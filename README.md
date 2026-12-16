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
  <img src="https://img.shields.io/badge/version-1.1.1-blue?style=flat-square" alt="Version 1.1.1">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-green?style=flat-square" alt="MIT license"></a>
  <a href="THIRD_PARTY.md"><img src="https://img.shields.io/badge/Omi-design_reserved-orange?style=flat-square" alt="Omi design license note"></a>
  <a href="#how-to-contribute"><img src="https://img.shields.io/badge/PRs-welcome-brightgreen?style=flat-square" alt="PRs welcome"></a>
</p>

<p align="center">
  <a href="#install">Install</a> ·
  <a href="#30-second-tour">Tour</a> ·
  <a href="#usage">Usage</a> ·
  <a href="#omarchy-oriented">Why</a> ·
  <a href="#why-i-built-it">Story</a> ·
  <a href="docs/README.md">Docs</a> ·
  <a href="#how-to-contribute">Contribute</a>
</p>

## Install

```sh
omarchy plugin add https://github.com/cbeaujoin/omikomorebi.git --enable
```

That is the whole install. Omarchy shows what the plugin is, asks you to trust the
repository, and asks where its bar icon goes; answer there.

Approvals need two more things, both explicit: an authentication agent in the
session (`sudo pacman -S hyprpolkitagent`, then start it — Omarchy ships none)
and the polkit action file (`omikomorebi-wire polkit install`, which asks sudo
for `/usr/share/polkit-1/actions/`). Without them the card can still deny, and
says why an allow is unavailable. On the first shell
load the plugin wires itself: it
links `omikomorebi-ctl` and `omikomorebi-wire` into `~/.local/bin`, links its systemd user unit into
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

## Update and remove

```sh
omarchy plugin update io.github.cbeaujoin.omikomorebi
```

The next time the shell loads the plugin, the wiring sees that the running
daemon was started from older code and restarts it, and refreshes any voice
worker you provisioned.

Remove: undo the wiring first (it stops the service and removes the CLI,
unit and skill links), then remove the plugin:

```sh
~/.config/omarchy/plugins/io.github.cbeaujoin.omikomorebi/bin/omikomorebi-wire uninstall
omarchy plugin remove io.github.cbeaujoin.omikomorebi
```

If you removed the plugin first, the daemon notices within about 10 seconds,
stops, and drops the links that pointed into the deleted folder.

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

## Omarchy oriented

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

## Characters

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

Both characters are drawn by the same player from an `omi-kit` v1 pack, so a
new character is data, not code. Every character opens with a greeting bubble
and the default idle motion; the stills are rendered from the kit data and the
same paint mapping the shell uses.

- **Omi** is the default: the official Omarchy mascot by Taha Hossein Nejad.
  The Omi design is not MIT, and its pack is vendored unmodified.
- **Ghostmi** ships with the plugin: an original MIT silhouette with a `>_`
  prompt face, a diamond mouth, and the frames to talk, listen, and sleep.

[The packs, the anchors, and the provenance →](docs/characters.md)

## Requirements and dependencies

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

## Usage

The short version is printed at the bottom of Settings:

> Hover the character to breathe. Click the mouth to toggle the chat; click the
> hem to spin Ghostmi. Right-click: menu. Right-drag / wheel: resize.
> Middle-click: mute. Left-drag: move. Ctrl+left-drag: precise move.

### First run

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
   ask-before-acting (on by default), and the skills, which stay off until you
   switch them on.

**Finish** opens the chat with the character's first session. **skip setup** marks the
wizard done for this plugin version; **Esc** closes it without marking it, so
it returns next start. Everything stays in Settings. A restart of the same
version never reopens setup — finishing records the manifest version beside
`onboarded`. A real plugin update offers the wizard once more, because the
questions may have changed. To preview it again on the current version, set
`"onboarded": false` in `~/.config/omikomorebi/config.json` and restart the shell.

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

Click the mouth or the bubble to open the conversation: one window per
character, showing that character's own agent session — never the one you are
working in. The composer, dictation, and voice all write into it, the agent's
tool steps are visible, and closing the window brings back the bare character.
The composer's mic dictates; in *always listen* you can just talk. An empty
conversation offers four starters — make a theme, a plugin, an app, a game —
each naming the Omarchy skill that does it. When the agent asks before acting,
Omi keeps asking anywhere you can see: he wears his warning face, the bubble
stays up, the bar pulses, and a sticky notification offers **Answer**.

