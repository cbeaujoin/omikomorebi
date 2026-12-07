# Voice bench

Development-only latency, RSS and accept/drop counters for Omi's voice path.
This is **not an Omi feature**: Omi's daemon contains only the no-op-by-default
call sites and a tiny loader. The meter, gate, aggregation, verb and CLI live
here. There is no settings row, no config schema key and no `omikomorebi-ctl`
verb; the settings card, QML and the user-facing CLI are untouched.

## Layout

- `meter.py` — the bounded ring, lifetime counters, `/proc` RSS reads, the
  `voice-stats` verb and its gate. Loaded by `daemon/omikomorebi/voice/probe.py`.
- `stats.py` — the operator CLI (table or `--json`) that reads through the
  daemon's normal ctl socket.
- `tests/` — sandboxed tests (no live config, mic, ONNX or worker).

## Enable against a development daemon

The gate is an environment variable read only when the daemon starts or
applies config — never per span:

```sh
systemctl --user set-environment OMIKOMOREBI_VOICE_BENCH=1
systemctl --user restart omikomorebi
mise run voice:bench:read                 # or: tools/voice/bench/stats.py
mise run voice:bench:read --json
```

`OMIKOMOREBI_VOICE_BENCH_RING` sets the per-name sample count (16–1024,
default 256). Anything in the env except empty/`0`/`false`/`off`/`no` enables
the counters. With the gate off, every span is a no-op and nothing reads
`/proc`; Omi's default behavior is unchanged.

## What it reports

- **Wake** — decision time, detect→VAD end/empty, capture and speech lengths;
  accepts, drops (reasoned), empty/error events.
- **Transcribe** — duration and ok/error on both the wake and always-listen
  paths; characters on success.
- **Speak** — preflight, first chunk, time-to-first-audio, per-chunk synth and
  playback, whole line; line/chunk/error counts.
- **Always listen** — phrases and drops.
- **Memory** — daemon RSS at request time, live wake/Kokoro/Pocket worker RSS,
  and Kokoro/Pocket RSS at load, before shutdown and after the pid is gone
  (the last sample is `0.0` with `gone: true`, proving the unload).

`voice-stats` is read-only: it never ticks the wake ear and never spawns a
worker. `stats.py` prints the same provider table as `voice doctor` before the
RSS and counter rows; `--json` matches the raw argument list.

## Development rules

- Keep new spans at the existing call sites in `daemon/omikomorebi/`; only add
  a `probe` call there. Aggregation, formatting and the gate belong here.
- Never add a runtime dependency or read config from a span.
- Tests belong in `tools/voice/bench/tests/`; `mise run test` (and therefore
  `mise run check`) runs them alongside `daemon/tests/`.
- No hardware, ONNX or live mic in tests; fake workers and fixture WAVs only.
