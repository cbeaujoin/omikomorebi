# wakeword-ghostmi-metrics.md — the trained Ghostmi model, measured

**Status: shipped in 0.25.0.** This is the record of the run that produced the
model installed at `~/.local/share/omikomorebi/voice/wakewords/ghostmi/`. The
pipeline is `tools/voice/wake/wakeword/`; the method is
[`wakeword-openwakeword.md`](wakeword-openwakeword.md) §8.

## The model

| | |
| --- | --- |
| Input | `(16, 96)` openWakeWord embedding frames (1.28 s) |
| Head | flatten → 128 → ReLU → dropout 0.15 → 128 → ReLU → dropout 0.15 → 1 |
| File | `model.onnx`, 854,661 B, opset 17, batch-dynamic, sigmoid in the graph |
| SHA-256 | `6085bd40ae3391bd7daf420d237713224a94892823d5a556ea0eb5068c6d034c` |
| ONNX/torch parity | 6e-08 max abs difference |
| Recommended threshold | **0.60** |
| Trained | 2026-11-22, CPU only (20 cores) |
| Versions | Python 3.12.14, torch 2.15.0+cpu, onnx 1.23.2, onnxruntime 1.32.0, openWakeWord 0.6.0 |

## Data

| | |
| --- | --- |
| Positives | 6 spellings × 6 piper voices × 3 rates × 3 resamples = 324 clips |
| Positive windows | 5,184 (one clean + 7 augmented per clip, the last two frames of the phrase) |
| Hard negatives | 15 near-misses × 6 voices = 90 clips |
| Distractors | 35 ordinary phrases × 6 voices = 210 clips |
| Negative windows | 11,568 (one clean + 5 augmented; every frame of a 0.2 s trailing pause plus 3 elsewhere) |
| Rooms | 30 MIT impulse responses, plus gain, noise and shifts |
| Background | openWakeWord validation features, 481,345 frames ≈ 10.7 h |
| Background split | first 80 % (8.56 h) trains and is swept for hard negatives; last 20 % (2.14 h, 96,253 frames) is held out |
| Positive split | every fifth generated clip validates: 65 clips, 1,040 windows |

The split is by **clip**, not by window: all augmentations of a clip land on
one side. Window-level splits would put near-duplicates on both sides and
make the recall number fiction.

## Training

16,000 steps, batch 128: 32 positives, 24 adversarial windows (half from the
current hard pool), up to 48 hard background windows and the rest random
background. Adam, lr 1e-3, weight decay 1e-4, seed 1. Every 1,000 steps the
model sweeps the whole 385,076-frame training background for windows scoring
≥ 0.3, scores every adversarial window, and re-uses the hard ones; the
checkpoint with the best `recall − 2 × adversarial_fa` at a threshold ≥ 0.6 is
kept.

## Held-out result

At the recommended threshold 0.60:

| Metric | Gate | Measured |
| --- | --- | --- |
| Recall on held-out windows | ≥ 90 % | **93.6 %** (973 / 1,040) |
| False-accept events on 2.14 h background | ≤ 0.2 / h | **0 / h** (0 events) |
| Adversarial windows above threshold | ≤ 5 % | **0.04 %** (5 / 11,568) |
| Held-out clips detected through `Model.predict` | ≥ 90 % | **65 / 65**, minimum score 0.7835 |
| Negative clips above threshold through `Model.predict` | ≤ 5 % | **0 / 300**, maximum score 0.5473 |

The full DET (`eval.json` in the work dir):

