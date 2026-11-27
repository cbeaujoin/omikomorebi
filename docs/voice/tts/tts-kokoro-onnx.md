# tts-kokoro-onnx.md — a pluggable TTS provider, and Kokoro-ONNX

**Status: shipped in 0.20.0 (design written 2026-11-22).** Companion to
`../pipeline/voice-pipeline-architecture.md`; it extends `voice-out.md` (the original
piper-only path) without changing what piper does. The phase status table in
`../pipeline/voice-v2-implementation-plan.md` records the release for each step.

## 1. Where we start

`voice/speak.py` is already almost a provider abstraction: it owns the
engine, and `server._speak` owns the policy (when to speak, the state, the
push, the temp-file lifetime). The pieces:

| Function | Contract | Used by |
| --- | --- | --- |
| `synth(text) -> wav_path` | raise on any failure; caller skips silently | `Daemon._speak`, `tts test` |
| `envelope(wav) -> [64 floats]` | any PCM rate, 20 ms hops | `Daemon._speak` → `tts:play` |
| `duration(wav) -> float` | 0.0 on a bad file | `Daemon._speak` |
| `play(wav) -> Popen \| None` | `pw-play` → `paplay` → `aplay` | `Daemon._speak`, `stop_tts` |
| `binary()/installed()/catalogue()` | piper on PATH/`~/.local/bin`, voices from disk | settings card (0.18.19) |

Two engines are enough to justify a seam, and the seam must not move the
policy: the daemon still decides *whether* to speak, the provider decides
*how*.

## 2. The provider interface

A provider is a module-level object in `voice/speak.py` (stdlib only, no
base classes for their own sake), registered by id:

```python
class Provider:                      # structural: duck-typed, not inherited
    id: str                          # "piper" | "kokoro"
    label: str                       # what the card shows
    def installed(self) -> bool      # binary/worker/assets present
    def health(self) -> dict         # {ok, detail, version, device, assets}
    def voices(self) -> list[dict]   # [{id, text, lang, current, available}]
    def synthesize(self, text: str, opts: dict) -> Synth
        # Synth = {wav: str, sample_rate: int, duration: float}
        # raises on failure; the caller owns (and unlinks) the temp file
    def stream_audio(self, text: str, opts: dict) -> Iterator[Synth]
        # sentence-sized chunks; the default implementation chunks the text
        # and calls synthesize() so a provider can ignore streaming entirely
```

Mapping onto today's code, so the refactor is mechanical:

| Interface | Today | After |
| --- | --- | --- |
| `synthesize` | `speak.synth` body | `piper.synthesize`, `kokoro.synthesize` |
| `stream_audio` | — | `speak.chunks(text)` + `provider.synthesize` per chunk (piper), or the worker's own stream (kokoro) |
| `voices` | `speak.catalogue()` | per provider; the card asks the active one |
| `health` | `installed()` | `installed()` + worker ping + asset checks |
| `envelope`/`duration`/`play` | shared | unchanged — they are format-agnostic |

`Daemon._speak` becomes: gate (unchanged) → `provider = speak.provider(config)`
→ for each `Synth` chunk: `tts:play` (with `seq`/`parts`) → play → wait.
The piper path stays byte-for-byte compatible; a piper reply is chunked only
when it is long enough to benefit (see §7).

**Why no plugin registry / entry points.** The plugin is copied into the
Omarchy plugins folder and validated by a gate; importing third-party
packages there is impossible (stdlib rule). Two in-tree providers with a
dict is the smallest thing that satisfies "selectable by config".

## 3. The Kokoro worker

`kokoro-onnx` requires `numpy>=2.0.2`, `onnxruntime>=1.20.1`,
`phonemizer`, `espeakng-loader`, and **Python `<3.14`**. The system Python
here is 3.15, so the library cannot live in-process even if the stdlib rule
were relaxed. Same shape as the wake worker:

- venv: `~/.local/share/omikomorebi/voice/venv` (Python 3.13, shared with
  openWakeWord; one `uv pip install` for both);
- entry: `~/.local/share/omikomorebi/voice/kokoro_worker.py` (shipped from
  `tools/voice/tts/kokoro/`);
- models: `~/.local/share/omikomorebi/voice/models/{kokoro-v1.0*.onnx,
  voices-v1.0.bin}`;
- lifetime: started on the first synthesis when `tts == "kokoro"`, kept warm
  for `kokoro.keep_warm_s` (default 120; `0` unloads just after the utterance, with a 1 s grace so a multi-clip line stays on one worker),
  stopped on provider switch, daemon stop, or idle timeout.

Protocol (NDJSON, one object per line; **one request, one reply**):

