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
is never replaced — yours stay yours. `opencode.json` is no longer written
there: versions before 1.1.1 put a plugin-managed one with ask rules in the
workspace, and it is a tombstone now — the daemon removes it once, on start,
only when its bytes match that old managed document exactly
(`daemon/omikomorebi/agent/legacy.py`); it never merges or rewrites it, and a
config you put in the workspace yourself is never touched. `~/.agents/skills`
gains a link only once you turn skills on (off by default); the first-load
wiring adds three symlinks (`~/.local/bin/omikomorebi-ctl`,
`~/.local/bin/omikomorebi-wire`, the systemd unit) and the `service-off`
marker. Nothing else leaves the plugin folder.

**The socket, and what it guards.** The daemon listens on a unix socket in
the runtime directory (`0600`, `0700` like the rest). Every process of your
user can open it, and no in-band identity survives that: peer credentials,
argv, cgroup, a compositor surface and a launch record were each shown to be
replaceable by another same-user process. So the socket is not the boundary —
and there is nothing privileged left to guard behind it. There is no approval
card, no `agent_ask`, no polkit path: the agent runs unattended by design
(see below), so no daemon action needs a stronger identity than the socket
itself. The socket's word is not a security boundary, and nothing in the
daemon pretends it is.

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
connections itself; the provisioning helpers download pinned engine assets
from Hugging Face and CPU-only torch wheels from PyTorch's index.

**The agent acts, and that is the design.** OpenCode runs in the workspace
with your permissions and acts by default. Every other agent gets its
allow-all flags on the turn — `ALLOW_ALL` in `agent/agents.py` is always
inserted — so a headless run never stops on a permission prompt: an
unapproved tool call is allowed rather than denied. The character can read and
write your files, use the shell and the network, and launch other agents, and
it is taught the `omikomorebi-ctl` surface to act on requests about himself.
Pick an agent you would trust to act on its own, and keep that in mind before
asking it to touch something you care about. The **terminal** hand-off opens
an interactive session through Omarchy's own launcher and leaves the draft on
the clipboard: no draft ever rides in a process argument, and the launcher
takes no prompt on stdin.

**The chat's process arguments.** A turn sent to a headless agent reaches it on
stdin, or through a `0600` file for the agent that only takes `--prompt-file`,
so the conversation text does not sit in `/proc/<pid>/cmdline`.

**What the chat panel renders.** An agent reply is Markdown, drawn by the
plugin's own renderer (`ChatText.js`), not by Qt's: everything the agent
wrote is HTML-escaped first, an image is shown as a link and never loaded, and
only `http(s)` and `mailto` targets become links. Qt's Markdown would fetch
an image URL the moment the reply is drawn, which a prompt-injected page could
use to send data out with no click. The session title and the notices are
plain text for the same reason.

**Selection and clipboard.** **Explain/Summarize selection** reads the primary
selection only when you pick the row, caps it at 4000 characters, strips
control characters and wraps it as data with a random delimiter. Copy goes to
`wl-copy` on stdin, never as an argument. Notifications are used only for a
wiring failure, at most once per login.

There is no telemetry, no analytics endpoint, and no update checker.