# Security and privacy

Omarchy shell plugins are **not sandboxed**: the QML runs inside the
long-lived `omarchy-shell` process, and the daemon is a user service. Both run
as you, with your files, and a compromised plugin is a compromised session.
It runs entirely as you — no elevated privileges, no extra group — and it asks
for no password.

**What it writes.** The daemon owns `~/.config/omikomorebi/config.json` and
`~/.local/state/omikomorebi/` (`state.json`, `chat.json`, the sleep/service
markers). `config.json`, `state.json` and `chat.json` are `0600` in `0700`
folders, and the journal gets the length of a hands-free command, never its
words. His own agent workspace (`~/.local/share/omikomorebi/agent` by
default) gets an `AGENTS.md` carrying the reply contract, and `CLAUDE.md` and
`GEMINI.md` alongside it. A workspace you chose yourself in Settings is never
given a file it did not already have, and a file without Omi's managed header
is never replaced — yours stay yours. `opencode.json` is written
there **only** when *ask before acting* is on, and only if you did not already
have one; turning it off removes exactly that file. `~/.agents/skills` gains a
link only once you turn skills on (off by default); the first-load wiring adds
three symlinks (`~/.local/bin/omikomorebi-ctl`, `~/.local/bin/omikomorebi-wire`,
the systemd unit) and the
`service-off` marker. Nothing else leaves the plugin folder.

**The socket, and what actually guards an approval.** The daemon listens on a
unix socket in the runtime directory (`0600`, `0700` like the rest). Every
process of your user can open it, and no in-band identity survives that: peer
credentials, argv, cgroup, a compositor surface and a launch record were each
shown to be replaceable by another same-user process. So the socket is not the
boundary. The **privileged actions** — allowing or always-allowing a card,
turning *ask before acting* off, picking an agent with no approval step — are
answered by **polkit**: the daemon asks the system's authority, the session's
authentication agent prompts *you* on **every allow** (the action is
`auth_self`, with no cached consent), and only `true` from polkit is accepted
(`daemon/omikomorebi/polkit.py`). Denying needs no prompt. An agent cannot
answer a polkit prompt for you, which is the property the socket could never
have.

That costs one root-installed action file,
`/usr/share/polkit-1/actions/io.github.cbeaujoin.omikomorebi.approve.policy`
(installed by you with `omikomorebi-wire polkit install`, never silently; the
daemon refuses an allow on a stale action, and the shell-load wiring says so),
and an authentication agent in the session (`hyprpolkitagent` or `polkit-gnome`;
Omarchy ships neither). Without them every allow is refused with the reason on
the card, and denying still works.

A headless agent's own prompt is a separate socket line, bound to the per-run
token its MCP server is started with.

**Microphone.** The mic opens only for a turn you started: the bar/menu listen
action, the composer's mic button, the wizard, or *always listen* when you
turned it on. Captured audio is 16 kHz PCM handed to local `voxtype` (or a
local `whisper`). It leaves the machine only if you set both
`WHISPER_API_BASE` and `WHISPER_API_KEY` in the daemon's environment: then,
when no local transcriber is available, the clip is posted to that endpoint's
`/audio/transcriptions`. Voice output is local piper, Kokoro-ONNX or Pocket TTS.

**What leaves the machine.** The text of a turn goes to whichever agent and
model you configured — that agent's own network calls and terms — or, for the
no-agent brain, the OpenAI-compatible endpoint you configure. Apart from that
endpoint and the opt-in `WHISPER_API_BASE` above, the daemon opens no network
connections itself; the provisioning helpers download pinned engine
assets from Hugging Face and CPU-only torch wheels from PyTorch's index.

**Permissions.** OpenCode runs in the workspace with your permissions; *ask
before acting* adds the plugin's ask rules there. The same setting governs the
headless adapters: by default none of their allow-all flags (`--auto-approve`,
`--permission-mode auto`, `--allow-all-tools`, `--yolo`, `bypassPermissions`,
`--approval-mode never` — `ALLOW_ALL` in `agent/agents.py`) are passed, so a
headless agent keeps its own approval policy and an unapproved tool call is
denied. For Claude the plugin also passes `--permission-prompt-tool` with a
small stdio MCP server (`daemon/omikomorebi/agent/approve_mcp.py`), so its
requests land on the chat card instead of being denied outright; only a
running turn can raise a card, and an unanswered one is a denial. Only turning
ask-before-acting off adds the allow-all flags, which is also when a daemon with
no terminal to answer a prompt would otherwise stall. An agent with no approval
step of its own has nothing to keep: `pi` runs its tools without asking
whatever the setting says (`NO_APPROVAL` in `agent/agents.py`), and Settings
says so under the switch. Only the Settings card can turn it off:
`omikomorebi-ctl config set agent_ask false`, the CLI the agent itself is
taught to use, is refused. Picking an agent with no approval step is refused
from ctl for the same reason: it would reach that end state without touching
the switch. Keep that in
mind before asking a headless agent to touch something you care about. The
**terminal** hand-off opens an empty interactive session and leaves the draft
on the clipboard: `omarchy agent prompt` would put the draft in an argument and
pre-approve it whatever ask-before-acting says, and the launcher takes no
prompt on stdin.

**The chat's process arguments.** A turn sent to a headless agent reaches it on
stdin, or through a `0600` file for the agent that only takes `--prompt-file`,
so the conversation text does not sit in `/proc/<pid>/cmdline`.

**What the chat panel renders.** An agent reply is Markdown, drawn by the
plugin's own renderer (`ChatText.js`), not by Qt's: everything the agent
wrote is HTML-escaped first, an image is shown as a link and never loaded, and
only `http(s)` and `mailto` targets become links. Qt's Markdown would fetch
an image URL the moment the reply is drawn, which a prompt-injected page could
use to send data out with no click. The session title, the notices and the
permission cards are plain text for the same reason.

**Selection and clipboard.** **Explain/Summarize selection** reads the primary
selection only when you pick the row, caps it at 4000 characters, strips
control characters and wraps it as data with a random delimiter. Copy goes to
`wl-copy` on stdin, never as an argument. Notifications are used only for a
wiring failure, at most once per login.

There is no telemetry, no analytics endpoint, and no update checker.

