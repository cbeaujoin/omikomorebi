# voice-v2-measurements.md — what the voice stack actually costs here

Measured on **2026-11-22**, the reference machine for the voice-v2 work:
20 cores, AVX2 (no AVX-512), 31 GB RAM, Arch + PipeWire, system Python 3.15.

Every number is from the shipped code path (`Daemon._speak` /
`voice/providers/*` / the provisioned worker venv), not a micro-benchmark of
the library.

## Kokoro-ONNX (phase 2, fp32)

| Metric | Value | How |
| --- | --- | --- |
| Runtime | Python 3.13.15 venv at `~/.local/share/omikomorebi/voice/venv` | `omikomorebi-wire voice status` |
| Assets | `kokoro-v1.0.onnx` 325,505,369 B (fp32) + `voices-v1.0.bin` 28,214,398 B | sha256 checked by `voice verify` |
| Voices | 54 style names | `voice status` |
| Cold first clip | **0.96 s** (includes model load) | `kokoro.synthesize` first call |
| Warm clip | **0.46 s** average | 3 sentences, `keep_warm` worker |
| Worker RSS | **488 MiB** | `/proc/<pid>/status VmRSS` after load |
| Output | 24 kHz mono s16 WAV; envelope 64 points | `speak.envelope` |
| Sentence chunking | one clip per sentence, 1-slot prefetch | `speak.chunk_texts` + `_speak` |

## Wake word (phase 3, openWakeWord 0.6.0, builtin `alexa`)

| Metric | Value | How |
| --- | --- | --- |
| Runtime | same 3.13 venv (installed with `--no-deps`) | `voice status` |
| Models | 6 built-ins downloaded at setup | `voice status`, `assets.json` |
| Armed RSS | **~200 MiB** | `/proc/<pid>/status VmRSS` |
| Armed CPU | **2.7 % of one core** | utime+stime delta over 15 s |
| Detection | `score 1.00` on a piper-rendered "Alexa" played through the sink monitor; the wake event lands under a second after the phrase | journal |
| Utterance | 400–480 ms captured for the phrase, then unlinked (phase 3 has no turn yet) | journal |
| Disabled | **no process, no mic handle** within half a second | `pgrep`, `wake off` |
| Settings change | restart + re-arm within one supervisor tick (0.5 s) | `wake status` |

### Shared microphone (phase 4 acceptance)

With the wake ear armed on a monitor source, a second `pw-record` on the same
node ran for two seconds alongside it: two capture clients, both streaming,
no error from either (`pactl list source-outputs` showed both). PipeWire mixes
capture, so voxtype's own push-to-talk and the wake ear can hold the
microphone at the same time — the design never asks for exclusive access.

### One wake turn (phase 4)

A piper-rendered "Alexa, what time is it?" played through the sink monitor:

| Moment | Value |
| --- | --- |
| Wake event | `wake alexa 0.98` |
| Transcript | `wake heard 'what time is it?'` **3.1 s after the wake** (1.8 s configured trailing silence + capture + `voxtype`) |
| Turn | one `ask`, `turns` +1, bubble shown, state back to `idle` |
| Re-trigger | none: the model reset + the verdict handshake keep the ear quiet after a turn |
| Guard | the `tts` pause is released after the reply (no paused reasons left) |

Caveat found while testing: this machine's *default source* is an unused
"Line" input, and `pw-record --target <that name>` fails ("no target node
available") with no output. The worker now reports the capture error and the
daemon backs off instead of pretending to be armed; a working source (the
USB mic, or a sink monitor for a loopback test) is a configuration choice,
not a code one.

## piper (for comparison)

| Metric | Value | How |
| --- | --- | --- |
| Clip | 3.40 s of audio for a two-sentence line | `speak.synth` |
| Synthesis time | **1.32 s** (≈2.6× realtime) | same |
| RSS | one `piper` process per clip, exits after | ps |

So on this box fp32 Kokoro is **faster than piper in synthesis time** and
runs at ~5× realtime when warm; the cost is RAM (488 MiB resident while
warm) and 353 MB on disk. Both are opt-in.

## Install cost

| Step | Observation |
| --- | --- |
| venv | `uv venv --python 3.13` + pinned wheels: one-time, a few hundred MB |
| Assets | 353 MB download, sha256-verified, resumable by re-running setup |
| Smoke | `voice setup` synthesizes one sentence with the installed worker; failure is reported, files are kept |
| Disk after | ~1.1 GB under `~/.local/share/omikomorebi/voice` (venv + assets) |

## Budget check against the design

| Target (architecture doc) | Measured | Verdict |
| --- | --- | --- |
| Kokoro first chunk ≤ 1.5 s | 0.96 s | passes |
| Kokoro warm RSS ≤ 1.2 GB | 488 MiB | passes |
| No worker while off | no process, 0 MB | passes (`tts: off/piper`) |
| Disk preflight (refuse < 5 GB free) | 24 GB free before, ~23 GB after | passes |

## Notes

- These numbers are the historical record for the shipped phases. To repeat
  or extend them against a development daemon, use the bench in
  `tools/voice/bench/` (`mise run voice:bench:read`; §10 of
  `voice-pipeline-architecture.md`). It is dev tooling outside Omi's config
  and user-facing CLI; its spans cover wake→VAD, transcribe, synth/playback
  and worker RSS, including proof that Kokoro's memory returns after unload.
- fp16/int8 were not exercised here beyond the size table in
  `../tts/tts-kokoro-onnx.md`: fp32 is the default on an AVX2-only CPU, and it
  already clears the budget.
- The prefetch is what keeps the sentence gap inaudible: the worker stamps
  chunk *n+1* while chunk *n* plays, so the measured 0.46 s is hidden behind
  playback.
- Wake-word numbers are not in this document yet; they land with phase 3.
