# wakeword-openwakeword.md — hands-free wake word, and training "Ghostmi"

**Status: shipped (0.21.0–0.25.0; the training pipeline in 0.25.0).** Companion to
`../pipeline/voice-pipeline-architecture.md` (the flow and the state machine) and
`../pipeline/voice-v2-implementation-plan.md` (the build order). The second engine,
LiveKit-WakeWord v2, and its four models are in
[`wakeword-livekit.md`](wakeword-livekit.md); the worker runs both.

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
  from `tools/voice/wake/wakeword/` in this repo, so provisioning is a copy +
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
`tools/voice/workers/requirements-runtime.in`), and `wire voice setup` runs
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
- `omikomorebi-ctl wake test` starts the worker in verbose mode for 30 s
  (`wake stop` ends the window early),
  printing `score` lines to the terminal and the journal; the user says the
  phrase five times and reads the separation. The card shows the same
  count with a "heard 4/5, median 0.78" summary.
- Guidance: pick the lowest threshold that does not fire on the user's own
  background (TV, keyboard, name). Because the engine is CPU-cheap, the
  usual advice is "one wake per day too many is a threshold too low".
- Per-room note in the docs: distance and mic gain dominate; `input_gain`
  exists for quiet headsets, not for fixing a bad mic.

## 8. Custom wake-word training ("Ghostmi")

Shipped in 0.25.0. The measured recall, false-accept rate and runtime checks
are in `docs/voice/wake/wakeword-ghostmi-metrics.md`; this section is the method of
record.

The pipeline is **offline, reproducible, and out of the runtime venv**: a
`tools/voice/wake/wakeword/` folder with its own `uv` environment (Python 3.12, torch
CPU, `onnxruntime`, `openwakeword`). The daemon and the runtime venv never
install torch, and `mise run check` never runs the pipeline. Why
synthetic-first: openWakeWord's own guidance is that fully synthetic positive
data over the frozen embedding backbone generalises well, and the project
publishes precomputed ACAV100M negatives precisely for this.

### 8.1 Layout

```
tools/voice/wake/wakeword/
├── README.md               # the exact commands, in order
├── requirements.in         # pinned training toolchain (not the runtime)
├── pin.json                # versions, URLs, sizes and every training parameter
├── phrases.py              # 6 positives, 15 near-miss negatives, 35 distractors, 6 voices
├── generate.py             # piper renders for positives and negatives
├── features.py             # streaming features, RIR/gain/noise/shift augmentation, splits
├── train.py                # MLP head, hard-negative mining, checkpointing
├── export.py               # ONNX export, parity check
├── evaluate.py             # DET, event-based FA/hour, threshold pick, meta.json
└── runtime_check.py        # per-clip scores through openWakeWord's Model.predict
```

Work root (never in the repo): `$WAKEWORD_DIR`, default
`~/.local/share/omikomorebi/wakewords/_work/`, with `audio/{pos,neg}/`,
`features/`, `run/` and `out/<id>/`. The installed model lives under the voice
data dir: `~/.local/share/omikomorebi/voice/wakewords/ghostmi/`
(`model.onnx` + `meta.json`).

### 8.2 Stage 1 — synthetic positives

`phrases.py` is the single source of the target vocabulary:

| Group | Entries |
| --- | --- |
| Spellings | `ghostmi`, `ghost me`, `ghost mee`, `ghost mii`, `goast me`, `ghost mi` |

Each phrase is rendered by piper across `en_US-lessac-medium`,
`en_US-amy-medium`, `en_US-ryan-medium`, `en_GB-alba-medium`,
`en_GB-northern_english_male-medium` and `fr_FR-siwis-medium` (French speakers
often wake an English word), at `--length-scale` 0.9 / 1.0 / 1.1, with a
0.96 / 1.0 / 1.04 resample for pitch and tempo: **324 clips**. A clip is
16 kHz mono, trimmed at −45 dBFS, peak-normalised to −3 dBFS and padded to
2.6 s with the phrase at the end — a 16-frame window ending on the phrase then
has the same ~2 s of look-back the runtime gives it. One clean copy plus seven
augmented copies per clip feed the features.
Feature extraction appends 0.2 s of silence to every **negative** clip: the
live worker keeps feeding frames after the file ends, and a near-miss that
scored 0.68 at the literal clip end scored 1.0 one frame of silence later.
Positives stay at the phrase end — a long pause is not part of the wake, and
teaching it as one only moves the boundary to the end of the pause.

### 8.3 Stage 2 — negatives and augmentation

1. **Adversarial phrases** (same TTS grid): `ghost`, `ghostly`, `ghosty`,
   `goast`, `toast me`, `mostly`, `roast me`, `coast me`, `post me`,
   `host me`, `homie`, `on me`, `oh my`, `ommy`, `omi`.
2. **Ordinary speech** — 35 assistant phrases and sentences (`hello there`,
   `turn on the lights`, `what time is it`, French greetings, …). The commonest
   false positive for a wake word is another sentence, not a near-homophone.
   Together with the near-misses: **300 clips**, one clean plus five augmented
   copies each.
3. **Background** — the openWakeWord precomputed validation features (~10.7 h
   of ACAV100M audio). The first 80 % (8.56 h) trains; the last 20 % (2.14 h,
   96,253 frames) is the held-out false-accept sample. The training portion is
   swept for hard negatives (§8.4).
