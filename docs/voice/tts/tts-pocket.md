# tts-pocket.md — Pocket TTS as a third provider

> **Status: phase 8 implemented in the tree, unreleased.** The code is here;
> there is no version tag for it yet. This note extends the provider seam in
> [`tts-kokoro-onnx.md`](tts-kokoro-onnx.md) and the engine table in
> [`voice-out.md`](voice-out.md); the end-to-end flow stays in
> [`../pipeline/voice-pipeline-architecture.md`](../pipeline/voice-pipeline-architecture.md).

## 1. Why this engine, and where it runs

Kyutai's [Pocket TTS](https://github.com/kyutai-labs/pocket-tts) is a local
CPU TTS with a ~200 ms first chunk, 24 kHz mono output, a small catalog of
named voices, and pinned model revisions. It passes the test this repo set for
a future engine in `voice-out.md`: local, testable without a private server,
and installable without a separate runtime stack. It is the third provider
after piper and Kokoro — not a replacement for either.

**Decision made: run the Python package in the existing voice venv, through a
worker process.** `omikomorebi-wire voice setup` provisions
`~/.local/share/omikomorebi/voice/venv` (Python 3.13 here) for the Kokoro and
wake workers. `pocket-tts` 4.0.1 supports Python 3.10–3.14, so 3.13 fits. Phase
8 adds packages to that same venv — not a second one — and a third worker
program beside `kokoro_worker.py` and `wake_worker.py`. This keeps the golden
rule intact: the daemon stays stdlib-only and only writes JSON lines to the
worker.

We are **not** using the AUR `pocket-tts` source package: its PKGBUILD runs
`cargo build --frozen --release` with `cargo` and `cmake` as makedepends. The
AUR `pocket-tts-bin` package would avoid that build, but it is still a
separate Rust binary with its own update path, which buys nothing over the
Python API for a keep-warm worker. The Python package pulls torch, so install
it from PyTorch's own **CPU wheel index**,
`https://download.pytorch.org/whl/cpu`. PyPI's Linux torch wheel declares the
`nvidia-*`/`cuda-*` wheels as dependencies (~3 GB extra, per Pocket TTS's own
README); the CPU wheel at `2.15.0+cpu` is a ~200 MB download with no NVIDIA
packages. There is no `torch-cpu` or `pytorch-cpu` package on PyPI — the
special *index* is the mechanism.

Two licensing limits shape the config: the model weights are CC BY 4.0, and
voice licenses differ by source. The plugin pins **all 27 upstream voices**,
with per-source attribution and terms in `THIRD_PARTY.md`: 24 CC0 or CC BY 4.0
voices plus three under non-commercial terms (`cosette`, `jean`, `rafael`). The
non-commercial voices are selectable but carry CC BY-NC / CC BY-NC-ND
restrictions; check those terms before commercial use. Nothing is vendored —
setup downloads the pinned files into the user's own data directory. Arbitrary
voice cloning from a path or URL is deliberately unsupported: upstream
prohibits cloning without consent, and this plugin has no consent UI.

## 2. The provider, as implemented

One module, `daemon/omikomorebi/voice/providers/pocket.py`, implements the
same contract as `kokoro.py`:

| Surface | What it does |
| --- | --- |
| `id`, `label` | `pocket`, `pocket` |
| `venv_python()`, `worker_script()` | the shared voice venv and `…/voice/pocket_worker.py` |
| `installed()` | venv + worker script + pinned config/model/tokenizer + chosen voice embedding |
| `health()` | `voice doctor` / settings note: python, worker, model, voice, language, quantization, voice count, worker alive |
| `voices()` | the pinned catalog as `[{id, text: "name (language)", current}]`; the configured voice always leads |
| `synthesize(text, opts)` | one NDJSON request to the worker; returns `base.Synth`; raises on any failure |

`tools/voice/tts/pocket/pocket_worker.py` reuses
`voice/providers/worker.py`'s client side unchanged: `hello` → `ready`, then
`{"op":"synth", "id":…, "text":…, "config":…, "voice":…, "quantize":…,
"language":…}` → one `chunk` reply with a temp WAV. The worker loads
`TTSModel.load_model(config=…, quantize=…)` once, caches the selected voice
state from a local `.safetensors` embedding with
`get_state_for_audio_prompt()`, calls `generate_audio()`, and writes a 24 kHz
16-bit mono WAV with stdlib `wave` plus numpy's float→PCM conversion (no
scipy). A keep-warm timer like Kokoro's holds the model between lines; a
worker error or a provider switch reaps it. `worker_pid()` feeds the dev
bench's RSS sample. No torch, numpy or safetensors is imported by the daemon.