```json
→ {"op":"hello","protocol":1}
← {"event":"ready","protocol":1,"version":"0.6.1",
   "providers":["CPUExecutionProvider"]}

→ {"op":"synth","id":7,"text":"The kettle is on.","model":"…onnx",
   "voices":"…bin","voice":"af_heart","blend":"","speed":1.0,"lang":"en-us",
   "threads":0,"provider":"CPUExecutionProvider"}
← {"event":"chunk","id":7,"wav":"/tmp/omikomorebi-7.wav",
   "sample_rate":24000,"duration":1.42}

→ {"op":"voices","id":8,"voices":"…voices-v1.0.bin"}
← {"event":"voices","id":8,"voices":["af_heart","af_bella","ff_siwis"]}

→ {"op":"health","id":9}
← {"event":"health","id":9,"loaded":true,"providers":["…"]}
→ {"op":"stop"}
```

The model loads lazily on the first `synth` (the `hello` handshake stays
instant, so a broken asset is a fast failure, not a 4 s hang). **Sentence
chunking lives in the daemon, not the worker**: `speak.chunk_texts` splits
the spoken line, one `synth` per piece, and `_speak` keeps a one-slot
prefetch (chunk *n+1* is synthesized while *n* plays). That gives the same
time-to-first-audio as the library's `create_stream` without an async
protocol, and it keeps every engine on one code path.

Chunks are WAV files, not raw PCM on the wire: the daemon already knows how
to read a WAV with the stdlib (`speak.envelope`, `speak.duration`) and how
to play one (`speak.play`). It keeps the daemon's lip-sync path identical
for both engines and keeps the socket payloads tiny (a path + numbers).

## 4. Kokoro facts we build on

| Item | Value |
| --- | --- |
| Package | `kokoro-onnx==0.6.1` (MIT wrapper), model Apache-2.0 |
| Python | 3.10–3.13 (**not** 3.14+) |
| API | `Kokoro(model_path, voices_path)`; `create(text, voice, speed, lang)` → `(float32 ndarray, 24000)`; `create_stream(...)` async generator of `(samples, sr)`; `create_timed(...)`; `get_voice_style(name)` |
| Model assets (release `model-files-v1.1`) | `kokoro-v1.0.onnx` 325,505,369 B · `kokoro-v1.0.fp16.onnx` 163,527,961 B · `kokoro-v1.0.int8.onnx` 114,119,327 B |
| Voices | `voices-v1.0.bin` 28,214,398 B (style vectors; 24 kHz output) |
| Text front end | `phonemizer` + `espeakng-loader` (bundled espeak-ng data); system `espeak-ng` is the fallback if the loader is unavailable |
| Output | 24 kHz mono float32 → we write 16-bit PCM WAV in the worker |

Voice blending is the library's documented pattern, not a guess:

```python
style = np.add(k.get_voice_style("af_bella") * 0.6, k.get_voice_style("af_sky") * 0.4)
samples, sr = k.create(text, voice=style, speed=1.0, lang="en-us")
```

so our config string is parsed in the **worker** (`af_bella:60,af_sky:40` →
weights normalised to 1.0) and passed as an ndarray. `voice` alone is used
when `blend` is empty, `blend` wins when both are set (and the card says so).

`lang` is explicit (`en-us`, `en-gb`, `fr-fr`) and defaults from the voice
prefix (`af/am` → en-us, `bf/bm` → en-gb, `ff` → fr-fr, `ef/em` → es,
`if/im` → it, `pf/pm` → pt-br, `jf/jm` → ja, `zf/zm` → zh). The mapping is
configuration, not inference: an unknown prefix requires an explicit
`kokoro.lang` and the card refuses to save otherwise.

## 5. Configuration

```json
"tts": "off | piper | kokoro",
"piper": {
  "model": "~/.local/share/piper/voices/en_US-lessac-medium.onnx",
  "length_scale": 1.0,
  "volume": 1.0
},
"kokoro": {
  "model": "",
  "voices": "",
  "quantization": "fp32",
  "voice": "af_heart",
  "blend": "",
  "speed": 1.0,
  "lang": "en-us",
  "keep_warm_s": 120,
  "providers": ["CPUExecutionProvider"],
  "threads": 0,
  "chunking": "sentence"
}
```

An empty `model`/`voices` means the data dir's own models folder
(`$XDG_DATA_HOME/omikomorebi/voice/models/`), resolved when the worker is
asked; a path pins a file the provisioner did not install.

`tts` remains the engine string, i.e. `tts.engine` in the task's wording.
Mapping and rationale:

