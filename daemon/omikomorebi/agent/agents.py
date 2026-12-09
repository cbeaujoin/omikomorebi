"""Omarchy's coding agents: which one is the default, and how to reach it.

The roster is the system menu's `setup.default.agent.*` section — the very
rows Omarchy shows when you pick its default agent — merged with the user's
menu extension, so an agent Omarchy adds later shows up here without an
update to this plugin. Omarchy 4.6 dropped that section; when the menu carries
no agent rows, `omarchy-default-agent`'s own catalogue is the roster instead.
A second overlay, `~/.config/omikomorebi/agents.json`
(app-launcher's format), can rename or shadow a row, or add rows of its own.

The machine's default is what `omarchy-default-agent` prints. Omi adopts it
once: while his `agent` setting is empty and a default is known, in the
roster, and actually installed, the first `resolve()` writes it into his own
config, after which Omi owns the choice — changing Omarchy's default no
longer moves him. A default that cannot run is never adopted: adopting it
would only move the failure to the first chat turn. No setting and no
usable default leaves Omi in the "pick one" state.

A daemon has no terminal, so an agent is only usable for the chat panel
when it has a non-interactive mode. The table below is the whole adapter
list: `headless` is the argv template (with `{prompt}`, or `{prompt_file}`
for an agent that reads the message from a file) that runs one prompt and
prints the answer, and `service` marks opencode, whose local service API can
drive a real session (see `agentchat`). Menu agents with neither are listed
in Settings but greyed out, and the chat's terminal button opens Omarchy's own
launcher so a TUI-only agent is never pretended to be drivable.

`INTERACTIVE_ONLY` is the reasoned half of that table: every menu agent
Omarchy can launch that this daemon cannot drive. `tests/test_agents.py`
checks that the menu and this file agree, so a new Omarchy agent fails the
suite instead of silently becoming a grey button nobody notices.
"""

from __future__ import annotations

import glob
import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from .. import config as configmod


@dataclass(frozen=True)
class Agent:
    id: str
    name: str
    # One-shot, non-interactive invocation. The message reaches the agent on
    # stdin at the `{prompt}` token, or through a file at `{prompt_file}`.
    headless: tuple[str, ...] | None = None
    # opencode runs a local service with a session API, which agentchat uses.
    service: bool = False
    # True for rows added (or shadowed) by the custom overlay file.
    custom: bool = False

    @property
    def drivable(self) -> bool:
        return self.service or self.headless is not None


# The unattended argv per known agent. `{prompt}` is a standalone token that
# agentchat replaces with stdin (or, for `{prompt_file}`, a private file):
# the chat text never goes into the process arguments. The table carries only
# the flags that make an agent non-interactive; approval-bypass flags live in
# ALLOW_ALL and are used only when the user turns "Ask before acting" off.
# An agent absent from the table is listed but greyed out.
CAPABILITIES: dict[str, tuple[str, ...] | None] = {
    "pi": ("pi", "-p", "{prompt}"),
    "omp": ("omp", "-p", "{prompt}"),
    # Omi keeps its own transcript and replays it, so a turn is not a session
    # to resume: without this each one leaves a ~250 KB transcript in
    # ~/.claude/projects and an entry in `claude --resume`.
    "claude": ("claude", "-p", "--no-session-persistence", "{prompt}"),
    "codex": ("codex", "exec", "{prompt}"),
    "grok": ("grok", "-p", "{prompt}"),
    "copilot": ("copilot", "{prompt}"),
    "crush": ("crush", "run", "{prompt}"),
    "cursor-agent": ("cursor-agent", "--print", "{prompt}"),
    "muse": ("muse", "exec", "--prompt-file", "{prompt_file}"),
}

# The unattended flags that let an agent act without asking. They are opt-in
# (`agent_ask` off): by default a headless run keeps the agent's own approval
# policy, so an unapproved tool call is denied rather than silently allowed.
ALLOW_ALL: dict[str, tuple[str, ...]] = {
    "pi": (),
    "omp": ("--auto-approve",),
    "claude": ("--permission-mode", "auto"),
    "codex": (),
    "grok": ("--permission-mode", "bypassPermissions"),
    "copilot": ("--allow-all-tools",),
    "crush": (),
    "cursor-agent": ("--yolo", "--trust"),
    "muse": ("--approval-mode", "never"),
}
# Driven through the local service API instead of an argv (see agentchat).
_SERVICE = {"opencode"}

