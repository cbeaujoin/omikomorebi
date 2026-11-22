# wakeword-openwakeword.md — hands-free wake word, and training "Ghostmi"

**Status: design specification (2026-11-22). Not implemented.** Companion to
`voice-pipeline-architecture.md` (the flow and the state machine) and
`voice-v2-implementation-plan.md` (the build order).

## 1. What we run

| Item | Pinned value | Why |
| --- | --- | --- |
| Engine | `openwakeword==0.6.0` (Apache-2.0) | the project's ONNX path, bundled feature models, `vad_threshold` support |
| Runtime | `onnxruntime==1.32.x` (CPU provider) | same wheel the Kokoro worker uses |
| Audio | 16 kHz, s16, mono, **1280 samples (80 ms)** frames | openWakeWord's efficient frame; longer frames use less CPU but add latency |
| Features | `melspectrogram.onnx` (1,087,958 B) → `embedding_model.onnx` (1,326,578 B) → our head | the frozen Google speech-embedding backbone, 16 × 96 features = 1.28 s of context |
| Builtin models | `alexa_v0.1.onnx`, `hey_jarvis_v0.1.onnx`, `hey_mycroft_v0.1.onnx`, `timer_v0.1`, `weather_v0.1` | bootstrap before a custom model exists |
| Utterance VAD | `silero_vad.onnx` (1,807,522 B, shipped with openWakeWord) | end-of-speech without hand-tuned RMS thresholds |

`predict(frame)` returns a score per loaded model; `Model(..., inference_framework="onnx")`
is mandatory — the package still defaults to tflite, which we do not install
or use.

## 2. Process model (why a worker)

`openwakeword` pulls `numpy`, `scipy`, `scikit-learn`, `onnxruntime` and
`tflite-runtime` on Linux. The daemon is stdlib-only and always runs on the
system Python; it therefore **never imports** the package. Instead:

- one **wake worker** runs from a dedicated venv at
  `~/.local/share/omikomorebi/voice/venv` (Python 3.13 via `uv` — Kokoro
  needs `<3.14`, so both workers share that venv and pin their own modules);
- entry script `~/.local/share/omikomorebi/voice/wake_worker.py`, shipped
  from `tools/voice/` in this repo, so the provisioning step is a copy +
  `uv pip install -r`, not a code drop;
- the daemon starts it on `wakeword.enabled: true`, stops it on `false`;
- **disabled ⇒ no process, no mic handle, no ONNX session, 0 MB.** That is
  the literal reading of "zero overhead", and it is testable
  (`pgrep -f wake_worker` is empty).

The venv, models and wake words all live under `XDG_DATA_HOME`
(`~/.local/share/omikomorebi/…`), never in the plugin folder (the gate
rejects symlinks and `rsync --delete` would wipe them).

Shipped in 0.21.0: `openwakeword` is installed with `--no-deps` (it
hard-requires `tflite-runtime`, which has no Python 3.13 wheel and which the
ONNX path never imports; its real dependencies are listed in
`tools/voice/requirements-runtime.in`), and `wire voice setup` runs
`--download` to fetch the built-in models, recording them in `assets.json`
for the daemon to list without spawning anything. The worker's capture runs
on its own thread so the op loop keeps reading pause/resume/stop; a dead
capture emits `{"event":"error","op":"capture"}` and the daemon backs off.

## 3. Worker protocol (NDJSON on stdin/stdout)

One JSON object per line, both directions; stderr is log text. Handshake
first, so a version mismatch is a clear error instead of a silent no-op.

Daemon → worker:

```json
{"op":"hello","protocol":1}
{"op":"start","source":"","models":[{"id":"ghostmi","path":"…/wakewords/ghostmi/model.onnx"}],
 "threshold":0.55,"score_floor":0.15,"cooldown_s":2.5,"input_gain":1.0,
 "vad":{"threshold":0.5,"min_silence_ms":1800,"max_utterance_s":15,
        "pre_roll_ms":300,"empty_ms":3000}}
{"op":"accept"}
{"op":"drop"}
{"op":"pause","reason":"tts"}
{"op":"resume","reason":"tts"}
{"op":"health"}
{"op":"stop"}
```

Worker → daemon:

