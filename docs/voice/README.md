# docs/voice — the voice stack, from wake to audio out

Every voice design, implementation and measurement doc lives under this
folder. The layout mirrors [`tools/voice/`](../../tools/voice/): `pipeline/`
holds the cross-cutting contract, and `stt/`, `tts/` and `wake/` own one stage
each. `docs/agent/a2ui.md` is the other doc tree — the agent/A2UI contract.

| Question | Start here |
| --- | --- |
| How does a wake turn into spoken audio? | [`pipeline/voice-pipeline-architecture.md`](pipeline/voice-pipeline-architecture.md) |
| Why is this phase built this way? | [`pipeline/voice-v2-implementation-plan.md`](pipeline/voice-v2-implementation-plan.md) |
| What does the stack cost (latency, RSS, disk)? | [`pipeline/voice-v2-measurements.md`](pipeline/voice-v2-measurements.md) |
| How does capture → VAD → transcription work? | [`stt/voxtype.md`](stt/voxtype.md) |
| How is the answer turned into speech? | [`tts/voice-out.md`](tts/voice-out.md) |
| What is the provider seam and Kokoro-ONNX? | [`tts/tts-kokoro-onnx.md`](tts/tts-kokoro-onnx.md) |
| What does the third TTS engine (Pocket) need? | [`tts/tts-pocket.md`](tts/tts-pocket.md) |
| How does the wake word work, and how was Ghostmi trained? | [`wake/wakeword-openwakeword.md`](wake/wakeword-openwakeword.md) |
| What is the second (LiveKit) engine? | [`wake/wakeword-livekit.md`](wake/wakeword-livekit.md) |
| How does the trained head measure, and how is it published? | [`wake/wakeword-ghostmi-metrics.md`](wake/wakeword-ghostmi-metrics.md), [`wake/wakeword-ghostmi-download.md`](wake/wakeword-ghostmi-download.md) |

## pipeline/ — the contract

- [`voice-pipeline-architecture.md`](pipeline/voice-pipeline-architecture.md) —
  the end-to-end flow, audio paths, state machine, echo gating and budgets.
  §10 is the map of the live development bench.
- [`voice-v2-implementation-plan.md`](pipeline/voice-v2-implementation-plan.md) —
  the phase-by-phase record: files, tests, acceptance, shipped version.
- [`voice-v2-measurements.md`](pipeline/voice-v2-measurements.md) — the historical
  numbers the shipped phases were accepted against.

## stt/ — capture and transcription

- [`voxtype.md`](stt/voxtype.md) — why STT stays outside Omi, and how capture,
  VAD and transcription are wired.

## tts — synthesis and playback

- [`voice-out.md`](tts/voice-out.md) — piper, streaming envelopes, mutes, knobs.
- [`tts-kokoro-onnx.md`](tts/tts-kokoro-onnx.md) — the provider abstraction, the
  worker protocol, provisioning and the Kokoro-ONNX engine.
- [`tts-pocket.md`](tts/tts-pocket.md) — the phase-8 provider: Pocket TTS in
  the existing Python voice venv, with pinned assets and a small catalog.

## wake — always listening

- [`wakeword-openwakeword.md`](wake/wakeword-openwakeword.md) — openWakeWord, the
  worker contract, and the Ghostmi training method (§8).
- [`wakeword-livekit.md`](wake/wakeword-livekit.md) — LiveKit-WakeWord v2, its
  four installed models and how they were trained.
- [`wakeword-ghostmi-metrics.md`](wake/wakeword-ghostmi-metrics.md) — measured
  DET, threshold and runtime checks for the shipped head.
- [`wakeword-ghostmi-download.md`](wake/wakeword-ghostmi-download.md) — the plan
  for publishing that head as a hash-pinned download.

## Observing the live path

[`tools/voice/bench/README.md`](../../tools/voice/bench/README.md) is the
development-only latency/RSS/counter probe. It is not an Omi feature: the
gate is an env var, the code lives outside the daemon, and `voice-stats` is a
tool-owned read-only verb. Enable it on a dev daemon with
`mise run voice:bench:read` (see §10 of the architecture doc).

## Rules for agents

- Put a new voice doc in the folder for its stage; do not recreate
  `docs/<name>.md` at the root. Update this index when adding one.
- Keep relative links between docs (same folder: `name.md`; across folders:
  `../tts/name.md`) so the tree can move again without repo-absolute edits.
- `CHANGELOG.md` paths are release history and deliberately keep their old
  paths; do not rewrite them when moving docs.
- Measurements in `pipeline/voice-v2-measurements.md` are the historical
  record. For fresh numbers use the bench, not an edit to that file.
