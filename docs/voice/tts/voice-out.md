# Voice output — the answer, made concrete

> Piper and Kokoro both ship: piper is the first engine, Kokoro the opt-in
> second (0.20.0, with its settings card in 0.23.0). The provider seam is
> specified in `tts-kokoro-onnx.md`, and the end-to-end flow in
> `../pipeline/voice-pipeline-architecture.md`; everything described here is live.
> A third engine, Pocket TTS, is implemented in `tts-pocket.md` (phase 8,
> unreleased); its rows below are live in the code.

## The design

The companion manages voice itself rather than the host: an explicit provider
switch with a default, provider knobs in the same settings object, a
fire-and-forget speak path that can silently skip, and it hands a generated WAV
to Omi with its envelope rather than trying to sync anything itself. The engine
is **piper** by default, with **Kokoro** as the opt-in local engine; both are
CPU-only. The LLM's own tokens are the only "voice" when TTS is off. The
design is translated onto this machine's Linux plumbing.

What we refuse to mirror: the OpenRouter remote path. A public plugin cannot
assume an OpenRouter key, and remote TTS is exactly what a local-first
companion should avoid. The old self-hosted **soVITS** arm was removed in
0.17.0: it required a resident GPU server and a reference clip, and it could
not be verified on a stock Omarchy install. A future engine should be local,
installable from Arch, and testable without a private server.

## Provider table (TTS is off by default; this is what "on" means)

| Engine | What it is | Cost | Packaging on Arch | Verdict |
| --- | --- | --- | --- | --- |
| **piper** (default when enabled) | Offline VITS-class voices; one ~60 MB model file per voice, CPU-only, sub-second sentences. | tens of MB | `piper-tts` (AUR, `uv tool install piper-tts` also works); voices are separate data files. | **The shipped provider.** Cheapest to enable, cheapest to reason about, no GPU claim, nothing to host. |
| **kokoro** (opt-in) | Kokoro-82M via `kokoro-onnx`, a worker process, 24 kHz, sentence-streamed. | ~310 MiB fp32 model + 27 MiB voices, 488 MiB RSS warm | `uv` venv (Python 3.13) + published ONNX assets, one `omikomorebi-wire voice setup` | **Shipped** (0.20.0). See `tts-kokoro-onnx.md` and `../pipeline/voice-v2-measurements.md`. |
| **pocket** (opt-in) | Kyutai Pocket TTS through a worker in the existing voice venv, sentence chunks, 24 kHz. | ~219 MiB pinned English model + CPU torch in the shared venv + ~5–8 MiB per voice | `omikomorebi-wire voice pocket setup` (CPU-index venv + pinned assets); no cargo/cmake | **Phase 8, implemented (unreleased).** See `tts-pocket.md`. |
| OpenRouter TTS | Remote TTS via an LLM relay. | — | — | **Skipped** for the reason above. |

## The pipeline, as implemented

`server.py::_speak` runs the whole path on its own thread — it never blocks
the answer — and `speak.py` provides the three pieces:

1. **`speak.synth(text)` → a temporary WAV.** piper: the `piper` binary
   (`PATH`, then `~/.local/bin`, where the PyPI package puts it) with
   `--model` the configured voice (default
   `~/.local/share/piper/voices/en_US-lessac-medium.onnx`) and
   `--length-scale` only when it differs from 1.0, text on stdin, 180 s
   timeout, an empty file counts as failure. It raises; the caller skips.
2. **`speak.envelope(wav)` → the mouth curve.** RMS over 20 ms hops,
   attack 0.35 / release 0.18 smoothing, gain 3.2, floor 0.02, pooled to
   64 points so the socket line stays small. `speak.duration(wav)` gives the
   clip length the avatar spreads those points over.
3. **The daemon plays it.** `_speak` sets the state to `speaking`, pushes
   `tts:play {"file", "envelope", "duration"}` so the avatar's mouth follows
   the audio, then `speak.play` (pw-play, else paplay, else aplay), waits for
   the clip, unlinks the temp file, and returns the state to `idle` if it is
   still `speaking`.

**What is spoken.** A voice or dictation turn goes into Omi's agent session.
Omi's workspace carries an instruction (`AGENTS.md`, also `CLAUDE.md` and
`GEMINI.md`), generated from `daemon/omikomorebi/agent/instructions.md` (edit
that file to change the wording, the voice or the standing answers): the agent ends every answer with one JSON envelope —
`detail` (the full chat answer), `bubble`/`say` (the short spoken view) and
`expression`/`mood`. The spoken line is `say` (else `bubble`), bounded to the
bubble limit; the chat shows `detail`. Because OpenCode caches a project's
instructions, the first turn of a session also carries the contract inline
(hidden from the panel; it leads with "Always answer in <language>." when the
wizard or Settings set one); a reply outside the envelope is shown as plain text
and re-arms the contract for the next turn. There is no second model call.
`reply.speak` (Settings → Voice → Agent replies) can keep replies bubble-only.

### The sample line