```json
{"event":"ready","protocol":1,"version":"0.6.0","builtins":["alexa","hey_jarvis",…]}
{"event":"armed","models":["ghostmi"]}
{"event":"score","model":"ghostmi","score":0.41}
{"event":"wake","model":"ghostmi","score":0.83}
{"event":"utterance","wav":"/tmp/omikomorebi-ab12.wav","speech_ms":1900,"total_ms":3100}
{"event":"empty"}
{"event":"paused","reason":"tts"}
{"event":"error","op":"capture","error":"capture ended: …"}
{"event":"health"}
```

Rules:

- `score` is sent at most once per 80 ms frame and only while it is above
  `wakeword.score_report_floor` (default 0.15) or changing, so an idle room
  does not flood the socket; `wake test` raises the verbosity instead of the
  engine.
- `wake` is debounced in the worker (`predict(..., debounce_time=…)`) **and**
  clamped in the daemon by `wakeword.cooldown_s`; one wake event per
  utterance, never two.
- A malformed line, a missing model, or a dead capture is logged and leaves
  wake **off** with a status string; it never raises into the socket path.
- The worker owns the microphone only while `start`ed; `stop` closes the
  `pw-record` child and exits after flushing.

## 4. Configuration

```json
"wakeword": {
  "enabled": false,
  "model": "ghostmi",
  "threshold": 0.55,
  "source": "",
  "input_gain": 1.0,
  "cooldown_s": 2.5,
  "score_report_floor": 0.15,
  "vad": { "engine": "silero", "threshold": 0.5, "min_silence_ms": 1800,
           "max_utterance_s": 15, "pre_roll_ms": 300 },
  "pause_on_media": false,
  "keep_capture_when_paused": true,
  "echo_guard": "always"
}
```

| Key | Default | Notes |
| --- | --- | --- |
| `enabled` | `false` | starts/stops the worker; the only master switch |
| `model` | `ghostmi` | id under `wakewords/`, or a builtin (`alexa`, `hey_jarvis`) |
| `threshold` | `0.55` | overrides the model's `meta.json` recommendation; the card warns under 0.4 |
| `source` | `""` | mic; empty = the same resolution as `ear.default_source()` |
| `cooldown_s` | `2.5` | minimum gap between accepted wakes |
| `vad.min_silence_ms` | `1800` | the trailing-silence stop, 1500–2000 is the useful band |
| `vad.max_utterance_s` | `15` | hard cap, same spirit as `ear.stream`'s 15 s |
| `pause_on_media` | `false` | gate while music plays (music rarely contains the phrase, but the option exists) |
| `echo_guard` | `always` | `off` is documented as "expect self-triggering" |
| `keep_capture_when_paused` | `true` | false re-opens the mic on resume (~150 ms) to save power |

Validation lives in `config.config()` like every other closed enum: an
unknown `model` falls back to the model list's first entry (or `wakeword`
off if none is installed), `threshold` is clamped to `0.05–0.99`,
`vad.min_silence_ms` to `400–5000`, `max_utterance_s` to `3–30`.
`commands._config_set` keeps rejecting unknown keys; no new read-only keys.

Runtime toggle: `omikomorebi-ctl wake on|off` patches `wakeword.enabled`
through the same `config set` path (so the settings card, the CLI and the
agent all agree), then `_apply_config` starts/stops the worker. The card's
toggle is the same patch — it never talks to the worker.

## 5. Lifecycle in the daemon

```
off ──enable──► starting ──ready──► armed ──wake──► listening(utterance) ──► …
                   │                   ▲                 │
                   └──error──► unavailable              └─ empty/utterance → armed
armed ──pause(tts|utterance|media)──► paused ──resume──► armed
armed/paused ──disable/mute/sleep──► off (worker stopped, mic released)
```

- **Arm** only while: `enabled`, worker `ready`, effective `listen` mute
  off, `state != sleeping`, no panel open. Sleep already holds `listen`, so
  going to sleep releases the mic — the same trick `always_allowed` uses.
- **Pause** is the echo guard's reason set (see the architecture doc): the
  daemon sends `pause`/`resume` and *also* re-checks on every received
  `wake`, so a race cannot pass.
- **Unavailable** (missing venv, missing model, worker crash) is not an
  error state: status says why, the setting stays on, the next `config set`
  or daemon restart retries. Logged once per transition, not per tick.
- Any change to the model, source, threshold, gain, cooldown or VAD timings
  restarts the worker on the next supervisor tick (0.5 s), so the running ear
  always matches the settings that are in the file.
- The worker is restarted with 2 s → 30 s backoff on a crash or a dead
  capture, so a broken install cannot spin the CPU; `wake status` keeps the
  last error.