# The drivable agents that have no approval step to keep: an empty ALLOW_ALL
# can mean "nothing to remove" (pi) as well as "already safe by default"
# (codex exec's read-only sandbox). These act without asking whatever
# "Ask before acting" says, so Settings must not present them as guarded.
NO_APPROVAL: dict[str, str] = {
    "pi": "no permission prompts; approval gates exist only as pi extensions",
}

# The menu agents with no unattended one-shot mode this daemon can drive.
# They are listed (and greyed) in Settings, and the chat's terminal button
# reaches them through Omarchy's launcher. The reason is for the next
# reader, not for the UI.
INTERACTIVE_ONLY: dict[str, str] = {
    "agy": "interactive TUI; Omarchy seeds it with --prompt-interactive",
    "amp": "interactive session; the one-shot --execute form is not a session",
    "devin": "interactive TUI seeded by a positional prompt",
    "dsh": "browser UI with no prompt option; Omarchy pastes it instead",
    "freebuff": "no starting prompt; Omarchy pastes it instead",
    "hermes": "TUI-only chat with its own gateway",
    "kilo": "interactive TUI (OpenCode's --prompt keeps the session open)",
    "kimi": "--prompt is print-only and cannot combine with --yolo",
    "mcode": "no no-approval flag; permissions belong to exec mode",
    "openclaw": "the gateway owns the TUI and its onboarding",
    "ori": "harness launcher; --prompt means one headless turn, not a session",
    "qwen": "interactive TUI seeded by --prompt-interactive",
}
# Omarchy's own migration moved commandcode and kiro-cli out of the platform
# ("no longer Omarchy's agents"), so they are not listed here any more. A
# machine still on an Omarchy release from before that migration (4.5.x) shows
# them in the menu; they stay grey there, like any agent without an adapter.
# They are named here so the live-menu test accepts them present or absent.
RETIRED_UPSTREAM: dict[str, str] = {
    "commandcode": "retired by Omarchy 4.6; 4.5 runs commandcode -- PROMPT",
    "kiro-cli": "retired by Omarchy 4.6; 4.5 runs kiro-cli chat -- PROMPT",
}


# ------------------------------------------------------------------ the menu


def menu_paths() -> tuple[Path, Path]:
    """The menu JSONC files, in merge order: system first, user on top.

    The same two files the shell's menu parses (Menu.qml): `$OMARCHY_PATH`
    locates the system one (falling back to the standard location), and the
    extension lives in the config home.
    """
    base = os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy"
    system = Path(base) / "default" / "omarchy" / "omarchy-menu.jsonc"
    config_home = os.environ.get("XDG_CONFIG_HOME")
    root = Path(config_home) if config_home else Path.home() / ".config"
    return (system, root / "omarchy" / "extensions" / "omarchy-menu.jsonc")


def overlay_path() -> Path:
    """The custom agent overlay, in app-launcher's agents.json format."""
    config_home = os.environ.get("XDG_CONFIG_HOME")
    root = Path(config_home) if config_home else Path.home() / ".config"
    return root / "omikomorebi" / "agents.json"


def _strip_jsonc(raw: str) -> str:
    """The shell's own JSONC rules (MenuModel.js): full-line `//` comments
    and a trailing comma before a closing bracket. Nothing else is touched."""
    text = re.sub(r"^\s*//[^\n]*(\n|$)", "", raw, flags=re.M)
    return re.sub(r",(\s*[}\]])", r"\1", text)


def _menu_rows(raw: str) -> dict[str, dict]:
    """One menu file as {dotted id: fields}; a broken file yields no rows."""
    try:
        data = json.loads(_strip_jsonc(raw))
    except ValueError:
        return {}
    if not isinstance(data, dict):
        return {}
    rows: dict[str, dict] = {}
    for key, value in data.items():
        if isinstance(value, dict):
            rows[str(key)] = dict(value)
    return rows


def _merged_menu() -> dict[str, dict]:
    """The system menu with the user extension merged on top.

    The shell's merge semantics: field-by-field override, first-seen order.
    """
    merged: dict[str, dict] = {}
    for path in menu_paths():
        try:
            raw = path.read_text()
        except OSError:
            continue
        for key, value in _menu_rows(raw).items():
            existing = merged.get(key)
            if existing is None:
                merged[key] = value
            else:
                existing.update(value)
    return merged


# --------------------------------------------------------------- the overlay