The play button in Voice settings and the wizard, and `omikomorebi-ctl tts
test`, speak a welcome line rather than a fixed English sentence.
`voice/welcome.py` holds "Hello, I am Omi." in the same 20 languages the reply
and hearing pickers offer; the resolver accepts display names (`Français`),
English keys (`French`), codes (`fr`) and region hints (`fr-CA`). The reply
language wins because it shapes spoken answers; when it is empty ("Match the
user"), the hearing language is the next best hint, and with neither set the
sample stays English. The `tts test` reply names the line and its language, so
the CLI can show what was requested. This is only a probe — no config key is
added, and real replies still speak the agent's `say` field. Pocket's pinned
English checkpoint may mispronounce non-English lines; the picker's language
tags still describe the voice's source, not a text-language switch.

The gate is `Daemon._voice_on()` plus `reply.speak`: voice is on only when
`tts` is not `off`, `reply.speak` is true, **and** the effective voice mute is
off — a sleep or media hold counts as a mute even when the config baseline
says otherwise. A failed synth or a missing
player is a silent skip — the bubble is already on screen, so TTS never blocks
or replaces text. The bubble is not on a clock while the voice talks: the
daemon holds the line until the last clip has played and only then starts the
reading pause, so a long answer never fades out mid-sentence.

### Mutes

The config's `muted` booleans are the **baseline** — the user's standing
intent, what the middle-click / menu / `omikomorebi-ctl mute` write. Holders
add on top without touching it (`voice/mutes.py`): a key is *effectively* muted
when the baseline holds it or any active holder does.

- **sleep**: sleeping engages the `sleep` holder on `listen` **and** `voice`
  (he closes his ears and his mouth); waking releases it;
- **media**: while music plays, the `media` holder engages whichever of
  `listen`/`voice` the media settings ask for (re-engaged every tick, so a
  settings change mid-playback applies), and releases when it stops.

Because a release recomputes from the baseline, a mute the user makes while a
hold is active survives the release — the old snapshot-and-restore model used
to clobber it. Composition holds in both orders (sleep → music, music →
sleep) and by key — that is what the tests cover.

## Where we deliberately diverge

- **No sanitize step.** Komorebi ports `sanitize_for_tts` because its model
  returns prose. Ours returns one strict JSON object (the `agent/contract.py` gate
  flattens and bounds every string to 240 characters before anything is
  shown or spoken), so there is nothing to sanitize: the `say` field is
  already the plain line that is synthesized. The strict contract makes the
  sanitizer unnecessary, not the other way around.
- **No echo-cancel sink.** The renderer-owns-echo design (a dedicated capture
  sink with `webrtcns2`, omavoice's pattern) is not implemented: the daemon
  plays through the normal sink and captures from the default source. In
  practice Omi only listens on demand (a manual listen, or a phrase the
  VAD cut while idle), so speaking rarely overlaps hearing. Kept open in the
  plan.
- **A whole WAV per answer.** piper writes the clip; there is no streaming of
  audio. The clip is synthesized, enveloped and played in one pass.

## The knobs

In `~/.config/omikomorebi/config.json`, next to the provider switch — the
knobs belong to the provider the user chose, not to the product:

| Key | Meaning |
| --- | --- |
| `tts` | `off` (default) \| `piper` \| `kokoro` \| `pocket` |
| `piper.model` | the voice file (default `~/.local/share/piper/voices/en_US-lessac-medium.onnx`; the settings card offers the `.onnx` files found there — and in the configured model's own folder — as a picker) |
| `piper.length_scale` | prosody: >1 slower, <1 faster (default 1.0; the flag is only passed when it differs) |
| `kokoro.voice` / `kokoro.blend` | a style name (`af_heart`), or a weighted blend (`af_bella:60,af_sky:40`) that wins over `voice` |
| `kokoro.speed` / `kokoro.lang` | 0.5–2.0; a language, filled from the voice prefix when empty |
| `kokoro.keep_warm_s` | how long the worker stays loaded; 0 unloads just after the line |
| `pocket.voice` / `pocket.language` / `pocket.quantize` | any pinned catalog voice shown as `name (language)` (three carry non-commercial terms), the pinned asset language (`english`) and int8 weights, plus `pocket.keep_warm_s` (0–3600); see `tts-pocket.md` |

## Lip-sync

Komorebi drives the mouth from the audio it is already holding: an RMS
envelope over 20 ms hops, attack 0.35/release 0.18, gain 3.2, floor 0.02 —
deliberately not a viseme model ("no phoneme library here"). We port exactly
that: the envelope is computed in the daemon, sent with `tts:play`, and the
avatar spreads its 64 points over the clip's duration with a timer, opening a
small mouth bar under the eyes (the kit has no mouth pieces, so this one is
ours). No viseme suggestions, no `ParamMouthOpenY`, no sync slider — the
envelope and the duration are the sync.

When tuning preflight, chunking or playback latency, use the development
bench in `tools/voice/bench/`; its `speak.*` spans (preflight, first chunk,
TTFA, per-chunk synth/playback, total) are off by default and are not part of
the user's voice settings. See `tools/voice/bench/README.md`.
