"""Opening the agent's window: once, and focused.

The chat's open buttons launch a terminal; clicking them twice launched a
second terminal, and neither window took focus. The window is identified by
the address we launched and remembered: the terminal ignores every marker we
could pass (this ghostty build drops `--app-id`), so the only honest
identifier is the window itself. A remembered address still in Hyprland's
list is focused; anything else launches a window, waits for the new address,
focuses it and remembers it for the next click.

One memory per kind ("session" for the OpenCode TUI, "terminal" for the agent
hand-off), stored in its own small file so the bar's state mirror stays
untouched. Hyprland missing is not an error: the window still opens, it just
cannot be focused or deduplicated.
"""

from __future__ import annotations

import json
import os
import subprocess
import time
from pathlib import Path

from . import hyprland

# How long to wait for the launched window to appear in Hyprland.
APPEAR_TIMEOUT = 3.0
POLL = 0.2


# ------------------------------------------------------------------- the memory


def _state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "omikomorebi" / "agentwin.json"


def _load() -> dict:
    try:
        data = json.loads(_state_path().read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _save(data: dict) -> None:
    path = _state_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data))
    os.replace(tmp, path)


def remembered(kind: str) -> str:
    value = _load().get(kind)
    return str(value) if value else ""


def remember(kind: str, address: str) -> None:
    data = _load()
    data[kind] = address
    _save(data)


# ------------------------------------------------------------------ hyprland


def _dispatch(expr: str) -> bool:
    try:
        subprocess.run(
            ["hyprctl", "dispatch", expr],
            capture_output=True,
            timeout=4,
            check=False,
        )
        return True
    except (OSError, subprocess.SubprocessError):
        return False


def _focus(address: str) -> bool:
    # The dispatcher string form is gone in Hyprland 0.57: `focuswindow` and
    # `hl.dsp.window.focus` both fail, and the shell's own QML focuses through
    # `hl.dsp.focus({window = hl.get_window(...)})`.
    return _dispatch(
        "hl.dsp.focus({window = hl.get_window('address:" + address + "')})"
    )


def _addresses() -> set[str]:
    snapshot = hyprland.snapshot()
    return {
        str(client.get("address"))
        for client in (snapshot.get("clients") or [])
        if client.get("address")
    }


def _await_new(before: set[str], timeout: float = APPEAR_TIMEOUT) -> str:
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(POLL)
        fresh = _addresses() - before
        if fresh:
            return sorted(fresh)[0]
    return ""


def _launch(argv: list[str]) -> None:
    subprocess.Popen(
        argv,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )


# ------------------------------------------------------------------ the action


def focus_or_launch(kind: str, argv: list[str]) -> dict:
    """Focus the window of this kind, or launch one and focus it."""
    address = remembered(kind)
    if address:
        try:
            alive = address in _addresses()
        except RuntimeError:
            alive = False
        if alive:
            return {"ok": True, "launched": False, "focused": _focus(address)}
    if not hyprland.available():
        # No Hyprland to diff or focus: the window still opens.
        _launch(argv)
        return {"ok": True, "launched": True, "focused": False}
    try:
        before = _addresses()
    except RuntimeError:
        before = set()
    _launch(argv)
    new = _await_new(before)
    if not new:
        return {"ok": True, "launched": True, "focused": False}
    remember(kind, new)
    return {"ok": True, "launched": True, "focused": _focus(new)}