4. **Room and channel augmentation** — the MIT environmental impulse
   responses, random RIR convolution, gain jitter, noise and time shifts.

Positives split **by clip**, never by window: every fifth generated clip is
validation (65 clips, 1,040 windows). Splitting windows would put near
duplicates of the same render on both sides and turn recall into fiction.

### 8.4 Stage 3 — training the head

- Input `(16, 96)` — the frozen openWakeWord embedding window the runtime feeds
  the model; the mel/embedding backbone is never trained.
- Head: flatten → 128 → ReLU → dropout 0.15 → 128 → ReLU → dropout 0.15 → 1.
- 16,000 steps, batch 128: 32 positives, 16 adversarial windows, up to 48
  hard background windows, the rest random background. Adam, lr 1e-3,
  weight decay 1e-4.
- Every 1,000 steps the model sweeps **all** 385,076 training background
  frames (~8.56 h) and adds every window scoring ≥ 0.3 to a hard-negative pool
  (capped at 6,000); the pool accumulates across the run. Sampling a fraction
  misses the rare isolated alignments that become false accepts.
- Negatives are sampled at every frame of the short trailing pause plus a few
  elsewhere in the clip: enough to cover the near-miss at the alignment where
  the live stream sees it, without teaching partial phrases. Positives use
  only the phrase end, so latch-on latency stays one frame.
- Checkpoints are scored at the threshold the product would use: recall on the
  held-out clips, **event** false accepts on the 2.14 h tail, adversarial
  confusion. The best checkpoint is kept, not the last.
- Deterministic seed; CPU-only, about half an hour on this machine (20 cores).

### 8.5 Stage 4 — evaluation gate

`evaluate.py` sweeps thresholds 0.05–0.95 and writes the full DET to
`eval.json`. A false accept is counted as an **event** (a run of frames), not
as one per 80 ms frame, because the runtime wakes once per run.
`runtime_check.py` then scores every generated clip through openWakeWord's own
`Model.predict`, with a second of silence appended: that per-clip view is what
the user experiences, and it is the gate below.

| Metric | Gate |
| --- | --- |
| Recall on held-out clips at the recommended threshold | ≥ 90 % |
| False-accept events on the held-out background | ≤ 0.2 per hour |
| Adversarial/distractor clips above threshold | ≤ 5 % |
| Held-out positive clips detected (runtime path) | ≥ 90 % |
| Real-microphone check | arming plus a live detection at the recommended threshold |

The recommended threshold is the highest-recall point within the FA budget,
never below 0.6 (a low threshold costs a wake every few minutes). The
2.14 h sample bounds an unobserved rate only loosely — zero events is
consistent with anything up to roughly 1.4/h at 95 % confidence — so the
training half was additionally mined to zero. A longer background recording
is the only way to tighten the number; in a real room, `wake test` is the
calibration tool.

The exported Ghostmi model clears the gate at **0.60**: 93.6 % window recall,
zero false-accept events in 2.14 h, 0.04 % adversarial windows; through
`Model.predict` it detects all 65 held-out clips (minimum 0.7835) and none of
the 300 near-miss/distractor clips (maximum 0.5473). The metrics doc records
the full table, the live channel check (where the near-homophone `toast me`
crosses the threshold through a speaker/mic loopback) and the caveats.

### 8.6 Stage 5 — export and packaging

- `torch.onnx.export` with opset 17, a dynamic batch axis, and the sigmoid in
  the graph (the head returns a probability, like the built-in models), then
  `onnx.checker`.
- Parity: the ONNX graph and the torch head agree to ≤ 1e-4 on random feature
  windows (measured: 6e-8).
- Runtime smoke: load in the **runtime** venv (not the training one), feed a
  clean synthetic positive and a near-miss; positive > threshold, negative
  < 0.1 (measured: 0.997 and 0.002).
- `omikomorebi-wire wakeword install <dir>` copies `model.onnx` and
  `meta.json` into `voice/wakewords/<id>/`, validating the id from the meta
  file; `wakeword list` prints the installed models with threshold, recall and
  FA/hour. The daemon lists custom models before the built-ins from the same
  `meta.json`; the settings card and `wake status` use it.
- `meta.json` carries the label, phrases, recommended threshold, metrics, the
  full DET, input shape, model sha256/size, training versions and the split
  description.

### 8.7 Reproducibility and provenance

`pin.json` is the manifest: upstream URLs, sizes, the openWakeWord/torch
versions, the training constants and the augmentation grid.
`mise run voice:wake:setup` creates `~/.venvs/omikomorebi-wakeword`;
`mise run voice:wake:train` runs generate → features → train → export → evaluate in
order. Existing clips, downloads and feature files are reused, so a rerun is
resumable; the data is reproduced exactly, the weights to the same metrics
within seed/torch tolerance (not bit-for-bit).

Licensing: openWakeWord, the mel/embedding models and our head are
Apache-2.0/MIT; piper voice files carry their own licences; the ACAV100M
features are **CC-BY-NC-SA-4.0**, so the trained model is a local artefact.
It is installed under the user's data dir, never committed, and redistribution
would inherit those terms — see `THIRD_PARTY.md`.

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
