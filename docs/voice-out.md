# Voice output — the answer, inherited from KomorebiUltra and made concrete

## The design we are mirroring

[KomorebiUltra](https://github.com/dexterfire/KomorebiUltra) puts voice
management "on the desktop companion" rather than on the host: an explicit provider
enum with a default, per-provider knobs in the same settings object, a
fire-and-forget speak path that can silently skip, and it hands a generated WAV
to Omi with its envelope rather than trying to sync anything itself. Its
engine default is `piper`; the clone voice is an opt-in second engine; the
LLM's own tokens are the only "voice" when TTS is off. We keep that shape and
translate its Windows-side plumbing (WPF/MediaSuite, DirectML) onto this
machine.

What we refuse to mirror: the OpenRouter remote path. A public plugin cannot
assume an OpenRouter key, and remote TTS is exactly what a local-first
companion should avoid.

## Provider table (TTS is off by default; this is what "on" means)

| Engine | What it is | Cost | Packaging on Arch | Verdict |
| --- | --- | --- | --- | --- |
| **piper** (default when enabled) | Offline VITS-class voices; one ~60 MB model file per voice, CPU-only, sub-second sentences. | tens of MB | `piper-tts` (AUR, `uv tool install piper-tts` also works); voices are separate data files. | **Default.** Cheapest to enable, cheapest to reason about, no GPU claim, nothing to host. |
| **soVITS** (self-hosted server) | The `/tts` GET arm of a self-hosted GPT-SoVITS WebUI (`text`, `text_language`, `refer_wav_path`, `prompt_text`, `prompt_language`). Zero-shot voice cloning, 3–10 s reference audio. | a few GB of weights on your own GPU; a resident process beside the Strata engine. | Nothing in Arch; it is already running here, and users with a voice pipeline have it. | **Opt-in.** This is the "clone a person from 5 seconds" feature, so it earns its own name, and like omavoice's Koko it is only reachable when the user runs the server. |
| (future) | CosyVoice3 / Qwen3-TTS-style servers answer the same JSON shape, so adding one is one case arm in `speak.py::synth` plus its knobs in the same config entry. | — | — | — |
| OpenRouter TTS | Remote TTS via an LLM relay. | — | — | **Skipped** for the reason above. |

## The pipeline, as implemented

`server.py::_speak` runs the whole path on its own thread — it never blocks
the answer — and `speak.py` provides the three pieces:

1. **`speak.synth(text)` → a temporary WAV.** piper: the `piper` binary
   (`PATH`, then `~/.local/bin`, where the PyPI package puts it) with
   `--model` the configured voice (default
   `~/.local/share/piper/voices/en_US-lessac-medium.onnx`) and
   `--length-scale` only when it differs from 1.0, text on stdin, 180 s
   timeout, an empty file counts as failure. soVITS: one GET to the
   configured server's `/tts` with `text`, `text_language`,
   `refer_wav_path`, `prompt_text`, `prompt_language` (the two language
   parameters both come from the one `prompt_lang` setting, default `ja`);
   a reply under 128 bytes is an error. Both arms raise; the caller skips.
2. **`speak.envelope(wav)` → the mouth curve.** RMS over 20 ms hops,
   attack 0.35 / release 0.18 smoothing, gain 3.2, floor 0.02, pooled to
   64 points so the socket line stays small. `speak.duration(wav)` gives the
   clip length the avatar spreads those points over.
3. **The daemon plays it.** `_speak` sets the state to `speaking`, pushes
   `tts:play {"file", "envelope", "duration"}` so the avatar's mouth follows
   the audio, then `speak.play` (pw-play, else paplay, else aplay), waits for
   the clip, unlinks the temp file, and returns the state to `idle` if it is
   still `speaking`.

**What is spoken.** A voice or dictation turn goes into Omi's agent session.
Omi's workspace carries an instruction (`AGENTS.md`, also `CLAUDE.md` and
`GEMINI.md`), generated from `daemon/omikomorebi/chat/instructions.md` (edit
that file to change the wording, the voice or the standing answers): the agent ends every answer with one JSON envelope —
`detail` (the full chat answer), `bubble`/`say` (the short spoken view) and
`expression`/`mood`. The spoken line is `say` (else `bubble`), bounded to the
bubble limit; the chat shows `detail`. Because OpenCode caches a project's
instructions, the first turn of a session also carries the contract inline
(hidden from the panel; it leads with "Always answer in <language>." when the
wizard or Settings set one); a reply outside the envelope is shown as plain text
and re-arms the contract for the next turn. There is no second model call.
`reply.speak` (Settings → Voice → Agent replies) can keep replies bubble-only.