## 6. Trigger → utterance loop

On `wake` (worker-side, same stream):

1. Trim the wake frame itself; keep `pre_roll_ms` (300 ms) of the audio
   before the VAD opens, exactly like `ear.stream` does, so "hey ghostmi,
   open…" does not lose the "open".
2. VAD opens on speech (silero probability ≥ `0.5` for 3 frames), closes
   after `min_silence_ms` of quiet or at `max_utterance_s`.
3. Write 16 kHz mono s16 WAV to a temp file; emit `utterance`.
4. If no speech ever opened (a false accept on a cough), emit `empty`, drop
   the buffer, stay armed.

Daemon side: `begin_wake_turn()` sets `state listening` (immediate visual
feedback) and holds the busy slot; the daemon answers `accept`, and the worker
captures. On the WAV: `transcribing` → `ear.transcribe(wav, language)` → the
same noise filter as Always listen → a leading wake word stripped →
`ask(text)`. `omikomorebi: wake heard '<text>'` makes the turn verifiable from
the journal. The temp WAV is unlinked in `finally`, the slot is released, and
`empty` frees it too.

After emitting `wake` the worker waits up to 600 ms for `accept`/`drop`; a
dropped wake discards its audio and keeps listening. That is what keeps a
busy companion from capturing a command it will refuse.

**Feature-window hygiene.** Inference is skipped while paused and while a
command is being captured, so the model's 16-frame window must be reset
afterwards (`Model.reset()`) — otherwise the next frame still contains the
old audio and re-fires the wake. The reset (and the verdict handshake) is why
the ear no longer loops on a stale detection.

The utterance audio is **not** forwarded over the socket; the file path is
the hand-off, which keeps the protocol small and lets `voxtype transcribe`
read a real file (its documented interface).

## 7. Threshold tuning

- Every model ships `meta.json` with `recommended_threshold`, the measured
  recall/FA curve and the target FA rate; the card shows the recommendation
  next to the slider.
- `omikomorebi-ctl wake test` starts the worker in verbose mode for 30 s,
  printing `score` lines to the terminal and the journal; the user says the
  phrase five times and reads the separation. The card shows the same
  count with a "heard 4/5, median 0.78" summary.
- Guidance: pick the lowest threshold that does not fire on the user's own
  background (TV, keyboard, name). Because the engine is CPU-cheap, the
  usual advice is "one wake per day too many is a threshold too low".
- Per-room note in the docs: distance and mic gain dominate; `input_gain`
  exists for quiet headsets, not for fixing a bad mic.

## 8. Custom wake-word training ("Ghostmi", optional "Omi")

The pipeline is **offline, reproducible, and out of the runtime venv**: a
`tools/wakeword/` folder with its own `uv` environment (`openwakeword[full]`,
`torch`, `torchaudio`, `piper-tts`, `numpy`, `scipy`, `soundfile`,
`datasets`, `onnx`, `onnxruntime`). The daemon and the runtime venv never
install torch.

Why synthetic-first: openWakeWord's own guidance is that fully synthetic
positive data over the frozen embedding backbone generalises well, and the
project publishes precomputed ACAV100M negatives precisely for this. We keep
to that method instead of inventing a second one.

### 8.1 Layout

```
tools/wakeword/
├── README.md               # the exact commands, in order
├── requirements.in         # pinned training toolchain (not the runtime)
├── pin.json                # versions + checksums of every upstream artefact
├── phrases.py              # phrase templates: spellings + phonetic variants
├── generate.py             # stage 1–2: positives, adversarial negatives, clips
├── features.py             # stage 2: features, RIR/noise augmentation, splits
├── train.py                # stage 3: head + config, early stop, metrics
├── export.py               # stage 3: ONNX export + parity + meta.json
└── evaluate.py             # stage 4: DET, FA/hour, threshold pick, report
```

Data root (never in the repo): `~/.local/share/omikomorebi/wakewords/_work/`
with `positive/`, `negative/`, `augment/`, `features/`, `runs/<id>/`.

### 8.2 Stage 1 — synthetic positives

`phrases.py` is the single source of the target vocabulary:

| Group | Entries |
| --- | --- |
| Spelling | `ghostmi`, `Ghostmi`, `ghost mee`, `ghost me`, `goast me`, `ghost-mii` |
| Split | `ghost me please` (only as a hard positive variant, never the trigger) |
| Optional second model | `omi`, `Omi`, `oh me`, `ommy` |

