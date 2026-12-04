# Omikomorebi

<p align="center">
  <img src="preview.gif" alt="Omikomorebi: a companion for the shell you already shaped." width="1280">
</p>

<p align="center">
  <strong>A companion for the shell you already shaped.</strong><br>
  An Omarchy shell plugin: Omi or Ghostmi follows your windows,
  chats through your default agent, and speaks locally when you ask.
</p>

<p align="center">
  <a href="https://omarchy.org"><img src="https://img.shields.io/badge/Omarchy-shell_plugin-2f6fed?style=flat-square" alt="Omarchy plugin"></a>
  <img src="https://img.shields.io/badge/version-0.32.0-blue?style=flat-square" alt="Version 0.32.0">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT license"></a>
  <a href="THIRD_PARTY.md"><img src="https://img.shields.io/badge/Omi-design_reserved-orange?style=flat-square" alt="Omi design license note"></a>
  <a href="#how-to-contribute"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square" alt="PRs welcome"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#30-second-tour">Tour</a> ·
  <a href="#why-omarchy-users-install-it">Why</a> ·
  <a href="#why-i-built-it">Story</a> ·
  <a href="#how-to-contribute">Contribute</a> ·
  <a href="#docs">Docs</a>
</p>

## Install

```sh
omarchy plugin add https://github.com/cbeaujoin/omikomorebi.git --enable --yes
```

That is the whole install. On the first shell load the plugin wires itself: it
links `omikomorebi-ctl` into `~/.local/bin`, links its systemd user unit into
`~/.config/systemd/user/` (a symlink, not a copy, so `omarchy plugin update`
keeps it current), then enables and starts the daemon. A unit file you already
have at that path is enabled but never overwritten.

To stop it starting at login, use **Settings → Behavior → Daemon service** or
`omikomorebi-wire off`; `on` brings it back. If the first load could not wire
it, `omikomorebi-wire status` says what is missing.

Add the **Omikomorebi** bar widget from Omarchy's bar settings if it is not
there yet. Summon Omi at any time with:

```sh
omarchy-shell shell summon io.github.cbeaujoin.omikomorebi '{}'
```

## Why Omarchy users install it

- **Native to your setup** — QML in the Omarchy shell, placed by Hyprland,
  drawn in your theme, with the character in your bar.
- **Agent-first** — it uses Omarchy's default agent and keeps one dedicated
  conversation for chat, dictation and voice turns.
- **Local by default** — voxtype hears; piper, Kokoro and Pocket speak on CPU.
  Voice is optional and off until you ask for it.

## 30-second tour

<p align="center">
  <img src="docs/assets/tour.gif" alt="Animated tour of the shell overlay, agent chat, local voices, movement, settings and sleep" width="1280">
</p>

A different loop from the card above: this one walks through the features —
where the companion lives, a chat turn, local speech, placement and motion,
the first-run wizard, and sleep/media. The character is rendered from the same
kit data and paint mapping the shell uses.

## What it is

Omikomorebi is a small companion that lives in the Omarchy shell: an overlay
on Hyprland and a face in your bar, drawn by the same QML your desktop runs.
The Python daemon behind it is stdlib-only, and every face is rectangles in
your theme's ink — no Electron, no renderer process, no image assets at
runtime.

It uses what you already chose:

- **voxtype** turns speech into text locally, with no cloud key.
- **Your default agent** holds one dedicated conversation for chat, dictation
  and voice turns. TUI-only agents get a hand-off through Omarchy's launcher.
- **Hyprland** places the character around your windows and steps aside for
  fullscreen and video.
- **MPRIS** gives it a party face when music is on.
- **Local voices** speak only when you ask: piper, Kokoro-ONNX or Pocket TTS,
  all on CPU.

What you get:

- **Talk or type.** One conversation, one agent session, one bubble.
- **Seven ways to sit.** Smart follow, window corners, window perimeter,
  screen corners, screen perimeter, whitespace parking, and manual placement.
- **Roaming and mood, separately.** How often it moves is one setting; which
  moods it shows on its own is another.
- **Seven motion styles.** Calm, bouncy, jelly, rolling, teleport, and two
  matrix flavours — the transit, not the path.
- **Sleep, mute, media.** It closes its ears and mouth while asleep, holds the
  mutes music asks for, and gets out of the way of fullscreen video.
- **A first-run wizard.** Look first, then movement, behavior, language and
  voice, and the agent — every choice applies to the live pet, and the missing
  speech tools are one Omarchy installer away.

### Characters

<table>
  <tr>
    <td align="center" valign="top">
      <img src="docs/assets/omi-idle.png" alt="Omi at idle with the greeting bubble" width="300"><br>
      <sub>Omi — official Omarchy mascot, idle</sub>
    </td>
    <td align="center" valign="top">
      <img src="docs/assets/ghostmi-idle.png" alt="Ghostmi at idle with the greeting bubble" width="300"><br>
      <sub>Ghostmi — original MIT character, idle</sub>
    </td>
  </tr>
</table>

Both open with a greeting bubble and use the default idle motion. The stills
are rendered from the same kit data and paint mapping the shell uses.

- **Ghostmi** — the original MIT character. An original terminal ghost drawn
  as a hollow outline: a 10-unit wall traces a rounded cowl, a wide body and a
  three-lobed wavy hem, a dimmer `aura` contour rings it one cell further out,
  and the `>_` prompt face is ink drawn inside the hollow. A diamond mouth
  under the face appears on hover, stays while speaking or loving, and blinks. It breathes the way the mascot does — a slow,
  centred squash-and-stretch of the whole sheet; it spins around its vertical
  axis now and then, and a click on the hem spins it once by hand. The silhouette and
  the prompt face are inspired by the Ghostty mascot; the rectangle geometry
  and the spin are original (see [THIRD_PARTY.md](THIRD_PARTY.md)). Ghostmi is
  this plugin's own work under the MIT license.
- **Omi** — the default, and the official Omarchy mascot by Taha Hossein Nejad.
  The pack is the unmodified official `omi-kit` v1 data and player, vendored
  with attribution. The Omi design keeps its own license; the MIT license does
  not cover it.

The character is a setting (`avatar`), selectable in **Settings → Look →
Character** and in the first-run wizard. Ghostmi may use every motion style;
Omi is position-only, because the official design rules forbid stretching it.
The motion buttons that do not apply to Omi are disabled while Omi is selected;
the stored style is kept for the next character.

## Requirements

### You need

- **Omarchy Quattro on Hyprland.** If `omarchy plugin add` works here, this
  works.
- **Python 3 and `systemd --user`** — both already on Omarchy. The daemon is
  stdlib-only; there is nothing to install for it.

### External dependencies, only if you use them

