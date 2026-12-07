# tools/voice/wake/wakeword — train the "Ghostmi" wake word

A local, reproducible pipeline for one custom openWakeWord model. It is not
part of the plugin's runtime: the daemon and the runtime venv never install
torch, and the trained model is a **local artefact** (see the licence note).

```bash
mise run voice:wake:setup     # the training venv (~/.venvs/omikomorebi-wakeword)
mise run voice:wake:train           # generate → features → train → export → evaluate → runtime check
bin/omikomorebi-wire wakeword install \
  ~/.local/share/omikomorebi/wakewords/_work/out/ghostmi
omikomorebi-ctl config set wakeword '{"model": "ghostmi", "threshold": 0.6}'
```

After installing, **Settings → Voice → Wake word** lists "Ghostmi"; pick it and
turn the ear on.

The run recorded in `docs/voice/wake/wakeword-ghostmi-metrics.md` recommends **0.60**:
93.6 % recall on held-out windows, zero false-accept events in 2.14 h, all 65
held-out clips detected and none of the 300 near-miss/distractor clips above
threshold through `Model.predict`.

## What each stage does

| Stage | File | Output |
| --- | --- | --- |
| Phrases | `phrases.py` | the vocabulary: six spellings of "ghostmi", 15 adversarial near-misses, 35 ordinary-speech distractors, six piper voices |
| Audio | `generate.py` | `<work>/audio/{pos,neg}/*.wav` — 16 kHz mono, trimmed, normalized, 2.6 s with the phrase at the end; one clip per phrase × voice × rate (× small pitch/tempo shifts for positives) |
| Features | `features.py` | `<work>/features/{positives,negatives}.npy`, `(N, 16, 96)` float16 windows: 0.2 s of silence appended to every negative clip and every frame around the pause sampled, augmented with the MIT impulse responses, gain, noise and shifts; the validation features are downloaded once |
| Train | `train.py` | `<work>/run/model.pt` + `train.json`; a 16×96 → 128 → 128 → 1 MLP over the frozen backbone, positives vs. background + adversarial windows, with hard-negative mining |
| Export | `export.py` | `<work>/out/ghostmi/model.onnx` (opset 17, dynamic batch, sigmoid in the graph) with a torch/ONNX parity check |
| Evaluate | `evaluate.py` | `eval.json` and `meta.json`: the DET table, event-based false accepts per hour, and the recommended threshold |
| Runtime check | `runtime_check.py` | `runtime.json`: every generated clip through openWakeWord's `Model.predict`, the per-clip recall and the near-miss clips that fire |

`<work>` is `$WAKEWORD_DIR`, default
`~/.local/share/omikomorebi/wakewords/_work`. Everything is resumable: an
existing clip, download or feature file is reused.

## Data and licensing

- Synthetic speech: piper voices from `rhasspy/piper-voices` (each voice has
  its own licence). Used locally, never redistributed.
- Room impulse responses: MIT McDermott Lab survey, via
  `davidscripka/MIT_environmental_impulse_responses`.
- Background negatives: the openWakeWord precomputed validation features
  (~11 h), **CC-BY-NC-SA-4.0**. The first 80 % train the head, the last 20 %
  estimate the false-accept rate.
- `pin.json` records the versions, URLs, sizes and the augmentation/training
  parameters, so a rerun is comparable.

A model trained this way is a derivative of the non-commercial/share-alike
features: it is installed under the user's data dir only. Redistributing it
would carry those terms; the repository never contains it.

## Why a separate venv

The runtime venv is Python 3.13 and holds only what the workers import.
Training needs torch (CPU), onnx and the openWakeWord feature models, which
are heavy and belong to a throwaway environment. `voice:wake:setup` creates
`~/.venvs/omikomorebi-wakeword` with Python 3.12 and installs torch from the
CPU wheel index.