# The ids an overlay row may use: what an agent's command can be named with.
_CUSTOM_ID = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")


def _overlay_rows() -> list[dict]:
    """The custom overlay's rows, in file order; malformed rows are skipped.

    The file is app-launcher's agents.json: `{"version":1,"agents":[…]}`,
    a bare array works too, and each row is `{id, name?, command?}`.
    """
    try:
        data = json.loads(overlay_path().read_text())
    except (OSError, ValueError):
        return []
    if isinstance(data, dict):
        data = data.get("agents")
    if not isinstance(data, list):
        return []
    rows = []
    for row in data:
        if not isinstance(row, dict):
            continue
        agent_id = str(row.get("id") or "").strip()
        if not _CUSTOM_ID.match(agent_id):
            continue
        rows.append(row)
    return rows


def _from_menu(agent_id: str, label: str) -> Agent:
    return Agent(
        id=agent_id,
        name=str(label),
        headless=CAPABILITIES.get(agent_id),
        service=agent_id in _SERVICE,
    )


# Omarchy 4.6 dropped the menu's `setup.default.agent.*` section: the default
# agent lives in `omarchy-default-agent`, and that script's case statement is
# the only place left pairing a harness id with the label Omarchy shows. When
# the menu carries no agent rows, that script is the roster. `local` is a
# model recipe rather than an agent, so it is not one.
_AGENT_ROW = re.compile(r'agent="([^"]+)";\s*name="([^"]+)"')


def _default_agent_rows() -> list[tuple[str, str]]:
    """(id, label) pairs from `omarchy-default-agent`, in its own order."""
    path = shutil.which("omarchy-default-agent")
    if not path:
        return []
    try:
        source = Path(path).read_text(encoding="utf-8", errors="replace")
    except OSError:
        return []
    rows: list[tuple[str, str]] = []
    for agent_id, name in _AGENT_ROW.findall(source):
        if agent_id != "local":
            rows.append((agent_id, name))
    return rows


# ------------------------------------------------------------------- the list


def roster() -> list[Agent]:
    """Every agent Omi can be pointed at, in menu order, overlay merged in.

    The rows are the menu's `setup.default.agent.*` leaves — id and label,
    with whatever the user's extension overrides. Omarchy 4.6 dropped that
    section, so when the menu carries no agent rows the roster is
    `omarchy-default-agent`'s own catalogue instead. A custom overlay row that
    names an existing id shadows that row in place (a rename, or a new way
    to reach it); a new id is appended at the end.
    """
    menu = _merged_menu()
    agents: list[Agent] = []
    for key, row in menu.items():
        if not key.startswith("setup.default.agent."):
            continue
        label = row.get("label")
        if not label:
            continue
        if any(other.startswith(key + ".") for other in menu):
            continue  # a submenu, not an agent
        agent_id = key.rsplit(".", 1)[-1]
        agents.append(_from_menu(agent_id, label))
    if not agents:
        # Omarchy 4.6 has no agent menu section: its own catalogue is the
        # roster, in the order it lists them.
        for agent_id, label in _default_agent_rows():
            agents.append(_from_menu(agent_id, label))
    for row in _overlay_rows():
        agent_id = str(row.get("id") or "").strip()
        name = str(row.get("name") or "").strip()
        command = row.get("command")
        argv = (
            tuple(str(part) for part in command)
            if isinstance(command, (list, tuple)) and command
            else None
        )
        headless = (
            argv
            if argv and any(part.startswith("{prompt") for part in argv)
            else None
        )
        for index, existing in enumerate(agents):
            if existing.id != agent_id:
                continue
            agents[index] = Agent(
                id=agent_id,
                name=name or existing.name,
                # An explicit command redefines how Omi reaches the agent;
                # without one the built-in capability stands (a rename).
                headless=headless if argv is not None else existing.headless,
                service=existing.service if argv is None else False,
                custom=True,
            )
            break
        else:
            agents.append(
                Agent(
                    id=agent_id,
                    name=name or agent_id,
                    headless=headless,
                    custom=True,
                )
            )
    return agents


def get(agent_id: str) -> Agent | None:
    wanted = str(agent_id or "").strip()
    for agent in roster():
        if agent.id == wanted:
            return agent
    return None


def name(agent_id: str) -> str:
    agent = get(agent_id)
    return agent.name if agent else str(agent_id or "")