The local YAML is a pinned copy of upstream `pocket_tts/config/english.yaml`
with both `weights_path` keys and `tokenizer_path` replaced by absolute paths
under the data dir. The earlier open question is resolved: 4.0.1 accepts
plain local paths, so inference never reaches Hugging Face. The worker also
accepts embeddings only as local `.safetensors` files; it never fetches a URL
or clones a voice from an audio prompt.

**What "pinned to English" means.** It is a model/tokenizer pin, not a voice
count alone: the installed `english.yaml`, weights and tokenizer come from the
upstream English checkpoint, and all 27 embeddings are the English-checkpoint
versions. The picker always lists the whole catalog, whatever the reply or
hearing language is: a missing embedding is marked `(not installed)` but stays
selectable, so a setup made before a catalog expansion cannot trap the choice.
`pocket.language` is metadata for health and the worker contract; the
worker does not select a model from it. Setting Omi's reply language to French
therefore changes the agent's answer but does not give Pocket a French
tokenizer — the English model would mispronounce it. The picker shows each
voice as `name (language)`, using upstream's source-language tag: `daan (Dutch)`,
`estelle (French)`, `giovanni (Italian)`, `juergen (German)`,
`lola (Spanish)` and `rafael (Portuguese)`; the rest are English. That label describes the voice, not a
selected text language. Upstream also publishes non-English checkpoints with
their own embeddings, but provisioning five more ~219 MB models would need a
separate asset and worker-selection phase. Until then there is deliberately no
"TTS text language" option here: it would be a control with no asset behind it.
The catalog is pinned files, not arbitrary voice paths or cloning.

**Sentence chunks, like Kokoro.** A warm worker makes process startup a
non-issue, so `speak.chunk_texts` keeps its normal sentence split for Pocket;
the daemon can play the first sentence while the rest is synthesized. Phase 8
uses whole-WAV chunks, not `generate_audio_stream`: streaming would need a new
NDJSON event and a streaming player, both deferred. Envelope, duration and
state handling stay in `speak.py` / `server.py`, unchanged.

## 3. Provisioning and assets

`omikomorebi-wire voice pocket status|setup|verify|remove` extends the existing
wire helper without changing the daemon's install path:

1. Check free disk against what is actually missing: absent pinned files plus
   a 256 MB copy headroom, and a 2 GB budget for CPU torch when the shared venv
   does not exist yet. A refresh that only adds embeddings therefore runs with
   a few hundred MB free; it no longer inherits Kokoro's flat 5 GB preflight.
