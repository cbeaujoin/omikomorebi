# voice-pipeline-architecture.md — wake word → voxtype → agent → TTS

**Status: all voice-v2 phases shipped (0.19.0 – 0.25.0); later releases added
push to talk (0.29.0), its configurable key (0.29.1) and key capture, mouse
buttons included (0.30.0).** This document and its three companions are the
contract for `voice-v2`; they extend `../tts/voice-out.md` (TTS) and `../stt/voxtype.md`
(STT). The measured results are in `voice-v2-measurements.md`.

| Document | Covers |
| --- | --- |
| `voice-pipeline-architecture.md` (this) | the end-to-end flow, the audio paths, the state machine, echo gating, budgets |
| `../wake/wakeword-openwakeword.md` | the wake-word subsystem, its config, and the custom-model training pipeline |
| `../tts/tts-kokoro-onnx.md` | the TTS provider abstraction and Kokoro-ONNX |
| `voice-v2-implementation-plan.md` | phases, file-by-file changes, tests, acceptance |

## 1. The 0.18.21 baseline

Everything below is shipped and tested; the design must slot into it rather
than replace it.

| Piece | Where | What it does |
| --- | --- | --- |
| Settings | `daemon/omikomorebi/config.py` | one JSON file, deep-merged patches, closed enums |
| Socket | `daemon/omikomorebi/server.py` | NDJSON to the overlay/bar; one JSON line per ctl verb |
| Ear (one-shot) | `voice/ear.py::hear` | `pw-record` (else `arecord`) → temp WAV → `voxtype transcribe` |
| Ear (always) | `voice/ear.py::stream` | one `pw-record` pipe, RMS VAD, 30 ms frames, 750 ms trailing silence, `ask` per phrase |
| Mutes | `voice/mutes.py` | baseline + holders (`sleep`, `media`); "effectively muted" = baseline ∪ holders |
| TTS | `voice/speak.py` + `server._speak` | piper binary → temp WAV → envelope → `speak.play` (`pw-play`/`paplay`/`aplay`) |
| States | `contract.STATES` | `offline idle listening transcribing thinking speaking sleeping error` |
| Bar mirror | `state.py` | `state.json` so the bar works while the socket is down |

Two constraints from `AGENTS.md` shape every decision below:

1. **The daemon is stdlib-only.** `daemon/requirements.in` holds `pytest`
   and nothing else. `numpy`, `onnxruntime`, `openwakeword` and
   `kokoro-onnx` may not be imported by the daemon.
2. **Tests never touch the machine.** No test may open the mic, load an
   ONNX model, or write the live config.

The repo already solves (1) by *driving programs*: `pw-record`, `voxtype`,
`piper`, `omarchy-shell`, the agent CLIs. voice-v2 keeps that model and adds
two **worker processes** behind the same kind of line protocol.

## 2. Target architecture

```
                     ┌─────────────────────────────┐
   mic (PipeWire) ──►│ capture clients (no lock)   │
                     └──────────────┬──────────────┘
                                    │ 16 kHz s16 mono, 80 ms frames
                     ┌──────────────▼──────────────┐
                     │ wake worker (own venv)      │
                     │  openWakeWord ONNX          │
                     │  mel → embedding → head     │
                     │  + silero VAD for utterance │
                     └──────────────┬──────────────┘
                        wake / utterance events
                                    │ NDJSON over stdio
┌───────────────┐       ┌───────────▼────────────────┐      ┌──────────────────┐
│ overlay / bar │◄──────┤ daemon (stdlib only)       ├─────►│ agent session    │
│  QML, pure    │ push  │  config · mutes · states   │ ask  │ (opencode/…)     │
│  view         │       │  ear · speak · roaming     │      └──────────────────┘
└───────────────┘       └───────────┬────────────────┘
                                    │ synth
                     ┌──────────────▼──────────────┐
                     │ TTS provider                │
                     │  piper: subprocess (today)  │
                     │  kokoro: worker (own venv)  │
                     └──────────────┬──────────────┘
                                    │ WAV chunks → envelope
                     ┌──────────────▼──────────────┐
                     │ pw-play / paplay / aplay    │
                     └─────────────────────────────┘
```

**Why workers, not libraries.** A crash in `onnxruntime` must not take the
companion down; a disabled feature must cost exactly zero processes, zero
RAM and zero CPU; and the daemon must keep running on a stock Python 3.15
where `kokoro-onnx` refuses to install (it requires `<3.14`). The worker
pattern gives all three for free, and it is already how voxtype, the agents
and piper are used.

**What a worker is:** a long-lived (or lazily started) child process ran from
its own venv under `~/.local/share/omikomorebi/voice/venv`, speaking NDJSON
on stdin/stdout, one request/event per line, stderr reserved for logs the
daemon prefixes with `omikomorebi:`. Workers hold no config and write no
config: the daemon is still the single source of truth.