| If you want… | You need… | Where it comes from |
| --- | --- | --- |
| Chat and voice turns | An agent Omarchy can drive | Omarchy's default agent, adopted on first use; an OpenAI-compatible endpoint can be configured instead |
| Dictation and listen | [voxtype](https://voxtype.io) | Omarchy's STT plugin; **Settings → Voice → Hearing (voxtype)** offers the installer |
| Spoken replies | piper, Kokoro-ONNX or Pocket TTS | `omarchy install app 'Piper TTS' piper-tts`, `omikomorebi-wire voice setup`, or `omikomorebi-wire voice pocket setup` |
| Hands-free wake word | A wake worker and model | **Settings → Voice → Hands-free listening**; `omikomorebi-ctl wake on` / `wake test`. [openWakeWord](docs/voice/wake/wakeword-ghostmi-metrics.md) and [LiveKit-WakeWord v2](docs/voice/wake/wakeword-livekit.md), one at a time because they share the mic |
| Push to talk | No extra package | A runtime Hyprland key, F8 by default; nothing is written into `~/.config/hypr` and voxtype's own keys stay untouched |

Everything voice-related is off until you choose it. Without an agent or
voxtype, Omi stays a silent, theme-aware pet that still moves and reacts to
music. Heavy engines run in worker processes, never inside the stdlib daemon.
Provenance and licences are in [THIRD_PARTY.md](THIRD_PARTY.md).

## First run

A fresh install has no settings file yet: the daemon writes the defaults with
`onboarded: false`, and the overlay opens a five-page setup card the first time
Omi appears. The wizard uses the same controls as Settings, including the
dropdown that picks the side with room instead of hanging off the card.

The wizard is a conversation, one question per page, and every choice applies
to the live pet as you pick it:

1. **Look** — character (Omi or Ghostmi), ink, size, eyes following the pointer,
   and the transit style (the styles Omi's design forbids stay disabled).
2. **Movement** — where it sits, whether window switches follow, and roaming.
3. **Behavior** — idle mood, the sleep timer, and visible or hidden at startup.
4. **Voice** — the hearing language, piper, Kokoro or Pocket, the hands-free
   mode, and the Omarchy installers for voxtype and piper. Kokoro, Pocket and
   the wake models keep their `omikomorebi-wire` guidance (`voice setup`,
   `voice pocket setup`) because Omarchy has no installer for them yet.
5. **Agent** — Omarchy's default or a specific agent, the reply language,
   ask-before-acting (on by default), and the optional skills.

**Finish** opens the chat with the character's first session. **skip setup** marks the
wizard done for this plugin version; **Esc** closes it without marking it, so
it returns next start. Everything stays in Settings. A restart of the same
version never reopens setup — finishing records the manifest version beside
`onboarded`. A real plugin update offers the wizard once more, because the
questions may have changed. To preview it again on the current version, set
`"onboarded": false` in `~/.config/omikomorebi/config.json` and restart the shell.

> **Screenshot coming soon.** The setup card will go here.

## Usage

The short version is printed at the bottom of Settings:

> Hover the character to breathe. Click the mouth to toggle the chat; click the
> hem to spin Ghostmi. Right-click: menu. Right-drag / wheel: resize.
> Middle-click: mute. Left-drag: move. Ctrl+left-drag: precise move.

### On the character

| Action | What it does |
| --- | --- |
| Hover | It breathes. |
| Left-click | Pokes it; it winks. |
| Click the mouth | Opens or closes the chat. |
| Click the hem | Spins it once around its vertical axis (Ghostmi; a pack without a hem anchor falls through to the poke). |
| Right-click | Opens the menu. |
| Left-drag | Moves it; it keeps that spot until something asks it to follow. |
| Ctrl+left-drag | Fine movement. |
| Right-drag / wheel | Resizes it (160–320; right-drag snaps on release, the wheel moves in 40 px steps). |
| Middle-click | Mutes or unmutes listening. |

### The menu

| Row | Tag | What it does |
| --- | --- | --- |
| Chat | agent | Opens the conversation. |
| Explain selection | agent | Asks the agent about the text you highlighted (primary selection). |
| Summarize selection | agent | The same, asking for a few sentences instead. |
| Unmute / Mute voice | voice | The standing voice mute. Only shown when a TTS provider is on. |
| Unmute / Mute listening | voice | The standing listening mute for both hands-free modes. Only shown when one of them is on. |
| Sleep / Wake up | | Closes the ears and the mouth; wakes it. |
| Hide | | Hides the overlay (the daemon keeps running). |
| Settings… | | Opens the settings card. |
| About | | Version, credits, and the character/kit note. |
| Quit | | Stops the daemon to free it; summoning starts it again. |

The tag on the right names the group (`agent`, `voice`). With voice off and
no hands-free mode on, both mute rows are hidden.

### The bar widget

The widget is the active character's face at bar size, plus its state as a word
(turn the label off in the widget's settings). **Left-click** starts the daemon
if needed and summons it; **right-click** opens Settings; **hover** shows the
tooltip.

### Chat

Click the bubble to expand it into the conversation; the mouth does the same.
Close it with **Esc**, its close button, or the mouth again — closing shows no
bubble. The bubble fades after a reading pause scaled to its length, holds the
line while the character is speaking (and gives it the full pause once the
voice stops), and is not replayed when it is summoned or the shell restarts.

The panel is **the character's own session**, never the one you are working in.
OpenCode gets a dedicated session inside its workspace folder
(`~/.local/share/omikomorebi/agent` by default); other agents answer headlessly
in the same folder. Voice, dictation and the composer all write into that
session, so the bubble is the short view of the conversation the chat shows in
full. The composer has its own mic button: click to dictate, click again to
stop early (the capture ends and no half sentence reaches the agent). It is
hidden in *always listen*, where the ear already owns the microphone — and the
open chat does not pause the ear, so you can just talk.

Because it is a real agent session, the character can act on it: the workspace
instructions teach it the `omikomorebi-ctl` surface and Omarchy's command
registry, so "go to sleep", "move to the top-left corner", "take a fullscreen
screenshot" or "lock the screen" land as real state, settings, and commands.
Persistent changes (themes, keybindings, window rules, anything under
`~/.config/hypr/` or `~/.config/omarchy/`) go through the installed `omarchy`
skill. Every command is a visible tool step in the panel.

Agents in the character's workspace are instructed to end with one JSON object:
`detail` for the chat, `bubble`/`say` for the bubble and voice, and
`expression`/`mood` for the face. The first turn of a session carries the
contract inline (the panel hides it); later turns rely on the session context.
A reply outside the envelope is shown as plain text. There is no second model
call either way. **new session** starts a fresh conversation and clears the
voice turns with it.

**Controls.** With Settings → Agent → *draw controls* on, that envelope may
also carry a `ui` key: an array of [A2UI](https://a2ui.org) 1.0 messages, which
the panel draws natively under the text — a choice of a few options, a small
form, a checklist, a card. The markdown `detail` stays the answer; the controls
are a shortcut. Clicking one sends `[ui] <name> {context}` back to the agent, so
a surface closes its own loop through the same conversation. Nothing executable
crosses the boundary: the agent sends layout data, validated against a catalog,
and only components the panel knows are drawn (anything else keeps its place as
a placeholder). Off, the chat is markdown only and the daemon does not even
forward the block.

Under the transcript, **copy**, **retry**, **go on** and **simpler** act on the
last answer or question. While the agent works, a **stop** button interrupts
the run: OpenCode through its own session route, a headless agent by killing
its process. Copy goes to the clipboard through the daemon on stdin, never as
a command-line argument.

**Explain selection** and **Summarize selection** in the menu ask about the
text you highlighted. The daemon reads the primary selection only when you
pick the row, trims it to 4000 characters, drops control characters, and wraps
it in a random delimiter marked as data rather than instructions. Nothing is
captured in the background.

The panel's header has **new** (start a fresh session; the old one stays in the
agent's own history) and, for OpenCode, **open** — the same session in its TUI,
started in the workspace folder. A headless agent has no session to reopen, so
that button stays hidden.

**terminal** appears when the chosen agent has no headless mode (or its binary
is missing). It hands the composer's text to `omarchy agent prompt`, so Omarchy
opens the system default agent in a terminal with its own per-agent flags. That
is the way through for the TUI-only agents (Antigravity, Amp, Kimi, Ori,
OpenClaw, …): the row is not a dead button, and the plugin never re-implements
the launcher. The prompt is one argument, never a shell string.

Omarchy's default is adopted once, and never while its binary is missing:
adopting a name that cannot run would only move the failure to the first turn.
Settings says when the default is set but not installed, and a **follow
Omarchy's default** button clears the pin when the machine's default changed.

**float** turns the chat into a normal window you can move, resize or tile;
**dock** returns it to the character's side. Hyprland tiles new windows by
default, so add a rule to float it at a comfortable size (`hyprland.lua`):

```lua
o.window({ title = "^Omikomorebi chat$" }, { float = true })
o.window({ title = "^Omikomorebi chat$" }, { center = true })
o.window({ title = "^Omikomorebi chat$" }, { size = { 460, 620 } })
```

When OpenCode asks before running a command or editing a file, the request
appears above the transcript with **allow once**, **always** and **deny**. It
is OpenCode's own permission request, not a re-implementation: the panel and
the TUI can answer the same request. A request that cannot be read does not
hide the transcript.

OpenCode's default is to act, so no requests appear until you ask for them.
**Settings → Agent → Acting → ask before acting** writes the companion
workspace's `opencode.json` with ask rules for commands, edits, web access,
outside folders and subagents. Off removes exactly that file; a config you
already have in the workspace is left untouched. The plugin owns that one
file, not your global OpenCode configuration.

### Skills

The plugin links its own skill — and any installed skill pack — into
`~/.agents/skills`, the shared directory OpenCode and other agents scan:

- **`omikomorebi`** — what the companion is, its CLI, where its settings, state
  and workspace live. Linked on first start.
- **`omarchy`, `diagnose-crash`, `omarchy-app`** — installed by Omarchy;
  listed in the UI, never touched.
- **`mocchi`** — optional: the Omarchy community's desktop triage workflow
  (symptom → short answer plus a ready-to-post report). **Settings → Agent →
  Skills → install** adds it *files only* — `omarchy plugin add` without
  `--enable`, so no bar icon and no greeting — and links its skill.
  `omarchy plugin update` keeps it current; **unlink** removes only the link.

Links are symlinks, never copies, and a removed plugin's dangling link heals on
the next start. `omikomorebi-ctl skills` prints the state; the **Skills**
switch in Settings (`auto`/`off`) leaves `~/.agents/skills` alone when off. The
reply contract names the skills that are actually present, so the chat can use
Omarchy's knowledge and the triage workflow; when Mocchi is missing it offers
the Settings row once, instead of installing anything from a conversation.

### Settings

`omikomorebi-ctl settings`, the menu's **Settings…**, or the bar widget's
right-click. A section menu on the left, the active section on the right. The
header's search box filters an index of every setting heading and jumps to it.

| Section | What is there |
| --- | --- |
| **Look** | Character (Ghostmi or Omi, with a live preview), ink (theme, Omarchy accent, or custom), size (a 160–320 slider; the wheel moves in 40 px steps), and eyes follow the pointer (on/off; rested while a card or the menu is open or the character sleeps). |
| **Movement** | Where it sits (seven placements, with an explanation), follow window switches (on/off), roaming (off/calm 60 s/normal 20 s/energetic 8 s), and how it moves (instant or animated: calm/bouncy/jelly/rolling/teleport/matrix/particles, plus **demo**). |
| **Behavior** | Idle mood (off/calm/balanced/lively), fall asleep after (off/5/15/30/60 min of quiet), at-startup visibility, and the daemon service. |
| **Voice** | Standing listening and voice mutes; hearing with voxtype (2/4/8 s, a record button for the hearing check (capture, transcribe, send as a turn), the voxtype settings cog, **hearing language** — written to voxtype's active engine key for our capture only; the choices come from voxtype's own schema, and an English-only whisper model still needs a multilingual sibling for other languages); **Hands-free listening** (off / wake word / always listen / push to talk, one at a time — they share the microphone; the wake mode adds model, threshold, trailing silence, a play/stop button for the 30 s score log, armed/unavailable status; push to talk holds the chosen key — captured by pressing it, or a mouse button, just below the mode — and sends the phrase on release without touching voxtype's own keys or config); TTS provider (off/piper/kokoro/pocket, a play/stop button that speaks a localized welcome line — reply language, then hearing language, else English — and a picker of the voices found on the machine, hidden while Voice is off and greyed when the engine is not installed); **Kokoro** voice and speed; **Pocket** voice, full/int8 weights and install note (all 27 pinned voices shown as `name (language)`; three carry non-commercial terms); whether agent replies are spoken or bubble-only (speech can be enabled before a provider is chosen). |
| **Media** | Auto-mute voice and/or listening while music plays; hide for real fullscreen and video (a maximized or tiled window keeps him on top). |
| **Agent** | The chat agent (Omarchy's default until you pick one; agents without a headless mode are greyed out and reachable through the chat's **terminal** button), **reply language** (part of the agent contract: changing it re-instructs the running session on the next turn; it does not switch TTS engines), the workspace folder, **new session**, **ask before acting** (OpenCode's workspace policy), **draw controls** (native A2UI surfaces under an answer, or text only), and **Skills** (the `~/.agents/skills` links and the optional Mocchi triage pack). |
| **Animations** | The active character's modes plus the two drawn effects (the Settings wheel and the mute face). Picking one plays it three times on the live character, and a play/stop control replays or stops it (stop returns the current face). |
| **About** | The version, the author credit, and the character/kit note. |

Always listen keeps a 16 kHz capture with a local RMS VAD (about 0.6 % of a
core for the daemon, plus the recorder, ~9 MB) and runs the normal voxtype
transcription only for complete phrases. Push to talk opens the microphone only
for the duration of the key hold: Hyprland gets a runtime press/release binding
on the chosen key or mouse button (F8 by default; F9 and Right Alt stay voxtype's), voxtype
still transcribes, and the key is unbound as soon as the mode is off. Nothing is written into
`~/.config/hypr`; a compositor reload drops the binding and the daemon
reinstalls it on its next check.

### Sleep

**Sleep** closes his ears and his voice for as long as it lasts; the two mute
rows go grey in the menu. He tucks into the emptiest corner once, whatever the
placement. Opening a panel does **not** wake him: Settings draws its
turning cog over the sleeping face, and closing it returns to the sleep. A
real turn (a sent chat message, a successful listen) or the menu's **Wake up**
row wakes him.

### Where it sits, when it moves, how it gets there

Movement has four layers, and **Idle mood is not one of them**.

**Where it sits** (`position_mode`) — the spots, in order:

| Place | Behaviour |
| --- | --- |
| Smart follow | The active window's **outer frame** (TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle), split into a **3×3 grid** of three vertical columns and three horizontal rows. The pointer's cell **asks for** a frame position, and **the character never covers the active window**: a position with no room outside it (a perch clamped onto the window at a screen edge) is replaced by the **nearest position that is outside** — ML falls back to MR, TL to TR — so the cell is intent, not a guarantee. At a corner the two outside choices (side-aligned or edge-aligned) are scored by **less overlap and more free gap**, with the pointer distance as the tie-break. The centre cell is a dead zone: from a diagonal corner it steps to that side's middle (BL/TL → ML, BR/TR → MR), otherwise it keeps the spot it has. When no position is outside (a full-screen or maximised window) he is forced to the **top middle** — the strip above an app's content is the most unused space on screen — wherever he was. A window/monitor change still re-anchors. Follows window switches; no autonomous roaming — the pointer is the clock. |
| Window corners | The active window's four corners, clockwise **TL → TR → BR → BL**. Each corner has two outside choices (side-aligned or edge-aligned); **outside the active window is a hard rule**, then the one with **less overlap and more free gap** wins. A spot clamped inside the window is only used when both choices are inside (a full-height window at the screen edge). A window switch follows to **TL**, then roaming steps through the four corners of the current active window — even while **Follow window switches** is on. |
| Window perimeter | The active window's eight frame stops, clockwise **TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle**. Each stop is used outside the window when it fits on the screen and clamped inside at the screen edge otherwise. A window switch follows to **TL**, then roaming walks the frame of the current active window — even while **Follow window switches** is on. |
| Screen corners | The screen's four corners, clockwise **TL → TR → BR → BL**. Screen-based: window switches never move it; a monitor change or first placement lands on **TL**. Roaming walks all four corners in order, including a corner a window covers. |
| Screen perimeter | The screen's eight rim stops: **TL → top-middle → TR → right-middle → BR → bottom-middle → BL → left-middle**. Screen-based: a monitor change or first placement lands on **TL**; roaming walks all eight in order, including a stop a window covers. |
| Whitespace | The empty space between windows. Follows re-park when the gaps change; roaming moves between gaps. When no gap fits, it behaves as **screen corners**: a follow lands on **TL**, then the roam walks the four-corner ring. |
| Manual | Only you move him. |

**Follow window switches** (`follow_active`) — whether a window change
re-anchors the window placements. Screen placements and Manual ignore it. The
pointer crossing from one window to another never triggers a move. For smart
follow, the pointer steers only while it is inside the active window; click
safety keeps the mouth and the menu reachable while it is on the character.

**Roaming** (`motion_profile`) — the minimum gap between autonomous moves:

| Profile | Dwell between autonomous moves |
| --- | --- |
| off | None; follows still work. |
| calm | 60 s |
| normal | 20 s |
| energetic | 8 s |

Roaming takes the **next** spot in the place's order. **Window corners** and
the **window perimeter** roam the current active window even while **Follow
window switches** is on: a window switch follows to TL, and the next dwell
steps to the next corner or frame stop. Smart follow is **cursor-steered**: the
pointer moves it between the frame stops while it is inside the active window,
with no clock. Manual never roams.

**How it moves** (`motion_on` + `motion_style`) — the visual transit only:

| `motion_on` | Behaviour |
| --- | --- |
| instant | The box jumps; no spring, CRT, roll or squash. |
| animated | `motion_style`: calm, bouncy, jelly, rolling, teleport, matrix or particles. |

Transit never changes where the character goes. Omi is position-only: the
styles that would deform it are disabled, and the stored style is kept for
the next character.

**Idle mood** (`idle_activity`) — the face, not the body:

| Level | Rotation |
| --- | --- |
| off | No idle moods; he keeps his state face. Agent reactions still show. |
| calm | 4 moods |
| balanced | 13 moods |
| lively | 23 moods |

The rotation never repeats the current mood and never uses a state face. An
agent's explicit reaction outside the level is skipped.

**What pauses.** Settings, the docked chat, the menu and the first-run wizard
are panels: movement and the idle rotation pause while one is up. The chat in
its own window does not pause, because it is a normal window rather than a
card beside the character. Panels never wake a sleeping character.

**The bubble.** It sits above by default. If the screen edge (or the bar) is in
the way it moves **below**, then **right**, then **left**; a bubble that fits
nowhere is clamped to the side with the most room. This is why the top perches
no longer reserve space for it.

### Media

A playing MPRIS player gives Omi the `party` face. A video player, or a
**real** fullscreen window, makes him step aside until it ends; a maximized or
tiled window that merely fills the monitor does not — he stays on top of it
(smart follow parks him in the top middle). Two toggles auto-mute voice and/or
listening while music plays; another turns the fullscreen/video vanishing off.

### The CLI

Every control is also a command. `omikomorebi-ctl help` prints the full list.

| Command | What it does |
| --- | --- |
| `ask "…"` | One turn through the character's agent session. |
| `listen [seconds]` | Records and transcribes through voxtype, then asks. |
| `ptt [start\|stop\|status]` | Held-key capture: press records, release transcribes and asks (the configured key or mouse button, F8 by default, while the mode is on). |
| `say "…"` | Shows a bubble without asking the agent. |
| `status` | State, bubble, voice, size, mutes, position, media, motion. |
| `config` / `config set <key> <value>` | Reads or changes a top-level setting. |
| `place <x> <y>` | Puts Omi at a screen point. |
| `toggle` / `show` / `hide` | Shows or hides the overlay. |
| `settings [section]` | Opens the settings card, on a tab (`look`, `agent`, …) if given. |
| `mute listen\|unlisten\|voice\|unvoice\|all\|none` | Standing mutes. |
| `size <px>` | Resizes him (160–320, clamped). |
| `tts off\|piper\|kokoro\|pocket\|status\|test` | Voice provider; `test` speaks the localized welcome line from `voice/welcome.py`. |
| `voice doctor` | Every engine's health: binary/worker, assets, voices, device. |
| `wake on\|off\|status\|test` | The hands-free ear: arm it, release the mic, read its state, or log live scores for 30 s. |
| `cancel` | Stops the current turn and speech. |
| `reset` / `forget` | Starts a fresh conversation. |
| `skills` | The `~/.agents/skills` links (`link`/`unlink`/`install mocchi`, `--json`). |
| `backend` | The resolved model endpoint. |
| `set <state>` | Forces a state, for debugging. |
| `--loopback ask "…"` | Asks the model directly, with no daemon. |

The keybinding and the menu entry are not chosen for you. Both are one line in
the Lua config Omarchy reads now (`~/.config/hypr/bindings.lua`):

```lua
o.bind("SUPER + CTRL + K", "Omikomorebi", "omikomorebi-ctl toggle")
```

[`integrations/hyprland/bindings.lua`](integrations/hyprland/bindings.lua) and
[`integrations/omarchy/menu.jsonc`](integrations/omarchy/menu.jsonc) are the
copy-paste forms, with the "pick a free combination" note. Nothing installs
these for you: they are snippets for config files the host owns. All three
entry points (bar, keybinding, menu) call the same CLI.

## Architecture

### How it works on this machine

| Stage | What runs | Where it comes from |
| --- | --- | --- |
| Hear you | `voxtype transcribe` on a 16 kHz capture (`voice/ear.py`) | the voxtype plugin already installed |
| Think | your configured agent, in the character's own session (`agent/agentchat.py`); an OpenAI-compatible endpoint is the no-agent fallback (`agent/brain.py`) | resolved at runtime, nothing baked in |
| Speak (optional) | piper, Kokoro-ONNX or Pocket TTS through the provider seam (`voice/speak.py`) | the engine and assets you installed; the daemon only drives workers |
| Draw | QML shapes in the overlay the shell already runs (`Overlay.qml`, `OmiAvatar.qml`) | this repository — the geometry is code |
| Place | `hyprctl` → `desktop/hyprland.py` → `desktop/placement/` → `desktop/roaming.py` | this repository |
| React | MPRIS players and the fullscreen window (`desktop/media.py`) | the desktop |

Nothing here is compiled for or pinned to a particular GPU, model, or account.

### Characters and the five display layers

The **character** (`avatar`) is a cross-cutting choice: it selects an
`omi-kit` pack, not a sixth display layer. The five display layers stay
independent of the pack's geometry.

| Layer | Question it answers | Setting | Values |
| --- | --- | --- | --- |
| `animation_library` | Which modes exist? | `avatar` + the pack's kit | Ghostmi's 20 modes; Omi's official 30 modes |
| `placement` | Where can the character sit? | `position_mode` | smart_follow, window_corners, window_perimeter, screen_corners, screen_perimeter, whitespace, free_placement (or manual) |
| `roaming` | Does it move on its own? | `motion_profile` | off, calm 60 s, normal 20 s, energetic 8 s (not smart follow/manual) |
| `activity` | Which face does it show on its own? | `idle_activity` | off, calm, balanced, lively |
| `transit` | How does a move look? | `motion_style` (+ `motion_on`) | calm, bouncy, jelly, rolling, teleport, matrix-stylized, matrix-particle; or instant |

```
avatar ──> animation_library ──> the face on screen
              ▲       ▲
 state_faces ─┘       └─ idle_moods     (the pack's app.json)

Hyprland ──> hyprland.py ──> placement ──> roaming ──> transit
                              (where:      (when: the   (how: the
                               candidates)  dwell)       springs)
```

**`animation_library` — the vocabulary.** Each pack has two files. `kit.json`
is pure `omi-kit` v1 design data: `modes`, pieces, `animations`, `morph`,
`gaze`. `app.json` is ours: `state_faces` maps daemon states to modes,
`idle_moods` names each activity tier, `anchors` locates the eyes, mouth and
(optionally) the spin target for the drawn effects, and `capabilities` says
whether the character may deform, is a solid knockout body, or turns.
The QML player reads `kit.json`; the daemon reads both. A mode is a list of
rectangles in one colour — the ink chosen in Look. A pack may also declare a
`hole` role: those rectangles are erased from the ink (a knockout), which is
how Omi's solid body carries its `>_` face. Ghostmi 0.27.12 does the opposite —
it draws no fill at all, only a `frame` contour plus an `aura` ring at lower
opacity — so its face and drawn effects are ordinary ink. The shared
`Paint.js` names the role; the canvas erases it and the preview sheets mask it
out.

**`placement` — the where.** `desktop/placement/` holds one module per place.
Each exposes `candidates(...)` only: the spots, in the order the place means
(follow preference, clockwise walk, gaps by distance). It also declares
`FOLLOWS_WINDOWS`, `FOLLOWS_CURSOR` and `ROAMS`. The dispatcher adds the
focused monitor, the mapped windows, the final clamp, and the floor fallback;
sleeping uses `empty_corner()` instead, because it is a one-shot tuck, not a
place. Seven places share the same contract: smart follow, window corners,
window perimeter, screen corners, screen perimeter, whitespace and manual.

**`roaming` — the when.** `desktop/roaming.py` owns the dwell clock, the
follow triggers, and the 48 px minimum move. A window switch follows only for
window placements and only when `follow_active` is on; a monitor change follows
any placement; smart follow follows the cursor's nearest **offered** frame stop (the two middle-of-an-edge stops are disabled; see Movement). A cursor
crossing windows never triggers a move. Otherwise the place roams to its next
candidate after the profile's dwell. Nothing moves while asleep, talking,
thinking, with a bubble up, or while a panel is open, and a change during a
panel is followed when it closes. While the pointer is on the character, a
cursor-steered move waits (click safety).

**`activity` — the face on its own.** `desktop/activity.py` picks one activity
by state. `IdleActivity` rotates the moods the active pack's `idle_moods`
level allows — one showing per `hold + 0.62 + 0.22` seconds, never repeating
the current mood; the first poll only arms, so a mood cannot land in the middle
of the hello replay. `SleepingActivity` is quiet. An agent's explicit reaction
is a second gate: `Daemon._deliver` only pushes a mood that the level's pool
allows.

**`transit` — the look of a move.** `Overlay.qml` holds the spring
presets. `calm`, `bouncy`, `jelly` and `rolling` are different spring/damping
pairs; `teleport` collapses a full-motion character to a CRT line, jumps, and
reopens; `matrix-stylized` glides near-critically and glitches the face;
`matrix-particle` is underdamped and dissolves it into points. `motion_on`
switches the transit without changing the cadence.

The pack's `capabilities.motion_styles` gates that. Ghostmi is `full`; Omi is
`position`. For Omi the same spring carries him, but the deformation is zeroed:
jelly and the matrix styles fall back to a position spring, teleport becomes an
instant jump, and the hover breath is off. The stored style is not rewritten,
so switching back to Ghostmi restores the full effect.

The invariants that keep the layers decoupled:

- Changing the profile or the style never mutates the geometry; follow
  triggers still work with roaming off.
- A place owns only its candidates; the roaming policy owns every decision to
  move. No place inherits another's wander, and no `tick` hides in a mode.
- Idle moods are validated against the active pack's level pool. State faces
  are never part of the rotation; the state channel always shows them. A
  refused mood leaves the character on its state face.
- Sleeping stops autonomous movement and the rotation, and locks the position
  until wake.
- A transit style is presentation only; it never chooses a spot.
- Switching the character does not change position, cadence, activity, or the
  stored motion setting.

### The shell (QML)

- `Overlay.qml` — the controller: the overlay surface, the character, the menu,
  the cards, the socket, and the transit styles.
- `qml/plugins/Client.qml` — the socket. Pushed verbs become QML properties;
  ctl replies come back as JSON on the same connection. `avatar` is one of them.
- `qml/plugins/CardShell.qml` — the shared panel window and keyboard shell.
- `qml/plugins/PanelLayout.js` — where the chat and settings sit; they stack at
  the screen edge.
- `qml/plugins/BubbleLayout.js` — the speech bubble's top/bottom/right/left
  choice; `qml/plugins/Size.js` — the one 160–320 character range.
- `qml/plugins/avatar/OmiAvatar.qml` — the Canvas: the active kit's modes, mood,
  mouth, squash/stretch, the CRT line, and the matrix glitch/dissolve. It reads
  the pack's anchors and capabilities; the kit itself is data.
- `qml/plugins/avatar/Animations.js` — the per-character library: state→mode map,
  groups, holds, and the gallery ordering.
- `qml/plugins/avatar/OmiMenu.qml`, `MenuRow.qml` — the right-click menu.
- `qml/plugins/cards/ChatCard.qml`, `SettingsCard.qml`, `ColorPicker.qml` — the
  chat, the settings sections (including Character), and the ink picker.
- `qml/plugins/cards/A2uiSurface.qml`, `A2uiNode.qml` — the native A2UI
  renderer: a resolved surface and its components, drawn with the panel's own
  widgets; `A2uiEngine.js` is the protocol/binding half, attached to the
  vendored core.
- `vendor/a2ui/a2ui.js` — generated: the pinned A2UI core plus its v1.0 basic
  catalog, rebuilt by `agent/tools/a2ui/build.js` (`mise run agent:a2ui:build`).
- `vendor/avatars/kits.js` — generated: every pack's kit and app table bundled
  for the QML. Do not edit it by hand.

The daemon pushes `state`, `mood`, `move`, `size`, `ink`, `avatar`, `mute`,
`media`, `vanish`, `motion`, `motionon`, `always`, `musicmode`,
`starthidden`, `bubble:<text>`, and `tts:play {...}`. A reconnecting avatar
gets the full state replayed on `hello`; the bubble is on-screen text, not
state, so it is not replayed.

### Avatar packs

```
vendor/avatars/
├── index.json                # installed packs, names, licenses, the default
├── kits.js                   # generated bundle for the QML (do not edit)
├── lib/omi.js                # the official reference player (MIT, pinned)
├── omi/                      # the official character, unmodified
│   ├── kit.json  app.json  conformance.json  omi.schema.json
│   ├── README.md  LICENSE     # upstream license: code MIT, design reserved
│   └── SOURCE.md              # commit, checksums, provenance
└── ghostmi/                  # the original MIT character
    ├── kit.json              # omi-kit v1 data
    ├── app.json              # state faces, idle tiers, anchors, capabilities
    ├── conformance.json      # sampled from the official player
    ├── LICENSE               # MIT
    └── README.md
```

- **One player.** `vendor/avatars/lib/omi.js` is the unmodified official
  reference player. Every pack is `omi-kit` v1, so the same player draws all of
  them. No second player lives under `qml/`.
- **One kit per pack.** `kit.json` is the design. Do not put app decisions in
  it; `app.json` is where the state table, idle tiers, anchors, and motion
  capability live.
- **Ghostmi is ours.** `tools/avatars/sources/ghostmi.js` is the declarative
  source; `tools/avatars/build.js` writes `kit.json`, `app.json`,
  `conformance.json`, and the `kits.js` bundle. `tools/avatars/check.js`
  validates every pack, the official Omi conformance, the bundle, and the
  render invariants.
- **The paint mapping is shared.** `qml/plugins/avatar/Paint.js` turns kit units
  into device pixels for the canvas and for `tools/avatars/render.js`, so the
  checks exercise the shipped formula. `qml/plugins/avatar/Face.js` owns the
  diamond mouth's state table.
- **Omi is upstream.** The official pack's `kit.json`, `omi.js`,
  `conformance.json`, `omi.schema.json`, `README.md`, and `LICENSE` are copied
  verbatim at a pinned commit (`SOURCE.md`). The design is not MIT; see
  [Credits](#credits).

`mise run vendor:avatars:build` regenerates the generated files; `mise run vendor:avatars:check`
runs the build check, the pack and conformance checks, every mode's render
frames at the sizes the app uses, and the mouth state table. `mise run vendor:avatars:previews`
writes contact sheets and per-mode strips to `/tmp/omikomorebi-previews`.


### The daemon

The package is grouped by feature: **`agent/`** is the conversation stack
(the `~/.agents/skills` links and the model→Omi contract),
**`voice/`** is hearing, speaking, their mute composition, and the dev bench
loader, **`desktop/`** is the desktop layer — reading it (`hyprland`), placing
Omi (`position`), deciding when he moves (`motion`), the face he shows on his
own (`activity`), and the installed pack registry (`avatars`) — and
**`setup/`** is the first-load wiring behind `omikomorebi-wire`.
The daemon's plumbing and shared state stay at the top. It is stdlib-only.

| Module | Behaviour |
| --- | --- |
| `server.py` | The `Daemon`: owns the unix socket (`$XDG_RUNTIME_DIR/omikomorebi.sock`) and its clients, replays the full state to an avatar on `hello` (including `avatar`), and holds the shared state. `ask` sends the turn into the character's agent session and delivers the reply as the bubble (`_speak` runs voice-out on its own thread); `listen` runs the ears and then `ask`. |
| `commands.py` | The whole ctl surface, one JSON line in, one JSON line out: a verb table (`ask`, `listen`, `say`, `config`, `config set`, `setup done`, `agent pick`, `mute`, `place`, `chat`, `forget`, `tts test`, `status`, `cancel`, `panel`, `size`, `tts`, `reset`, `backend`, `set`, `ping`) with `handle()` as the only entry point. The terminal, the settings card, and the bar all speak this one dialect. |
| `config.py` | `~/.config/omikomorebi/config.json`, the single source of truth: `DEFAULTS`, atomic `update()` (nested dicts merge, scalars replace), `enabled()` (voice is on = tts ≠ off and voice not muted), `set_provider`; `reply.speak` decides whether the agent's reply is voiced, `language` is the character's reply language, and `onboarded` plus `onboarding_version` gate the first-run wizard (written only by `setup done`, so a restart of the same version stays quiet and a plugin update offers setup once). The display settings are `position_mode`, `idle_activity`, `motion_profile`, and `motion_style` (plus the visual `motion_on` switch); `avatar` selects the character pack. An older file's `position`/`world`/`world_dwell`/`motion` are translated once on read. |
| `desktop/avatars.py` | The installed pack registry: reads `vendor/avatars/index.json`, `kit.json`, and `app.json`; normalizes an unknown avatar to the default; exposes `state_faces`, `idle_moods`, `modes`, and `hold` per character. The daemon has no second copy of the tables. |
| `loops.py` | The five background clocks. `activity_loop`: a ~1 s poll that lets the idle rotation show the next mood; sleeping stays quiet. `desktop_loop`: one snapshot per 2 s tick — `Roaming.decide` follows the placement's declared triggers, roams after the profile's dwell, and the loop pushes the move. `always_loop`: runs `ear.stream` (the VAD capture) while Always listen is on, not muted, the character is idle, no phrase is in flight, no ear-blocking panel is open (settings, setup, the menu — the chat does not count), and the wake ear is not armed (one capture loop, one microphone). `ptt_loop`: reapplies the runtime push-to-talk key every 30 s, so a compositor reload that dropped it heals. `media_loop`: MPRIS + fullscreen every 3 s; pushes `vanish`/`media` and engages/releases the media mutes. |
| `state.py` | The state file (`$XDG_STATE_HOME/omikomorebi/state.json`) the bar reads when the socket is down, written atomically. It carries `state`, `bubble`, and `avatar`, so the bar draws the right character too. |
| `agent/agents.py` | Omarchy's agent contract: `default_agent()` reads the user's choice live, `resolve()` applies the `agent` setting over it (adopting an installed default once), and the table holds what Omi needs to drive each agent headlessly plus the reasoned `INTERACTIVE_ONLY` list. `tests/test_agents.py` checks both against the live menu and `omarchy-agent`. `catalogue()` is the settings card's list. |
| `agent/brain.py` | The no-agent fallback: resolves an OpenAI-compatible endpoint and asks it for one strict JSON pet object. The normal voice path goes through the agent session instead; the Brain keeps Omi answering when no agent is drivable, and powers `omikomorebi-ctl --loopback`. |
| `agent/agentchat.py` | The character's own chat session — never the user's current one. OpenCode: a dedicated session named after the active character in the `agent_dir` workspace, created and read through OpenCode's service API, remembered in `$XDG_STATE_HOME/omikomorebi/chat.json`. Other agents: their non-interactive mode runs in the same folder, and the daemon keeps the transcript there. It also carries an answer's optional `ui` block (A2UI) through to the panel, size-capped, and only while `chat.a2ui` is on. |
| `agent/contract.py` | The only gate between the model and Omi: the shared state vocabulary (`offline`, `idle`, `listening`, `transcribing`, `thinking`, `speaking`, `sleeping`, `error`), the mood set, text flattened and bounded to 240 characters, unknown moods/expressions/actions dropped. The contract is `daemon/schemas/instruction.schema.json`. |
| `agent/skills.py` | The `~/.agents/skills` links: ours at the plugin's `agent/skills/`, Omarchy's, and the optional Mocchi pack. Never copies, never replaces a real folder or a foreign link, heals only its own dangling links, and `skills: off` creates nothing. |
| `agent/instructions.md` | The editable contract (content, not code): the JSON envelope, the no-questions rule, the character's voice, and a standing-answers section. It is written to the workspace as `AGENTS.md`/`CLAUDE.md`/`GEMINI.md` and carried inline in the first turn of a session. |
| `voice/ear.py` | The ears: 16 kHz mono capture (`pw-record` or `arecord`, the source discovered via pactl/wpctl). `hear()` records one shot and transcribes it; `stream()` is the Always listen capture with a pure-Python RMS VAD. `transcribe()` calls `voxtype transcribe` with a per-call config that writes the language to voxtype's active engine key (`config schema --json` supplies the picker's choices), then falls back to `whisper`/`whisper-cli` and a `WHISPER_API_BASE` endpoint. |
| `voice/ptt.py` | Push to talk: the held-key capture state machine. `start()` takes the shared busy slot and records; `stop()` (the key's release) transcribes and asks. It refuses while the wake ear is armed, another turn holds the slot, or Omi is thinking/speaking, and the chat's cancel drops the phrase. It also owns the key's lifecycle: `tick()` installs/removes it and `shutdown()` takes it back. |
| `voice/speak.py` | Voice-out facade: the provider seam (`provider()`, `chunk_texts()`, `synthesize()`), the shared `envelope()` mouth curve and `play()` sink. Everything raises on failure; the caller skips. |
| `voice/providers/` | The engines behind that seam: `piper.py` (binary, voices, install probe), `kokoro.py` and `pocket.py` (worker clients, assets, keep-warm), `worker.py` (the NDJSON child-process client the worker engines share) and `base.py` (the `Synth` hand-off). A streaming engine registers here without `server.py` learning its name. |
| `voice/mutes.py` | Mute composition: the config's `muted` booleans are the baseline; holders add on top — `sleep` holds both keys while the character is asleep, `media` holds whatever the media settings ask for while music plays. A release recomputes from the baseline, so a user write mid-hold survives. |
| `desktop/hotkey.py` | The push-to-talk key, installed at runtime with `hyprctl eval` and never written into `~/.config/hypr`. Follows Omarchy's `o.bind_hold` recipe: a press bind and a transparent, non-consuming release bind, both described so `hyprctl binds` can tell ours from a user's F8. Key and modifier mask are matched together (Omarchy's SUPER+mouse:272 drag is not our bare mouse:272), a mouse button's press is non-consuming so the click still reaches the window, and a foreign bind wins — PTT then has no key. |
| `desktop/hyprland.py` | The only place that reads Hyprland: `available()`, `snapshot()` (clients, monitors, active window), `monitor()`, `cursor()` (for the gaze and smart follow), and `inside()` (the click-safe guard). Pure reads, no policy. |
| `desktop/placement/` | The seven places. Each module exposes `candidates(...)` and the `FOLLOWS_WINDOWS` / `FOLLOWS_CURSOR` / `ROAMS` flags; `__init__.py` resolves the monitor, filters on-screen spots, picks a follow (nearest or cursor) or the next roam, and falls back to the floor. `common.py` holds the geometry, window frame/corners, perimeter stops, whitespace gaps, overlap scoring, and the sleep tuck. |
| `desktop/roaming.py` | The `Roaming` class: current spot, dwell clock, active-window and monitor tracking, the cursor target for smart follow, and the click-safe guard. `decide()` follows where the place declares, roams after the profile's dwell (off/calm 60 s/normal 20 s/energetic 8 s), skips moves under 48 px, and waits while a panel, a bubble, sleep or the pointer holds it. `on_move()` adopts a user drag. |
| `desktop/activity.py` | The autonomous face. `IdleActivity` rotates the moods the `idle_activity` level allows (the kit's `idle_moods` table, cumulative: calm 4, balanced 13, lively 23; state faces are never listed; `off` rotates nothing), one showing per `hold + 0.62 + 0.22` s, never repeating the current mood; the first poll arms instead of showing. `SleepingActivity` is quiet; an open panel pauses the rotation. `hold()` mirrors `Animations.hold()` from the kit's authoring file. |
| `desktop/media.py` | `status()` → `{kind: none/music/video, fullscreen: bool}`: any MPRIS player at `Playing` (video players count as video) plus Hyprland's fullscreen active window. |
| `setup/wire.py` | The code behind `omikomorebi-wire`: links the CLI and the systemd user unit (never copies), respects the `service-off` marker, and provisions the optional voice/wakeword engines. Idempotent because the shell calls it on every load. |

### Repository layout

The tree below is the whole project; the daemon module table above goes deeper
on the Python side.

```
omikomorebi/                        # the plugin root Omarchy loads
├── manifest.json                   # id, kinds, entryPoints, bar-widget metadata
├── Overlay.qml                     # controller: overlay surface, Omi, menu, cards, socket
├── BarWidget.qml                   # top-bar widget: state face + label, summon/close
├── integrations/                   # optional host-config snippets (never auto-installed)
│   ├── hyprland/bindings.lua       # → ~/.config/hypr/bindings.lua
│   └── omarchy/menu.jsonc          # → ~/.config/omarchy/extensions/omarchy-menu.jsonc
├── agent/                          # the umbrella for everything agent-related
│   ├── skills/omikomorebi/SKILL.md # the plugin's own skill (linked into ~/.agents/skills)
│   └── tools/a2ui/                 # A2UI build, patches, prelude, conformance
├── qml/
│   └── plugins/                    # the views (the controller injects the daemon state)
│       ├── Client.qml              # the socket: pushed verbs → QML properties
│       ├── CardShell.qml           # shared panel window + keyboard shell for the cards
│       ├── ChatWindow.qml          # the chat as a normal, movable window (float/dock)
│       ├── PanelLayout.js          # one layout(ctx): where chat/settings sit
│       ├── BubbleLayout.js         # top/bottom/right/left speech bubble
│       ├── Size.js                 # the 160–320 range shared by every input
│       ├── SettingsIndex.js        # the settings search index
│       ├── avatar/                  # the avatar renderer: canvas, animation, paint, gaze
│       │   ├── OmiAvatar.qml       # the Canvas: kit faces, mood, mouth, squash/stretch
│       │   ├── Animations.js       # the animation library: state→face map, groups, holds
│       │   ├── Paint.js            # kit→pixel mapping shared with the render checks
│       │   ├── Face.js             # the diamond mouth's state table
│       │   ├── Gaze.js             # the pointer→gaze vector
│       │   ├── OmiMenu.qml         # the right-click menu (pure view, in the overlay window)
│       │   └── MenuRow.qml         # one menu row
│       └── cards/
│           ├── ChatCard.qml        # the character's own session transcript + composer
│           ├── A2uiSurface.qml     # one agent-composed surface, drawn natively
│           ├── A2uiNode.qml        # one resolved component (recursive)
│           ├── A2uiEngine.js       # A2UI protocol/binding adapter (singleton)
│           ├── SettingsCard.qml    # the section menu + Look/Movement/Behavior/Voice/Media/Agent/Animations/About
│           ├── SetupCard.qml       # the five-page first-run wizard
│           └── ColorPicker.qml     # the ink picker
├── daemon/                         # the Python bridge daemon (separate process)
│   ├── run.py                      # entry: from omikomorebi.server import Daemon
│   ├── requirements.in             # dev toolchain the venv holds (the daemon is stdlib-only)
│   ├── schemas/
│   │   └── instruction.schema.json # the model→avatar contract (agent/contract.py enforces it)
│   ├── tests/                      # pytest suite, sandboxed per test (conftest.py)
│   └── omikomorebi/                # the package
│       ├── server.py               # socket, clients, hello replay, lifecycle, ask/listen
│       ├── commands.py             # the ctl verb table (one handle())
│       ├── loops.py                # the clocks: activity / desktop / always-listen / media
│       ├── config.py               # ~/.config/omikomorebi/config.json, the source of truth
│       ├── state.py                # state.json the bar reads when the socket is down
│       ├── setup/                  # first-load wiring behind omikomorebi-wire
│       │   └── wire.py             # the CLI link, the user service, voice provisioning
│       ├── agent/                  # the agent/conversation stack
│       │   ├── agents.py           # Omarchy's agent catalogue + headless argv
│       │   ├── brain.py            # resolves the LLM endpoint; asks for strict JSON
│       │   ├── agentchat.py        # the character's own session / headless transcript
│       │   ├── contract.py         # the model→Omi gate (normalize, states, moods)
│       │   ├── skills.py           # ~/.agents/skills links: ours, Omarchy's, Mocchi's
│       │   └── instructions.md     # the agent contract: envelope, no questions, voice, FAQ
│       ├── voice/                  # hearing, speaking, and their mutes
│       │   ├── ear.py              # 16 kHz capture, RMS VAD, voxtype transcription
│       │   ├── ptt.py              # the held-key capture: start/stop, key lifecycle
│       │   ├── speak.py            # the provider seam, chunker, envelope, playback
│       │   ├── welcome.py          # localized welcome lines for the TTS sample
│       │   ├── probe.py            # the only link to tools/voice/bench (dev only)
│       │   ├── paths.py            # the voice data dir (models, venv, wakewords)
│       │   ├── wake.py             # the wake ear: arm/pause/backoff + events
│       │   ├── providers/          # one module per TTS engine
│       │   │   ├── base.py         # the Synth hand-off (wav, rate, duration)
│       │   │   ├── worker.py       # the NDJSON child-process client
│       │   │   ├── piper.py        # piper binary, voices, install probe
│       │   │   ├── kokoro.py       # Kokoro worker: assets, voices, keep-warm
│       │   │   └── pocket.py       # Pocket worker: pinned assets, keep-warm
│       │   └── mutes.py            # baseline + holders (sleep, media)
│       └── desktop/                # the desktop the character moves in
│           ├── avatars.py          # the installed packs: state faces, idle tiers, holds
│           ├── hotkey.py           # the runtime push-to-talk bind (no ~/.config writes)
│           ├── hyprland.py         # hyprctl geometry + the cursor
│           ├── placement/          # where the character can sit (one file per place)
│           │   ├── __init__.py     # candidates()/follow()/next() + the registry
│           │   ├── README.md       # the placement layer's own map
│           │   ├── common.py       # geometry, window frame/corners, gaps, the floor
│           │   ├── smart_follow.py # cursor-steered window frame
│           │   ├── window_corners.py
│           │   ├── window_perimeter.py
│           │   ├── screen_corners.py
│           │   ├── screen_perimeter.py
│           │   ├── whitespace.py   # the empty space between windows
│           │   └── manual.py       # only the user moves him
│           ├── roaming.py          # when: the dwell, the follows, the click-safe guard
│           ├── activity.py         # the idle mood rotation by level
│           └── media.py            # MPRIS + fullscreen
├── vendor/a2ui/
│   ├── a2ui.js                     # generated: pinned A2UI core + basic catalog (Apache-2.0)
│   └── README.md                   # what the bundle is, and how to update it
├── vendor/avatars/                 # the character packs + the shared player
│   ├── index.json                  # installed packs, names, licenses, default
│   ├── kits.js                     # generated QML bundle (node tools/avatars/build.js)
│   ├── lib/omi.js                  # official reference player (MIT, pinned)
│   ├── omi/                        # official character, unmodified
│   │   ├── kit.json                # official omi-kit v1 data
│   │   ├── app.json                # state faces, idle tiers, anchors, capabilities
│   │   ├── conformance.json        # upstream expected rects
│   │   ├── omi.schema.json         # the kit's JSON Schema
│   │   ├── README.md  LICENSE      # upstream docs + license (code MIT, design reserved)
│   │   └── SOURCE.md               # commit, checksums, provenance
│   └── ghostmi/                    # original MIT character
│       ├── kit.json                # omi-kit v1 data (generated)
│       ├── app.json                # state faces, idle tiers, anchors, capabilities
│       ├── conformance.json        # sampled from the official player
│       ├── LICENSE                 # MIT
│       └── README.md               # design notes
├── bin/omikomorebi-ctl             # the one CLI: ask/listen/status/config/mute/toggle/chat…
├── bin/omikomorebi-wire            # first-load wiring: the CLI link and the user service
├── systemd/omikomorebi.service     # user unit that runs daemon/run.py
├── tools/
│   ├── avatars/
│   │   ├── sources/ghostmi.js      # declarative Ghostmi source
│   │   ├── build.js                # kit/app/conformance/kits.js generator
│   │   ├── check.js                # structure, player, conformance, render, face
│   │   ├── render.js               # frames/morphs/sizes invariants (uses Paint.js)
│   │   ├── preview.js              # contact sheets + per-mode strips
│   │   ├── face.js                 # the diamond mouth's state table (uses Face.js)
│   │   └── gaze.js                 # the pointer→gaze mapping (uses Gaze.js)
│   ├── voice/                      # the umbrella for all voice tooling
│   │   ├── bench/                  # dev-only latency/RSS probe (not an Omi feature)
│   │   ├── workers/                # shared runtime pins (wire voice setup)
│   │   ├── tts/kokoro/             # the ONNX worker (runs in the 3.13 venv)
│   │   ├── tts/pocket/             # the Pocket worker, CPU pin and YAML
│   │   └── wake/wakeword/          # openWakeWord worker + the Ghostmi trainer
│   │                               #   (generate → features → train → export → evaluate)
│   ├── preview/                    # README GIF generators (hero card + feature tour)
│   │   ├── build-gif.js            # root preview.gif: social/marketplace card
│   │   └── build-tour.js           # docs/assets/tour.gif: 30-second feature tour
│   └── qml/                        # the QML checkers (also run by `mise run check`)
│       ├── bubble.js               # speech-bubble placement cases
│       ├── settings.js             # settings search index: anchors and expected hits
│       └── size.js                 # the shared 160–320 size range
├── docs/
│   ├── a2ui.md                     # the A2UI protocol and renderer contract
│   ├── assets/                     # README images: hero, tour GIF, idle character stills
│   └── voice/                      # the umbrella for all voice documentation
│       ├── README.md               # index: design → STT/TTS/wake → measurements
│       ├── pipeline/               # end-to-end design, phase plan, measurements
│       ├── stt/                    # voxtype: capture → VAD → transcription
│       ├── tts/                    # voice-out + Kokoro-ONNX/Pocket providers
│       └── wake/                   # openWakeWord, LiveKit-WakeWord, Ghostmi
├── mise.toml                       # the dev environment: tools + tasks (setup/test/gate/avatars/a2ui/install…)
├── AGENTS.md                       # the development guide for coding agents
├── README.md
└── LICENSE
```

### Tests and the gate

`daemon/tests/` covers the daemon: unit tests for the mute composition (both
sleep/media orders), the sleep/wake state machine, the ctl verb table, config
merging and the old-key migration, the contract gate, the installed character
packs, the ear's RMS and VAD, the placement pins, the roaming dwells, the
activity levels, plus socket-level integration tests against a real in-process
daemon. Every test is sandboxed away from the live config, state, and desktop.

The development environment is [mise](https://mise.jdx.dev/): `mise trust`
once on a fresh checkout, then `mise run setup` builds the dev venv from
`daemon/requirements.in` — it lives outside the plugin root, because the
gate rejects symlinks in a plugin folder and a venv is nothing but symlinks —
and `mise run test` runs the suite in it. The daemon itself is stdlib-only,
so the venv holds just the dev toolchain.

`mise run check` runs everything: the test suite, the marketplace gate
(`omarchy plugin validate` plus Qt 6's `qmllint` over every QML file and the
JS libraries), the avatar checks (the generated data, every pack's structure,
the official Omi conformance, and the Ghostmi conformance), the settings
index, and the A2UI check — the vendored bundle's pin and checksum, then a
real surface driven through a headless quickshell. To rebuild that bundle from
the pinned `@a2ui/web_core`, use `mise run agent:a2ui:build`; its npm toolchain
lives in the cache, not in the plugin root, for the same symlink reason as the
venv. `mise run voice:wake:train` is separate on purpose: it creates a 3.12
torch venv, downloads ~1 GB of training data and takes about half an hour on
CPU. See [AGENTS.md](AGENTS.md) for the full development loop.

## Security and privacy

Omarchy shell plugins are **not sandboxed**: the QML runs inside the
long-lived `omarchy-shell` process, and the daemon is a user service. Both run
as you, with your files, and a compromised plugin is a compromised session.
The plugin asks for no sudo, no pkexec, and no extra group.

**What it writes.** The daemon owns `~/.config/omikomorebi/config.json` and
`~/.local/state/omikomorebi/` (`state.json`, `chat.json`, the sleep/service
markers). The agent workspace (`~/.local/share/omikomorebi/agent` by default)
gets an `AGENTS.md` carrying the reply contract. `opencode.json` is written
there **only** when *ask before acting* is on, and only if you did not already
have one; turning it off removes exactly that file. The first-load wiring adds
two symlinks (`~/.local/bin/omikomorebi-ctl`, the systemd unit) and the
`service-off` marker; nothing else leaves the plugin folder.

**Microphone.** The mic opens only for a turn you started: the bar/menu listen
action, the composer's mic button, the wizard, or *always listen* when you
turned it on. Captured audio is 16 kHz PCM handed to local `voxtype`; the
plugin uploads no audio. Voice output is local piper, Kokoro-ONNX or Pocket TTS.

**What leaves the machine.** The text of a turn goes to whichever agent and
model you configured — that agent's own network calls and terms — or, for the
no-agent brain, the OpenAI-compatible endpoint you configure. The daemon opens
no network connections itself; the provisioning helpers download pinned engine
assets from Hugging Face and CPU-only torch wheels from PyTorch's index.

**Permissions.** OpenCode runs in the workspace with your permissions; *ask
before acting* adds the plugin's ask rules there. The headless adapters
(`claude -p --permission-mode auto`, `grok … bypassPermissions`, `copilot
--allow-all-tools`, `cursor-agent --yolo`, … in `agent/agents.py`) start with
each agent's own unattended flags, because a daemon has no terminal to answer
a prompt. Keep that in mind before asking a headless agent to touch something
you care about. The **terminal** hand-off uses `omarchy agent prompt`, which
also pre-approves; the draft is one argv element (visible in `ps` while the
agent starts, like any command).

**Selection and clipboard.** **Explain/Summarize selection** reads the primary
selection only when you pick the row, caps it at 4000 characters, strips
control characters and wraps it as data with a random delimiter. Copy goes to
`wl-copy` on stdin, never as an argument. Notifications are used only for a
wiring failure, at most once per login.

There is no telemetry, no analytics endpoint, and no update checker.

## Update and remove

```sh
omarchy plugin update io.github.cbeaujoin.omikomorebi
```

Remove:

```sh
omarchy plugin remove io.github.cbeaujoin.omikomorebi
systemctl --user disable --now omikomorebi
rm -f ~/.config/systemd/user/omikomorebi.service \
      ~/.local/bin/omikomorebi-ctl
systemctl --user daemon-reload
```

Your settings, state, and the character's agent workspace are left in place. To
remove those too:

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
  `omikomorebi-ctl voice doctor` reports each engine's assets. piper needs a
  working install and a voice file, Kokoro and Pocket need
  `omikomorebi-wire voice setup` / `voice pocket setup`. **Settings → Voice**
  lists the `.onnx` voices in `~/.local/share/piper/voices` and the pinned
  Pocket catalog, says so when an engine is not installed, and hides those
  voice rows while Voice is off. “Speak replies” can be turned on first; then
  the off/piper/kokoro/pocket buttons all become available.
- **No agent** — pick one in **Settings → Agent**. With no agent and no
  OpenAI-compatible endpoint, Omi stays a silent pet.
- **Listening does nothing** — voxtype must be installed and working; the
  settings card's microphone button opens voxtype's own config. If the daemon
  holds the microphone but hears nothing, it logs `the microphone is silent`:
  that is the device (a hardware mute switch, a raised boom, or the wrong
  default source), not the plugin. `pactl list short sources` shows the active
  one, and `listen.source` pins it when the default is wrong.
- **Push to talk does nothing** — check `omikomorebi-ctl ptt status` (mode and
  key) and `hyprctl binds | grep 'Omi: talk'` (the runtime press/release bind).
  A foreign bind on the same key *and* modifier mask wins, and a press while
  Omi is thinking or speaking is refused by design.
- **A stale character after an update** — restart the daemon and the shell
  (`mise run install` from a checkout). If you edited a pack, regenerate the
  bundle with `mise run vendor:avatars:build` first.

## Docs

- [Voice docs index](docs/voice/README.md)
- [Voice pipeline architecture](docs/voice/pipeline/voice-pipeline-architecture.md)
- [Implementation plan and phase status](docs/voice/pipeline/voice-v2-implementation-plan.md)
- [Measured voice costs](docs/voice/pipeline/voice-v2-measurements.md)
- [Pocket TTS](docs/voice/tts/tts-pocket.md)
- [A2UI design note](docs/agent/a2ui.md)
- [Changelog](CHANGELOG.md)
- [Third-party notices](THIRD_PARTY.md)
- [Working contract for code changes](AGENTS.md)

## Why I built it

Omikomorebi started as a playground for learning how Omarchy really works:
how a shell plugin is wired, how Quickshell draws a living surface, how
Hyprland places things without fighting the user, and how an agent can feel at
home on the machine instead of inside another chat app.

It is also an excuse to learn the internal mechanics I care about:

- **Omarchy usage and customization** — themes, bar widgets, plugin wiring,
  keybindings, and config files the user can still read and change.
- **Hyprland and Quickshell architecture** — placement, layering, panels,
  pointer behaviour, and QML that stays a pure view.
- **Agentic engineering** — writing the contract, tests, docs and worker seams
  so an agent can safely help build the next change.
- **Agents in daily use** — one dedicated session for chat, dictation and
  voice turns, using Omarchy's default agent rather than a separate silo.
- **Local and self-hosted model workflows** — local STT and TTS first, with
  the agent/model layer left configurable, so nothing depends on a cloud voice.
- **Local LLM and resource questions** — what can realistically run on the
  desktop, what belongs in a worker process, and what should stay optional.

The result is intentionally small, inspectable and removable. It is a toy with
a serious engineering constraint: the desktop you already shaped stays in
control.

## How to contribute

Pull requests are welcome. Start with [AGENTS.md](AGENTS.md): it is the working
contract for the repository, especially the "no runtime dependency in the
daemon", "tests never touch the live machine", and "generated data is rebuilt,
never hand-edited" rules.

### Add a feature with a PR

1. Open an issue first if the change affects a config key, a ctl verb, a
   voice provider, a character pack, or the settings/wizard UI.
2. Keep one change per PR.
3. Add a sandboxed test for the new behaviour.
4. Run:

   ```sh
   mise run check
   ```

5. For QML, manifest or pack changes, say what you verified with
   `mise run install` and a shell restart.

### Review with your own agent

You can use your agent to review a diff before opening or merging a PR. Useful
review prompts:

- **Security:** "Review this as an Omarchy plugin that runs unsandboxed as the
  user. Look for sudo/pkexec, unpinned downloads, remote code execution,
  unsafe config writes, and anything that touches files outside the plugin's
  documented paths."
- **Architecture:** "Check that this change respects the daemon/QML/data split,
  keeps heavy engines in workers, and does not add a second copy of a shared
  mapping, player, or settings table."
- **Resources:** "Find new wakeups, timers, polling, RSS, CPU, or worker
  lifetime costs. Which bench counter would show the regression?"
- **Docs:** "List every README, AGENTS.md, THIRD_PARTY.md, settings index,
  and About-card line that this change makes stale."

Please turn agent findings into a concrete issue or PR comment with file paths
and evidence, not a wall of generated prose.

### Feedback from real usage

The most useful feedback is boring and specific:

- Omarchy version, shell version, and plugin version.
- What you expected, what happened, and the exact command or click path.
- `journalctl --user -u omikomorebi -n 100` when the daemon is involved.
- `mise run log` when the shell/UI is involved.
- Whether the behaviour survives a daemon restart and a full shell restart.

Security findings should not be posted publicly with exploit details. Use
GitHub's private vulnerability reporting for the repository, or contact the
maintainer privately first.

### Support the work

Support is optional; code and feedback matter more.

- **Tokens:** if you have spare model/API tokens for evaluation, benchmarking,
  or documentation review, open an issue titled `[tokens] ...` with what you
  can provide and any limits.
- **Crypto:** crypto donations are welcome when a stable address is published;
  ask in an issue before sending anything.
- **Never required:** funding does not buy roadmap control, and PRs do not
  depend on it.

## Credits

- **Ghostmi**, this project's original character, is released under the MIT
  license. Its solid silhouette and `>_` prompt face are original rectangle
  geometry inspired by the Ghostty mascot (Ghostty is MIT; the mascot is a
  Ghostty trademark). No third-party asset, frame data, or code is included.
- **Omi**, the default character and the Omarchy mascot, is designed by
  [Taha Hossein Nejad](https://github.com/tahayvr) — see the
  [Omi project page](https://taha.gg/projects/design/omi/). The official
  `omi-kit` code is MIT; the Omi design is a derivative of the Omarchy logo and
  keeps its own reservation (see `vendor/avatars/omi/LICENSE`).
- **[Omarchy](https://omarchy.org)** ([omacom/omarchy](https://github.com/omacom/omarchy)):
  the shell, the plugin system, voxtype, the agent registry and the agent
  skills (`omarchy`, `diagnose-crash`, `omarchy-app`) the companion builds on.
- **[A2UI](https://a2ui.org)** ([a2ui-project/a2ui](https://github.com/a2ui-project/a2ui)):
  the agent-to-UI protocol behind the chat's optional controls. Its protocol and
  state core (`@a2ui/web_core` 0.15.0) and the v1.0 basic catalog are vendored
  as one generated file, Apache-2.0; the QML renderer is this plugin's own.
- **[Pawmpt](https://github.com/qempexe/omarchy-pawmpt)** by
  [qempexe](https://github.com/qempexe): another desktop pal for Omarchy. Its
  feature set — chat actions and stop, approval cards, selection prompts,
  settings search, a popout window, quiet sleep, and eyes that follow the
  pointer — shaped this project's roadmap. No Pawmpt code is vendored here;
  Pawmpt is MIT.
- **[agent-voice](https://github.com/duaneoca/agent-voice)** by
  [duaneoca](https://github.com/duaneoca): another Omarchy voice extension.
  Its mic consent, per-agent permission and measured wake-word work was
  improvement inspiration for this project's voice path. No code is vendored;
  agent-voice is MIT.
- **[Mocchi](https://github.com/signaldirective/mocchi)** by
  [Signal Directive](https://github.com/signaldirective): the **optional**
  desktop triage skill this plugin can link into `~/.agents/skills`, and the
  model for the first-load wiring (symlink, never copy). It is installed from
  your own checkout, never vendored here; MIT. Its triage workflow builds on
  [omarchy-triage](https://github.com/Deoxizn/omarchy-triage) by Deoxizn and
  Omarchy's own `omarchy` skill.
- **[Dragosol](https://github.com/dragosol)** (Dragos Robu) for the ideas and
  the support that shaped the project.

Settings → **About** shows the same list in short form.

The plugin's own code and Ghostmi are MIT — see [LICENSE](LICENSE) and
[THIRD_PARTY.md](THIRD_PARTY.md). Omi and its design are Taha Hossein Nejad's
work, vendored with attribution and **not** covered by the MIT license.
