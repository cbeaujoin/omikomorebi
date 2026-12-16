"""Omi's own conversation with the machine's agent.

The chat panel is Omi's *own* session, never the one the user is working in:

  * opencode — its local service API (`~/.local/state/opencode/service.json`)
    creates and drives a real session. Omi asks for one titled "Omi" in its
    own folder (`agent_dir`) and remembers the id, so the panel shows that
    session's transcript with its tool steps and busy state — and the same
    session is visible in opencode's own list for that project.
  * every other agent — Omarchy agents are terminal programs, so Omi runs the
    agent's non-interactive mode in the same folder, with the recent turns as
    context, and keeps its own transcript in
    `$XDG_STATE_HOME/omikomorebi/chat.json`.

The agent itself is a setting (`agent` in the config). An empty setting is
"not chosen yet": while the machine has a default of its own, Omi adopts it
into his config once (see `agents.resolve`) and owns the choice since —
changing Omarchy's default afterwards no longer moves him. Switching agents
starts a fresh transcript; nothing leaks from one agent to another.
"""

from __future__ import annotations

import base64
import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

from . import agents, contract, skills
from .. import config, omarchy, private
from ..desktop import avatars

SERVICE = "~/.local/state/opencode/service.json"
TIMEOUT = 4.0
RUN_TIMEOUT = 240  # a headless agent answering a chat message
WAIT_INTERVAL = 0.5  # how often a waiting ask checks the session
ASK_TIMEOUT = 300.0  # a voice turn waiting for its answer
CONTEXT_TURNS = 8
CONTEXT_CHARS = 1200
MAX_REPLY = 12000
MAX_MESSAGES = 80

# OpenCode's permission ids are `per…`; decisions are its own three words.
PERMISSION_ID = re.compile(r"^per[A-Za-z0-9_-]{1,128}$")
PERMISSION_DECISIONS = {"once", "always", "reject"}
PERMISSION_ACTIONS = {
    "bash": "Run a command",
    "shell": "Run a command",
    "execute": "Run code",
    "edit": "Edit a file",
    "write": "Write a file",
    "read": "Read a file",
    "webfetch": "Open a web page",
    "websearch": "Search the web",
    "codesearch": "Search code online",
    "grep": "Search the files",
    "task": "Start another agent",
    "subagent": "Start another agent",
    "skill": "Use a skill",
    "external_directory": "Work outside the workspace",
}


# --------------------------------------------------------------------- state


def _state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "omikomorebi" / "chat.json"


def _load() -> dict:
    try:
        data = json.loads(_state_path().read_text())
    except (OSError, ValueError):
        data = {}
    if not isinstance(data, dict):
        data = {}
    data.setdefault("agent", "")
    data.setdefault("session", "")
    data.setdefault("messages", [])
    data.setdefault("instructed", "")
    return data


def _save(state: dict) -> None:
    # The transcript is the most private file the plugin keeps: 0600.
    private.write_text(_state_path(), json.dumps(state, indent=1) + "\n")


INSTRUCTIONS_PATH = Path(__file__).with_name("instructions.md")
FALLBACK_INSTRUCTIONS = (
    "Answer directly; never ask questions or use the question tool. Reply "
    'with exactly one JSON object: {"detail": ..., "bubble": ..., "say": ..., '
    '"expression": ..., "mood": ...}.'
)

try:
    INSTRUCTIONS = INSTRUCTIONS_PATH.read_text(encoding="utf-8").strip() + "\n"
except OSError as error:  # a stripped install must still work
    print(f"omikomorebi: cannot read instructions.md ({error})", flush=True)
    INSTRUCTIONS = FALLBACK_INSTRUCTIONS + "\n"


def character_name() -> str:
    """The active character's display name, or a neutral fallback."""
    try:
        avatar = str(config.config().get("avatar") or "")
        name = str((avatars.app(avatar) or {}).get("name") or "")
        return name or "the companion"
    except Exception:  # noqa: BLE001 - a face name must never break a turn
        return "the companion"


def reply_language() -> str:
    """Omi's reply language as a display name ("Français"), or "" to match."""
    return str(config.config().get("language") or "").strip()


def instructions() -> str:
    """The contract with the active character's name and skills filled in."""
    language = reply_language()
    line = (
        f"Always answer in {language}, whatever language the request is in."
        if language
        else "Answer in the user's language: read the request and match it."
    )
    text = INSTRUCTIONS.replace("{{character}}", character_name())
    text = text.replace("{{language}}", line)
    try:
        block = skills.context()
    except Exception as error:  # noqa: BLE001 - a skill must never break a turn
        print(f"omikomorebi: cannot describe the skills ({error})", flush=True)
        block = ""
    text = text.replace("{{skills}}", block)
    try:
        desktop = omarchy.context()
    except Exception:  # noqa: BLE001 - the desktop block must never break a turn
        desktop = ""
    return text.replace("{{omarchy}}", desktop).strip() + "\n"

INSTRUCTION_FILES = ("AGENTS.md", "CLAUDE.md", "GEMINI.md")
MANAGED_MARKER = "<!-- Managed by omikomorebi"

PROTOCOL_START = "[[omikomorebi companion protocol]]"
PROTOCOL_END = "[[/omikomorebi companion protocol]]"


def _with_protocol(text: str) -> str:
    """The first turn of a session carries the contract inline.

    OpenCode caches a project's instructions when the project is first seen,
    so an existing workspace may never pick up a newly written AGENTS.md.
    Repeating the contract in the first user turn makes it reliable; the
    panel strips it (see `_display_user`).
    """
    return (PROTOCOL_START + "\n" + instructions().strip() + "\n"
            + PROTOCOL_END + "\n\n" + text)


