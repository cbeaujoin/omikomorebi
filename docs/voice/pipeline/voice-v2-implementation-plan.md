# voice-v2-implementation-plan.md — phases, files, tests, acceptance

**Status: phases 0–7 shipped (0.19.0 – 0.25.0; polish with each release);
phase 8 is implemented in the tree and unreleased.** See the phase status
table below. This is the build order and the definition of done for the design
in `voice-pipeline-architecture.md`, `../wake/wakeword-openwakeword.md`,
`../tts/tts-kokoro-onnx.md` and `../tts/tts-pocket.md`; the shipped part is the
record of what was implemented, and phase 8 awaits release.

## 1. Principles

1. **The daemon stays stdlib-only.** Everything heavy runs in a worker
   process; the daemon drives it with a line protocol.
2. **Off by default, reversible.** `tts: "piper"` behaviour is byte-identical
   after phase 1; `wakeword.enabled` defaults to `false`; disabling either
   leaves no process behind.
3. **Policy stays in the daemon.** Providers synthesize; the daemon decides
   when to speak, which state to be in, and which guard applies.
4. **No test touches hardware.** Fake workers + fixture WAVs for everything;
   real audio only in the manual checklist.
5. **Docs move with the code.** Every phase updates the doc it implements and
   the CHANGELOG entry; the gate (`mise run check`) stays green.

## 2. Preconditions (checked before phase 2)

| Check | This machine now | Action in `omikomorebi-wire voice setup` |
| --- | --- | --- |
| `uv` | present | require it, print the install command otherwise |
| Python 3.13 for the worker venv | system is 3.15, venv can be created by `uv` | `uv venv --python 3.13` |
| Disk | 24 GB free on `/home` (90 % used) | refuse under 5 GB free; report after install (`~1.5 GB` for both features, plus 2–3 GB for training data) |
| `espeak-ng` | not installed | `espeakng-loader` bundles data; fall back to `pacman -S espeak-ng` with a clear message |
| `sox` | not installed | training only (`pitch` augmentation); setup refuses with a message, runtime unaffected |
| PipeWire | `pw-record`/`pw-play` present | nothing; `arecord` is the fallback |

## 3. Phases

Each phase is independently shippable and leaves the plugin working.

### Phase 0 — this document set (done)

`docs/voice/pipeline/voice-pipeline-architecture.md`, `docs/voice/wake/wakeword-openwakeword.md`,
`docs/voice/tts/tts-kokoro-onnx.md`, `docs/voice/pipeline/voice-v2-implementation-plan.md`, plus
cross-links from `docs/voice/tts/voice-out.md`, `docs/voice/stt/voxtype.md`, `README.md`
(tree) and `AGENTS.md` (doc list). **No code.**

### Phase 1 — the TTS provider seam (piper only, no behaviour change)

| File | Change |
| --- | --- |
| `daemon/omikomorebi/voice/speak.py` | keeps the public names (`synth`, `envelope`, `duration`, `play`, `installed`, `catalogue`, `binary`); adds `providers()`, `provider(settings)`, `sentence_chunks(text)`; `synth` becomes `provider(settings).synthesize(...)` |
| `daemon/omikomorebi/voice/providers/__init__.py` | the registry and the `Synth` record |
| `daemon/omikomorebi/voice/providers/piper.py` | the current piper body, verbatim, plus `voices()`/`health()` |
| `daemon/omikomorebi/voice/providers/base.py` | the `Synth` hand-off (wav, sample rate, duration) both providers return |
| `daemon/omikomorebi/voice/providers/worker.py` | **moved to phase 2**: the spawn/handshake/line-reader helper is dead code until Kokoro exists |
| `daemon/omikomorebi/server.py` | `_speak` loops chunks; `tts:play` gains optional `seq`/`parts` |
| `daemon/omikomorebi/config.py` | `kokoro` defaults block, `tts` enum stays `("off","piper")` for now |

Tests: provider contract against piper (skipped when the binary is absent,
like today's tests), `sentence_chunks` unit table (short, long, punctuation
runs, 240-char split), `_speak` chunk ordering with a stub provider,
`test_integration.py` replay unchanged (no new verbs yet).

Acceptance: 0 behaviour difference with `tts: piper`; all 364 tests green;
gate green; `tts: off` still zero work.

Rollback: revert the phase; config untouched.

### Phase 2 — Kokoro-ONNX behind the worker