## 3. Audio paths

| Path | Rate / format | Owner | Lifetime |
| --- | --- | --- | --- |
| Wake capture | 16 kHz, s16, mono | wake worker (`pw-record --target … -`) | while wake is enabled |
| Utterance capture | same stream | wake worker (continuation after a trigger) | one utterance |
| Manual / always listen | 16 kHz, s16, mono | daemon (`ear.py`) | one shot / while allowed |
| TTS playback | 24 kHz (kokoro) or 22.05 kHz (piper), s16 | daemon (`speak.play`) | per chunk |

**Shared microphone.** PipeWire mixes capture: a second client may open the
same source while voxtype's daemon (or the daemon's own `pw-record`) is
recording. Nothing in the design asks for exclusive access, and nothing
stops the user's push-to-talk from working while Omi is armed. On a machine
without PipeWire the `arecord` fallback is still shared by ALSA's `dsnoop`
only if the user configured it; the docs and the settings note say so
explicitly instead of pretending otherwise. The wake worker logs the source
it resolved (the same resolution order as `ear.default_source()`) so a
`pactl list source-outputs` check is easy.

**Why the worker owns the utterance capture.** After a trigger, the worker
already has the stream, the frame clock and (optionally) silero VAD; letting
it write the utterance WAV removes a second `pw-record` spawn (~150 ms), a
hand-off race, and any gap between the wake phrase and the first command
word. The daemon keeps the transcription and the `ask`, because those are
its policy. `voxtype record start/stop` is **not** used: `docs/voice/stt/voxtype.md`
already records why (clipboard + OSD, no stable stdout, and it owns the
user's recording state).

**Rates.** 16 kHz is what openWakeWord and voxtype both want; 24 kHz is
Kokoro's output. The daemon never resamples: piper/kokoro produce WAV at
their own rate, `pw-play` handles it, and `speak.envelope()` already reads
any PCM rate from the WAV header.

## 4. The state machine

`contract.STATES` is closed and the QML faces key off it, so voice-v2 adds **no
state**. "Armed" is a runtime flag, not a face.

```
            wake score ≥ threshold (armed, idle, unmuted)
   idle ────────────────────────────────────────────────► listening
     ▲                                                      │ utterance end
     │                                                      ▼
     │            agent reply (bubble)                 transcribing
     │◄─────────────────────────┐                            │
     │                          │                            ▼
     │                     speaking ◄── reply.speak   thinking ──ask──► agent
     │                          │
     └──────────────────────────┘ (clip ends; if still speaking → idle)
```

| Transition | Trigger | Guards |
| --- | --- | --- |
| `idle → listening` | wake event from the worker | armed, effective `listen` mute off, not sleeping, no panel open, not busy, cooldown elapsed |
| `listening → transcribing` | worker emits `utterance` | text length > 0 |
| `listening → idle` | worker emits `empty` | no bubble, no error (a silent miss is not an error) |
| `transcribing → thinking` | transcript non-empty after noise filtering | same filters as `ear.NOISE` |
| `thinking → speaking` | reply with `reply.speak` and `_voice_on()` | unchanged from today |
| `speaking → idle` | last chunk played | unchanged |

Guards reuse what exists: `effective_muted()["listen"]`, `state == "idle"`,
`panel_open`, `_always_busy`, `cancel_event`. Sleeping already engages the
`sleep` holder on `listen` **and** `voice`, so a sleeping Omi cannot be
woken by a false accept.

**Always-listen vs wake word.** They are two listening modes, not two
switches: both use the same microphone and only one capture loop runs. The
settings card offers one choice — *off*, *wake word*, *always listen* — and
picking one turns the other off. The daemon enforces the same rule for a
hand-edited config: the wake worker is the ear whenever `wakeword.enabled` is
true, and `always_allowed()` requires `not wake.armed()`, so the daemon's own
VAD stream stands down the moment the ear arms. The one case where both
settings may be true is **fallback**: when the wake word cannot arm (no model
installed, the worker backing off after a crash) `armed()` is false and
Always listen takes the microphone on the next 0.6 s poll — and hands it back
when the ear returns. Turning either off hands the mic back without a restart.

**Which panels close the ears.** Settings, the setup wizard and the menu pause
both modes: you are configuring Omi, not talking to him. The **chat** does not
pause them — it is the conversation surface, so a hands-free mode keeps working
with the panel open. In Always listen the chat therefore hides its dictation
button (the ear already has the microphone); in wake word and off it stays, and
a second click ends a capture early.

## 5. Echo / self-trigger guard

A wake word detector that hears the companion's own voice will loop. The
guard is a **reason set**, mirroring `voice/mutes.py`, not a boolean:

| Reason | Engaged | Released |
| --- | --- | --- |
| `tts` | just before `speak.play`, held across all chunks of one utterance **+ 250 ms tail** (room reverb outlives the clip) | after the tail |
| `utterance` | on `wake`, while the command capture runs | after the WAV is handed to the transcriber |
| `media` | while `media.kind == "music"` and `wakeword.pause_on_media` | when it stops |

While any reason is held the worker keeps reading frames (so the pipe never
backs up) but **skips inference and drops the frame**; a `pause`/`resume`
line tells it which. `wakeword.keep_capture_when_paused: false` closes the
capture instead, for battery on laptops; the trade is ~150 ms of re-open
latency on resume. Echo gating is **not** configurable off by default:
missing a wake while Omi talks is annoying, waking himself up in a loop is
unusable. An `echo_guard: "always" | "off"` escape hatch is documented in
the wake-word spec with a warning in the settings card.

Note the ordering rule: the guard is engaged by the daemon *before* the
player starts, and released *after* the player exits. A wake event already
in flight when TTS begins is dropped (the daemon checks the guard again on
receipt), so a race cannot slip a self-trigger through.

## 6. One turn, end to end

```
t+0      mic frame (80 ms) scored 0.71 ≥ 0.55          worker
t+0      {"event":"wake","model":"ghostmi","score":0.71}
t+0      daemon: guard.check() · cooldown ok · state=idle
t+0      daemon: state listening · push "wake 1" · worker: capture utterance
t+0..    worker: VAD opens after speech, closes after 1.8 s silence (cap 15 s)
t+2.4    {"event":"utterance","wav":"/tmp/omikomorebi-…wav","speech_ms":1900}
t+2.4    daemon: state transcribing · voxtype transcribe (language pinned)
t+3.1    transcript "what's on my screen?" → ask()
t+3.1    daemon: state thinking · worker: pause("utterance") released
t+9.0    agent reply + envelope → bubble → state speaking
t+9.0    guard.pause("tts") · synth chunk 1 (piper ~0.4 s / kokoro ~0.9 s)
t+9.4    tts:play {seq:1, parts:3, …} · play · synth chunk 2 in parallel
t+14.2   last chunk ends · +250 ms · guard.resume("tts") · state idle
```

Budgets to verify (measured, on this machine — 20 cores, AVX2, no AVX-512):

| Segment | Target | Notes |
| --- | --- | --- |
| Frame → wake event | ≤ 120 ms | 80 ms frame + ~10–20 ms inference + line hop |
| Wake → capture open | 0 ms | same stream, no re-open |
| Silence → `utterance` | as configured (1.5–2.0 s) | the dominant, deliberate delay |
| Transcribe | ≤ 2 s | voxtype `base`; unchanged from today |
| TTS time-to-first-audio | piper ≤ 0.8 s, kokoro ≤ 1.5 s | first sentence chunk |
| Resident cost, armed | measure (target ≤ 350 MB, ≤ 3 % of a core) | worker + 80 ms loop |
| Resident cost, disabled | 0 processes, 0 MB | worker not started |

## 7. Surfaces (config, IPC, UI)

Config (flattened, matching today's style — the full schema is in each
sub-document):

```json
"tts": "off | piper | kokoro",
"piper": { "model": "…", "length_scale": 1.0, "volume": 1.0 },
"kokoro": { "voice": "af_heart", "speed": 1.0, "lang": "en-us", "keep_warm_s": 120 },
"wakeword": { "enabled": false, "model": "ghostmi", "threshold": 0.55,
              "utterance": { "silence_ms": 1800, "max_s": 15 } }
```

`tts` stays a flat string enum (`off`/`piper`/`kokoro`) instead of becoming
`tts.engine`: it is already the engine selector, every existing read
(`config.enabled()`, `set_provider`, the settings card, `omikomorebi-ctl tts`)
depends on it, and the per-engine knobs already live in sibling objects
(`piper.*`). `docs/voice/tts/tts-kokoro-onnx.md` has the mapping table and the
migration note (none needed: an unknown engine still degrades to `off`).

IPC additions (all additive; the protocol rule is one line in, one line out):

| Kind | Verb | Meaning |
| --- | --- | --- |
| ctl | `wake on \| off \| status \| test` | runtime toggle, live scores, a 30 s probe |
| ctl | `tts kokoro \| piper \| off \| test` | engine switch (existing verb, new value) |
| ctl | `voice doctor` | worker/venv/assets health, one line each |
| push | `wake <0\|1>` | armed indicator for the overlay/bar |
| push | `tts:play {…, seq, parts}` | per-chunk playback; `seq`/`parts` are optional for old overlays |
| reply | `wakeword`, `kokoro` in `config` reply | the settings card is a pure view of them |

Settings card: a new **Wake word** sub-block under Voice (toggle, model
picker, threshold slider, trailing-silence slider, "test" that prints live
scores), and Kokoro rows in the existing **Voice** block (engine, voice,
speed, quantization + asset status). Wizard: one question — "Hands-free
wake word?" — off by default. All of this shipped in 0.20.0–0.23.0.

**Push to talk (0.29.0–0.30.0)** is a fourth hands-free mode beside off, wake
word and always listen. A runtime Hyprland press/release binding on a key or
mouse button — captured by pressing it in Settings, F8 by default — opens the
same `ear.record` path; the release transcribes and sends the phrase as a
chat turn. It shares the one-turn slot with the other ears, and writes
nothing into `~/.config/hypr`.

## 8. Privacy and failure behaviour

- **No recording at rest.** Utterance WAVs are temp files, unlinked after
  transcription (today's rule). Wake frames are scored and dropped.
- **One switch, no hidden capture.** `wakeword.enabled` off stops and reaps
  the worker; the settings card shows the armed state; a `pw-record`
  process existing is the ground truth a user can inspect.
- **Degrade, never block.** Missing venv/model/worker → wake is "unavailable"
  (not armed, status says why); TTS failure is a silent skip with the bubble
  intact (today's behaviour); every failure is a `print` line the journal
  shows, never a traceback in the socket path.
- **No new hard dependency.** A stock install with neither worker keeps
  working exactly as 0.18.21.

## 9. Decisions (settled 2026-11-22)

| Question | Decision | Rationale |
| --- | --- | --- |
| Config shape | **Flat `tts: "off" \| "piper" \| "kokoro"`** | zero migration; one obvious active provider; `kokoro.*` sits beside `piper.*` exactly like today's knobs |
| Utterance capture | **worker-owned** (same 16 kHz stream, ring/pre-roll, trailing-silence stop) | no second `pw-record`, no hand-off race, no duplicated VAD state |
| Always listen vs wake | **wake wins while armed** | an explicit trigger preempts continuous listening; the arm/pause/unavailable status and the echo guard keep it observable |
| Echo guard | **always** by default, `wakeword.echo_guard: "off"` as a documented escape hatch | self-triggering is a correctness invariant, not a preference; the 250 ms tail and receipt re-check are part of it |
| Runtime venv | **one shared Python 3.13 venv** for both workers | no duplicate onnxruntime/numpy/scipy on a 24 GB-free disk; strict process isolation is kept by separate entrypoints |
| Kokoro precision | **fp32 default** | 20 AVX2 cores, no AVX-512: fp32 avoids quantise/dequantise overhead; fp16/int8 stay selectable |

Consequences for the implementation: no `tts.engine` migration, no second
capture loop, no "both ears" mode, no echo-guard switch in the card (the
escape hatch is documented, not offered as a setting), one `uv pip install`
for both workers, and `fp32` is the only variant the setup step installs
unless asked otherwise.

## 10. Observing the live pipeline (development bench)

The budgets in §6 are checked with a **development probe**, not with a user
setting. `tools/voice/bench/` owns the meter, the gate, the aggregation, the
`voice-stats` verb and the CLI (`mise run voice:bench:read`, `--json` for raw).
`daemon/omikomorebi/voice/probe.py` just loads that tool from the plugin root and
exposes it as `daemon.stats`; the voice call sites are no-op calls into that
object. There is no config key, no Settings row, no ctl help entry and no
runtime dependency. With the gate off, no span runs and nothing reads `/proc`.

Enable it only on a development daemon:

```sh
systemctl --user set-environment OMIKOMOREBI_VOICE_BENCH=1
systemctl --user restart omikomorebi
mise run voice:bench:read
```

`OMIKOMOREBI_VOICE_BENCH_RING` bounds each named series (16–1024, default
256). The reply is read-only — it never ticks the ear or spawns a worker —
and reports:

| Path | Measures | Counts |
| --- | --- | --- |
| Wake | `wake.decision`, `wake.detect_to_vad`, `wake.detect_to_empty`, `wake.capture`, `wake.speech` | `wake.accept`, `wake.drop` (+ reason), `wake.empty`, `wake.error`, `wake.utterance` |
| STT | `transcribe` (`ok`, `chars`) | `transcribe.ok`, `transcribe.error` |
| TTS | `speak.preflight`, `speak.first_chunk`, `speak.ttfa`, `speak.synth`, `speak.playback`, `speak.total` | `speak.line`, `speak.chunk`, `speak.error`, `speak.chunk_error` |
| Always listen | `always.phrase` | `always.drop` |
| Memory | `kokoro.rss` and `pocket.rss` at load, before shutdown and after the pid is gone (`gone: true`, `0.0` MiB), plus daemon/worker RSS at request time | — |

This is the instrument to use when improving the latency or memory story;
`voice-v2-measurements.md` stays the historical record of the measurements
that shipped each phase. Tests for the tool live in
`tools/voice/bench/tests/` and run with `mise run test`.