For each entry: piper renders across **en_US** (`en_US-lessac-medium`,
`en_US-amy-medium`, `en_US-ryan-medium`), **en_GB** (`en_GB-alba-medium`,
`en_GB-northern_english_male-medium`), **fr_FR** (`fr_FR-siwis-medium`,
`fr_FR-tom-medium` — French speakers often wake an English word):

- rate: `--length-scale` ∈ `0.85, 0.95, 1.0, 1.05, 1.15`;
- pitch: ±2 semitones by resampling (`sox <in> <out> pitch <cents>`); piper
  has no pitch flag, and this is the documented trick;
- variability: `--noise-scale` / `--noise-w` (verify the flags against the
  pinned piper version; if they drift, rerender from `pin.json`);
- output: 16 kHz mono s16 WAV, trimmed to −45 dBFS, peak-normalised to
  −3 dBFS.

Counts: 6 spellings × 8 voices × 5 rates × 3 pitches ≈ 720 base renders;
`augmentation_rounds` 4–8 on features gives 3–6 k effective positives. The
exact number is recorded in `pin.json` so a rerun is comparable.

### 8.3 Stage 2 — negatives and augmentation

Three sources, in the project's own order of importance:

1. **Adversarial phrases** (same TTS grid, same voices): `ghost`, `toast
   me`, `mostly`, `roast me`, `homie`, `on me`, `post me`, `coast me`,
   `ghostly`, `host me`, plus the neighbours of `omi` (`on me`, `homie`,
   `oh my`). These are hard negatives; they dominate the error budget.
2. **Precomputed ACAV100M features** — the project's published training
   negatives (`openwakeword_features_ACAV100M_2000_hrs_16bit.npy`, ~2000 h)
   and the ~11 h validation archive (`validation_set_features.npy`) from
   the `davidscripka/openwakeword_features` dataset. `pin.json` records the
   size and sha256; these are the only large downloads.
3. **Room and channel augmentation** — MIT environmental impulse responses
   (`davidscripka/MIT_environmental_impulse_responses`, the same set the
   openWakeWord notebook downloads), random RIR convolutions, gain jitter
   (−12…+6 dB), a band-pass/EQ tilt, and optional background beds from
   AudioSet/FMA if a local copy exists (both are in the notebook's
   `background_paths`; they are optional and recorded when used).

Splits are **by template, not by clip**: all renders of `ghost me` land on
one side of the train/validation boundary, otherwise the model memorises
the voice and the reported recall is fiction.

### 8.4 Stage 3 — training the head

- Input: `(16, 96)` features (`Model(input_shape=(16, 96), layer_dim=128,
  n_blocks=1)` is the project default; the values are pinned in
  `pin.json`, not hardcoded in prose).
- Frozen backbone: mel and embedding ONNX/torch modules are never trained.
- Config, adapted from the project's `automatic_model_training.ipynb`:
  `target_phrase`, `n_samples` (start 4,000), `n_samples_val` (1,000),
  `steps` (10,000), `feature_data_files` → the ACAV100M archive,
  `false_positive_validation_data_path` → the 11 h validation features,
  `background_paths` → the augmented set. The notebook's early-stop targets
  are accuracy 0.7 / recall 0.5 / ≤ 0.2 false positives per hour; we tighten
  accuracy and recall to 0.9 because the synthetic corpus on this machine
  clears it, and keep the 0.2/h early-stop because §8.5's gate is the real
  bar.
- Early stopping on validation recall **and** FA/hour; keep the checkpoint
  with the best DET point, not the best accuracy.
- Determinism: fixed seed, `torch.use_deterministic_algorithms(True)` where
  it does not break the ops, versions pinned, and the run id is
  `<model>-<yyyymmdd>-<short-sha>`.

Rough cost on this machine (20 cores, CPU only): 1–3 h for 10 k steps;
a GPU is optional and only changes wall time. Disk: ~2 GB of features for
the 2000 h archive, plus ~1 GB of generated clips.

### 8.5 Stage 4 — evaluation gate

Run over the held-out validation features (scaled to 24 h) and the
adversarial set:

| Metric | Gate |
| --- | --- |
| Recall at the chosen threshold | ≥ 97 % |
| False accepts | ≤ 1 per 24 h of background |
| Adversarial confusion (`ghost`, `toast me`, …) | ≤ 2 % of clips above threshold |
| Device/room check | one real recording session, 20 repetitions, no miss |