The gate is `Daemon._voice_on()` plus `reply.speak`: voice is on only when
`tts` is not `off`, `reply.speak` is true, **and** the effective voice mute is
off — a sleep or media hold counts as a mute even when the config baseline
says otherwise. A failed synth or a missing
player is a silent skip — the bubble is already on screen, so TTS never blocks
or replaces text.

### Mutes

The config's `muted` booleans are the **baseline** — the user's standing
intent, what the middle-click / menu / `omikomorebi-ctl mute` write. Holders
add on top without touching it (`voice/mutes.py`): a key is *effectively* muted
when the baseline holds it or any active holder does.

- **sleep**: sleeping engages the `sleep` holder on `listen` **and** `voice`
  (he closes his ears and his mouth); waking releases it;
- **media**: while music plays, the `media` holder engages whichever of
  `listen`/`voice` the media settings ask for (re-engaged every tick, so a
  settings change mid-playback applies), and releases when it stops.

Because a release recomputes from the baseline, a mute the user makes while a
hold is active survives the release — the old snapshot-and-restore model used
to clobber it. Composition holds in both orders (sleep → music, music →
sleep) and by key — that is what the tests cover.

## Where we deliberately diverge

- **No sanitize step.** Komorebi ports `sanitize_for_tts` because its model
  returns prose. Ours returns one strict JSON object (the `schema.py` gate
  flattens and bounds every string to 240 characters before anything is
  shown or spoken), so there is nothing to sanitize: the `say` field is
  already the plain line that is synthesized. The strict contract makes the
  sanitizer unnecessary, not the other way around.
- **No echo-cancel sink.** The renderer-owns-echo design (a dedicated capture
  sink with `webrtcns2`, omavoice's pattern) is not implemented: the daemon
  plays through the normal sink and captures from the default source. In
  practice Omi only listens on demand (a manual listen, or a phrase the
  VAD cut while idle), so speaking rarely overlaps hearing. Kept open in the
  plan.
- **No `/sdv2` POST arm.** Only the WebUI's `/tts` GET is spoken for;
  registering reference audio through a second API is not built.
- **piper writes a whole WAV, soVITS returns a whole WAV.** There is no
  streaming of audio in either arm; the clip is synthesized, enveloped and
  played in one pass.

## The knobs

In `~/.config/omikomorebi/config.json`, next to the provider enum, exactly as
KomorebiUltra keeps them next to its provider field — the knobs belong to the
provider the user chose, not to the product:

| Key | Meaning |
| --- | --- |
| `tts` | `off` (default) \| `piper` \| `sovits` |
| `piper.model` | the voice file (default `~/.local/share/piper/voices/en_US-lessac-medium.onnx`) |
| `piper.length_scale` | prosody: >1 slower, <1 faster (default 1.0; the flag is only passed when it differs) |
| `sovits.url` | the self-hosted server's base URL (required for the soVITS arm) |
| `sovits.ref_audio` | the reference audio path the server understands |
| `sovits.prompt_text` | the transcript of that reference audio |
| `sovits.prompt_lang` | language for `text_language` and `prompt_language` (default `ja`) |

## Lip-sync

Komorebi drives the mouth from the audio it is already holding: an RMS
envelope over 20 ms hops, attack 0.35/release 0.18, gain 3.2, floor 0.02 —
deliberately not a viseme model ("no phoneme library here"). We port exactly
that: the envelope is computed in the daemon, sent with `tts:play`, and the
avatar spreads its 64 points over the clip's duration with a timer, opening a
small mouth bar under the eyes (the kit has no mouth pieces, so this one is
ours). No viseme suggestions, no `ParamMouthOpenY`, no sync slider — the
envelope and the duration are the sync.