def _display_user(text: str) -> str:
    # Older inline contracts (and manual tests) carried the managed header
    # without the end marker; keep them out of the panel too.
    marker = "\n\nUser: "
    if PROTOCOL_END in text:
        text = text.split(PROTOCOL_END, 1)[1].strip()
    elif text.startswith("<!-- Managed by omikomorebi") and marker in text:
        text = text.split(marker, 1)[1].strip()
    return text


def _display_text(text: str) -> str:
    envelope = contract.envelope(text)
    if envelope is not None:
        return str(envelope.get("detail") or envelope.get("bubble") or text).strip()
    return text


def _ensure_instructions(directory: Path) -> None:
    """Put the output contract where the selected agent can read it.

    OpenCode and Codex read `AGENTS.md`; Claude reads `CLAUDE.md`; Gemini
    reads `GEMINI.md`. The default workspace is Omi's own folder, so all three
    are written there; a user-chosen workspace only gets a file that already
    carries our managed marker. A foreign file, or a symlink, is never
    replaced, and a user-chosen folder never gains a file it did not have.
    """
    body = instructions()
    owned = _is_owned_workspace(directory)
    for name in INSTRUCTION_FILES:
        path = directory / name
        if path.is_symlink():
            continue
        try:
            existing = path.read_text(encoding="utf-8")
        except FileNotFoundError:
            existing = None
        except OSError:
            continue
        if existing is None:
            if not owned:
                continue
        elif existing == body:
            continue
        elif not existing.startswith(MANAGED_MARKER):
            continue
        try:
            path.write_text(body, encoding="utf-8")
        except OSError as error:
            print(f"omikomorebi: cannot write {name} ({error})", flush=True)


def _is_owned_workspace(directory: Path) -> bool:
    """Whether `directory` is Omi's own folder rather than one the user chose."""
    default = Path(str(config.DEFAULTS.get("agent_dir") or ""))
    try:
        return directory.resolve() == default.expanduser().resolve()
    except OSError:
        return False


def agent_dir() -> Path:
    """Where Omi's agent session lives: a folder of its own, created lazily."""
    raw = str(config.config().get("agent_dir") or "").strip()
    path = Path(os.path.expanduser(raw)) if raw else (
        Path.home() / ".local/share/omikomorebi/agent"
    )
    path.mkdir(parents=True, exist_ok=True)
    _ensure_instructions(path)
    return path


def selected_agent() -> str:
    return agents.resolve(str(config.config().get("agent") or ""))


# A headless run owns its agent for the duration: one message at a time, so
# two prompts cannot interleave in the transcript.
_LOCK = threading.Lock()
# Headless runs are one per agent, killable while they work: the Stop button
# sets the event and the watcher kills the process. OpenCode is stopped
# through its own interrupt route instead.
_BUSY: dict[str, bool] = {}
_PROCS: dict[str, subprocess.Popen] = {}
_CANCEL: dict[str, threading.Event] = {}
# Seconds each live run spent waiting for the user to answer a card: the run's
# own limit covers work, not a screensaver nobody is sitting in front of.
_WAITED: dict[str, float] = {}
# The requests this daemon answered, briefly. A click that lands after its
# request timed out (or after the run ended) still clears the row quietly; an
# id the daemon never issued is refused, so an answer names a real request.
_RESOLVED: dict[str, float] = {}
RESOLVED_TTL = 600.0
_RESOLVED_MAX = 32
# The token a run hands its MCP server: a request is answered by the turn that
# asked, not by another process of the same user that found the socket.
_RUN_TOKEN: dict[str, str] = {}


# ------------------------------------------------- headless approval (Claude)

# Agents whose headless mode can hand a permission prompt to an MCP tool.
# With "Ask before acting" on, their requests show on the same chat card as
# OpenCode's instead of being denied outright (approve_mcp.py is the tool).
APPROVAL_AGENTS = {"claude"}
APPROVE_TOOL = "mcp__omikomorebi__approve"
APPROVE_SCRIPT = Path(__file__).with_name("approve_mcp.py")
# How long a request waits for Allow/Deny before it is denied. Below
# RUN_TIMEOUT, so an unanswered card ends as a denial the agent can report,
# not as a killed run.
PERMISSION_TIMEOUT = 180.0
LOCAL_PERMISSION_ID = re.compile(r"^omi[0-9a-f]{16}$")
# Pending requests by id, and the "always" answers per agent for this
# conversation (cleared by reset): the tool, plus the exact command for Bash.
_PENDING: dict[str, dict] = {}
_ALWAYS: dict[str, set[str]] = {}


def _approval_flags(agent_id: str, token: str = "") -> tuple[str, ...]:
    """The argv that routes the agent's permission prompts to Omi's card."""
    if agent_id not in APPROVAL_AGENTS:
        return ()
    # Imported here: server imports this module.
    from ..server import socket_path

    args = [str(APPROVE_SCRIPT), "--socket", str(socket_path())]
    if token:
        args += ["--token", token]
    server = {"type": "stdio", "command": sys.executable, "args": args}
    return (
        "--permission-prompt-tool", APPROVE_TOOL,
        "--mcp-config", json.dumps({"mcpServers": {"omikomorebi": server}}),
    )


# The fields that say *what* a tool acts on. "Always" pins one of these, so an
# answer about one file, command or page never widens to the whole tool.
_ALWAYS_TARGETS = ("command", "file_path", "notebook_path", "url", "query",
                   "pattern")
_ALWAYS_SCOPE = {
    "command": "this command", "file_path": "this file",
    "notebook_path": "this notebook", "url": "this page",
    "query": "this search", "pattern": "this pattern",
}
# One card's worth of request. What does not fit is named, never dropped.
DETAIL_LIMIT = 900
_DETAIL_ORDER = ("command", "file_path", "notebook_path", "url", "query",
                 "pattern", "description", "prompt", "content")


