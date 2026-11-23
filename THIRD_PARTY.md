# Third-party notices

This repository contains three kinds of material.

## The plugin code

MIT, copyright © 2026 cbeaujoin. See [LICENSE](LICENSE). This covers the QML,
the Python daemon, the build tools, and everything in `tools/`.

## Ghostmi

The default character in `vendor/avatars/ghostmi/` is an original design by
cbeaujoin, released under the MIT license (see
`vendor/avatars/ghostmi/LICENSE`). It is drawn from axis-aligned rectangles on
its own 10-unit grid.

Its solid silhouette and `>_` prompt face are **inspired by the Ghostty
mascot** ([ghostty.org](https://ghostty.org)); Ghostty's repository is MIT
(copyright © 2024 Mitchell Hashimoto, Ghostty contributors), and the mascot is
a Ghostty trademark. No Ghostty image, SVG, ASCII frame, animation data, or
code is included: the body, hem, face, expressions and the vertical-axis spin
are original geometry written for this project. The spin's timing was informed
by watching the public mascot animation, not by copying its frames. Ghostty is
not affiliated with this plugin.

## Omi and the omi-kit

The pack in `vendor/avatars/` for Omi comes from
[tahayvr/omi](https://github.com/tahayvr/omi), pinned at
`7685f92a17e8db23460782351bb9f4a84f6fe007` (see
`vendor/avatars/omi/SOURCE.md`). It is vendored unmodified.

- The **source code** — the reference player `omi.js`, the kit tooling, and the
  data format — is MIT, copyright © 2026 Taha Hossein Nejad.
- The **Omi design** — its look, modes, and shapes, including the kit data,
  images, and anything a player draws from them — is **not** MIT. It is a
  derivative of the Omarchy logo, owned by the Omacom Foundation. No license to
  the Omi design or the Omarchy logo is granted here; all rights are reserved
  by their owners.

The root MIT license does **not** cover the Omi design, and nothing in this
repository claims otherwise.

## The voice stack

The voice features drive programs the user installs; no engine binary, model
or voice file is vendored here. `omikomorebi-wire voice setup` downloads the
Kokoro assets into the user's data dir after checking their sha256, and the
wake engine's built-in models after the same check.

- **piper** (`piper-tts`, GPL-3.0-or-later) — the optional local TTS. The
  plugin runs the user's binary on the user's voice files.
- **Kokoro-ONNX** — the `kokoro-onnx` wrapper is MIT
  (github.com/thewh1teagle/kokoro-onnx); the Kokoro-82M model is Apache-2.0
  (hexgrad/Kokoro-82M).
- **espeak-ng** (GPL-3.0) — reached through `espeakng-loader` inside the
  Kokoro worker process, the same way piper is invoked as a program.
- **openWakeWord** (Apache-2.0) — the wake-word engine, its bundled
  melspectrogram/embedding models, and **silero-vad** (MIT, snakers4) for the
  end of a command.
- **LiveKit-WakeWord** (Apache-2.0, `livekit/livekit-wakeword`) — the second
  wake engine. Its v2 streaming contract (`chunk` + state tensors, 80 ms
  steps) is reimplemented in `tools/voice/wake_worker.py`; nothing of its
  client or trainer is vendored. Its pretrained encoders are used only by the
  out-of-repo training harness (`docs/wakeword-livekit.md`).
- **Training data**, for the optional custom wake word only: the openWakeWord
  precomputed ACAV100M features (`davidscripka/openwakeword_features`,
  **CC-BY-NC-SA-4.0**), the MIT McDermott Lab impulse responses
  (`davidscripka/MIT_environmental_impulse_responses`, no licence declared —
  cite the survey), and piper voices from `rhasspy/piper-voices` (each voice
  has its own licence). The resulting Ghostmi model is a **local artefact**
  trained on that data: it is not committed here, and anyone who redistributes
  it inherits the non-commercial / share-alike terms of the ACAV100M features.
- **Training data for the LiveKit-WakeWord v2 models** (also local artefacts,
  never committed): LiveKit Inference TTS under the project's own LiveKit
  Cloud account; piper and Kokoro-82M (Apache-2.0) voices; LFM3-Audio-2B
  (LFM Open License v1.0); VoxCPM2 (Apache-2.0). The trainer's background
  speech and room/noise pools are streamed or downloaded from their public
  corpora (LibriSpeech, FLEURS, CommonVoice, MUSAN, DNS, MIT RIRs) and are
  not redistributed.