| File | Change |
| --- | --- |
| `tools/voice/tts/kokoro/kokoro_worker.py` | new; NDJSON worker (§3 of `../tts/tts-kokoro-onnx.md`) |
| `tools/voice/workers/requirements-runtime.in` | `kokoro-onnx==0.6.1`, `numpy`, `onnxruntime` (the venv is shared with phase 3) |
| `daemon/omikomorebi/voice/providers/kokoro.py` | worker client: `installed`, `health`, `voices`, `synthesize`, `stream_audio`; temp-WAV discipline |
| `daemon/omikomorebi/setup/wire.py` | `voice setup|status|verify|remove` (`uv venv` 3.13, downloads, sha256, atomic install, `assets.json`, offline `--from-dir`) |
| `daemon/omikomorebi/config.py` | `tts` enum + `("kokoro")`; `kokoro` block validation |
| `daemon/omikomorebi/commands.py` | `_config_reply` carries `kokoro_ready`, `kokoro_health`, `kokoro_voices`; `_tts` accepts `kokoro` |
| `daemon/omikomorebi/server.py` | provider switch reaps the worker; `stop` kills it; `_speak` handles streamed chunks |
| `qml/plugins/cards/SettingsCard.qml` | Voice block: engine `off/piper/kokoro`, voice select (worker list), speed, quantisation, install state/button |
| `qml/plugins/Client.qml`, `Overlay.qml` | new fields through the config reply |
| `qml/plugins/cards/SettingsIndex.js` | entries for the engine/voice rows |
| `bin/omikomorebi-ctl` | `tts kokoro`, `voice doctor` |

Tests: `test_kokoro_provider.py` against a **fake worker**
(`daemon/tests/fixtures/fake_kokoro_worker.py`, stdlib, writes a 0.5 s beep
WAV) — hello, synth, chunk ordering, cancel, crash/restart, keep-warm
timeout; `test_wire.py` for setup/verify/remove with a local fixture dir;
`test_config.py` enum + clamps; `test_commands.py` reply fields; qmllint gate.

Acceptance: `tts kokoro` speaks a test sentence on this machine with the
assets installed; ffmpeg-free WAV at 24 kHz; TTFA and RSS recorded in
`docs/voice/pipeline/voice-v2-measurements.md`; a missing venv/assets leaves the card
greyed and the daemon healthy; `tts piper` still byte-identical.

Rollback: `tts piper` (or delete the venv); no wake dependency yet.

### Phase 3 — the wake worker, the toggle, and the IPC

| File | Change |
| --- | --- |
| `tools/voice/wake/wakeword/wake_worker.py` | new; capture + 80 ms frames + `Model(..., inference_framework="onnx")` + optional silero VAD; protocol §3 |
| `tools/voice/workers/requirements-runtime.in` | add `openwakeword==0.6.0` |
| `daemon/omikomorebi/voice/wake.py` | `Wake` class: start/stop/arm/pause/resume/status/test; reason set; cooldown; reader thread; backoff; no policy about states |
| `daemon/omikomorebi/loops.py` | `wake_loop(daemon)` supervises (0.5 s poll), so a crashed worker is restarted outside the socket path |
| `daemon/omikomorebi/server.py` | start/stop the worker with the daemon; `_apply_config` applies `wakeword.*`; hello replay gains `wake <0|1>` (13 → 14 lines); `_speak` engages the `tts` pause reason |
| `daemon/omikomorebi/config.py` | the `wakeword` block + validation |
| `daemon/omikomorebi/commands.py` | `wake on|off|status|test` verb; config reply carries the worker status and installed models |
| `bin/omikomorebi-ctl` | `wake [on|off|status|test]` |
| `daemon/tests/test_integration.py` | replay count + the new verb |

Tests: `test_wake.py` with a fake worker (scripted `ready`/`score`/`wake`/
`utterance`/`empty`/`error`), gating matrix (mute, sleep, panel, busy,
cooldown), pause reasons emitted before playback and released after, restart
backoff, and "disabled ⇒ no process" (the fake is started via a factory the
test can count).

Acceptance: `wake on` arms in ≤ 2 s; `wake test` prints live scores; `wake
off` leaves no worker and no `pw-record`; a forced `error` event degrades to
`unavailable` with one log line.

Rollback: `wakeword.enabled: false`; phase 2 unaffected.

### Phase 4 — the trigger → utterance → ask loop, echo guard

| File | Change |
| --- | --- |
| `daemon/omikomorebi/server.py` | `Daemon.take_utterance(wav)`: `listening → transcribing → ask`; reuses `ear.transcribe` + `ear.NOISE`; temp unlink in `finally`; busy/cancel handling |
| `daemon/omikomorebi/voice/wake.py` | dispatch `wake`/`utterance`/`empty` to the daemon callbacks; release the `utterance` pause reason |
| `daemon/omikomorebi/loops.py` | optional `media` pause reason when `pause_on_media` |
| `daemon/omikomorebi/server.py` | 250 ms echo tail after the last chunk; guard re-check on received `wake` |
| `daemon/omikomorebi/agent/contract.py` | no change (no new state) |