| Threshold | Recall | FA/hour | Adversarial windows |
| --- | --- | --- | --- |
| 0.05 | 97.8 % | 0.00 | 0.73 % |
| 0.10 | 96.9 % | 0.00 | 0.45 % |
| 0.15 | 96.4 % | 0.00 | 0.28 % |
| 0.20 | 96.1 % | 0.00 | 0.24 % |
| 0.25 | 95.4 % | 0.00 | 0.13 % |
| 0.30 | 95.0 % | 0.00 | 0.10 % |
| 0.35 | 94.7 % | 0.00 | 0.09 % |
| 0.40 | 94.4 % | 0.00 | 0.08 % |
| 0.45 | 94.1 % | 0.00 | 0.07 % |
| 0.50 | 93.7 % | 0.00 | 0.06 % |
| 0.55 | 93.7 % | 0.00 | 0.06 % |
| **0.60** | **93.6 %** | **0.00** | **0.04 %** |
| 0.65 | 93.2 % | 0.00 | 0.04 % |
| 0.70 | 92.7 % | 0.00 | 0.04 % |
| 0.75 | 92.1 % | 0.00 | 0.04 % |
| 0.80 | 91.4 % | 0.00 | 0.03 % |
| 0.85 | 90.4 % | 0.00 | 0.02 % |
| 0.90 | 89.2 % | 0.00 | 0.01 % |
| 0.95 | 85.4 % | 0.00 | 0.00 % |

The threshold policy is the highest-recall point within the FA budget, never
below 0.6, preferring a point where the adversarial window rate is ≤ 0.05 %.
0.60 is that point; 0.55 has the same recall but twice the adversarial tail.

## Live check

Installed with `omikomorebi-wire wakeword install`, armed on this machine's
PipeWire monitor, `wakeword.threshold: 0.6`:

- Three synthesised positives woke Omi once each: 0.993 (`en_US-lessac`),
  0.645 (`en_GB-alba`, "ghost me"), 0.999 (`fr_FR-siwis`). In a later run the
  same US positive scored 0.618 live and 0.997 when the monitor audio was
  scored offline: the acoustic path moves scores on both sides.
- `ghostly` (fr), `coast me` (en_GB), `good morning` (fr) and `hello there`
  produced **no wake** through the speaker → USB microphone loopback.
- `toast me` (en_US-ryan) did wake Omi once (0.977 live) while scoring 0.547
  offline and 0.751 from the monitor capture. This is the near-homophone
  tradeoff the phrase list already encodes: "toast me" and "ghost me" differ by
  one consonant, and the room plus the Bluetooth speaker smear it. The gate
  (≤5 % of 300 clips) is met on the clean files; the live acoustic path is
  harsher, and `wake test` is the calibration tool for a real room.

The gap between the file and the live channel is real in both directions: an
earlier iteration scored `ghostly` 0.68 at the clip end and 1.0 one 80 ms frame
into the silence after it, which is why negatives are trained through a short
trailing pause.

## Caveats

- The false-accept sample is 2.14 h. Zero events is consistent with a rate up
  to roughly 1.4 / h at 95 % confidence; the 8.56 h training half was mined to
  zero as well. A longer background recording is the only way to tighten the
  number.
- The positives are synthetic piper speech. The embedding backbone generalises
  across voices, but a real user's accent is the true test: `omikomorebi-ctl
  wake test` shows the live scores, and raising the threshold is the intended
  knob.
- The model is a **local artefact**. It is trained with the ACAV100M
  validation features (CC-BY-NC-SA-4.0), so redistributing it would inherit
  those terms. It is not in this repository; see `THIRD_PARTY.md`.

## Reproduce

```bash
mise run voice:wake:setup
mise run voice:wake:train            # generate → features → train → export → evaluate → runtime check
bin/omikomorebi-wire wakeword install \
  ~/.local/share/omikomorebi/wakewords/_work/out/ghostmi
omikomorebi-ctl config set wakeword '{"model": "ghostmi", "threshold": 0.6}'
```

The work dir is `$WAKEWORD_DIR`, default
`~/.local/share/omikomorebi/wakewords/_work`. `pin.json` pins the versions,
URLs, sizes, phrase lists and every training constant; the data is
deterministic (seed 1337 for augmentation, 1 for training), the weights are
not bit-for-bit reproducible across torch builds. `eval.json`, `runtime.json`
and `meta.json` in `out/ghostmi/` are the raw records behind this page.
