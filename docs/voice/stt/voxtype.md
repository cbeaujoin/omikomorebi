# voxtype.md — the STT side, and why it stays outside Omi

> Hands-free activation is shipped: the wake word (`../wake/wakeword-openwakeword.md`),
> always listen and push to talk all end in the same `transcribe` call. The
> capture/echo flow is in `../pipeline/voice-pipeline-architecture.md`.

## The contract we use (checked against this machine, Nov 2026)

`/usr/bin/voxtype` (v1.2.2) already runs a user daemon (`voxtype.service`) with
a model pool, and its plugin puts text into the clipboard with an on-screen
card. Two facts decide how Omikomorebi uses it:

- The plugin's dictation pipeline is the wrong pipe for a conversation: output
  goes to the clipboard and an OSD card; there is no stable stdout to read.
- The CLI underneath it has exactly what we need:
  `voxtype transcribe <file>` (options: `--engine`) on a 16 kHz mono
  WAV, a `voxtype record <file>` verb for 16 kHz capture, `voxtype status`,
  and a `state_file = "auto"` convention (`$XDG_RUNTIME_DIR/voxtype/state`)
  the bar widget mirrors instead of inventing a second one. Version 1.2.2
  also offers a top-level `--language` flag, but the companion pins the
  language with a per-call config: `voxtype -c <file>` *replaces* the user's
  config (built-in defaults fill the gaps), so copying it first keeps the
  model and threads — and lets the companion swap an English-only model for
  its multilingual sibling, which the flag alone would not do. The key is
  `<active engine>.language`, not a hardcoded `[whisper]`: voxtype 1.2 also
  exposes `voxtype config schema --json`, which the settings card reads for
  the engine's choices and open-ended values. See Transcription below.

So: **the companion captures its own microphone and calls `voxtype transcribe`
on the capture** (`daemon/ear.py`). Reuse without a second model, and no fork
of their code: we import none of voxtype, we call its documented verbs.
Capture is the daemon's own: 16 kHz mono through `pw-record` (or `arecord`
when PipeWire is absent), from the source the user picked in settings or the
machine's default discovered at runtime (pactl's default source, else wpctl's
"Microphone", else the first source). That is why a user can hold Omi to
its ear and whisper: mic capture works while the companion is open, and `ask`
carries the typed path when it is not.

## The two ways to hear

**One-shot — `ear.hear(seconds)`** is the manual "listen now": the settings
card's listen button, `omikomorebi-ctl listen`, or the `listen` ctl verb. It
records one shot (the configured seconds, default 4) to a temporary WAV,
transcribes it, and hands the text to Omi's agent session as an `ask`. It refuses while
listening is muted, and an empty hearing ends at `idle` with "heard nothing".

**Always — `ear.stream(should_run, on_phrase, source)`** is the *Always
listen* mode (off by default, `listen.always` in the config). One continuous
`pw-record` pipe feeds a pure-Python RMS VAD — no extra process, no model:

- frames of 30 ms; a noise floor is an EMA of the frame RMS (0.98/0.02) and a
  frame counts as speech above `max(280.0, 3 × noise)`;
- 300 ms of pre-roll is kept before the speech starts, so the first syllable
  survives;
- 750 ms of quiet ends a phrase; phrases shorter than 510 ms (noise) or longer
  than 15 s (the user gave up) are dropped;
- the loop polls `should_run` every 300 ms, so turning the mode off, muting,
  or waking from sleep stops the capture within a beat and the recorder ends
  cleanly.

Each cut phrase is transcribed (voxtype first, the fallback chain below) on a
worker thread, and the text becomes an `ask` into the same agent session. The stream only runs while
`always_allowed` holds: the mode is on, listening is not muted, no phrase is
already in flight, and Omi is `idle` — so it never overlaps a conversation,
and **sleeping stops it for free**: sleeping engages the `sleep` mute holder
on `listen`, which `always_allowed` reads as muted. Measured on this machine:
~0.6 % daemon CPU plus ~0.2 % for pw-record, ~9 MB resident, and the usual
whisper `base` spike only when a phrase is actually detected.

## Transcription

`ear.transcribe(path, language)` tries, in order:

1. **voxtype** — `voxtype transcribe <wav>`. When the user set a language
   (`listen.language`, from the wizard or Settings), the companion builds a
   *per-call* config: a copy of the user's `~/.config/voxtype/config.toml`
   with the `language` line in the active engine's section forced —
   `[whisper]` by default, `[sensevoice]`, `[cohere]`, `[gguf]` or `[openvino]`
   when that is the engine — and the matching minimal section when the user
   has no config. It is passed with `voxtype -c <file> transcribe <wav>` and
   unlinked afterwards. Copying is essential: `-c` replaces the user's
   config, so a bare `language = "fr"` file would silently downgrade their
   model to the built-in default. The user's model, threads, and push-to-talk
   setup are never touched — and because it is per call, nothing needs a
   daemon restart. Its log lines mix into stdout, so the transcriber keeps the
   last plain line and drops status lines.
2. **system whisper** — the `whisper` or `whisper-cli` binary, `--model base`
   (plus `--language <code>` when set).
3. **a whisper API** — a `WHISPER_API_BASE` (+ `WHISPER_API_KEY`)
   OpenAI-compatible endpoint from the environment (the `language` form
   field when set).

Whisper-family silence hallucinations ("you", "thank you", "hello", …) are
filtered out of an otherwise-empty capture, and a no-pipeline machine gets a
clear `RuntimeError` — the caller reports it, it is not swallowed.

## What stays out of our scope

- Any STT model choice, engine choice, or hotword config. Those are voxtype's
  settings; its own config app owns them. The only thing we pin is the
  `language` the user picked for Omi, written to whichever `<engine>.language`
  key voxtype reports as active and only for the duration of our own
  `transcribe` call (the per-call `-c` file above) — we never write the user's
  config. The per-call copy may point at the multilingual sibling of an
  installed `.en` whisper model (see Transcription), but the user's own model
  is untouched. The settings card's voxtype button just launches the machine's
  own voxtype config app.
- **Push to talk** is Omi's own key or mouse button (F8 by default, captured in Settings), not
  voxtype's: the plugin installs a runtime Hyprland press/release binding,
  records through `ear.py`, and sends the phrase as a chat turn. voxtype's own dictation keys and config
  are never bound, written, or started by it.
- Its background-job path (`--background`) exists so the transcription never
  blocks; we do not use it — the daemon's worker threads already keep the
  socket responsive.
- Their OSD and clipboard card: our bubble is the reply surface, so we do not
  write to the clipboard.

## What a no-voxtype user sees

A `listen` whose pipeline is down sets the state to `error` and puts
"I cannot hear: …" in the bubble, so the bar (which mirrors the daemon's
state file) never claims `listening` while nothing can hear. The visual
companion keeps working — the error is about the ear, not about Omi.