| Task wording | This config | Why |
| --- | --- | --- |
| `tts.engine: "piper" \| "kokoro"` | `tts: "off" \| "piper" \| "kokoro"` | it already is the engine; keeping it flat avoids a migration of `config.enabled()`, `set_provider`, `ctl tts`, the card, and the tests |
| `tts.kokoro.*` | sibling `kokoro: {…}` | exactly the existing `piper: {…}` shape |
| existing `tts: "off"` | unchanged | off means silence; no worker, no asset check |

Validation (in `config.config()`, same place as the current provider enum):
`tts` not in `("off","piper","kokoro")` → `off`; `speed` clamped to
`0.5–2.0`; `quantization` in `("fp32","fp16","int8")`; `keep_warm_s` clamped
to `0–3600`; `providers` filtered to what the worker reports at runtime (an
unknown value is dropped with a log line, not a crash).

`config.set_provider` grows the third value; `omikomorebi-ctl tts kokoro`
works with no CLI change beyond the help text.

## 6. Quantization trade-offs

Measured file sizes are upstream facts; speed and RAM are **targets to
measure on this machine** (20 cores, AVX2, **no AVX-512**, 31 GB RAM).

| Variant | Disk | CPU notes | Recommended for |
| --- | --- | --- | --- |
| `fp32` | 310 MiB | ORT runs native fp32; best accuracy | **default** here |
| `fp16` | 156 MiB | on x86 without AVX-512-FP16 the runtime widens to fp32 per op: smaller disk, usually **slower** | disk-tight machines; never sold as a speed win |
| `int8` | 109 MiB | dynamic quantisation; often 1.3–2× faster on AVX2 for transformer matmuls, with a small quality risk (test the voice) | RAM-tight or older CPUs; opt-in |

All three are published upstream in the same release, so provisioning is a
download + checksum, not a conversion step. The runtime logs the resolved
file and the provider it got (`CPUExecutionProvider`), and `voice doctor`
reports both. If a user brings a custom quantised file, `kokoro.model`
points at it and the checksum is recorded on first use.

`providers: ["CPUExecutionProvider"]` is the default. CUDA is opt-in and
documented with its cost: `onnxruntime-gpu` replaces the CPU wheel in the
worker venv, the CUDA EP is requested explicitly, and it reserves VRAM for
the whole worker's lifetime (`keep_warm_s`). On a machine that already runs
local LLM stacks, the doc's guidance is "leave Kokoro on CPU"; a `--gpu`
setup step exists for users who want it and know their VRAM budget.

## 7. Streaming and chunking

The reply is one bubble string; it is split into speakable chunks by
`sentence_chunks(text)`:

1. split on `[.!?…]` followed by whitespace, and on newlines;
2. merge neighbours under 40 characters (so "Yes." does not become its own
   clip) and hard-split anything over 240 characters at the last comma;
3. cap at 6 chunks; the remainder joins the last chunk (a long reply must
   not become a 20-clip queue);
4. never split inside a code fence (the envelope's `say` should not contain
   one, but the path is shared with `plain()`).

Pipeline per reply:

```
chunk 1: synthesize ──► tts:play(seq 1/3) ──► play ────────────► wait
chunk 2:            synthesize ──► tts:play(seq 2/3) ──► play ──► wait
chunk 3:                          synthesize ──► tts:play(seq 3/3) ──► play
```

- `tts:play` gains `seq` and `parts`; both optional, so an old overlay
  ignores them and still plays every chunk (it restarts its mouth timer per
  clip, which is visually correct).
- The state stays `speaking` across chunks; `stop_tts` sets the cancel flag,
  terminates the player, sends `{"op":"cancel"}` to the worker, unlinks the
  remaining temp files, and returns to `idle` once.