def _always_key(tool: str, tool_input: dict) -> str:
    """What an "always" answer pins: the tool's target, or the exact request.

    The tool name alone extended one answer to every later use of that tool (a
    marketplace review called it out): "always" on a Write to one file must not
    allow writing any file for the rest of the conversation.
    """
    for key in _ALWAYS_TARGETS:
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return f"{tool}\0{key}\0{value.strip()}"
    return tool + "\0" + json.dumps(tool_input, sort_keys=True, ensure_ascii=False)


def _always_scope(tool_input: dict) -> str:
    """The words the card prints for what an "always" answer would pin."""
    for key in _ALWAYS_TARGETS:
        value = tool_input.get(key)
        if isinstance(value, str) and value.strip():
            return _ALWAYS_SCOPE[key]
    return "this exact request"


def _describe(tool: str, tool_input: dict) -> tuple[str, str]:
    """A card title and detail for one Claude tool call.

    Every argument is on the card: only the first field used to be, so a Write
    card showed the path and hid the content it was about to write. The detail
    is bounded, and what does not fit is named rather than silently dropped —
    the card authorizes the whole request, so it has to say when it is showing
    less than that.
    """
    titles = {
        "Bash": "Run a command", "Write": "Write a file", "Edit": "Edit a file",
        "MultiEdit": "Edit a file", "NotebookEdit": "Edit a notebook",
        "WebFetch": "Open a web page", "WebSearch": "Search the web",
        "Read": "Read a file", "Task": "Start another agent", "Agent": "Start another agent",
    }
    title = titles.get(tool, f"Use {tool}" if tool else "Continue")
    values = [
        (key, str(value).strip())
        for key, value in tool_input.items()
        if isinstance(value, str) and str(value).strip()
    ]
    values.sort(key=lambda item: (
        _DETAIL_ORDER.index(item[0]) if item[0] in _DETAIL_ORDER
        else len(_DETAIL_ORDER), item[0]
    ))
    lines: list[str] = []
    used = 0
    shown = 0
    for key, value in values:
        room = DETAIL_LIMIT - used
        if room <= 32:
            break
        text = f"{key}: {value}"
        if len(text) > room:
            text = text[:room - 2].rstrip() + " …"
        lines.append(text)
        used += len(text) + 1
        shown += 1
    hidden = len(tool_input) - shown
    if hidden > 0:
        lines.append(f"… {hidden} more argument{'s' if hidden > 1 else ''} not shown")
    if not lines:
        return title[:200], json.dumps(tool_input, ensure_ascii=False)[:300]
    return title[:200], "\n".join(lines)[:DETAIL_LIMIT]


def request_permission(tool: str, tool_input: dict, timeout: float | None = None,
                       token: str = "") -> dict:
    """Show one headless permission request on the card; wait for the answer.

    Returns Claude's permission-prompt shape: `{"behavior": "allow",
    "updatedInput": …}` or `{"behavior": "deny", "message": …}`. Only a
    running headless turn can ask, and only the turn whose token the request
    carries: another process of the same user that found the socket gets no
    card and no answer. A run started without a token (the in-process path, a
    test) accepts a token-less request.
    """
    tool = str(tool or "")
    tool_input = tool_input if isinstance(tool_input, dict) else {}
    with _LOCK:
        running = [agent_id for agent_id in _PROCS if agent_id in APPROVAL_AGENTS]
        if token:
            running = [agent_id for agent_id in running
                       if _RUN_TOKEN.get(agent_id) == token]
        else:
            running = [agent_id for agent_id in running if not _RUN_TOKEN.get(agent_id)]
        if not running:
            return {"behavior": "deny", "message": "no companion turn is running"}
        agent_id = running[0]
        if _always_key(tool, tool_input) in _ALWAYS.get(agent_id, set()):
            return {"behavior": "allow", "updatedInput": tool_input}
        request_id = "omi" + os.urandom(8).hex()
        title, detail = _describe(tool, tool_input)
        entry = {
            "agent": agent_id, "tool": tool, "input": tool_input,
            "title": title, "detail": detail, "scope": _always_scope(tool_input),
            "event": threading.Event(), "decision": "",
        }
        _PENDING[request_id] = entry
    waited_from = time.monotonic()
    try:
        answered = entry["event"].wait(PERMISSION_TIMEOUT if timeout is None else timeout)
    finally:
        waited = time.monotonic() - waited_from
        with _LOCK:
            _PENDING.pop(request_id, None)
            # Remember it for a click that lands late, and keep the memory
            # bounded: the daemon runs for weeks.
            _RESOLVED.pop(request_id, None)
            _RESOLVED[request_id] = time.monotonic()
            while len(_RESOLVED) > _RESOLVED_MAX:
                _RESOLVED.pop(next(iter(_RESOLVED)))
            # The run's deadline is pushed back by exactly this much.
            _WAITED[agent_id] = _WAITED.get(agent_id, 0.0) + waited
    decision = entry["decision"] if answered else ""
    if decision in {"once", "always"}:
        if decision == "always":
            with _LOCK:
                _ALWAYS.setdefault(agent_id, set()).add(_always_key(tool, tool_input))
        return {"behavior": "allow", "updatedInput": tool_input}
    if not answered:
        return {"behavior": "deny", "message": "the user did not answer in time"}
    return {"behavior": "deny", "message": "the user denied this"}


def _local_permissions(agent_id: str) -> list[dict]:
    with _LOCK:
        rows = [
            {"id": request_id, "title": entry["title"], "detail": entry["detail"],
             "scope": entry["scope"]}
            for request_id, entry in _PENDING.items()
            if entry["agent"] == agent_id and not entry["event"].is_set()
        ]
    return rows[:4]