Tests: a state-machine test with fake events (`wake → listening`,
`utterance → transcribing`, `empty → idle`, mute/sleep ignored); a guard
ordering test with a stub player asserting `pause` before `play` and
`resume` after the tail; a race test (wake event delivered while paused is
dropped); a transcript-noise test.

Acceptance: the manual checklist (§5) passes end to end, including "no wake
while Omi talks".

Rollback: `wakeword.enabled: false`.

### Phase 5 — settings card and wizard

| File | Change |
| --- | --- |
| `qml/plugins/cards/SettingsCard.qml` | **Wake word** section: toggle, model select, threshold slider, trailing-silence slider, `test` with live score, install state; **Voice** rows for Kokoro (engine, voice, speed, quantisation, install/verify) |
| `qml/plugins/cards/SetupCard.qml` | one wizard question ("hands-free wake word?"), off by default |
| `qml/plugins/cards/SettingsIndex.js` | anchors + keywords (`wake word`, `ghostmi`, `kokoro`, `hands-free`, `activation`) |
| `qml/plugins/Client.qml`, `Overlay.qml` | `wake` push → a subtle armed indicator; pass model/voice lists |
| `README.md` (Voice + Movement tables), `AGENTS.md` (recipes) | document the new surface |

Tests: `mise run check` (qmllint, settings index anchors, size, bubble);
no QML behaviour tests exist, so the manual checklist is the gate.

Acceptance: every new control is reachable from the search box
(`tools/qml/settings.js` queries), a disabled worker greys the controls with the
one command that fixes it, and nothing in the card talks to the socket
directly (still a pure view).

### Phase 6 — custom wake-word training ("Ghostmi")

| File | Change |
| --- | --- |
| `tools/voice/wake/wakeword/` | `README.md`, `requirements.in`, `pin.json`, `phrases.py`, `generate.py`, `features.py`, `train.py`, `export.py`, `evaluate.py` |
| `mise.toml` | `voice:wake:train` task (training venv + the pipeline), documented as long-running and not part of `check` |
| `daemon/omikomorebi/setup/wire.py` | `wakeword install <dir>` (copy `model.onnx` + `meta.json` into the data dir, verify, register) |
| `daemon/omikomorebi/voice/wake.py` | model listing from `wakewords/*/meta.json` |
| `THIRD_PARTY.md` | openWakeWord, the embedding/mel models, the ACAV100M/RIR datasets, piper voices |

Tests: the runtime side tests model discovery and `meta.json` parsing with
a fixture model **path**, and `test_wire.py` covers `wakeword install`
(copy, id validation, missing meta) without loading ONNX. The training
pipeline itself is exercised by `mise run voice:wake:train` and is deliberately not
part of `check` (it downloads ~1 GB and needs torch).

Acceptance: the Ghostmi model passes the Stage 4 gate, installs with one
command, and is selectable in the card; the metrics are committed in
`docs/voice/wake/wakeword-ghostmi-metrics.md`.

### Phase 7 — release polish

Measurements doc, README screenshots/notes, CHANGELOG entries per phase
(with version bumps), `mise run install` + live verification, and a
`docs/voice/pipeline/voice-v2-measurements.md` recording: TTFA, wake latency, CPU/RSS per
worker, disk, and the guard test timings.

### Phase 8 — Pocket TTS as a third provider (implemented, unreleased)

Design and acceptance are in `../tts/tts-pocket.md`. A worker in the **existing**
Python 3.13 voice venv (no second venv, no Rust/cargo/cmake), with CPU-only
torch installed from the PyTorch CPU index, pinned model/voice assets, a
`pocket` config block and knobs, a card row shared by Settings and the wizard,
and a fake worker in the tests. Sentence chunks, whole WAV per chunk;
streaming and voice cloning stay out of scope.

