"""Omarchy's coding agents: which one is the default, and how to reach it.

Omarchy keeps the default agent's name in `~/.config/omarchy/defaults/agent`
and prints it with `omarchy-default-agent`. The settings card offers that
default plus every agent Omarchy knows how to launch, so Omi follows the
machine's own choice instead of baking in one agent.

A daemon has no terminal, so an agent is only usable for the chat panel when
it has a non-interactive mode. The table below is the whole adapter list:
`headless` is the argv template (with `{prompt}`) that runs one prompt and
prints the answer, and `service` marks opencode, whose local service API can
drive a real session (see `agentchat`). Agents with neither are listed in
Settings but greyed out: Omi says why instead of pretending.
"""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    # One-shot, non-interactive invocation; `{prompt}` is the whole message.
    headless: tuple[str, ...] | None = None
    # opencode runs a local service with a session API, which agentchat uses.
    service: bool = False

    @property
    def drivable(self) -> bool:
        return self.service or self.headless is not None


# Omarchy's order (the default-agent menu). The flags mirror what Omarchy's
# own launcher passes for unattended runs, so an agent asked from the desktop
# never stops to wait for a terminal it does not have.
AGENTS: dict[str, Agent] = {
    "pi": Agent("pi", "Pi", ("pi", "-p", "{prompt}")),
    "omp": Agent("omp", "Oh My Pi", ("omp", "--auto-approve", "-p", "{prompt}")),
    "opencode": Agent("opencode", "OpenCode", service=True),
    "claude": Agent(
        "claude", "Claude Code",
        ("claude", "-p", "--permission-mode", "auto", "{prompt}"),
    ),
    "codex": Agent("codex", "Codex", ("codex", "exec", "{prompt}")),
    "grok": Agent(
        "grok", "Grok",
        ("grok", "--permission-mode", "bypassPermissions", "-p", "{prompt}"),
    ),
    "gemini": Agent("gemini", "Gemini", ("gemini", "--yolo", "-p", "{prompt}")),
    "openclaw": Agent("openclaw", "OpenClaw"),
    "hermes": Agent("hermes", "Hermes"),
    "copilot": Agent(
        "copilot", "GitHub Copilot", ("copilot", "--allow-all-tools", "-p", "{prompt}")
    ),
    "crush": Agent("crush", "Crush", ("crush", "run", "{prompt}")),
    "cursor-agent": Agent(
        "cursor-agent", "Cursor CLI",
        ("cursor-agent", "--print", "--yolo", "--trust", "{prompt}"),
    ),
    "muse": Agent(
        "muse", "Muse Code", ("muse", "exec", "--approval-mode", "never", "{prompt}")
    ),
}


def default_agent() -> str:
    """The agent Omarchy is set to launch, or "" when none is chosen."""
    try:
        result = subprocess.run(
            ["omarchy-default-agent"], capture_output=True, text=True, timeout=3
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    lines = (result.stdout or "").strip().splitlines()
    return lines[0].strip() if lines else ""


def resolve(configured: str = "") -> str:
    """The agent Omi should use: the setting, else the system default."""
    chosen = str(configured or "").strip()
    return chosen or default_agent()


def get(agent_id: str) -> Agent | None:
    return AGENTS.get(str(agent_id or "").strip())


def installed(agent_id: str) -> bool:
    return shutil.which(str(agent_id)) is not None


def headless(agent_id: str) -> tuple[str, ...] | None:
    agent = get(agent_id)
    return agent.headless if agent else None


def name(agent_id: str) -> str:
    agent = get(agent_id)
    return agent.name if agent else str(agent_id or "")


def catalogue(configured: str = "") -> list[dict]:
    """The settings card's agent list: every agent Omarchy knows, in its order.

    `default` is the system default (what `omarchy-default-agent` prints),
    `selected` is what Omi is set to use (the config value, else the default),
    and `drivable` says whether a headless daemon can reach it at all.
    """
    system_default = default_agent()
    resolved = resolve(configured)
    rows = []
    for agent in AGENTS.values():
        rows.append(
            {
                "id": agent.id,
                "name": agent.name,
                "installed": installed(agent.id),
                "drivable": agent.drivable,
                "default": agent.id == system_default,
                "selected": agent.id == resolved,
            }
        )
    return rows