def _settle_pending(agent_id: str | None = None, decision: str = "reject") -> None:
    """Answer every open request (of one agent): a stopped run asks nothing."""
    with _LOCK:
        for entry in _PENDING.values():
            if agent_id is None or entry["agent"] == agent_id:
                entry["decision"] = decision
                entry["event"].set()


# ------------------------------------------------------------------ the reply


def _unsupported(agent_id: str) -> str:
    if not agent_id:
        return ("no agent is set yet: pick one in Settings under Chat agent, "
                "or choose Omarchy's default agent")
    agent = agents.get(agent_id)
    if agent is None:
        return f"unknown agent {agent_id!r}: pick one in Settings"
    if not agents.installed(agent_id):
        return (f"{agent.name} is not installed: install it from Omarchy's "
                f"agent menu, or pick another agent in Settings")
    if not agent.drivable:
        return (f"{agent.name} runs in a terminal: use the chat's terminal "
                f"button to hand the text to Omarchy's default agent, or pick "
                f"another agent in Settings")
    return ""


def _shape(session: dict, busy: bool, messages: list[dict], permissions: list[dict] | None = None) -> dict:
    return {
        "ok": True,
        "chat": True,
        "session": session,
        "busy": busy,
        # What the session is waiting on: OpenCode's own requests, or a
        # headless agent's through its MCP approval tool (Claude). Empty for
        # the other headless agents, which run one prompt to completion.
        "permissions": permissions or [],
        "messages": [
            {
                "role": m.get("role"),
                "text": m.get("text"),
                "raw": m.get("raw", m.get("text")),
                "id": m.get("id"),
                # Show as written, not as Markdown (an error, not an answer).
                "plain": bool(m.get("plain")),
            }
            for m in messages
        ],
    }


# --------------------------------------------------------------- opencode API


def _endpoint() -> tuple[str, str] | None:
    try:
        with open(os.path.expanduser(SERVICE), encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError):
        return None
    url = str(data.get("url") or "").rstrip("/")
    password = str(data.get("password") or "")
    if not url or not password:
        return None
    return url, password


def _request(path: str, payload: dict | None = None) -> object:
    endpoint = _endpoint()
    if endpoint is None:
        raise RuntimeError("opencode is not running")
    url, password = endpoint
    token = base64.b64encode(("opencode:" + password).encode()).decode()
    data = None
    headers = {"Authorization": "Basic " + token, "Accept": "application/json"}
    if payload is not None:
        data = json.dumps(payload).encode()
        headers["Content-Type"] = "application/json"
    request = urllib.request.Request(
        url + path, data=data, headers=headers, method="POST" if data else "GET"
    )
    try:
        with urllib.request.urlopen(request, timeout=TIMEOUT) as response:
            body = response.read().decode() or "null"
    except urllib.error.HTTPError as error:
        detail = ""
        try:
            detail = error.read().decode()[:200]
        except OSError:
            pass
        raise RuntimeError(f"opencode API {error.code}: {detail or error.reason}") from error
    except (urllib.error.URLError, TimeoutError, OSError) as error:
        raise RuntimeError(f"cannot reach opencode: {error}") from error
    try:
        return json.loads(body)
    except ValueError as error:
        raise RuntimeError("opencode returned something that is not JSON") from error


def _payload_data(reply: object) -> object:
    return reply.get("data") if isinstance(reply, dict) else None


def _session_id(info: object) -> str:
    if isinstance(info, dict):
        return str(info.get("id") or "")
    return ""


def _opencode_session(directory: Path) -> tuple[str, dict]:
    """Omi's session: the remembered one, recreated if opencode lost it."""
    state = _load()
    remembered = str(state.get("session") or "")
    if state.get("agent") == "opencode" and remembered:
        try:
            info = _payload_data(_request(f"/api/session/{remembered}"))
        except RuntimeError:
            info = None
        if _session_id(info):
            where = str((info.get("location") or {}).get("directory") or "")
            if where and os.path.abspath(where) != os.path.abspath(str(directory)):
                # The workspace setting moved: take the session with it.
                _request(
                    f"/api/session/{remembered}/move", {"directory": str(directory)}
                )
                info["location"] = {"directory": str(directory)}
            return remembered, info

    info = _payload_data(
        _request(
            "/api/session",
            {"title": character_name(), "location": {"directory": str(directory)}},
        )
    )
    session_id = _session_id(info)
    if not session_id:
        raise RuntimeError("opencode did not return a session id")
    state.update({"agent": "opencode", "session": session_id, "messages": []})
    _save(state)
    return session_id, info if isinstance(info, dict) else {}


# The daemon keeps the last transcript it showed. Fetches are reconciled into
# it by message id: polls ask only for the newest handful (the API sends whole
# tool steps, so a wide poll would move megabytes per second), while opening
# the panel pays once for a deep page. A session switch starts over.
_CACHE: dict = {"session": None, "messages": []}


def _raw_text(message: dict) -> str:
    """The message's own text, before any display shaping."""
    if message.get("type") == "user":
        return str(message.get("text") or "").strip()
    if message.get("type") != "assistant":
        return ""
    parts = []
    for part in message.get("content") or []:
        if part.get("type") == "text" and part.get("text"):
            parts.append(str(part["text"]).strip())
    return "\n\n".join(part for part in parts if part)


def _message_text(message: dict) -> str:
    """One transcript row: the user's words, or the agent's full detail."""
    raw = _raw_text(message)
    if message.get("type") == "user":
        return _display_user(raw)
    return _display_text(raw)


def _absorb(rows: list[dict]) -> list[dict]:
    known = {m["id"]: m for m in _CACHE["messages"]}
    for message in reversed(rows):
        raw = _raw_text(message)
        text = _message_text(message)
        if not text:
            continue
        if len(text) > 4000:
            text = text[:4000].rstrip() + " …"
        known[str(message.get("id"))] = {
            "id": str(message.get("id")),
            "role": message.get("type"),
            "text": text,
            "raw": raw,
            "created": int((message.get("time") or {}).get("created") or 0),
        }
    merged = sorted(known.values(), key=lambda m: m["created"])
    _CACHE["messages"] = merged[-MAX_MESSAGES:]
    return _CACHE["messages"]


