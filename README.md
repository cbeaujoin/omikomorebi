# Omikomorebi

**Omi** is a desktop companion for [Omarchy](https://omarchy.org). He lives in
the shell you already run, hears you through
[voxtype](https://github.com/peteonrails/voxtype), thinks with your machine's own
agent, and answers on screen — and out loud if you ask him to.

<p align="center">
  <em>Demo coming soon — a short recording and screenshots will live here.</em>
</p>

<!--
When the assets exist, replace the note above with a two-column table:

<table>
  <tr>
    <td align="center" valign="top">
      <img src="screenshots/demo.gif" alt="Omi on the desktop: breathing, listening, thinking, and answering in a bubble" width="480"><br>
      <sub>Omi on the Hyprland desktop</sub>
    </td>
    <td align="center" valign="top">
      <img src="screenshots/chat.png" alt="Omi's chat panel open beside him" width="360"><br>
      <sub>One conversation, in Omi's own agent session</sub>
    </td>
  </tr>
</table>
-->

## The pitch

Omi is not another app window. He is an **Omarchy shell plugin** — an overlay
and a bar widget — drawn in the same QML the shell already runs. No Electron,
no renderer process, no image assets: every face is rectangles in your theme's
ink.

He is native to the stack you already have:

- **voxtype hears you.** The STT plugin Omarchy ships turns speech into text;
  Omi never uploads audio and needs no cloud key.
- **Your default agent thinks.** Omi resolves Omarchy's default agent live —
  OpenCode, Claude, Gemini, Codex, whatever you have chosen. He gets one
  dedicated session titled **Omi** in his own workspace, so chat, dictation and
  voice turns are one conversation. The same session can run the `omarchy`
  commands and skills you already use.
- **Hyprland places him.** Through `hyprctl` he follows the active window,
  avoids the cursor, parks in whitespace, walks the screen's rim, and steps
  aside for fullscreen or video.
- **The shell draws him.** Theme-aware ink, a bar widget that wears his face,
  and panels that sit beside him instead of in the middle of the screen.
- **MPRIS speaks to him.** Music gives him the party face; video and fullscreen
  make him vanish until it ends.
- **Voice is optional.** Off by default. piper is local and CPU-only;
  GPT-SoVITS is opt-in for a cloned voice.

What you get:

- **Talk or type.** One conversation, one agent session, one bubble.
- **Six ways to sit.** Smart follow, window corners, screen corners, screen
  perimeter, whitespace parking, and free placement.
- **Roaming and mood, separately.** How often he moves is one setting; which
  moods he shows on his own is another.
- **Seven motion styles.** Calm, bouncy, jelly, rolling, teleport, and two
  matrix flavours — the transit, not the path.
- **Sleep, mute, media.** He closes his ears and mouth while asleep, holds the
  mutes music asks for, and gets out of the way of fullscreen video.
- **A first-run wizard.** Language first, then voice, look, placement, and the
  agent — every choice applies to the live pet.

## Requirements

- **Omarchy with the Quattro shell** on Hyprland.
- **voxtype** for hearing (the Omarchy STT plugin). Without it Omi still chats
  and draws, but `listen` and Always listen cannot transcribe.
- **An agent Omarchy can drive** for chat and voice turns. Without one, Omi
  falls back to a configured OpenAI-compatible endpoint; otherwise he stays a
  silent pet.
- **Optional voice out:** [piper](https://github.com/OHF-Voice/piper1-gpl) —
  local, CPU-only, one ~60 MB voice (`uv tool install piper-tts`) — or a
  self-hosted GPT-SoVITS server.
- **Python 3 and systemd --user** — both already on Omarchy. The daemon is
  stdlib-only; there is nothing to install for it.

## Install

```sh
omarchy plugin add https://github.com/cbeaujoin/omikomorebi.git --enable
```

The plugin brings the overlay and the bar widget. The daemon runs as a user
service; install its unit once from the plugin folder:

```sh
mkdir -p ~/.config/systemd/user
cp ~/.config/omarchy/plugins/io.github.cbeaujoin.omikomorebi/systemd/omikomorebi.service \
  ~/.config/systemd/user/
systemctl --user daemon-reload
systemctl --user enable --now omikomorebi
```

Add the **Omikomorebi** bar widget from Omarchy's bar settings if it is not
there yet. Summon Omi at any time with:

```sh
omarchy-shell shell summon io.github.cbeaujoin.omikomorebi '{}'
```

## First run

A fresh install has no settings file yet: the daemon writes the defaults with
`onboarded: false`, and the overlay opens a six-page setup card the first time
Omi appears.

The wizard is a conversation, one question per page, and every choice applies
to the live pet as you pick it:

1. **Language** — first, because it sets both Omi's replies and voxtype's
   hearing language.
2. **Voice** — off, piper, or GPT-SoVITS.
3. **Look** — ink and size.
4. **Placement** — the position mode, roaming profile, and idle mood.
5. **At startup and hearing** — visible or hidden, and Always listen.
6. **Chat agent** — Omarchy's default, or a specific agent.

**Finish** opens the chat with Omi's first session. **skip setup** marks the
wizard done; **Esc** closes it without marking it, so it returns next start.
Everything stays in Settings. An existing settings file counts as onboarded;
to preview the wizard again, set `"onboarded": false` in
`~/.config/omikomorebi/config.json` and restart the shell.

> **Screenshot coming soon.** The setup card's language page will go here.

## Usage

The short version is printed at the bottom of Settings:

> Hover Omi to breathe. Click the mouth to toggle the chat. Right-click: menu.
> Right-drag / wheel: resize. Middle-click: mute. Left-drag: move.
> Ctrl+left-drag: precise move.

### On Omi

| Action | What it does |
| --- | --- |
| Hover | He breathes. |
| Left-click | Pokes him; he winks. |
| Click the mouth | Opens or closes the chat. |
| Right-click | Opens the menu. |
| Left-drag | Moves him; he keeps that spot until something asks him to follow. |
| Ctrl+left-drag | Fine movement. |
| Right-drag / wheel | Resizes him (the settings offer 160–320 px). |
| Middle-click | Mutes or unmutes listening. |

### The menu

| Row | What it does |
| --- | --- |
| Chat | Opens the conversation. |
| Unmute / Mute listening | The standing listening mute. |
| Unmute / Mute voice | The standing voice mute. |
| Settings… | Opens the settings card. |
| About | Version, credits, and the kit note. |
| Sleep / Wake up | Closes the ears and the mouth; wakes him. |
| Hide | Hides the overlay (the daemon keeps running). |
| Quit | Stops the daemon to free it; summoning starts it again. |

### The bar widget

The widget is Omi's face at bar size, plus his state as a word (turn the label
off in the widget's settings). **Left-click** starts the daemon if needed and
summons him; **right-click** opens Settings; **hover** shows the tooltip.

### Chat

Click the bubble to expand it into the conversation; the mouth does the same.
Close it with **Esc**, its close button, or the mouth again — closing shows no
bubble. The bubble fades after a reading pause scaled to its length, waits
while Omi is speaking, and is not replayed when he is summoned or the shell
restarts.

The panel is **Omi's own session**, never the one you are working in. OpenCode
gets a dedicated session titled "Omi" inside Omi's workspace folder
(`~/.local/share/omikomorebi/agent` by default); other agents answer headlessly
in the same folder. Voice, dictation and the composer all write into that
session, so the bubble is the short view of the conversation the chat shows in
full. The composer has its own mic button.

Because it is a real agent session, Omi can act on it: the workspace
instructions teach him the `omikomorebi-ctl` surface and Omarchy's command
registry, so "go to sleep", "move to the top-left corner", "take a fullscreen
screenshot" or "lock the screen" land as real state, settings, and commands.
Persistent changes (themes, keybindings, window rules, anything under
`~/.config/hypr/` or `~/.config/omarchy/`) go through the installed `omarchy`
skill. Every command is a visible tool step in the panel.

Agents in Omi's workspace are instructed to end with one JSON object:
`detail` for the chat, `bubble`/`say` for the bubble and voice, and
`expression`/`mood` for the face. The first turn of a session carries the
contract inline (the panel hides it); later turns rely on the session context.
A reply outside the envelope is shown as plain text. There is no second model
call either way. **new session** starts a fresh conversation and clears the
voice turns with it.

### Settings

`omikomorebi-ctl settings`, the menu's **Settings…**, or the bar widget's
right-click. A section menu on the left, the active section on the right.

| Section | What is there |
| --- | --- |
| **Look** | Ink (theme, Omarchy accent, or custom), size (160/210/260/320), motion style on/off and calm/bouncy/jelly/rolling/teleport/matrix/particles, and a **demo** button. |
| **Behavior** | Position mode (six, with an explanation), roaming profile (off/calm 60 s/normal 20 s/energetic 8 s), idle mood (off/calm/balanced/lively), and at-startup visibility. |
| **Voice** | Standing listening and voice mutes; hearing with voxtype (2/4/8 s, listen now, the voxtype settings button, hearing language); reply language; **Always listen**; TTS provider (off/piper/soVITS, test, model paths); whether agent replies are spoken or bubble-only. |
| **Media** | Auto-mute voice and/or listening while music plays; hide for fullscreen and video. |
| **Agent** | The chat agent (Omarchy's default until you pick one; agents without a headless mode are greyed out), the workspace folder, and **new session**. |
| **Animations** | The kit's faces plus Omi's two drawn effects (the Settings wheel and the mute face). Picking one plays it three times on the live Omi; **stop** returns his current face. |
| **About** | The version, the author credit, and the kit note. |

Always listen keeps a 16 kHz capture with a local RMS VAD (about 0.6 % of a
core for the daemon, plus the recorder, ~9 MB) and runs the normal voxtype
transcription only for complete phrases.

### Sleep

**Sleep** closes his ears and his voice for as long as it lasts; the two mute
rows go grey in the menu. He tucks into the emptiest corner once, whatever the
position mode. Opening a panel does **not** wake him: Settings draws its
turning cog over the sleeping face, and closing it returns to the sleep. A
real turn (a sent chat message, a successful listen) or the menu's **Wake up**
row wakes him.

### Where he sits, how often he moves, what he shows

Three independent settings. Changing one never changes another.

**Position mode** (`position_mode`) — the *where*:

| Mode | Behaviour |
| --- | --- |
| Smart follow | Perch on the active window's edges (above the top-right when there is room for a bubble, then beside the bottom corners), then the floor. |
| Window corners | The active window's nearest free corner, clockwise. |
| Screen corners | The screen's free corners; idle moves step to the next corner clockwise. |
| Screen perimeter | The screen's rim: four corners and four edge midpoints; idle moves step to the next stop clockwise. |
| Whitespace parking | The empty space between windows; the floor takes over when no gap fits. |
| Free placement | Never moves on his own; only you move him. |

Window switches and cursor moves follow within about 3 seconds, whatever the
roaming profile. Omi never parks under the pointer or over the active window:
the perch scan skips candidates under the cursor and treats the active window
as blocked.

**Roaming profile** (`motion_profile`) — the *how often*, the minimum gap
between his own idle moves:

| Profile | Dwell between idle moves |
| --- | --- |
| off | No idle moves at all; follows still work. |
| calm | 60 s |
| normal | 20 s |
| energetic | 8 s |

**Idle mood** (`idle_activity`) — the *what he shows* on his own:

| Level | Rotation |
| --- | --- |
| off | No idle moods; he keeps his state face. Agent reactions still show. |
| calm | 4 moods |
| balanced | 13 moods |
| lively | 23 moods |

The rotation never repeats the current mood and never uses a state face. An
agent's explicit reaction outside the level is skipped. While a panel is open,
roaming and the rotation pause: the cog is a face, not a state, but Omi holds
still until it closes.

### Media

A playing MPRIS player gives Omi the `party` face. A video player, or any
fullscreen window, makes him step aside until it ends. Two toggles auto-mute
voice and/or listening while music plays; another turns the fullscreen/video
vanishing off.

### The CLI

Every control is also a command. `omikomorebi-ctl help` prints the full list.

| Command | What it does |
| --- | --- |
| `ask "…"` | One turn through Omi's agent session. |
| `listen [seconds]` | Records and transcribes through voxtype, then asks. |
| `say "…"` | Shows a bubble without asking the agent. |
| `status` | State, bubble, voice, size, mutes, position, media, motion. |
| `config` / `config set <key> <value>` | Reads or changes a top-level setting. |
| `place <x> <y>` | Puts Omi at a screen point. |
| `toggle` / `show` / `hide` | Shows or hides the overlay. |
| `settings` | Opens the settings card. |
| `mute listen\|unlisten\|voice\|unvoice\|all\|none` | Standing mutes. |
| `size <px>` | Resizes him (120–480; the UI offers 160–320). |
| `tts off\|piper\|sovits\|on\|test` | Voice provider. |
| `cancel` | Stops the current turn and speech. |
| `reset` / `forget` | Starts a fresh conversation. |
| `backend` | The resolved model endpoint. |
| `set <state>` | Forces a state, for debugging. |
| `--loopback ask "…"` | Asks the model directly, with no daemon. |

The keybinding is not chosen for you:

```ini
keybind = SUPER+CTRL+K,exec,omikomorebi-ctl toggle
```

## Architecture

### How it works on this machine

| Stage | What runs | Where it comes from |
| --- | --- | --- |
| Hear you | `voxtype transcribe` on a 16 kHz capture (`voice/ear.py`) | the voxtype plugin already installed |
| Think | your configured agent, in Omi's own session (`chat/agentchat.py`); an OpenAI-compatible endpoint is the no-agent fallback (`chat/brain.py`) | resolved at runtime, nothing baked in |
| Speak (optional) | piper (default when enabled) or a configured GPT-SoVITS server (`voice/speak.py`) | a piper install you own / your own server |
| Draw | QML shapes in the overlay the shell already runs (`Overlay.qml`, `OmiAvatar.qml`) | this repository — the geometry is code |
| Place | `hyprctl` → `desktop/hyprland.py` → `desktop/position/` → `desktop/motion.py` | this repository |
| React | MPRIS players and the fullscreen window (`desktop/media.py`) | the desktop |

Nothing here is compiled for or pinned to a particular GPU, model, or account.

### The five display layers

The display is five decoupled layers. Each answers one question and owns one
setting; none reaches into another's state.

| Layer | Question it answers | Setting | Values |
| --- | --- | --- | --- |
| `animation_library` | Which faces exist? | *(the kit)* | the kit's 32 faces in `vendor/omi-kit/omi.json` |
| `position_modes` | Where does Omi sit? | `position_mode` | smart_follow, window_corners, screen_corners, screen_perimeter, whitespace, free_placement |
| `motion_profile` | How often does he move on his own? | `motion_profile` | off, calm 60 s, normal 20 s, energetic 8 s |
| `activity` | Which face does he show on his own? | `idle_activity` | off, calm, balanced, lively |
| `motion_styles` | How does a move look? | `motion_style` (+ `motion_on`) | calm, bouncy, jelly, rolling, teleport, matrix-stylized, matrix-particle |

```
Hyprland ──> hyprland.py ──> position_modes ──> motion_profile ──> motion_styles
                              (where: spot/tick)   (when: the dwell)  (how: the springs)

Omi's state ──> animation_library ──> the face on screen
                     ▲
        activity ────┘   (which idle face, from the kit's idle_moods)
```

**`animation_library` — the vocabulary.** `vendor/omi-kit/omi.json` is the
single source of truth: the shared frame, the 32 faces, the named animation
tracks, `idle_moods`, and `state_faces`. The QML player reads the faces; the
daemon reads each face's `hold` and the `idle_moods` table. A face is a list of
rectangles in one colour — the ink chosen in Look.

**`position_modes` — the where.** `desktop/position/` holds one module per
mode. Each exposes `spot(...)` (the follow decision) and `tick(...)` (the
mode's own autonomous move). There is no shared wander default: a new mode is
one file, one `MODES` entry, and one settings button. The dispatcher adds the
focused monitor, the mapped windows, the cursor, and the final clamp; sleeping
uses `empty_corner()` instead, because it is a one-shot tuck, not a mode.

**`motion_profile` — the when.** `desktop/motion.py` owns the dwell clock, the
follow triggers, and the 48 px minimum move. A window switch, a cursor moving
onto Omi, or a cursor switching windows is followed on the next tick. Otherwise
Omi moves only after the profile's dwell; `off` disables those moves but never
the follow. Nothing moves while he is asleep, talking, thinking, with a bubble
up, or while a panel is open.

**`activity` — the face on his own.** `desktop/activity.py` picks one activity
by state. `IdleActivity` rotates the moods the level allows — one showing per
`hold + 0.62 + 0.22` seconds, never repeating the current mood; the first poll
only arms, so a mood cannot land in the middle of the hello replay.
`SleepingActivity` is quiet. An agent's explicit reaction is a second gate:
`Daemon._deliver` only pushes a mood that the level's pool allows.

**`motion_styles` — the look of a move.** `Overlay.qml` holds the spring
presets. `calm`, `bouncy`, `jelly` and `rolling` are different spring/damping
pairs; `teleport` collapses Omi to a CRT line, jumps, and reopens;
`matrix-stylized` glides near-critically and glitches the face;
`matrix-particle` is underdamped and dissolves him into points. `motion_on`
switches the transit without changing the cadence.

The invariants that keep them decoupled:

- Changing the profile or the style never mutates the geometry; follow
  triggers still work with roaming off.
- A position mode owns both its follow spot and its own tick — no mode inherits
  another's wander.
- Idle moods are validated against the active level's pool. State faces are
  never part of the rotation; the state channel always shows them. A refused
  mood leaves Omi on his state face.
- Sleeping stops autonomous movement and the rotation, and locks the position
  until wake.
- A motion style is presentation only; it never chooses a spot.

### The shell (QML)

- `Overlay.qml` — the controller: the overlay surface, Omi, the menu, the
  cards, the socket, and the transit styles.
- `qml/plugins/Client.qml` — the socket. Pushed verbs become QML properties;
  ctl replies come back as JSON on the same connection.
- `qml/plugins/CardShell.qml` — the shared panel window and keyboard shell.
- `qml/plugins/PanelLayout.js` — where the chat and settings sit; they stack at
  the screen edge.
- `qml/plugins/omi/OmiAvatar.qml` — the Canvas: kit faces, mood, mouth,
  squash/stretch, the CRT line, and the matrix glitch/dissolve.
- `qml/plugins/omi/Animations.js` — the library: state→face map, groups, holds,
  and the About picker's ordering.
- `qml/plugins/omi/OmiMenu.qml`, `MenuRow.qml` — the right-click menu.
- `qml/plugins/cards/ChatCard.qml`, `SettingsCard.qml`, `ColorPicker.qml` — the
  chat, the settings sections, and the ink picker.

The daemon pushes `state`, `mood`, `move`, `size`, `ink`, `mute`, `media`,
`vanish`, `motion`, `motionon`, `always`, `musicmode`, `starthidden`,
`bubble:<text>`, and `tts:play {...}`. A reconnecting avatar gets the full
state replayed on `hello`; the bubble is on-screen text, not state, so it is
not replayed.

### The animation kit

- `vendor/omi-kit/omi.json` — the authoring data: the shared 13-piece frame,
  the 32 face designs, the named animation tracks, `idle_moods`, and
  `state_faces`.
- `vendor/omi-kit/omi.js` — the kit's reference player, running under Qt's QML
  JS engine.
- `vendor/omi-kit/omi-kit.js` — the generated QML-importable runtime. Do not
  edit it by hand: `mise run kit` regenerates it from `omi.json`.
- `vendor/omi-kit/conformance.json` — the expected rects, checked by
  `tools/check-kit.js`.
- `vendor/omi-kit/README.md` — the data format and the layer map.

The kit is vendored as one copy and imported directly by the QML; there is no
second `omi.js` under `qml/`. Omi himself is by Taha Hossein Nejad — see
[Credits](#credits).

### The daemon

The package is grouped by feature: **`chat/`** is the conversation stack,
**`voice/`** is hearing, speaking, and their mute composition, and **`desktop/`**
is the world — reading it (`hyprland`), placing Omi (`position`), deciding when
he moves (`motion`), and deciding which face he shows on his own (`activity`).
The daemon's plumbing and shared state stay at the top. It is stdlib-only.

| Module | Behaviour |
| --- | --- |
| `server.py` | The `Daemon`: owns the unix socket (`$XDG_RUNTIME_DIR/omikomorebi.sock`) and its clients, replays the full state to an avatar on `hello`, and holds the shared state. `ask` sends the turn into Omi's agent session and delivers the reply as the bubble (`_speak` runs voice-out on its own thread); `listen` runs the ears and then `ask`. |
| `commands.py` | The whole ctl surface, one JSON line in, one JSON line out: a verb table (`ask`, `listen`, `say`, `config`, `config set`, `agent pick`, `mute`, `place`, `chat`, `forget`, `tts test`, `status`, `cancel`, `panel`, `size`, `tts`, `reset`, `backend`, `set`, `ping`) with `handle()` as the only entry point. The terminal, the settings card, and the bar all speak this one dialect. |
| `config.py` | `~/.config/omikomorebi/config.json`, the single source of truth: `DEFAULTS`, atomic `update()` (nested dicts merge, scalars replace), `enabled()` (voice is on = tts ≠ off and voice not muted), `set_provider`; `reply.speak` decides whether the agent's reply is voiced, `language` is Omi's reply language, and `onboarded` gates the first-run wizard. The display settings are `position_mode`, `idle_activity`, `motion_profile`, and `motion_style` (plus the visual `motion_on` switch); the animation library itself is the kit. An older file's `position`/`world`/`world_dwell`/`motion` are translated once on read. |
| `loops.py` | The four background clocks. `activity_loop`: a ~1 s poll that lets the idle rotation show the next mood; sleeping stays quiet. `world_loop`: one look per 2 s tick — `HyprlandState.step` answers what changed, `Motion.decide` says whether/where Omi moves, and the loop pushes the move. `always_loop`: runs `ear.stream` (the VAD capture) while Always listen is on, not muted, Omi is idle, and no phrase is in flight. `media_loop`: MPRIS + fullscreen every 3 s; pushes `vanish`/`media` and engages/releases the media mutes. |
| `schema.py` | The only gate between the model and Omi: the shared state vocabulary (`offline`, `idle`, `listening`, `transcribing`, `thinking`, `speaking`, `sleeping`, `error`), the mood set, text flattened and bounded to 240 characters, unknown moods/expressions/actions dropped. The contract is `daemon/schemas/instruction.schema.json`. |
| `state.py` | The state file (`$XDG_STATE_HOME/omikomorebi/state.json`) the bar reads when the socket is down, written atomically. |
| `chat/agents.py` | Omarchy's agent contract: `default_agent()` reads the user's choice live, `resolve()` applies the `agent` setting over it, and the table holds what Omi needs to drive each agent headlessly plus which ones are TUI-only. `catalogue()` is the settings card's list. |
| `chat/brain.py` | The no-agent fallback: resolves an OpenAI-compatible endpoint and asks it for one strict JSON pet object. The normal voice path goes through the agent session instead; the Brain keeps Omi answering when no agent is drivable, and powers `omikomorebi-ctl --loopback`. |
| `chat/agentchat.py` | Omi's own chat session — never the user's current one. OpenCode: a dedicated session titled "Omi" in the `agent_dir` workspace, created and read through OpenCode's service API, remembered in `$XDG_STATE_HOME/omikomorebi/chat.json`. Other agents: their non-interactive mode runs in the same folder, and the daemon keeps the transcript there. |
| `chat/instructions.md` | The editable contract (content, not code): the JSON envelope, the no-questions rule, Omi's voice, and a standing-answers section. It is written to the workspace as `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` and carried inline in the first turn of a session. |
| `voice/ear.py` | The ears: 16 kHz mono capture (`pw-record` or `arecord`, the source discovered via pactl/wpctl). `hear()` records one shot and transcribes it; `stream()` is the Always listen capture with a pure-Python RMS VAD. `transcribe()` calls `voxtype transcribe` and falls back to `whisper`/`whisper-cli`, then to a `WHISPER_API_BASE` endpoint. |
| `voice/speak.py` | Voice-out: `synth()` produces a temporary WAV (piper or soVITS), `envelope()` computes the mouth curve, `play()` starts playback. Everything raises on failure; the caller skips. |
| `voice/mutes.py` | Mute composition: the config's `muted` booleans are the baseline; holders add on top — `sleep` holds both keys while Omi is asleep, `media` holds whatever the media settings ask for while music plays. A release recomputes from the baseline, so a user write mid-hold survives. |
| `desktop/hyprland.py` | The only place that reads Hyprland: `available()`, `snapshot()` (clients, monitors, active window, cursor), `monitor()`, `window_titles()`, `window_at()`, `inside()`, and `HyprlandState.step()` (the window diff plus the snapshot). Pure reads, no policy. |
| `desktop/position/` | The six position modes. `spot(snap, box, mode, current)` is the follow decision and `tick(...)` the mode's own autonomous move; the dispatcher adds the focused monitor, the mapped windows, the cursor, the unknown-mode fallback (smart follow), and the final clamp. `common.py` holds the candidate builders, overlap scoring, cursor avoidance, the clockwise walk, the perimeter stops, and the sleep tuck. |
| `desktop/motion.py` | The `Motion` class: current spot, dwell clock, follow tracking. `decide()` follows a window switch or a cursor move within the next tick, takes the mode's `tick` after the profile's dwell (off/calm 60 s/normal 20 s/energetic 8 s), skips moves under 48 px on both axes, and never moves while asleep, talking, thinking, with a bubble up, or with a panel open. `on_move()` adopts a user drag; the follow triggers still work with the profile off. |
| `desktop/activity.py` | The autonomous face. `IdleActivity` rotates the moods the `idle_activity` level allows (the kit's `idle_moods` table, cumulative: calm 4, balanced 13, lively 23; state faces are never listed; `off` rotates nothing), one showing per `hold + 0.62 + 0.22` s, never repeating the current mood; the first poll arms instead of showing. `SleepingActivity` is quiet; an open panel pauses the rotation. `hold()` mirrors `Animations.hold()` from the kit's authoring file. |
| `desktop/media.py` | `status()` → `{kind: none/music/video, fullscreen: bool}`: any MPRIS player at `Playing` (video players count as video) plus Hyprland's fullscreen active window. |

### Repository layout

The tree below is the whole project; the daemon module table above goes deeper
on the Python side.

```
omikomorebi/                        # the plugin root Omarchy loads
├── manifest.json                   # id, kinds, entryPoints, bar-widget metadata
├── Overlay.qml                     # controller: overlay surface, Omi, menu, cards, socket
├── BarWidget.qml                   # top-bar widget: state face + label, summon/close
├── qml/
│   └── plugins/                    # the views (the controller injects the daemon state)
│       ├── Client.qml              # the socket: pushed verbs → QML properties
│       ├── CardShell.qml           # shared panel window + keyboard shell for the cards
│       ├── PanelLayout.js          # one layout(ctx): where chat/settings sit
│       ├── omi/                    # Omi the character
│       │   ├── OmiAvatar.qml       # the Canvas: kit faces, mood, mouth, squash/stretch
│       │   ├── Animations.js       # the animation library: state→face map, groups, holds
│       │   ├── OmiMenu.qml         # the right-click menu window (pure view)
│       │   └── MenuRow.qml         # one menu row
│       └── cards/
│           ├── ChatCard.qml        # Omi's own session transcript + composer
│           ├── SettingsCard.qml    # the section menu + Look/Behavior/Voice/Media/Agent/Animations/About
│           ├── SetupCard.qml       # the six-page first-run wizard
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
│       ├── loops.py                # the clocks: activity / world / always-listen / media
│       ├── config.py               # ~/.config/omikomorebi/config.json, the source of truth
│       ├── schema.py               # the model→Omi gate (normalize)
│       ├── state.py                # state.json the bar reads when the socket is down
│       ├── chat/                   # the conversation stack
│       │   ├── agents.py           # Omarchy's agent catalogue + headless argv
│       │   ├── brain.py            # resolves the LLM endpoint; asks for strict JSON
│       │   ├── agentchat.py        # Omi's own session / headless transcript
│       │   └── instructions.md     # the agent contract: envelope, no questions, voice, FAQ
│       ├── voice/                  # hearing, speaking, and their mutes
│       │   ├── ear.py              # 16 kHz capture, RMS VAD, voxtype transcription
│       │   ├── speak.py            # piper / soVITS, envelope, playback
│       │   └── mutes.py            # baseline + holders (sleep, media)
│       └── desktop/                # the world Omi moves in
│           ├── hyprland.py         # hyprctl geometry + the window change tracker
│           ├── position/           # where Omi sits (one file per mode)
│           │   ├── __init__.py     # spot()/tick() + the MODES registry
│           │   ├── README.md       # the position layer's own map
│           │   ├── common.py       # candidates, scoring, the clockwise walk, the clamp
│           │   ├── smart_follow.py
│           │   ├── window_corners.py
│           │   ├── screen_corners.py
│           │   ├── screen_perimeter.py
│           │   ├── whitespace.py   # the empty space between windows
│           │   └── free_placement.py
│           ├── motion.py           # when: the dwell by profile, the follow triggers
│           ├── activity.py         # the idle mood rotation by level
│           └── media.py            # MPRIS + fullscreen
├── vendor/omi-kit/                 # the kit: our authoring data + the reference player
│   ├── omi.json                    # authoring data: shared frame, faces, idle_moods, state_faces
│   ├── omi.js                      # the kit's reference player (Omi is by Taha Hossein Nejad)
│   ├── omi-kit.js                  # the generated QML-importable runtime (node tools/build-kit.js)
│   ├── conformance.json            # expected rects for tools/check-kit.js
│   └── README.md                   # the data format and the layer map
├── bin/omikomorebi-ctl             # the one CLI: ask/listen/status/config/mute/toggle/chat…
├── systemd/omikomorebi.service     # user unit that runs daemon/run.py
├── tools/
│   ├── kit-runtime.js              # expand the shared frame into the runtime faces
│   ├── build-kit.js                # regenerate the runtime from the authoring file
│   └── check-kit.js                # verify the player against conformance.json
├── docs/
│   ├── voice-out.md                # TTS: providers, pipeline, mutes, knobs
│   └── voxtype.md                  # STT: capture → VAD → transcription
├── mise.toml                       # the dev environment: tools + tasks (setup/test/gate/kit/install…)
├── AGENTS.md                       # the development guide for coding agents
├── README.md
└── LICENSE
```

### Tests and the gate

`daemon/tests/` covers the daemon: unit tests for the mute composition (both
sleep/media orders), the sleep/wake state machine, the ctl verb table, config
merging and the old-key migration, the schema gate, the ear's RMS and VAD, the
position modes' pins, the motion dwells, the activity levels, plus socket-level
integration tests against a real in-process daemon. Every test is sandboxed
away from the live config, state, and desktop.

The development environment is [mise](https://mise.jdx.dev/): `mise trust`
once on a fresh checkout, then `mise run setup` builds the dev venv from
`daemon/requirements.in` — it lives outside the plugin root, because the
gate rejects symlinks in a plugin folder and a venv is nothing but symlinks —
and `mise run test` runs the suite in it. The daemon itself is stdlib-only,
so the venv holds just the dev toolchain.

`mise run check` runs everything: the test suite, the marketplace gate
(`omarchy plugin validate` plus Qt 6's `qmllint` over every QML file and the
JS libraries), and the kit conformance check. See [AGENTS.md](AGENTS.md) for
the full development loop.

## Update and remove

```sh
omarchy plugin update io.github.cbeaujoin.omikomorebi
```

Remove:

```sh
omarchy plugin remove io.github.cbeaujoin.omikomorebi
systemctl --user disable --now omikomorebi
rm -f ~/.config/systemd/user/omikomorebi.service
systemctl --user daemon-reload
```

Your settings, state, and Omi's agent workspace are left in place. To remove
those too:

```sh
rm -rf ~/.config/omikomorebi ~/.local/state/omikomorebi \
       ~/.local/share/omikomorebi
```

To take him off the desktop and keep the plugin installed:

```sh
omarchy plugin disable io.github.cbeaujoin.omikomorebi
```

## Troubleshooting

- **"daemon unreachable"** — start it with
  `systemctl --user start omikomorebi` and read
  `journalctl --user -u omikomorebi -n 100`.
- **No face on the desktop** — check that the plugin is enabled
  (`omarchy plugin list`), then read the shell log with
  `qs log -p "$(omarchy shell --config 2>/dev/null || echo /usr/share/omarchy/shell)" --tail 100`.
- **QML edits do not show up** — a QML change needs a full shell restart, not
  a rescan. From a checkout, `mise run install` does it.
- **No voice** — check `omikomorebi-ctl status` for the provider and mutes;
  piper needs its model path, GPT-SoVITS needs its URL.
- **No agent** — pick one in **Settings → Agent**. With no agent and no
  OpenAI-compatible endpoint, Omi stays a silent pet.
- **Listening does nothing** — voxtype must be installed and working; the
  settings card's microphone button opens voxtype's own config.
- **A stale kit after an update** — restart the daemon and the shell
  (`mise run install` from a checkout).

## Credits

- **Omi**, the Omarchy mascot, is designed by
  [Taha Hossein Nejad](https://github.com/tahayvr) — see the
  [Omi project page](https://taha.gg/projects/design/omi/).
- **[Omarchy](https://omarchy.org)** ([omacom/omarchy](https://github.com/omacom/omarchy)):
  the shell, the plugin system, voxtype and the agent registry Omi builds on.
- **[Dragosol](https://github.com/dragosol)** (Dragos Robu) for the ideas and
  the support that shaped the project.

The plugin's own code is MIT — see [LICENSE](LICENSE). Omi and the kit are
Taha Hossein Nejad's work, vendored here with attribution.
