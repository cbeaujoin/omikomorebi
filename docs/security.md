# Security and privacy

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