def _opencode_history(limit: int, full: bool) -> dict:
    directory = agent_dir()
    session_id, info = _opencode_session(directory)
    if _CACHE["session"] != session_id:
        _CACHE["session"] = session_id
        _CACHE["messages"] = []
        full = True
    page = 200 if full else 12
    reply = _request(f"/api/session/{session_id}/message?limit={page}&order=desc")
    rows = _payload_data(reply)
    messages = _absorb(rows if isinstance(rows, list) else [])
    times = (info.get("time") if isinstance(info, dict) else {}) or {}
    busy = int(times.get("busy") or 0) > int(times.get("idle") or 0)
    session = {
        "id": session_id,
        "title": str((info or {}).get("title") or character_name()),
        "agent": str((info or {}).get("agent") or ""),
    }
    return _shape(session, busy, messages[-limit:], _permissions(session_id))


def session_id() -> str:
    """The remembered session id, or "" when there is none."""
    return str(_load().get("session") or "")


def watch() -> dict:
    """One cheap probe: is the session busy, and what is it waiting on?

    Deliberately lighter than `history()`: no transcript is fetched, so the
    daemon can call it every couple of seconds without paying for a page of
    messages. Only OpenCode parks on a permission request, so every other
    agent reports off and the watcher idles.
    """
    agent_id = selected_agent()
    if agent_id != "opencode":
        # Headless agents park on no permission, but they do run: the busy
        # slot is the run. Without this the watcher never sees their turn end
        # and their reply never reaches the bubble. Claude asks through its
        # MCP tool (approve_mcp.py): those requests are the pending list, so
        # the bar cue, the bubble hold and the notification fire for it too.
        pending = _local_permissions(agent_id) if agent_id in APPROVAL_AGENTS else []
        return {"ok": True, "busy": bool(_BUSY.get(agent_id)), "permissions": pending}
    try:
        session_id, info = _opencode_session(agent_dir())
        times = (info.get("time") if isinstance(info, dict) else {}) or {}
        busy = int(times.get("busy") or 0) > int(times.get("idle") or 0)
        return {"ok": True, "busy": busy, "permissions": _permissions(session_id)}
    except Exception:  # noqa: BLE001 - the agent service is optional
        return {"ok": False}


def _permissions(session_id: str) -> list[dict]:
    """Pending permission requests, shaped for the panel.

    A failure here is never fatal: the transcript still loads, and a request
    that cannot be read simply does not show. The panel is one place to
    answer; OpenCode's own TUI can answer the same request.
    """
    try:
        reply = _request(f"/api/session/{session_id}/permission")
    except RuntimeError:
        return []
    rows = _payload_data(reply)
    if not isinstance(rows, list):
        return []
    shaped = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        request_id = str(row.get("id") or "")
        if not PERMISSION_ID.match(request_id):
            continue
        action = str(row.get("action") or "")
        title = str(row.get("message") or "").strip()
        if not title:
            title = PERMISSION_ACTIONS.get(action, action or "Continue")
        resources = [
            str(item) for item in (row.get("resources") or []) if str(item).strip()
        ]
        detail = "\n".join(resources[:3])
        if len(resources) > 3:
            detail += f"\n… and {len(resources) - 3} more"
        if len(detail) > 600:
            detail = detail[:600].rstrip() + " …"
        shaped.append({
            "id": request_id,
            "title": title[:200],
            "detail": detail,
        })
    return shaped[:4]


def reply_permission(request_id: str, decision: str) -> dict:
    """Answer one pending request: once, always, or reject."""
    if LOCAL_PERMISSION_ID.match(str(request_id or "")):
        # A headless agent's request (see request_permission).
        if decision not in PERMISSION_DECISIONS:
            return {"ok": False, "chat": True, "error": "unknown permission decision"}
        with _LOCK:
            entry = _PENDING.get(request_id)
            if entry is not None:
                entry["decision"] = decision
                entry["event"].set()
                agent_id = entry["agent"]
        if entry is None:
            # A decision names a request this daemon issued. One it issued and
            # has since answered, timed out or settled still resolves quietly
            # (that is a click landing late, not a failure); one it never
            # issued is refused, so a made-up id cannot be answered at all.
            with _LOCK:
                resolved_at = _RESOLVED.get(request_id)
            if resolved_at is None or time.monotonic() - resolved_at > RESOLVED_TTL:
                return {"ok": False, "chat": True,
                        "error": "unknown permission request"}
            return {
                "ok": True,
                "chat": True,
                "resolved": True,
                "permissions": _local_permissions(selected_agent()),
            }
        return {
            "ok": True,
            "chat": True,
            "permission": {"id": request_id, "decision": decision},
            # The panel drops a resolved row from this list at once, instead
            # of leaving it clickable until the next poll.
            "permissions": _local_permissions(agent_id),
        }
    if selected_agent() != "opencode":
        return {
            "ok": False,
            "chat": True,
            "error": "permission requests are only available for opencode",
        }
    if not PERMISSION_ID.match(str(request_id or "")):
        return {"ok": False, "chat": True, "error": "unknown permission request"}
    if decision not in PERMISSION_DECISIONS:
        return {"ok": False, "chat": True, "error": "unknown permission decision"}
    session_id = ""
    try:
        session_id, _ = _opencode_session(agent_dir())
        _request(
            f"/api/session/{session_id}/permission/{request_id}/reply",
            {"decision": decision},
        )
    except RuntimeError as error:
        if "PermissionNotFound" not in str(error):
            return {"ok": False, "chat": True, "error": str(error)}
        # The request is gone by the time it is clicked: answered in the TUI,
        # answered twice, or expired. That is an answer, not a failure — so
        # report the list that remains and let the row leave the panel.
        return {
            "ok": True,
            "chat": True,
            "resolved": True,
            "permissions": _safe_permissions(session_id),
        }
    return {
        "ok": True,
        "chat": True,
        "permission": {"id": request_id, "decision": decision},
        # The panel drops a resolved row from this list at once, instead of
        # leaving it clickable until the next poll.
        "permissions": _safe_permissions(session_id),
    }


