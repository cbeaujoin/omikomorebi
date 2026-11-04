# Omikomorebi

A desktop companion for [Omarchy](https://omarchy.org)'s Hyprland desktop —
drawn in the shell's own QML, no render engine involved.

It sits on your desktop, breathes, blinks, reacts to what you do. Say something
out loud and it answers — it hears you through [voxtype](https://github.com/kleman/voxtype)
(see `docs/voxtype.md`), thinks with whatever agent your machine is configured
to use by default, and replies in a speech bubble. Turn voice output on and it
says the same words back to you out loud, its mouth moving on the audio.

The interaction language follows [KomorebiUltra](https://github.com/dexterfire/KomorebiUltra) —
a companion that manages its own voice the way a desktop companion should. The
companion itself is **Omi**, the Omarchy logo brought to life, drawn in QML;
the code is ours and runs on Linux, natively, on the same compositor you
already use.

**Status:** in development. This repository is the plugin; see the setup section
once it is publishable.

## What it is

- An **Omarchy shell plugin** (`io.github.cbeaujoin.omikomorebi`): an overlay for
  the companion and a bar widget for its state. No separate window manager, no
  compositor assumptions beyond Wayland.
- A small **daemon** that owns the conversation: microphone → `voxtype transcribe`
  → the default agent → a strict JSON instruction set for Omi.
- The companion is **drawn in QML** — QtQuick.Shapes geometry inside the very
  overlay the shell already owns: no renderer process, no render engine, no
  art files. It simply stops animating instead of dropping frames when the
  machine is under pressure.
- Voice output is **off by default**. When on, the default engine is
  [`piper`](https://github.com/rhymebee/piper) (`uv tool install piper-tts`, one
  ~60 MB voice model, CPU-only); the second engine is a self-hosted
  GPT-SoVITS server, opt-in (see `docs/voice-out.md`).
  `omikomorebi-ctl tts off|piper|sovits`.

## How it works on this machine

| Stage            | What runs                                                                                               | Where it comes from                                                                              |
| ---------------- | ------------------------------------------------------------------------------------------------------- | ------------------------------------------------------------------------------------------------ |
| Hear you         | `voxtype transcribe` on our own 16 kHz capture                                                          | the voxtype plugin already installed                                                             |
| Think            | your configured agent, in Omi's own session                                                             | resolved at runtime, nothing baked in; voice, dictation and the chat composer write into the same session (the OpenAI-compatible endpoint is the no-agent fallback) |
| Speak (optional) | `piper` (default when enabled) or a configured GPT-SoVITS server                                        | a `piper` install you own / your own server                                                      |
| Draw             | QML shapes in the overlay the shell already runs (`Overlay.qml`)                                        | this repository — the geometry is code                                                           |

Nothing here is compiled for or pinned to a particular GPU, model, or account.

## Using it

The plugin contract: open/close it from the bar widget or the shell host
(`omarchy-shell shell summon io.github.cbeaujoin.omikomorebi '{}'`). The
daemon (`systemctl --user start omikomorebi`) owns the conversation: read its
state with `omikomorebi-ctl status`, send text with `omikomorebi-ctl ask "…"`,
or speak after `omikomorebi-ctl listen` (voxtype transcribes — see
`docs/voxtype.md`). A spoken or typed turn goes into Omi's own agent session,
so speaking and typing are the same conversation. Development controls
(`--headless`, `--loopback`) are
covered in the docs; there is no asset to choose — the companion is drawn
from code. On Omi: hover makes him breathe, left-drag
moves, right-drag (or the wheel) resizes, right-click opens the menu (Chat,
mute listening, mute voice, Settings, About, Sleep, Hide, Quit), middle-click
mutes listening, left-click pokes — and a left-click on his **mouth** opens
the chat panel. Sleep closes his ears and his voice while it lasts (the two
mute rows go grey in the menu), and opening a panel does not wake him —
the settings window draws its turning cog over the sleeping face, and
closing it returns to the sleep — while a real turn (a sent chat message,
a successful listen) or the menu's **Wake up** row does. The panel is
**Omi's own session**, never the one you
are working in: OpenCode gets a dedicated session titled "Omi" inside Omi's
workspace folder (the **Agent** tab's workspace, by default
`~/.local/share/omikomorebi/agent`), so the panel shows that session's
transcript — and the same session is listed in OpenCode for that project.
Voice and dictation write into that same session, so the bubble is just the
short view of the conversation the chat shows in full; the chat composer has
its own mic button for the same dictation path; the dictated user turn shows
up as soon as it is sent, while the agent is still working. Omi's workspace
carries an instruction file (`AGENTS.md`, plus `CLAUDE.md`/`GEMINI.md` for
those agents): the agent answers with a small JSON envelope — `detail` for the
chat, `bubble`/`say` for the bubble and voice, `expression`/`mood` for the
face. Because OpenCode caches a project's instructions, the **first turn of a
session also carries the contract inline** (the chat panel hides it); later
turns rely on the session context, and a reply outside the envelope is shown
as plain text. There is no second model call either way. **Click the bubble**
to expand it into the conversation; closing the chat (Esc, its close button,
or the mouth again) simply closes it — no bubble is shown. The bubble fades
after a reading pause scaled to its length, waits while Omi is speaking, and
is not replayed when Omi is summoned or the shell restarts. The agent itself is a
setting: empty follows **Omarchy's default agent**, and every agent Omarchy
knows is offered in **Settings → Agent** (agents with a headless mode answer
in the same workspace; the TUI-only ones are greyed out). **new session**
starts a fresh conversation (and clears the voice turns with it). The menu's
first entry is
**Chat** (the mouth toggles the same panel — click to open, click again to
close — with a little mouth-breathing animation; hovering the mouth reveals it
first).
The menu's **Quit** closes the surface and stops the daemon to free it;
summoning Omi starts it again. By default Omi is **visible when the shell
starts**; **Settings → Behavior → At startup** can make him stay hidden until
summoned. `omikomorebi-ctl settings` opens the settings
card, now five short tabs: **Look** (ink, size, motion), **Behavior**
(position auto/corners/still with an explanation of each, wander and its
timeouts explained as calm/normal/energetic, at-startup visibility),
**Voice**
(the standing listening/voice mutes, listening/voxtype with the bar's
microphone icon opening the existing voxtype config app, Omi's reply
language, an opt-in **Always listen** mode, the TTS provider, and whether
agent replies are spoken or bubble-only),
**Media** (auto-mutes, fullscreen/video hide), and **Agent** (the chat agent,
its workspace, new session). Always listen keeps a
16 kHz capture with a local RMS VAD (about 0.6 % CPU, ~9 MB) and runs the
normal voxtype transcription only for complete phrases. **Look → Motion** has a **demo** button that plays the
chosen personality — stretch, launch, spring back — on Omi. The **About** window (menu → About) lists every kit
mode **and Omi's own effects** — including the **Settings wheel**. Selecting
one (or pressing **play**) runs it three times on the live Omi, not in the
About window; **stop** returns him to the current face. The panels are stuck to Omi instead of floating in the centre: the
chat takes one side, the settings the other side when there is room, and when
Omi is at the screen edge the two stack (settings above the chat). The About
window takes the opposite side or stacks with the chat when all three are
open. Faces follow the open panels, highest precedence first: **Settings** →
the turning cog (even with About or Chat open); **About** → the mind-blown
face; **Chat or nothing** → the ordinary status face. So Settings+About shows
the cog, About+Chat shows mind-blown, and Chat alone adds nothing. Clicking
the cog closes the Settings window.

Omi never parks under the pointer or over the active window: the perch scan
skips candidates under the cursor and treats the active window as blocked.
Switching windows or moving the cursor makes him follow within about 3
seconds regardless of the wander timeout. Corner mode follows the active
window's nearest free corner; idle moves alternate between the active window
and a far wander corner, so at least one in two stays with the window you are
using.

Media is watched too: a playing MPRIS player gives Omi the `party` face, and a
video player or any fullscreen window makes him step aside until it ends. Two
toggles auto-mute voice and/or listening while music plays, and another turns
the fullscreen/video vanishing off. All of it lives in
`~/.config/omikomorebi/config.json`.

The keybinding is not chosen for you; set it to whatever you like, e.g.:

```
keybind = SUPER+CTRL+K,exec,omikomorebi-ctl toggle
```

## Repository layout

The tree below is the whole project; the daemon module table after it goes
deeper on the Python side.

```
omikomorebi/                        # the plugin root Omarchy loads
├── manifest.json                   # id, kinds, entryPoints, bar-widget metadata
├── Overlay.qml                     # controller: overlay surface, Omi, menu, cards, socket
├── BarWidget.qml                   # top-bar widget: state dot + label, summon/close
├── qml/
│   └── plugins/                    # the views (the controller injects the daemon state)
│       ├── Client.qml              # the socket: pushed verbs → QML properties
│       ├── CardShell.qml           # shared panel window + keyboard shell for the cards
│       ├── PanelLayout.js          # one layout(ctx): where chat/settings/about sit
│       ├── omi/                    # Omi the character
│       │   ├── OmiAvatar.qml       # the Canvas: kit modes, mood, mouth, squash/stretch
│       │   ├── Animations.js       # the animation library: state→mode map, groups, holds
│       │   ├── OmiMenu.qml         # the right-click menu window (pure view)
│       │   └── MenuRow.qml         # one menu row
│       └── cards/
│           ├── ChatCard.qml        # Omi's own session transcript + composer
│           ├── SettingsCard.qml    # Look / Behavior / Voice / Media / Agent
│           ├── AboutCard.qml       # the animation picker / "play on Omi"
│           └── ColorPicker.qml     # the ink picker
├── daemon/                         # the Python bridge daemon (separate process)
│   ├── run.py                      # entry: from omikomorebi.server import Daemon
│   ├── requirements.in             # dev toolchain the venv holds (the daemon is stdlib-only)
│   ├── schemas/
│   │   └── instruction.schema.json # the model→avatar contract (schema.py enforces it)
│   ├── tests/                      # pytest suite, sandboxed per test (conftest.py)
│   └── omikomorebi/                # the package
│       ├── server.py               # socket, clients, hello replay, lifecycle, ask/listen
│       ├── commands.py             # the ctl verb table (one handle())
│       ├── loops.py                # the clocks: world / always-listen / media
│       ├── config.py               # ~/.config/omikomorebi/config.json, the source of truth
│       ├── schema.py               # the model→Omi gate (normalize)
│       ├── state.py                # state.json the bar reads when the socket is down
│       ├── chat/                   # the conversation stack
│       │   ├── agents.py           # Omarchy's agent catalogue + headless argv
│       │   ├── brain.py            # resolves the LLM endpoint; asks for strict JSON
│       │   ├── agentchat.py        # Omi's own session (OpenCode) / headless transcript
│       │   └── instructions.md     # the agent contract: envelope, no questions, voice, FAQ
│       ├── voice/                  # hearing, speaking, and their mutes
│       │   ├── ear.py              # 16 kHz capture, RMS VAD, voxtype transcription
│       │   ├── speak.py            # piper / soVITS, envelope, playback
│       │   └── mutes.py            # baseline + holders (sleep, media)
│       └── desktop/                # the stage Omi moves on
│           ├── stage.py            # hyprctl geometry: monitors, windows, cursor
│           ├── position/           # where Omi sits (one file per mode)
│           │   ├── __init__.py     # spot() + the MODES registry
│           │   ├── common.py       # shared candidates, scoring, floor scan
│           │   ├── auto.py         # active-window edges → floor
│           │   ├── corners.py      # active-window nearest free corner
│           │   ├── still.py        # never moves on his own
│           │   └── wander.py       # the idle kind: free corner / floor
│           ├── motion.py           # when: dwell, follow, sticky/wander alternation
│           ├── behavior.py         # what: window opened/closed → peek/startle
│           └── media.py            # MPRIS + fullscreen
├── vendor/omi-kit/                 # third-party, verbatim + generated; the only kit copy
│   ├── omi.json                    # kit data (mode/animation tables)
│   ├── omi.js                      # the kit's reference player
│   ├── omi-kit.js                  # generated from omi.json (node tools/build-kit.js)
│   ├── conformance.json            # expected rects for tools/check-kit.js
│   ├── LICENSE                     # the player's MIT
│   └── README.md                   # provenance and regeneration notes
├── bin/omikomorebi-ctl             # the one CLI: ask/listen/status/config/mute/toggle/chat…
├── systemd/omikomorebi.service     # user unit that runs daemon/run.py
├── tools/
│   ├── build-kit.js                # regenerate vendor/omi-kit/omi-kit.js
│   └── check-kit.js                # verify the player against conformance.json (90/90)
├── docs/
│   ├── voice-out.md                # TTS: providers, pipeline, mutes, knobs
│   └── voxtype.md                  # STT: capture → VAD → transcription
├── mise.toml                       # the dev environment: tools + tasks (setup/test/gate/kit/install…)
├── README.md
└── LICENSE
```

### First run

A fresh install has no settings file yet: the daemon writes the defaults with
`onboarded: false`, and the overlay opens a **setup card** when Omi appears.
It introduces himself and asks one question per page — **language first**
(which sets both his reply language and voxtype's hearing language), then
voice, look and motion, placement, startup/hearing, and a note on the chat
agent. Every choice applies to the live pet as you pick it. **Finish** opens
the chat with his first session; **skip setup** marks the setup done; **Esc**
closes the card without marking it, so it returns on the next start.
Everything remains in Settings, and an existing settings file (from a previous
install) counts as already onboarded. To preview the wizard again, set
`"onboarded": false` in `~/.config/omikomorebi/config.json` and restart the
shell.

### The daemon (`daemon/omikomorebi/`)

The package is grouped by feature: **`chat/`** is the conversation stack,
**`voice/`** is hearing, speaking, and their mute composition, and **`desktop/`**
is the stage — reading it (`stage`), placing Omi (`position`), deciding when he
moves (`motion`), and reacting to what changed (`behavior`). The daemon's
plumbing and shared state stay at the top.

| Module | Behaviour |
| --- | --- |
| `server.py` | The `Daemon`: owns the unix socket (`$XDG_RUNTIME_DIR/omikomorebi.sock`) and its clients, replays the full state to an avatar on `hello`, and holds the shared state. `ask` sends the turn into Omi's agent session and delivers the reply as the bubble (`_speak` runs voice-out on its own thread); `listen` runs the ears and then `ask`. |
| `commands.py` | The whole ctl surface, one JSON line in, one JSON line out: a verb table (`ask`, `listen`, `say`, `config`, `config set`, `mute`, `place`, `chat`, `forget`, `tts test`, `status`, `cancel`, `world`, `size`, `tts`, `reset`, `backend`, `set`, `ping`) with `handle()` as the only entry point. The terminal, the settings card, and the bar all speak this one dialect. |
| `config.py` | `~/.config/omikomorebi/config.json`, the single source of truth: `DEFAULTS`, atomic `update()` (nested dicts merge, scalars replace), `enabled()` (voice is on = tts ≠ off and voice not muted), `set_provider`/`set_world`; `reply.speak` decides whether the agent's reply is voiced, `language` is Omi's reply language, and `onboarded` gates the first-run wizard (a pre-wizard settings file counts as done). |
| `loops.py` | The three background clocks. `world_loop`: one look per 2 s tick — `behavior.react` answers what changed, `motion.decide` says whether/where Omi moves, and the loop pushes the move. `always_loop`: runs `ear.stream` (the VAD capture) while Always listen is on, not muted, Omi is idle, and no phrase is in flight. `media_loop`: MPRIS + fullscreen every 3 s; pushes `vanish`/`media` and engages/releases the media mutes. |
| `schema.py` | The only gate between the model and Omi: the shared state vocabulary (`offline|idle|listening|transcribing|thinking|speaking|sleeping|error`), the mood set, text flattened and bounded to 240 characters, unknown moods/expressions/actions dropped. The contract is `daemon/schemas/instruction.schema.json`. |
| `state.py` | The state file (`$XDG_STATE_HOME/omikomorebi/state.json`) the bar reads when the socket is down, written atomically. |
| `chat/agents.py` | Omarchy's agent contract: `default_agent()` runs `omarchy-default-agent` (the user's choice, read live), `resolve()` applies the `agent` setting over it, and the table holds what Omi needs to drive each agent headlessly (the argv template with `{prompt}`) plus which ones are TUI-only. `catalogue()` is the settings card's list: id, name, installed, drivable, is-default, is-selected. |
| `chat/brain.py` | The no-agent fallback: resolves an OpenAI-compatible endpoint (env vars → the opencode config's selected provider → its auth store) and asks it for one strict JSON pet object. The normal voice path goes through the agent session instead; the Brain keeps Omi answering when no agent is drivable, and powers `omikomorebi-ctl --loopback`. |
| `chat/instructions.md` | The editable contract (content, not code): the JSON envelope, the no-questions rule, Omi's voice, and a standing-answers (FAQ) section. It is written to the workspace as `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` and carried inline in the first turn of a session. Edit it, restart the daemon, and a new session picks it up. |
| `chat/agentchat.py` | Omi's own chat session — never the user's current one. OpenCode: a dedicated session titled "Omi" in the `agent_dir` workspace, created and read through opencode's service API (`~/.local/state/opencode/service.json`, read on every call because the port moves with restarts), remembered in `$XDG_STATE_HOME/omikomorebi/chat.json` and moved when the workspace setting changes. Other agents: their non-interactive mode runs in the same folder, and the daemon keeps the transcript there. `ask()` sends a turn and waits for the new assistant reply (voice, dictation and the composer all use it); `chat reset` / `forget` start a fresh session. |
| `voice/ear.py` | The ears: 16 kHz mono capture (`pw-record` or `arecord`, the source discovered via pactl/wpctl). `hear()` records one shot and transcribes it (the manual listen). `stream()` is the always-listen capture with a pure-Python RMS VAD — an adaptive noise floor (`max(280, 3×noise)`), 300 ms of pre-roll kept, 750 ms of quiet ends a phrase, phrases shorter than 510 ms or longer than 15 s are dropped. `transcribe()` calls `voxtype transcribe` and falls back to `whisper`/`whisper-cli`, then to a `WHISPER_API_BASE` endpoint; silence-hallucination lines are filtered out. |
| `voice/speak.py` | Voice-out: `synth()` produces a temporary WAV (piper: the `piper` binary with the configured model and `--length-scale`; soVITS: the `/tts` GET arm of a self-hosted GPT-SoVITS server), `envelope()` computes the mouth curve (20 ms RMS hops, attack 0.35 / release 0.18, gain 3.2, floor 0.02, pooled to 64 points), `play()` starts playback (pw-play/paplay/aplay). Everything raises on failure; the caller skips. |
| `voice/mutes.py` | Mute composition: the config's `muted` booleans are the baseline (the user's standing intent); holders add on top — `sleep` holds both keys while Omi is asleep, `media` holds whatever the media settings ask for while music plays. A key is effectively muted when the baseline or any active holder holds it; a release recomputes from the baseline, so a user write mid-hold survives; re-engaging a source updates its keys mid-hold. |
| `desktop/stage.py` | The only place that reads Hyprland: `available()`, `snapshot()` (clients, monitors, active window, cursor), `monitor()`, `windows()` (address → title for mapped/visible windows), `window_at()`, and `inside()` (is a point in Omi's box). Pure reads, no policy. |
| `desktop/position/` | The position modes and the idle kind. `spot(snap, box, mode, current, sticky)` adds the shared parts (monitor fallback, `still`, clamping) and dispatches to the mode's `sticky()`; `common.py` holds the candidate builders, overlap scoring, cursor avoidance and the floor scan. One file per mode — `auto.py`, `corners.py`, `still.py` — plus `wander.py` for `sticky=False`; a new mode is one file and one `MODES` entry. |
| `desktop/motion.py` | When Omi moves: `decide()` follows a window switch or a cursor move within the next tick, alternates sticky/wander on idle dwells, skips moves under 48 px, and never moves while asleep, talking, thinking, or with a bubble up. It also keeps the follow tracking (`_world_active`, `_world_cursor_window`) current. |
| `desktop/behavior.py` | What the stage did: `World.step()` diffs mapped windows (opened/closed) and reports the active/cursor windows plus the snapshot; `react()` turns an opening into `mood peek` and a closing into `mood mind-blown` (never while asleep). |
| `desktop/media.py` | `status()` → `{kind: none|music|video, fullscreen: bool}`: any MPRIS player at `Playing` (video players count as video) plus Hyprland's fullscreen active window. |
| `__init__.py` | Package marker and version. |

### Tests and the gate

`daemon/tests/` covers the daemon: unit tests for the mute composition (both
sleep/media orders), the sleep/wake state machine, the ctl verb table, config
merging, the schema gate, the ear's RMS and VAD, and the world's perch
scans, plus socket-level integration tests against a real in-process daemon.
Every test is sandboxed away from the live config and state.

The development environment is [mise](https://mise.jdx.dev/): `mise trust`
once on a fresh checkout, then `mise run setup` builds the dev venv from
`daemon/requirements.in` — it lives outside the plugin root, because the
gate rejects symlinks in a plugin folder and a venv is nothing but symlinks —
and `mise run test` runs the suite in it. The daemon itself is stdlib-only,
so the venv holds just the dev toolchain.

The gate (`mise run gate`) is what the marketplace runs: `omarchy plugin validate`
plus Qt 6's `qmllint` over every QML file and the JS libraries.

## License

MIT — see `LICENSE`.

## Development plan

The build plan and decision log live outside the published plugin, at the
workspace root (`../PLAN.md`); `docs/` also
carries what we learned from the reference projects, including where
[KomorebiUltra](https://github.com/dexterfire/KomorebiUltra)'s TTS shape
maps onto Arch and why the code is not a port of it.