2. Install into the **same** venv with one uv call, using the CPU index as an
   extra index rather than replacing PyPI (the CPU index has torch's own
   dependencies but not Pocket's `einops`/`typer`):

   ```bash
   uv pip install --python "$DATA/voice/venv/bin/python" \
     --index https://download.pytorch.org/whl/cpu \
     -r tools/voice/tts/pocket/requirements.in
   ```

   `requirements.in` pins `torch==2.15.0+cpu`, `pocket-tts==4.0.1` and
   `numpy==2.5.5`. uv 0.12.24 was dry-run checked on 2026-11-27: it resolves
   49 distributions (39 installed) with **no** `nvidia-*` packages.
   (`--index-url` is deprecated in this uv; `--index` is the flag that keeps
   PyPI as the default.) Setup re-checks the installed distribution list for
   `nvidia-*` and refuses to continue if any appear.
3. Copy `pocket_worker.py` into the flat voice data dir, as the other workers
   are copied.
4. Download and verify size + sha256 for the pinned English weights and
   tokenizer from `kyutai/pocket-tts-without-voice-cloning` at revision
   `a7056f505a4a8ca72d8b5fb1440071d6f1a35739`: the 219,029,196-byte
   `model.safetensors`, the 245,020-byte `tokenizer.json`, and 27 voice
   embeddings (3.6–7.6 MB each). All 29 pins, with their hashes and
   destinations, live in `setup/wire.py`'s `POCKET_ASSETS`; the hashes come from the
   pinned tree's LFS OIDs. The catalog covers every upstream voice, including
   the three non-commercial ones, and `pocket_voice_label()` adds the language
   tag. `setup --from-dir DIR` copies the same files from a local mirror for
   offline installs; accept the model card's terms once if a plain fetch asks
   for credentials. `verify` re-checks every size/hash plus the generated
   YAML; `remove` deletes only Pocket's own files and manifest keys, leaving
   Kokoro, wake and any user-dropped voice alone.

No cargo, cmake, AUR install or symlinks inside the plugin root.

## 4. Settings, tooling and tests

| Surface | Change |
| --- | --- |
| `config.py` | `pocket` in the closed `tts` enum and `set_provider()`; a bounded `pocket` block (`voice`, `language` = `english`, `quantize`, `keep_warm_s` 0–3600) with a default voice from the pinned catalog |
| `qml/plugins/cards/VoicePicker.qml`, `SettingsCard.qml`, `SetupCard.qml` | a third choice button, a pinned voice picker, full/int8 weight buttons, install note, wizard summary and search anchor; all driven by `pocketReady` / `pocketVoices` / `pocketNote` in the config reply |
| `commands.py` / `bin/omikomorebi-ctl` | no new verb: `tts off\|piper\|kokoro\|pocket\|status\|test` covers it, exactly as for Kokoro |
| `bin/omikomorebi-wire` / `setup/wire.py` | `voice pocket …` provisioning, sandbox-testable |
| `mise.toml` | `voice:tts:pocket:setup\|verify\|check`, namespaced under `voice:tts:`. `setup`/`verify` stay outside `check` (torch + assets are large); `check` compiles the worker, and its fake-worker tests also run in `check` via `daemon:test` |
| `daemon/tests/fixtures/fake_pocket_worker.py`, `daemon/tests/` | the Kokoro fake-worker shape with a real 24 kHz WAV: enum, health, catalog, chunking, keep-warm, wire setup/verify/remove and provider-set expectations |

No test may install a package, download a model, import torch, open the mic or
touch the live config: `HOME` and the data dirs stay sandboxed. The bench
stays dev-only: a `pocket.rss` span is a no-op unless
`OMIKOMOREBI_VOICE_BENCH=1`, with no config key, Settings row, ctl verb or
runtime dependency.

## 5. Live handoff (manual, when you're back)

The automated gate deliberately does not enable voice or touch the microphone.
To record the numbers that phase 8 leaves open, on the real desktop:

```sh
systemctl --user set-environment OMIKOMOREBI_VOICE_BENCH=1
systemctl --user restart omikomorebi
bin/omikomorebi-ctl tts pocket
bin/omikomorebi-ctl tts test          # localized "Hello, I am Omi." line
mise run voice:bench:read --json      # speak.ttfa + pocket.rss, and live worker RSS
bin/omikomorebi-ctl tts off           # restore the usual quiet default
systemctl --user unset-environment OMIKOMOREBI_VOICE_BENCH
systemctl --user restart omikomorebi
```

Watch the bubble and lip-sync during the test: they should be unchanged. Record
`mise run check`, `voice pocket status` and the bench reply in the release note;
do not edit `voice-v2-measurements.md` with guessed values. The bench reply is
read-only, and `pocket.rss` is a no-op without the environment gate.

## 6. Acceptance

1. `mise run check` is green: tests, marketplace gate, avatar checks and
   A2UI conformance. The new tests drive a fake worker, not torch.
2. `omikomorebi-wire voice pocket setup` provisions offline-usable assets in
   a sandbox (covered by tests); `verify` passes, `remove` deletes only what
   it wrote, and no `nvidia-*` wheel appears in the venv.
3. `omikomorebi-ctl tts status` and Settings → Voice show Pocket as installed
   with its catalog; selecting it, switching away and back leaves no worker
   running after the keep-warm window.
4. A real desktop turn with Pocket selected should speak with bubble and
   lip-sync unchanged. Follow §5 to measure TTFA/RSS with the dev bench instead
   of guessing; voice is normally off, so this deliberate temporary enable is
   **not** part of phase 8's gate.
5. `THIRD_PARTY.md`, the in-app About card, `README.md`, `AGENTS.md` and
   `CHANGELOG.md` name the engine, its MIT code and CC BY 4.0 model, with the
   per-voice licenses of the shipped catalog.

## 7. Explicitly out of scope

Streaming playback, echo-cancel sink, GPU execution, voice cloning, a new
control verb, a second venv, the Rust/AUR builds and any daemon dependency.
Those are separate phases; the deferred items are listed in `voice-out.md`.