def _safe_permissions(session_id: str) -> list[dict]:
    """The pending list, or empty when the service cannot be reached."""
    try:
        return _permissions(session_id)
    except RuntimeError:
        return []


def _opencode_send(text: str) -> dict:
    session_id, _ = _opencode_session(agent_dir())
    state = _load()
    # The contract is sent once per session — and again when the reply language
    # changed, because it is part of that contract: a session told to answer in
    # English stays English until it is told otherwise.
    language = reply_language()
    prefix = (
        state.get("instructed") != session_id
        or str(state.get("language") or "") != language
    )
    payload = _with_protocol(text) if prefix else text
    _request(f"/api/session/{session_id}/prompt", {"text": payload})
    if prefix:
        state["instructed"] = session_id
        state["language"] = language
        _save(state)
    return {"ok": True, "chat": True, "sent": True, "session": session_id}


# ------------------------------------------------------------- headless agent


def _prompt_with_context(state: dict, text: str) -> str:
    """Recent turns replayed for agents whose own session store Omi cannot use."""
    turns = (state.get("messages") or [])[:-1][-CONTEXT_TURNS:]
    if not turns:
        return text
    lines = []
    for turn in turns:
        role = "Assistant" if turn.get("role") == "assistant" else "User"
        raw = str(turn.get("text") or "")
        body = _display_user(raw) if turn.get("role") != "assistant" else _display_text(raw)
        body = body.strip()
        if len(body) > CONTEXT_CHARS:
            body = body[:CONTEXT_CHARS].rstrip() + " …"
        lines.append(f"{role}: {body}")
    return (
        "We are continuing this conversation from the desktop companion.\n\n"
        + "\n".join(lines)
        + "\n\nNew message:\n"
        + text
    )


def _prompt_delivery(spec, prompt):
    """Split a headless spec into (argv, stdin_text, prompt_file).

    The prompt never rides in argv: agents that read a pipe get it on stdin;
    `muse`, which only takes `--prompt-file`, gets a 0600 temp file whose path
    (not contents) is the argument.
    """
    if "{prompt_file}" in spec:
        fd, path = tempfile.mkstemp(prefix="omikomorebi-prompt-", suffix=".md")
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(prompt)
        return [part.replace("{prompt_file}", path) for part in spec], None, Path(path)
    argv = [part for part in spec if part != "{prompt}"]
    return argv, prompt, None


def _waited(agent_id: str) -> float:
    """How long this run has waited on the user, in seconds."""
    with _LOCK:
        return float(_WAITED.get(agent_id, 0.0))


def _run_command(argv, cwd, timeout, process_ready=None, stdin_text=None,
                 extra=None):
    """Run one headless agent command.

    A `subprocess.run` cannot be reached once it starts, so Stop needs the
    handle while it runs: `process_ready` gets the Popen, and the caller
    kills it from the watcher. The prompt arrives on stdin (or, for agents
    that only take a file, in `stdin_text=None` and a `{prompt_file}` path),
    so private chat text never shows in `/proc/<pid>/cmdline`. Tests replace
    this whole function.

    `extra()` returns the seconds this run has spent waiting for the user to
    answer a permission card; they are added to `timeout`, so a run that sat
    behind a screensaver is not killed for the agent's slowness. The output is
    read on its own thread (a child that fills the pipe must never block
    us), and the deadline is checked here, because `communicate`'s timeout
    cannot be extended once it starts.
    """
    process = subprocess.Popen(
        argv,
        cwd=cwd,
        stdin=subprocess.PIPE if stdin_text is not None else subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        # One process group: Claude, Codex and the custom commands start
        # children of their own, and Stop must end those too.
        start_new_session=True,
    )
    if process_ready is not None:
        process_ready(process)
    done = threading.Event()
    output: dict[str, str] = {}

    def read() -> None:
        try:
            output["out"], output["err"] = process.communicate(input=stdin_text)
        finally:
            done.set()

    threading.Thread(target=read, name="omi-chat-read", daemon=True).start()
    started = time.monotonic()
    while not done.wait(0.1):
        granted = float(extra()) if extra is not None else 0.0
        if time.monotonic() - started > timeout + granted:
            _stop_process(process, grace=0.3)
            done.wait(2.0)
            raise subprocess.TimeoutExpired(argv, timeout)
    return subprocess.CompletedProcess(
        argv, process.returncode, output.get("out", ""), output.get("err", "")
    )


def _stop_process(process, grace: float = 0.3) -> None:
    """Stop a headless run and everything it started.

    SIGTERM first, so an agent can write its own state; SIGKILL the group if
    it is still there after the grace. A process that already exited is fine.
    """
    def send(sig: int) -> None:
        try:
            os.killpg(os.getpgid(process.pid), sig)
        except OSError:
            try:
                process.send_signal(sig)
            except OSError:
                pass

    send(signal.SIGTERM)
    if grace and process.poll() is None:
        deadline = time.time() + grace
        while process.poll() is None and time.time() < deadline:
            time.sleep(0.05)
        if process.poll() is None:
            send(signal.SIGKILL)