def headless(agent_id: str, ask: bool = True) -> tuple[str, ...] | None:
    """The unattended argv, with approval bypass only when the user opted out.

    `ask` mirrors the workspace's "Ask before acting" setting. Left on (the
    default), a headless run keeps the agent's own permission policy; turned
    off, the agent's allow-all flags are inserted before the prompt token.
    """
    agent = get(agent_id)
    if not agent or not agent.headless:
        return None
    spec = agent.headless
    if ask:
        return spec
    flags = ALLOW_ALL.get(agent.id, ())
    if not flags:
        return spec
    for index, part in enumerate(spec):
        if part.startswith("{prompt"):
            # `{prompt_file}` becomes a real argument, the value of the
            # option before it (`--prompt-file {prompt_file}`): the flags go
            # before that option, or it would take them as its value.
            # `{prompt}` is dropped from argv (the text goes on stdin), so
            # a `-p` before it is a mode switch, not an option with a value.
            if part == "{prompt_file}" and index > 0 and spec[index - 1].startswith("-"):
                index -= 1
            return spec[:index] + flags + spec[index:]
    return spec + flags


# ------------------------------------------------------------------- the default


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
    """The agent Omi should use: his own setting, else the system default.

    While the setting is empty and the machine has a default of its own
    that is in the roster and actually installed, the first resolve adopts
    it into Omi's config — once: after that Omi owns the choice, and
    changing Omarchy's default no longer moves him.

    An uninstalled default is deliberately not adopted. Omarchy lets a
    default be set before its install finishes (or after it was removed), and
    adopting that name would only dead-end the first chat turn; leaving the
    setting empty keeps the "pick one" path, where Settings can say which
    name is missing.
    """
    chosen = str(configured or "").strip()
    if chosen:
        return chosen
    system_default = default_agent()
    agent = get(system_default) if system_default else None
    if agent is None or not _installed(agent):
        return ""
    # The re-read narrows the race with a concurrent adoption (both would
    # write the same agent, but a lost update would hit the other fields).
    current = str(configmod.config().get("agent") or "").strip()
    if current:
        return current
    try:
        configmod.update({"agent": system_default})
    except OSError:
        pass
    return system_default


# -------------------------------------------------------------------- installed


def installed(agent_id: str) -> bool:
    """Whether the agent can actually run here, umbra-style.

    Omarchy puts an install-on-first-run stub in ~/.local/bin for every
    agent it offers; a real install lands earlier on PATH (mise), so PATH
    still resolving to a stub means the agent is not installed yet. Asking
    mise directly is correct too, but takes seconds per agent.
    """
    agent = get(agent_id)
    if agent is None:
        return False
    return _installed(agent)


def _installed(agent: Agent) -> bool:
    # The binary is what Omi would exec: the argv's first token, else the id.
    binary = agent.headless[0] if agent.headless else agent.id
    path = shutil.which(binary)
    if path is None:
        return False
    try:
        with open(path, "rb") as handle:
            shebang = handle.read(2)
    except OSError:
        return False
    if shebang != b"#!":
        return True  # a real binary (stubs are scripts)
    try:
        text = Path(path).read_text(errors="replace")
    except OSError:
        return False
    if re.search(r"^mise use -g", text, flags=re.M):
        return False  # an Omarchy first-run stub
    if re.search(r"^# Written by omarchy-install-", text, flags=re.M):
        installs = Path.home() / ".local" / "share" / "mise" / "installs"
        return bool(glob.glob(str(installs / f"*{binary}*")))
    return True


# ------------------------------------------------------------------- the list


def catalogue(configured: str = "") -> list[dict]:
    """The settings card's agent list, in roster order.

    `default` is the system default (what `omarchy-default-agent` prints —
    a display chip: Omi adopted it on first resolve and owns the choice
    since), `selected` is what Omi is set to use, `drivable` says
    whether a headless daemon can reach it at all, and `asks` whether
    "Ask before acting" means anything for it (see `NO_APPROVAL`).
    """
    system_default = default_agent()
    resolved = resolve(configured)
    rows = []
    for agent in roster():
        rows.append(
            {
                "id": agent.id,
                "name": agent.name,
                "installed": _installed(agent),
                "drivable": agent.drivable,
                # False when "Ask before acting" cannot hold for this agent.
                "asks": agent.id not in NO_APPROVAL,
                "default": agent.id == system_default,
                "selected": agent.id == resolved,
            }
        )
    return rows