[Chat, skills, and agents →](docs/usage/chat.md)

### Settings

`omikomorebi-ctl settings`, the menu's **Settings…**, or the bar widget's
right-click. A section menu on the left, the active section on the right, and
a search box that filters every setting heading. [What each section holds →](docs/usage/settings.md)

### Sleep

**Sleep** closes his ears and his voice for as long as it lasts; the two mute
rows go grey in the menu. He tucks into the emptiest corner once, whatever the
placement. Opening a panel does **not** wake him: Settings draws its
turning cog over the sleeping face, and closing it returns to the sleep. A
real turn (a sent chat message, a successful listen) or the menu's **Wake up**
row wakes him.

### Media

A playing MPRIS player gives Omi the `party` face. A video player showing a
video (a video file, or a stream in a window; mpv or vlc playing a song is
music), or a **real** fullscreen window, makes him step aside until it ends;
a maximized or tiled window that merely fills the monitor does not — he stays
on top of it (smart follow parks him in the top middle). Two toggles auto-mute
voice and/or listening while music plays; another turns the
fullscreen/video vanishing off.

More detail: [chat and skills](docs/usage/chat.md),
[settings](docs/usage/settings.md), [placement](docs/usage/placement.md), and
[the CLI](docs/usage/cli.md).

## Security and privacy

Omarchy shell plugins are **not sandboxed**: the QML runs inside the long-lived
`omarchy-shell` process, and the daemon is a user service. Both run as you, with
your files. Approvals are confirmed by **polkit** — the system's own
authentication agent prompts you, which the agent cannot answer for you — so the
plugin needs an authentication agent in the session and one root-installed
action file: `omikomorebi-wire polkit install` does the install, and the action
file itself is in the repository. It asks for nothing else, and it has no
telemetry. Text leaves the machine only in the request to the agent you
configured, and the microphone opens only for a turn you started.

[What it can reach, and what it writes →](docs/security.md)

## Troubleshooting

If the character does not appear, check the daemon first:
`systemctl --user start omikomorebi`, then
`journalctl --user -u omikomorebi -n 100`.

[The failure modes worth knowing →](docs/troubleshooting.md)

## How to contribute

Pull requests are welcome. Start with [AGENTS.md](AGENTS.md): it is the working
contract for the repository, especially the "no runtime dependency in the
daemon", "tests never touch the live machine", and "generated data is rebuilt,
never hand-edited" rules.

### Development

The checkout builds a dev venv outside the repository:

```bash
mise run setup     # once per checkout
mise run test      # daemon tests
mise run check     # tests + plugin validation + qmllint + data checks
mise run install   # deploy to ~/.config/omarchy/plugins and restart the shell
```

Read [AGENTS.md](AGENTS.md) for the full dev loop and the change recipes.
[Contributing](docs/contributing.md) covers the gate, a feature PR, and how to
review with your own agent.

## Docs

- [Documentation index](docs/README.md) — usage guides, architecture, security,
  troubleshooting, and the voice docs.
- [Changelog](CHANGELOG.md)
- [Third-party notices](THIRD_PARTY.md)
- [Working contract for code changes](AGENTS.md)

## Support the work

Support is optional; code and feedback matter more.

- **Tokens:** if you have spare model/API tokens for evaluation, benchmarking,
  or documentation review, open an issue titled `[tokens] ...` with what you
  can provide and any limits.
- **Funding:** there is no funding route today. If one is opened later, it
  will be announced here; nothing is accepted until then.
- **Never required:** funding does not buy roadmap control, and PRs do not
  depend on it.

## Credits

- **Ghostmi** is Omikomorebi's original MIT character.
- **Omi** is Taha Hossein Nejad's official Omarchy mascot; its design is not MIT,
  and Omi's pack is vendored unmodified.
- **Omarchy** is the shell this plugin runs in.
- Inspired by Pawmpt, agent-voice, Mocchi, and Dragosol.

The full provenance, licences, and trademark notes are in
[docs/credits.md](docs/credits.md); Settings → About shows the same list in
short form. The plugin's own code and Ghostmi are MIT — see [LICENSE](LICENSE)
and [THIRD_PARTY.md](THIRD_PARTY.md).