def _run_headless(agent_id: str, text: str, directory: Path) -> None:
    output = ""
    # Only the agent's own stdout is an answer, rendered as Markdown. An error
    # (its stderr, an exit status, a timeout, a failure to start) is shown as
    # written: a "~/path" pair in it must not turn into strikethrough.
    plain = True
    cancel = _CANCEL.setdefault(agent_id, threading.Event())
    cancel.clear()
    # A per-run token for the approval server, and a zeroed wait: this run's
    # limit is its own, not the screensaver's.
    token = os.urandom(16).hex()
    with _LOCK:
        _RUN_TOKEN[agent_id] = token
        _WAITED[agent_id] = 0.0

    def started(process) -> None:
        _PROCS[agent_id] = process

        def watch() -> None:
            while process.poll() is None:
                if cancel.is_set():
                    _stop_process(process)
                    return
                time.sleep(0.1)

        threading.Thread(target=watch, name="omi-chat-watch", daemon=True).start()

    prompt_file = None
    try:
        state = _load()
        prompt = _prompt_with_context(state, text)
        ask = bool(config.config().get("agent_ask", True))
        spec = agents.headless(agent_id, ask=ask) or ()
        if ask and "{prompt}" in spec:
            # Ask before acting: route the agent's prompts to the card.
            at = spec.index("{prompt}")
            spec = spec[:at] + _approval_flags(agent_id, token) + spec[at:]
        argv, stdin_text, prompt_file = _prompt_delivery(spec, prompt)
        result = _run_command(
            argv, str(directory), RUN_TIMEOUT, started, stdin_text=stdin_text,
            extra=lambda: _waited(agent_id),
        )
        output = (result.stdout or "").strip()
        plain = not output
        if not output:
            output = (result.stderr or "").strip()
        if not output:
            output = f"{agents.name(agent_id)} exited with status {result.returncode}"
    except subprocess.TimeoutExpired:
        output = f"{agents.name(agent_id)} took too long and was stopped"
    except OSError as error:
        output = f"cannot run {agents.name(agent_id)}: {error}"
    except Exception as error:  # noqa: BLE001 - an answer always lands
        output = f"{agents.name(agent_id)} failed: {error}"
    finally:
        if prompt_file is not None:
            prompt_file.unlink(missing_ok=True)
        _PROCS.pop(agent_id, None)
        with _LOCK:
            _RUN_TOKEN.pop(agent_id, None)
            _WAITED.pop(agent_id, None)
        # A card left open would outlive the run that asked.
        _settle_pending(agent_id)

    if cancel.is_set() and not output.strip():
        output = "Stopped."

    with _LOCK:
        state = _load()
        if state.get("agent") != agent_id:
            state = {"agent": agent_id, "session": "", "messages": []}
        message = {"role": "assistant", "text": output[:MAX_REPLY], "id": _new_id()}
        if plain:
            message["plain"] = True
        state.setdefault("messages", []).append(message)
        state["messages"] = state["messages"][-MAX_MESSAGES:]
        _save(state)
        _BUSY.pop(agent_id, None)


def _local_history(agent_id: str, limit: int) -> dict:
    with _LOCK:
        state = _load()
        busy = bool(_BUSY.get(agent_id))
    if state.get("agent") != agent_id:
        state = {"agent": "", "session": "", "messages": []}
    shaped = []
    for message in (state.get("messages") or [])[-limit:]:
        raw = str(message.get("text") or "")
        role = message.get("role")
        shaped.append({
            "role": role,
            "text": _display_user(raw) if role == "user" else _display_text(raw),
            "raw": raw,
            "id": message.get("id"),
            "plain": bool(message.get("plain")),
        })
    session = {"id": "omi", "title": character_name(), "agent": agents.name(agent_id)}
    return _shape(session, busy, shaped, _local_permissions(agent_id))


def _local_send(agent_id: str, text: str) -> dict:
    try:
        directory = agent_dir()
    except OSError as error:
        return {"ok": False, "chat": True,
                "error": f"cannot use the character's workspace: {error}"}
    with _LOCK:
        if _BUSY.get(agent_id):
            return {"ok": False, "chat": True, "error": "the agent is already working"}
        state = _load()
        if state.get("agent") != agent_id:
            state = {"agent": agent_id, "session": "", "messages": []}
        # The transcript keeps what the user wrote. The contract rides only
        # in the prompt the agent receives (see _run_headless): storing it
        # here put ~6 KB into chat.json for every user turn.
        state.setdefault("messages", []).append(
            {"role": "user", "text": text, "id": _new_id()}
        )
        state["messages"] = state["messages"][-MAX_MESSAGES:]
        _save(state)
        _BUSY[agent_id] = True
    threading.Thread(
        target=_run_headless,
        args=(agent_id, _with_protocol(text), directory),
        name="omi-chat",
        daemon=True,
    ).start()
    return {"ok": True, "chat": True, "sent": True, "session": "omi"}


# ------------------------------------------------------------------- the API


def history(limit: int = 30, full: bool = False) -> dict:
    """Omi's last `limit` messages, ready for the panel."""
    agent_id = selected_agent()
    problem = _unsupported(agent_id)
    if problem:
        return {"ok": False, "chat": True, "error": problem}
    try:
        if agent_id == "opencode":
            return _opencode_history(limit, full)
        return _local_history(agent_id, limit)
    except RuntimeError as error:
        return {"ok": False, "chat": True, "error": str(error)}


def send(text: str) -> dict:
    """Put a prompt into Omi's own session; the chosen agent does the rest."""
    text = text.strip()
    if not text:
        return {"ok": False, "chat": True, "error": "nothing to send"}
    agent_id = selected_agent()
    problem = _unsupported(agent_id)
    if problem:
        return {"ok": False, "chat": True, "error": problem}
    try:
        if agent_id == "opencode":
            return _opencode_send(text)
        return _local_send(agent_id, text)
    except RuntimeError as error:
        return {"ok": False, "chat": True, "error": str(error)}