| File | Change |
| --- | --- |
| `daemon/omikomorebi/voice/providers/pocket.py` | the provider contract, NDJSON worker client, keep-warm lifecycle |
| `daemon/omikomorebi/config.py` | `tts` enum + bounded `pocket` knobs |
| `daemon/omikomorebi/setup/wire.py`, `bin/omikomorebi-wire` | `voice pocket status\|setup\|verify\|remove`, sandbox-testable |
| `qml/plugins/cards/{VoicePicker,SettingsCard,SetupCard}.qml`, `SettingsIndex.js` | shared rows and search anchor |
| `tools/voice/tts/pocket/`, `mise.toml` | `pocket_worker.py`, pinned requirements/config, `voice:tts:pocket:*` tasks |
| `daemon/tests/fixtures/`, `daemon/tests/` | fake Pocket worker, enum/health/catalog/chunk/wire tests |
| `THIRD_PARTY.md`, in-app About, `README.md`, `AGENTS.md`, `CHANGELOG.md` | MIT code, CC-BY model, per-voice licenses (no vendored binary) |

Acceptance: `mise run check` green, offline provisioning in a sandbox, a real
spoken turn with unchanged bubble/lip-sync, and bench numbers taken while the
dev probe is on. The live spoken turn and bench numbers are a deliberate manual
follow-up, not part of phase 8's gate; no version tag or release is claimed
until they are recorded.

### Phase status

| Phase | State | Shipped as |
| --- | --- | --- |
| 0 — the design set | done | docs only |
| 1 — the provider seam (piper unchanged) | done | 0.19.0 |
| 2 — Kokoro-ONNX + provisioning + card | done | 0.20.0 (`docs/voice/pipeline/voice-v2-measurements.md`) |
| 3 — wake worker + IPC | done (the turn is phase 4) | 0.21.0 |
| 4 — trigger loop + echo guard | done | 0.22.0 |
| 5 — settings card and wizard | done | 0.23.0 |
| 6 — custom wake-word training | done | 0.25.0 (`docs/voice/wake/wakeword-ghostmi-metrics.md`) |
| 7 — release polish | done with each phase (0.24.4) | — |
| 8 — Pocket TTS provider | implemented, unreleased (see `docs/voice/tts/tts-pocket.md`) | — |

## 4. Test plan

| Layer | What | Tools |
| --- | --- | --- |
| Unit | chunker, provider registry, config enums/clamps, wake gating matrix, guard reason set, backoff | pytest, no I/O |
| Contrac | both worker protocols against fake workers (happy, error, crash, cancel, timeout) | stdlib fixture scripts |
| Integration | socket verbs (`wake`, `tts`, `config` reply), hello replay, state transitions | `test_integration.py` in-process daemon |
| Gate | QML lint, settings anchors, avatar checks, size, bubble | `mise run check` |
| Manual | real mic, real models, echo guard, sleep/mute, two simultaneous capture clients | checklist below |

The fake-worker rule is absolute: a test that loads `onnxruntime` is a bug,
because CI and a fresh checkout have neither the venv nor the models.

## 5. Manual verification checklist

```bash
# 0. preflight
mise run install && sleep 8
jq .version ~/.config/omarchy/plugins/io.github.cbeaujoin.omikomorebi/manifest.json
systemctl --user is-active omikomorebi

# 1. providers report honestly
bin/omikomorebi-ctl voice doctor          # venv, assets, workers, device
bin/omikomorebi-ctl tts piper && bin/omikomorebi-ctl tts test
bin/omikomorebi-ctl tts kokoro && bin/omikomorebi-ctl tts test   # after setup

# 2. kokoro streaming
bin/omikomorebi-ctl say "One. Two. Three. Four."   # 4 chunks? watch tts:play seq
journalctl --user -u omikomorebi -f | grep -E "tts|chunk|kokoro"

# 3. wake: armed cost
bin/omikomorebi-ctl wake on
pgrep -af wake_worker; pw-top -b -n 2 | head
bin/omikomorebi-ctl wake test            # speak "Ghostmi" 5×, read the scores

# 4. shared mic (the whole point)
#   with wake armed, hold the voxtype push-to-talk and dictate:
pactl list source-outputs | grep -c "pw-record\|voxtype"   # ≥ 2 clients, no error

# 5. one full turn
#   say "Ghostmi, what's on my screen?" → listening → transcribing → thinking → speaking

# 6. echo guard
bin/omikomorebi-ctl say "Ghostmi ghostmi ghostmi ghostmi"
journalctl --user -u omikomorebi --since "-1 min" | grep -E "wake|guard"
#   expect dropped/guarded lines, never a wake during playback

# 7. gating
bin/omikomorebi-ctl mute listen          # say it: no trigger
bin/omikomorebi-ctl set sleeping         # say it: no trigger
bin/omikomorebi-ctl settings voice       # panel open: no trigger
bin/omikomorebi-ctl wake off
pgrep -af wake_worker                    # empty
```

## 6. Risks and mitigations

