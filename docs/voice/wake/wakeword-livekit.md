# wakeword-livekit.md — LiveKit-WakeWord v2 models, and how they were trained

**Status: shipped in 0.27.0.** Companion to
[`wakeword-openwakeword.md`](wakeword-openwakeword.md) (the first engine and
its Ghostmi head) and [`voice-pipeline-architecture.md`](../pipeline/voice-pipeline-architecture.md)
(the flow and the state machine).

## 1. Why a second engine

The openWakeWord head we trained for "Ghostmi" worked on its own synthetic
voices but was fragile across timbres, and the near-homophone boundary
("toast me") moved with the speaker. LiveKit-WakeWord v2 attacks the same
problem differently: a pretrained encoder is adapted to the phrase, the
dataset is generated across many TTS voices with confusables and room/noise
augmentation, and the export is **one self-contained streaming ONNX** that is
calibrated so a score of 0.5 corresponds to a target false-alarm rate. LiveKit
reports 89 % recall at 0.5 false alarms/hour against 46 % for
openWakeWord 0.6 in their own benchmark; more importantly for us, the model
needs no mel/embedding backbone beside it.

## 2. The model contract

| | |
| --- | --- |
| Inputs | `chunk` `(1, 1280)` float32 (80 ms at 16 kHz) + one tensor per state |
| Outputs | `score` + `<state>_out` for each state input |
| Warm-up | 25 frames (2 s) of silence, the state every stream starts from |
| Calibration | score 0.5 ≈ `target_fpph` (0.5/h) in the trainer's calibration |
| Size / cost | ~7.1 MB; one CPU thread, ~1 ms per 80 ms step (measured RTF 0.010–0.03 here) |
| File format | standard ONNX, batch-dynamic; the state makes it streaming |

The model is self-contained: unlike the openWakeWord head, it does not need
`melspectrogram.onnx`/`embedding_model.onnx` beside it.

## 3. How the worker runs it

`tools/voice/wake/wakeword/wake_worker.py` detects the engine **from the file**: an ONNX
graph with a `chunk` input is a v2 model, anything else stays openWakeWord
(built-ins and the v1 head). `LiveKitStream` is a port of the client's
`_Stream` (chunk + state tensors, warm-up, pending buffer); `ModelSet` merges
its scores with openWakeWord's, so `predict()`/`reset()` and the whole
capture/VAD/turn flow are unchanged. There is no new runtime dependency:
`onnxruntime` and `numpy` are already in the voice venv.

## 4. The four models

| Model | Phrase | Threshold | Recall @0.5 | FPPH | Confusable FA | Score (FPPH≤0.5) | Test hours | RTF |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `ghostmi` | Ghostmi | 0.5 | 36.8% | 0.00/h | 0.0% | 69.2% | 0.23 h | 0.027 |
| `hey_ghostmi` | Hey Ghostmi | 0.5 | 81.5% | 0.00/h | 0.0% | 93.5% | 0.23 h | 0.026 |
| `omi` | Omi | 0.5 | 43.8% | 0.00/h | 9.3% | 62.5% | 0.23 h | 0.026 |
| `hey_omi` | Hey Omi | 0.5 | 20.5% | 0.00/h | 5.0% | 31.5% | 0.23 h | 0.027 |

`hey_ghostmi` is the strong one: 81.5 % of the held-out piper clips at the
calibrated threshold, no false accepts in 0.23 h, and 93.5 % recall at the
false-alarm budget. The one-word `ghostmi` and the `omi` pair are harder:
"omi" is two short syllables, and the piper test voices disagree on its
pronunciation far more than they do on "ghost-mee". The models are also
**voice-dependent** — on a direct per-voice sweep, `omi` scores 0.86–0.96 on
alba/northern but ~0.1 on lessac/ryan, and `hey_omi` scores 0.92–0.97 on
amy/northern but near zero on the rest. That is the synthetic corpus talking,
not a property of the phrase; a real microphone is the next measurement.
`hey_ghostmi` is the recommended default until then.

## 5. How they were trained

The trainer is LiveKit's (`livekit-wakeword[train]`, Apache-2.0); the harness
lives outside this repository in `livekit-wakeword-build/` (see its README).

- **Speech.** The intended source is LiveKit Inference TTS (many vendor
  voices per phrase). This project's TTS credits were exhausted by the first
  1,650-clip set (`ghostmi`), so that phrase uses it and the others fall back
  to local sources: piper (5 voices), Kokoro-82M (28 English voices, **phoneme
  input** so every voice says the phrase identically), LFM3-Audio-2B and
  VoxCPM2 voice design (ASR-gated positives). `omi`/`hey omi` never use the
  free-form models for positives: isolated "omi" came back as
  "army"/"homey"/"oh man" too often, and those are hard negatives.
- **Negatives.** 12–17 hand-written confusables per phrase (the same families
  as the openWakeWord build), plus the trainer's streamed background speech
  (LibriSpeech, FLEURS, CommonVoice), MUSAN/DNS noise and MIT RIRs.
- **Test sources.** `setup` otherwise generates a held-out bench test set from
  gated Hugging Face corpora (ESC-50, WHAM!, GTZAN, DEMAND, SLR28, Treble10,
  AMI, …). Those require an authenticated account, so the harness drops the
  test-pool sources and evaluates on local piper test sets instead.
- **Evaluation.** 400 positives, 300 confusables and ~0.23 h of speech
  negatives per phrase, in **held-out piper voices** (northern English male,
  French-accented English) — a cross-engine test, not the vendor benchmark.

## 6. Using them

```bash
bin/omikomorebi-wire wakeword install <package-dir>   # model.onnx + meta.json
omikomorebi-ctl config set wakeword '{"model": "ghostmi", "threshold": 0.5}'
```

The card's model picker lists every installed model; `test` streams the live
scores to the journal for 30 s. `meta.json` carries the recommended threshold
(0.5, the calibration point) and the measured metrics. Upgrading the plugin
does **not** refresh the copy of `wake_worker.py` in the voice data dir: run
`omikomorebi-wire voice setup` (or copy `tools/voice/wake/wakeword/wake_worker.py` there)
once after the upgrade, then restart the service.

## 7. Limits

- The test set is synthetic piper speech. It measures cross-engine
  generalisation, not a real human accent; the true test is `wake test` from
  the user's own microphone, and the threshold is the knob.
- `ghostmi` is the only phrase trained on LiveKit TTS speech; the other three
  are locally generated. Regenerating them after a credit top-up only needs
  `gen_train_dataset.py` (it resumes from cached clips) plus a retrain.
- The false-accept estimate is ~0.23 h of negatives: zero events bounds the
  rate at roughly 13/h at 95 % confidence. Longer real background is the only
  way to tighten it.
- The models are local artefacts (trained speech, not committed); see
  `THIRD_PARTY.md` for the licences of the speech sources.

## 8. Reproduce

Everything is scripted in `livekit-wakeword-build/` (outside the plugin):
`official/gen_train_dataset.py` → `kokoro_dataset.py`/`build_dataset.py`/
`lfm3_dataset.py`/`voxcpm_dataset.py` → `merge_datasets.py` →
`official/train_all.py` → `official/install_all.sh`. The README there lists
the credentials, quotas and caveats.