def interrupt() -> dict:
    """Stop the current chat turn, whichever agent is running it.

    A headless run can outlive a switch in Settings, so every live process is
    stopped first; only then is the selected agent's own stop used.
    """
    stopped = False
    with _LOCK:
        running = list(_PROCS.items())
    for running_id, process in running:
        cancel = _CANCEL.setdefault(running_id, threading.Event())
        cancel.set()
        _settle_pending(running_id)
        _stop_process(process)
        stopped = True

    agent_id = selected_agent()
    problem = _unsupported(agent_id)
    if problem:
        if stopped:
            return {"ok": True, "chat": True, "cancelled": True}
        return {"ok": False, "chat": True, "error": problem}

    if agent_id == "opencode":
        try:
            session_id, _ = _opencode_session(agent_dir())
            # OpenCode's own stop: the session keeps its partial answer and
            # the transcript reconciles on the next poll.
            _request(f"/api/session/{session_id}/interrupt", {})
            return {"ok": True, "chat": True, "cancelled": True, "session": session_id}
        except RuntimeError as error:
            return {"ok": False, "chat": True, "error": str(error)}

    # Nothing is running yet (the thread may be about to start): flag it so
    # the watcher stops it on its first check.
    cancel = _CANCEL.setdefault(agent_id, threading.Event())
    cancel.set()
    return {"ok": True, "chat": True, "cancelled": stopped}


def _new_id() -> str:
    return f"m{time.time_ns()}"


def _assistant_count(messages: list[dict]) -> int:
    return sum(1 for message in messages if message.get("role") == "assistant")


def _last_assistant_id(messages: list[dict]) -> str:
    for message in reversed(messages or []):
        if message.get("role") == "assistant":
            return str(message.get("id") or "")
    return ""


def _last_assistant_text(messages: list[dict]) -> str:
    for message in reversed(messages or []):
        if message.get("role") == "assistant":
            # Raw: the envelope is what the daemon parses; the panel shows
            # its `detail` (the shaped `text`), so the wait must not lose it.
            return str(message.get("raw") or message.get("text") or "")
    return ""


def _wait_for_reply(
    before: list[dict], timeout: float, cancel
) -> tuple[str | None, str]:
    """Poll Omi's session until a new assistant turn lands and it is idle."""
    base_id = _last_assistant_id(before)
    base_count = _assistant_count(before)
    deadline = time.time() + timeout
    while time.time() < deadline:
        if cancel is not None and cancel():
            return None, "cancelled"
        time.sleep(WAIT_INTERVAL)
        current = history(limit=MAX_MESSAGES)
        if not current.get("ok"):
            continue
        messages = current.get("messages") or []
        fresh = (
            _assistant_count(messages) > base_count
            or _last_assistant_id(messages) != base_id
        )
        if fresh and not current.get("busy"):
            return _last_assistant_text(messages), ""
    return None, "the agent took too long"


def _ask_opencode(text: str, timeout: float, cancel) -> dict:
    before = history(limit=MAX_MESSAGES)
    if not before.get("ok"):
        return {
            "ok": False,
            "error": before.get("error") or "chat unavailable",
            "sent": False,
            "fallback": True,
        }
    sent = _opencode_send(text)
    if not sent.get("ok"):
        return {"ok": False, "error": sent.get("error") or "send failed", "sent": False}
    reply, error = _wait_for_reply(before.get("messages") or [], timeout, cancel)
    if reply is None:
        return {"ok": False, "error": error, "sent": True}
    if contract.envelope(reply) is None:
        # The agent ignored the contract; the next turn repeats it.
        state = _load()
        state["instructed"] = ""
        _save(state)
    return {"ok": True, "text": reply, "sent": True, "agent": "opencode"}


def _ask_headless(agent_id: str, text: str, timeout: float, cancel) -> dict:
    before = history(limit=MAX_MESSAGES)
    if not before.get("ok"):
        return {
            "ok": False,
            "error": before.get("error") or "chat unavailable",
            "sent": False,
            "fallback": True,
        }
    sent = _local_send(agent_id, text)
    if not sent.get("ok"):
        return {"ok": False, "error": sent.get("error") or "send failed", "sent": False}
    reply, error = _wait_for_reply(before.get("messages") or [], timeout, cancel)
    if reply is None:
        return {"ok": False, "error": error, "sent": True}
    return {"ok": True, "text": reply, "sent": True, "agent": agent_id}


def ask(text: str, timeout: float = ASK_TIMEOUT, cancel=None) -> dict:
    """Send a turn into Omi's session and wait for the assistant reply.

    Voice, dictation and the chat composer all use this one session. Returns
    `{"ok", "text"}` on success; `fallback=True` means no agent was reachable
    at all (the daemon may then use the strict-JSON companion path).
    """
    text = text.strip()
    if not text:
        return {"ok": False, "error": "nothing to send", "sent": False}
    agent_id = selected_agent()
    problem = _unsupported(agent_id)
    if problem:
        return {"ok": False, "error": problem, "sent": False, "fallback": True}
    try:
        if agent_id == "opencode":
            return _ask_opencode(text, timeout, cancel)
        return _ask_headless(agent_id, text, timeout, cancel)
    except RuntimeError as error:
        return {"ok": False, "error": str(error), "sent": True}


def reset() -> dict:
    """Forget Omi's session: the next call starts a fresh one."""
    agent_id = selected_agent()
    with _LOCK:
        if _BUSY.get(agent_id):
            return {"ok": False, "chat": True, "error": "the agent is working"}
        state = _load()
        state.update({"session": "", "messages": [], "instructed": ""})
        _save(state)
        # "Always" was an answer within this conversation.
        _ALWAYS.clear()
        _CACHE["session"] = None
        _CACHE["messages"] = []
    return {"ok": True, "chat": True, "reset": True}