| Risk | Mitigation |
| --- | --- |
| Always-on mic feels invasive | single toggle, visible armed indicator, no recordings at rest, docs state exactly what is captured; wake is off by default |
| False accepts in a noisy room | threshold + adversarial training + `wake test` calibration + cooldown |
| Self-trigger loop | echo guard always on, 250 ms tail, re-check on receipt |
| Python 3.14+ drift on Arch | worker venv pinned to 3.13 by `uv`; `voice doctor` reports the resolved version; setup re-creates a stale venv |
| onnxruntime wheel churn | versions pinned in `requirements-runtime.in`; upgrade is a deliberate `wire voice setup --upgrade` |
| RAM/CPU contention with the agent and local LLMs | CPU providers, thread cap, `nice`, keep-warm timeout, measured budgets |
| Disk (24 GB free today) | preflight refuses under 5 GB; training data lives outside the plugin and can be deleted after export |
| Worker sprawl (two ONNX processes) | one shared venv, one process per feature, both reaped on stop; `voice doctor` lists them |
| Kokoro quality on int8 | default fp32; int8 opt-in with a sample test |
| Training data licensing | Apache-2.0 engine/models, datasets recorded in `THIRD_PARTY.md`, no redistribution of piper voices |

## 7. Release and documentation duties

- One CHANGELOG entry and one version bump per phase (the repo's habit:
  0.19.x for TTS, 0.20.x for wake, etc. — exact numbers at implementation).
- `README.md`: Voice section rows, a "Hands-free" paragraph, the module tree
  (`voice/providers/`, `tools/voice/{bench,workers,tts/kokoro,wake/wakeword}`),
  and the ctl verb
  table.
- `AGENTS.md`: the worker recipe (add a worker, its protocol, its fake, its
  lifecycle), and the "no new runtime dependency" rule restated with the
  worker exception.
- `THIRD_PARTY.md`: openWakeWord (Apache-2.0), the Google speech-embedding
  reimplementation, the silero VAD model that ships with it, the Kokoro model
  (Apache-2.0) and the `kokoro-onnx` wrapper (MIT), espeak-ng (GPL-3.0,
  reached through `espeakng-loader` **inside** the worker — a licensing note
  to review before redistributing anything), and the training datasets.
- `docs/voice/pipeline/voice-v2-measurements.md`: the measured table (TTFA, latency, RSS,
  CPU, disk) filled in after each phase.

## 8. Definition of done

1. Piper path unchanged: same WAV, same envelope, same push, `tts piper`
   speaks before and after.
2. `tts kokoro` synthesizes and streams chunk-by-chunk, with voice, blend,
   speed and language honoured, and no worker while off.
3. Wake word: toggleable at runtime, zero footprint when off, arms ≤ 2 s,
   triggers the full chain, stops on trailing silence, never triggers itself.
4. Shared mic proven with two simultaneous capture clients.
5. Gating matrix (mute, sleep, panel, busy, cooldown, echo) covered by tests.
6. Fakes only in the test suite; `mise run check` green at every phase.
7. Ghostmi model trained reproducibly from `pin.json`, passing the Stage 4
   gate, installed and selectable.
8. Docs, measurements, CHANGELOG, README, AGENTS and THIRD_PARTY updated in
   the same releases as the code.

## 9. Decisions (settled 2026-11-22)

All six were accepted as recommended, so phase 1 is unblocked:

| # | Decision | Effect on the plan |
| --- | --- | --- |
| 1 | Flat `tts: "off"\|"piper"\|"kokoro"` | phase 1/2 add the enum value and the `kokoro` block; no migration code |
| 2 | Worker-owned utterance capture | phase 4 hands the WAV to `Daemon.take_utterance`; no second `pw-record` |
| 3 | Wake wins over Always listen while armed | `always_allowed()` gains the wake-arm condition; documented in phase 3 |
| 4 | Echo guard always on | no toggle in the card; phase 4 tests are mandatory, not optional |
| 5 | One shared Python 3.13 venv | `requirements-runtime.in` holds both engines; `wire voice setup` is one install |
| 6 | Kokoro fp32 default | setup installs `kokoro-v1.0.onnx` unless `--quant int8|fp16` |

The three sub-decisions left open in `../tts/tts-kokoro-onnx.md` (WAV chunks over
the wire, the ~220-character piper chunk threshold, worker-owned G2P) are
adopted as designed; they are internal to phase 1/2 and cheap to change
before the code is public.

Phase 1 starts with the provider seam and **no behaviour change**: piper
keeps its exact WAV, envelope, push order and silence rules, and the 364
tests stay green.
