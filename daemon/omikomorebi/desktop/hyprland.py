"""Hyprland's geometry, read through `hyprctl`.

Quickshell 0.3.2's toplevel API gives us app ids and activation but no
geometry, so Omi's desktop comes from Hyprland's own IPC (`hyprctl` JSON).
This is Omarchy-on-Hyprland by design; elsewhere the daemon simply has no
desktop to read and Omi stays where the user put him.

Only *reading* lives here: snapshots, monitors, windows, the cursor, and the
change tracker that notices windows opening and closing.
"""

from __future__ import annotations

import json
import subprocess

# The overlay's default box, in pixels (Overlay.qml's omiSize).
OMI_BOX = 240
# Room a bubble needs above Omi, used by the window-edge perches.
BUBBLE_ROOM = 96
# How far a window perch sits from the window's edge.
MARGIN = 24
# The shell bar's height: the very top of the screen is not free.
BAR = 52


def _json(*args: str) -> object:
    try:
        result = subprocess.run(
            ["hyprctl", *args], capture_output=True, text=True, timeout=5
        )
        return json.loads(result.stdout or "null")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def available() -> bool:
    return _json("version", "-j") is not None


def _cursor() -> tuple[int, int] | None:
    try:
        result = subprocess.run(
            ["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=5
        )
        x, y = (part.strip() for part in result.stdout.strip().split(","))
        return (int(x), int(y))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def snapshot() -> dict:
    return {
        "clients": _json("clients", "-j") or [],
        "monitors": _json("monitors", "-j") or [],
        "active": _json("activewindow", "-j") or {},
        "cursor": _cursor(),
    }


def monitor(snap: dict) -> dict | None:
    """The focused monitor, else the first one."""
    for entry in snap.get("monitors") or []:
        if entry.get("focused"):
            return entry
    monitors = snap.get("monitors") or []
    return monitors[0] if monitors else None


def window_titles(snap: dict) -> dict[str, str]:
    """Mapped, visible windows: address → title (or class)."""
    return {
        str(client.get("address")): str(client.get("title") or client.get("class") or "")
        for client in snap.get("clients") or []
        if client.get("mapped") and not client.get("hidden")
    }


def inside(omi: tuple[int, int], box: int, point: tuple[int, int] | None) -> bool:
    if point is None:
        return False
    x, y = omi
    return x <= point[0] <= x + box and y <= point[1] <= y + box


def window_at(snap: dict, point: tuple[int, int] | None) -> str:
    """The active window if the cursor is over it, else the first window."""
    if point is None:
        return ""
    active = snap.get("active") or {}
    active_address = str(active.get("address") or "")
    fallback = ""
    for client in snap.get("clients") or []:
        if not client.get("mapped") or client.get("hidden"):
            continue
        at = client.get("at") or []
        size = client.get("size") or []
        if len(at) != 2 or len(size) != 2:
            continue
        x, y, w, h = int(at[0]), int(at[1]), int(size[0]), int(size[1])
        if x <= point[0] < x + w and y <= point[1] < y + h:
            address = str(client.get("address") or "")
            if address == active_address:
                return address
            fallback = fallback or address
    return fallback


class HyprlandState:
    """Polls Hyprland and remembers what changed since the last look."""

    def __init__(self) -> None:
        self.ready = False
        self.windows: dict[str, str] = {}

    def step(self) -> dict:
        """One look: the window diff, the active/cursor windows, and the snapshot."""
        snap = snapshot()
        windows = window_titles(snap)
        was_ready = self.ready
        opened = [title for key, title in windows.items() if key not in self.windows]
        closed = [title for key, title in self.windows.items() if key not in windows]
        self.windows = windows
        self.ready = True
        active = snap.get("active") or {}
        return {
            "opened": opened if was_ready else [],
            "closed": closed,
            "active": str(active.get("address") or ""),
            "cursor_window": window_at(snap, snap.get("cursor")),
            "cursor": snap.get("cursor"),
            "snap": snap,
        }