`evaluate.py` writes `eval.json` (DET points, threshold curve, confusion
top-10) and prints the recommended threshold — the value that meets the FA
budget with the highest recall. If the gate fails, the doc requires fixing
the data (more adversarial phrases, more voices) rather than lowering the
gate.

### 8.6 Stage 5 — export and packaging

- `torch.onnx.export(..., opset_version=17, dynamic_axes={"input": {0:
  "batch"}})` then `onnx.checker` and an opset-11 compatibility check
  (`onnx.version_converter`) because the task requires ≥ 11; the exact
  exported opset is recorded in `meta.json`.
- Parity: the ONNX head and the torch head must agree to ≤ 1e-4 on 1,000
  random feature windows.
- Runtime smoke: load the exported model in the **runtime** venv (not the
  training one), feed a real recording and a synthetic clip, assert
  score > threshold and score < 0.1 respectively.
- Package:

```
~/.local/share/omikomorebi/wakewords/ghostmi/
├── model.onnx            # the head only (≈ 200–800 kB)
├── meta.json             # id, phrases, threshold, metrics, opset, checksums, git sha
└── README.md             # how it was made (generated from pin.json)
```

`meta.json` is what the settings card lists (label, phrases, threshold) and
what `wake status` reports.

### 8.7 Reproducibility and provenance

`pin.json` is the manifest: upstream URLs, sizes and sha256 for the
openWakeWord package, mel/embedding models, ACAV100M features, RIRs, the
piper voice files, and the torch/onnx/steps config. `mise run wakeword`
runs generate → features → train → export → evaluate in order and refuses to
run when a checksum mismatches. A second run on a clean checkout with the
same `pin.json` must reproduce `meta.json`'s metrics within ±1 %.

Licensing: openWakeWord, the Google speech-embedding reimplementation and
the mel/embedding models are Apache-2.0; our head is MIT like the rest of
the plugin; piper voice files carry their own licences (recorded in
`THIRD_PARTY.md` when a voice is redistributed — we do not redistribute
them, we require the user's install).

## 9. Failure modes

| Symptom | Behaviour |
| --- | --- |
| venv missing | wake `unavailable`, one log line with the exact `omikomorebi-wire voice setup` command |
| model file missing/corrupt | `unavailable`, names the path; other models still load |
| `pw-record` fails (no PipeWire/ALSA) | `unavailable` with the same message the ear uses today |
| mic busy (some ALSA setups) | retry with backoff; status says "mic busy"; PipeWire users never see it |
| ONNX runtime error | worker exits, daemon restarts it (3 attempts, backoff) |
| false accepts | user raises the threshold; `wake test` shows the separation |
| self-trigger | impossible with the echo guard on; logged as `dropped wake (guard: tts)` when it happens |

## 10. Decisions (settled 2026-11-22)

- **Shared runtime venv**: one Python 3.13 environment under
  `~/.local/share/omikomorebi/voice/venv` hosts both `openwakeword` and
  `kokoro-onnx`; the workers stay isolated as separate entrypoints.
- **Wake wins over Always listen while armed**: the daemon's own VAD stream
  stands down while the wake worker is the ear; the status/event surface
  (`arm → pause → unavailable`) and the echo guard keep the handover visible.
- **Echo guard always on**: no config escape hatch in the card; the guard is
  a correctness invariant with a 250 ms tail and a receipt re-check.
- **Worker-owned utterance capture**: the same stream, ring/pre-roll and
  silero VAD produce the utterance WAV; the daemon only transcribes and asks.

## 11. Acceptance criteria (for the implementation phase)

1. `wakeword.enabled: false` ⇒ no worker process, no `pw-record`, no ONNX
   session, and `pgrep -f wake_worker` is empty after 1 s.
2. Enabling arms within 2 s on this machine; `wake test` prints scores and
   five spoken repetitions produce five `wake` events.
3. A wake triggers `state listening` within 150 ms, the utterance ends after
   `vad.min_silence_ms` (±100 ms), and the transcript reaches `ask`.
4. With TTS playing, no `wake` is accepted for the utterance plus a 250 ms
   tail; the journal shows the guard reason.
5. Sleep, the `listen` mute, an open settings card, and a busy turn each
   prevent arming/triggering, and each is covered by a test.
6. Worker crash fake (`kill`) leaves the daemon healthy, reports
   `unavailable`, and recovers on toggle.
7. The Ghostmi model passes the Stage 4 gate and loads in the runtime venv.
8. No test opens a real microphone or loads a real ONNX model.
