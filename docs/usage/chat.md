# Chat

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

Under the transcript, **copy**, **retry**, **go on** and **simpler** act on the
last answer or question. While the agent works, a **stop** button interrupts
the run: OpenCode through its own session route, a headless agent by killing
its process. Copy goes to the clipboard through the daemon on stdin, never as
a command-line argument.

An empty conversation offers four starters — **make a theme**, **plugin**,
**app**, **game** — that send a sentence naming the matching `omarchy-make-*`
skill, so Omarchy writes the theme or the app the way its own docs do. A
starter appears only for a skill Omarchy has linked; nothing here installs or
owns one.

**Explain selection** and **Summarize selection** in the menu ask about the
text you highlighted. The daemon reads the primary selection only when you
pick the row, trims it to 4000 characters, drops control characters, and wraps
it in a random delimiter marked as data rather than instructions. Nothing is
captured in the background.

The panel's header has **new** (start a fresh session; the old one stays in the
agent's own history) and, for OpenCode, **open** — the same session in its TUI,
started in the workspace folder. A headless agent has no session to reopen, so
that button stays hidden. **terminal** appears when the chosen agent has no
headless mode (or its binary is missing). It runs Omarchy's own launcher,
`omarchy-agent`, in a terminal started in the workspace folder: the system
default agent's TUI with the launcher's per-agent flags. When the default agent
can resume and the chat's stored session belongs to it, the launcher resumes
that session; otherwise the hand-off is one-way — a fresh TUI. Either way the
composer's text stays on the clipboard to paste in: no draft ever rides in a
process argument, and the launcher reads no prompt from stdin. That is the way
through for the TUI-only agents (Antigravity, Amp, Kimi, Ori, OpenClaw, …): the
row is not a dead button, and the plugin never re-implements the launcher.

Both buttons open the window once and focused: the window's Hyprland address
is remembered, and a second click focuses the window that is already open
instead of stacking another one. (Hyprland 0.57 dropped the old
`focuswindow` dispatcher string, so the focus goes through
`hl.dsp.focus({window = hl.get_window(...)})`, the same call the shell's own
QML makes.)

A headless turn is different: its prompt is never a shell string. It goes to
the agent on stdin, or through a private file for the agent that cannot read
one, so it never shows up in `ps`.

Omarchy's default is adopted once, and never while its binary is missing:
adopting a name that cannot run would only move the failure to the first turn.
Settings says when the default is set but not installed, and a **follow
Omarchy's default** button clears the pin when the machine's default changed.

The list itself is Omarchy's: the menu's `setup.default.agent.*` rows, and on
Omarchy 4.6 — which dropped that section — `omarchy-default-agent`'s own
catalogue. A `~/.config/omikomorebi/agents.json` overlay can rename a row or
add a custom command.

**float** turns the chat into a normal window you can move, resize or tile;
**dock** returns it to the character's side. Hyprland tiles new windows by
default, so add a rule to float it at a comfortable size (`hyprland.lua`):

```lua
o.window({ title = "^Omikomorebi chat$" }, { float = true })
o.window({ title = "^Omikomorebi chat$" }, { center = true })
o.window({ title = "^Omikomorebi chat$" }, { size = { 460, 620 } })
```

A chat turn runs **unattended**. OpenCode acts by default, and every other
agent gets its allow-all flags on the turn (`agents.ALLOW_ALL` is always
inserted), so no permission prompt ever stops a run: an unapproved tool call
is allowed rather than denied. There is no request card, no bar prompt and no
notification — the turn simply runs, and **stop** interrupts it.

Versions before 1.1.1 wrote a plugin-managed `opencode.json` into the
workspace with ask rules for commands, edits, web access, outside folders and
subagents. It is a tombstone now: on start the daemon removes that file when
its bytes match the old managed document exactly (`agent/legacy.py`), and
never merges, rewrites, or touches a config you put in the workspace
yourself.

## Skills

Off until you ask for it. **Settings → Agent → Skills** links the plugin's own
skill — and any installed skill pack — into `~/.agents/skills`, the shared
directory OpenCode and other agents scan:

- **`omikomorebi`** — what the companion is, its CLI, where its settings, state
  and workspace live. Linked once you switch skills on.
- **`omarchy`, `omarchy-contribute`, `omarchy-diagnose-crash`** — the desktop
  manual, reporting a bug or a fix upstream, and reading a core dump.
- **`omarchy-make-theme`, `omarchy-make-plugin`, `omarchy-make-app`,
  `omarchy-make-game`** — building each kind of Omarchy extension. The empty
  chat offers these four as starters.

  All seven are installed and linked by Omarchy itself and listed in the UI,
  never touched; the list is read from Omarchy's own skills tree, so a skill a
  later release adds appears without an Omi update.
- **`mocchi`** — optional: the Omarchy community's desktop triage workflow
  (symptom → short answer plus a ready-to-post report). **Settings → Agent →
  Skills → install** opens Omarchy's `omarchy plugin add` in a terminal: it
  shows the repo URL and Omarchy's "only add repos you trust" warning and waits
  for your yes. Answer no when it offers to enable the widget to keep it *files
  only* (no bar icon, no greeting); the terminal then links its skill.
  `omarchy plugin update` keeps it current; **unlink** removes only the link.

Links are symlinks, never copies, and a removed plugin's dangling link heals on
the next start. `omikomorebi-ctl skills` prints the state; the **Skills**
switch in Settings (`auto`/`off`) leaves `~/.agents/skills` alone when off. The
reply contract names the skills that are actually present, so the chat can use
Omarchy's knowledge and the triage workflow; when Mocchi is missing it offers
the Settings row once, instead of installing anything from a conversation.

