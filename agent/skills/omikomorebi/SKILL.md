---
name: omikomorebi
description: >-
  The Omikomorebi desktop companion for Omarchy. Use when asked what the
  companion can do, how to configure it, which command controls it, or where
  its settings, state and workspace live. Triggers: omikomorebi, companion,
  Ghostmi, Omi avatar, desktop pet, voice companion.
---

# Omikomorebi

Omikomorebi is a desktop companion for [Omarchy](https://omarchy.org/): a
small figure on a Hyprland overlay layer, a bar widget that wears its face,
and a Python bridge daemon. The default character is **Omi**, the Omarchy
mascot; **Ghostmi** (original, MIT) is selectable. It hears through voxtype,
thinks with a coding-agent session, answers on screen, and optionally speaks.

This skill is background knowledge. When a reply travels through the
companion's own chat, the injected reply contract wins (one JSON object, no
questions, no tool that stops for input); when you are in an ordinary agent
session, answer normally.

## The CLI

`omikomorebi-ctl` is the one command everything else calls.

| Command | What it does |
| --- | --- |
| `ask "…"` | One turn through the character's agent session. |
| `listen [seconds]` | Records through voxtype, then asks. |
| `say "…"` | Shows a bubble without asking the agent. |
| `status` | State, bubble, voice, size, mutes, position, media. |
| `config` / `config set <key> <value>` | Reads or changes a top-level setting. |
| `place <x> <y>` | Puts the character at a screen point. |
| `toggle` / `show` / `hide` | Shows or hides the overlay. |
| `settings [section]` | Opens Settings, on `look`, `behavior`, `voice`, `media`, `agent`, `animations` or `about` if given. |
| `mute listen\|unlisten\|voice\|unvoice\|all\|none` | Standing mutes. |
| `size <px>` | Resizes the character (160–320). |
| `tts off\|piper\|on\|test` | Voice output. |
| `cancel` | Stops the current turn and speech. |
| `reset` / `forget` | Starts a fresh conversation. |
| `skills` | Shows the skill links (see below). |
| `backend` | The resolved model endpoint. |

`omikomorebi-wire` is the install/runtime helper:
`auto|on|off|status` controls the user service and the CLI link.

## Where things live

- Config: `~/.config/omikomorebi/config.json` (atomic writes; the daemon owns it).
- State: `~/.local/state/omikomorebi/` (`state.json`, `chat.json`, sleep and
  service markers).
- Agent workspace: the `agent_dir` setting, default
  `~/.local/share/omikomorebi/agent`; the chat's `AGENTS.md` lives there.
- The character packs: `<plugin>/vendor/avatars/` (Ghostmi's source is
  `tools/avatars/sources/ghostmi.js`; do not hand-edit generated JSON).
- Settings UI: the menu's **Settings…**, the bar widget's right-click,
  `omikomorebi-ctl settings [section]`, or Settings → Agent for the agent and
  workspace.

## The agent session

The character chats in **its own** session, never yours: OpenCode gets a
dedicated session in the workspace; other agents answer headlessly there.
Voice, dictation and the composer all write into that session. **new session**
starts a fresh one and clears the voice turns with it.

- A turn runs **unattended**: OpenCode acts by default and every other agent
  gets its allow-all flags on the turn, so nothing stops on a permission
  prompt. The panel's **terminal** button opens an interactive session of the
  chosen agent and leaves the draft on the clipboard.
- Versions before 1.1.1 wrote a plugin-managed `opencode.json` into the
  workspace with ask rules. It is a tombstone now: the daemon removes it on
  start only on an exact byte match, and never touches a config you own.
- When Omarchy has a default agent and this plugin has no choice yet, it adopts
  the default once — only if that agent is installed. **follow Omarchy's
  default** clears the pin.

## Skills

The plugin links its own skill and any installed skill pack into
`~/.agents/skills` (never copies; it heals its own links on start). Settings →
Agent → Skills shows the state and, when **Mocchi's** triage skill is missing,
opens Omarchy's `plugin add` in a terminal for the user to confirm. `omikomorebi-ctl skills` prints the
same. For desktop help, prefer the `omarchy` skill; crashes are
`diagnose-crash`; symptom → report triage is `mocchi` when present.

## Changing things safely

- Read first; one-shot actions rarely need the `omarchy` skill, but persistent
  changes (themes, keybindings, window rules, anything under `~/.config/hypr/`
  or `~/.config/omarchy/`) do — follow its rules and back up before editing.
- Prefer `omikomorebi-ctl config set` and the Settings UI over hand-editing
  `config.json`: the daemon applies changes live and the UI reflects them.
- Never edit `/usr/share/omarchy/`; user changes belong in `~/.config/`.
