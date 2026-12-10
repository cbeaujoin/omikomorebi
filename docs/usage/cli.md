# The CLI

Every control is also a command. `omikomorebi-ctl help` prints the full list.

| Command | What it does |
| --- | --- |
| `ask "…"` | One turn through the character's agent session. |
| `listen [seconds]` | Records and transcribes through voxtype, then asks. |
| `ptt [start\|stop\|status]` | Held-key capture: press records, release transcribes and asks (the configured key or mouse button, F8 by default, while the mode is on). |
| `say "…"` | Shows a bubble without asking the agent. |
| `status` | State, bubble, voice, size, mutes, position, media, motion. |
| `config` / `config set <key> <value>` | Reads or changes a top-level setting. |
| `place <x> <y>` | Puts Omi at a screen point (kept on a monitor, the whole box inside). |
| `toggle` / `show` / `hide` | Shows or hides the overlay. |
| `chat` | Summons Omi straight into the chat — what a permission notification's **Answer** action runs. |
| `settings [section]` | Opens the settings card, on a tab (`look`, `agent`, …) if given. |
| `mute listen\|unlisten\|voice\|unvoice\|all\|none\|status` | Standing mutes; `status` (the default) prints them. |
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
| `--version` | The plugin version from `manifest.json`; no daemon needed. |

`config set` reads the value as JSON when it parses (`8`, `true`, an object),
and as a plain string otherwise; a value of the wrong type for that setting is
refused and nothing is written.

The keybinding and the menu entry are not chosen for you. Both are one line in
the Lua config Omarchy reads now (`~/.config/hypr/bindings.lua`):

```lua
o.bind("SUPER + CTRL + K", "Omikomorebi", "omikomorebi-ctl toggle")
```

[`integrations/hyprland/bindings.lua`](../../integrations/hyprland/bindings.lua) and
[`integrations/omarchy/menu.jsonc`](../../integrations/omarchy/menu.jsonc) are the
copy-paste forms, with the "pick a free combination" note. Nothing installs
these for you: they are snippets for config files the host owns. All three
entry points (bar, keybinding, menu) call the same CLI.