- Any chunk failure is logged and skipped; all chunks failing is a silent
  skip (today's behaviour). A partial reply is better than no reply.
- Piper is **always one clip** in practice: the spoken line is capped at the
  bubble limit (`contract.MAX_BUBBLE`, 240 characters), and the chunk threshold
  is that same cap, so a piper reply can never trip it. The chunker is
  provider-agnostic — the seam is what makes an engine that streams a
  one-line change — and it starts earning its keep when the bubble cap grows
  or a slower engine arrives.

Time-to-first-audio targets (measure, do not assume): piper ≤ 0.8 s for a
first chunk of ≤ 120 characters; Kokoro fp32 ≤ 1.5 s on CPU, int8 ≤ 1.0 s.
The measured table goes into `docs/voice/pipeline/voice-v2-measurements.md` after
implementation, together with RSS at keep-warm and at first load.

## 8. Assets and provisioning

Everything lives under `XDG_DATA_HOME`, never beside the plugin:

```
~/.local/share/omikomorebi/voice/
├── venv/                         # python 3.13: kokoro-onnx, openwakeword
├── kokoro_worker.py
├── wake_worker.py
├── models/
│   ├── kokoro-v1.0.onnx
│   └── voices-v1.0.bin
└── assets.json                   # url, size, sha256, installed_at per file
```

`bin/omikomorebi-wire voice setup|status|verify|remove` is the only writer:

- **setup** — ensure `uv`, create the venv if absent, `uv pip install`
  the pinned wheels, download the selected quantisation + voices (resumable,
  `curl`-equivalent through `urllib`), verify sha256 against
  `assets.json`, atomically `os.replace` into place, then run the worker's
  `health` as a smoke test. `--from-dir DIR` installs offline from a
  pre-downloaded folder; `--mirror URL` rewrites the base URL.
- **verify** — checksums + a 1-sentence synthesis to a temp WAV, deleted.
- **remove** — unlinks only the files it recorded; never `rm -rf` a path the
  user might have pointed at.
- **status** — versions, disk, whether the worker is loaded, device.

Why not fetch on first use silently: a 310 MiB download must be a deliberate
action with progress, and the settings card must be able to say "not
installed" before the user picks Kokoro (the 0.18.19 piper picker made the
same choice: report, never ghost-install).

## 9. Resources and concurrency

| State | Target |
| --- | --- |
| `tts: off` / piper | 0 worker processes |
| Kokoro cold (first synth) | ~2–4 s before the first chunk (load + warm-up); the card shows "loading…" |
| Kokoro warm, fp32 | RSS target ≤ 1.2 GB, no VRAM |
| Kokoro warm, int8 | RSS target ≤ 0.8 GB |
| Two workers armed (wake + kokoro) | target ≤ 1.6 GB combined; measured and recorded |
| Idle unload | `keep_warm_s` elapsed → worker exits, RSS back to 0 |

Details that matter:

- `threads: 0` = let ORT pick (it defaults to the core count; on a 20-core
  box that can starve the agent). Implementation sets
  `intra_op_num_threads` to `min(4, cores//2)` by default and documents the
  knob; the agent and the wake worker must keep their CPU.
- Only one synthesis at a time in the worker; a second request queues (the
  daemon serialises utterances anyway, and `cancel` drains the queue).
- The worker is reaped on daemon shutdown (`Daemon.stop`) and on provider
  switch; a leaked worker is a bug the integration test checks for.
- Both workers are started with `nice` +10 relative to the daemon so a
  synthesis never makes the companion stutter.

## 10. Failure, degradation, tests

| Situation | Result |
| --- | --- |
| venv missing / wrong Python | `kokoro.installed() == False`; the card greys the engine and explains; `tts: kokoro` is kept but silently silent (no crash) |
| assets missing/corrupt | `health` reports the file + expected sha256; engine unavailable |
| worker dies mid-reply | remaining chunks skipped, state returns to idle, one log line, next reply restarts the worker |
| espeak-ng data missing | worker reports it at `hello`; the setup step installs the loader or the system package |
| CUDA requested but unavailable | falls back to CPU with a log line; never loops |

Tests (see the plan for the full list): the provider contract is tested
twice, once against piper (real binary, skipped if absent) and once against
a **fake worker** — a stdlib Python script that speaks the protocol and
writes a beep WAV — so no test needs numpy, ONNX or the network.

For live tuning, the development bench in `tools/voice/bench/` samples the
worker's RSS at load, before shutdown and after the pid is gone; the last
`kokoro.rss` row carries `gone: true` and `0.0` MiB. That is the evidence for
the "idle unload returns the memory" row above. No test or user setting
starts it — see `tools/voice/bench/README.md`.

## 11. Decisions (settled 2026-11-22)

| Question | Decision |
| --- | --- |
| `tts` shape | **flat `tts: "off" \| "piper" \| "kokoro"`** (no `tts.engine`) — documented as the engine selector; `kokoro.*` is a sibling of `piper.*` |
| Default precision | **fp32** on this AVX2/no-AVX-512 machine; `fp16`/`int8` remain selectable in config and provisioning |
| Worker payload | **WAV chunk files** (path over the protocol), not raw PCM — the daemon keeps the same envelope/play path for both engines |
| Piper chunking | **never in practice**: the threshold is the 240-character bubble cap, so a piper line is always one clip; the shared chunker is for streaming engines |
| Text front end | **worker-owned** (`phonemizer` + `espeakng-loader` inside the worker); the daemon never duplicates G2P rules |
