"""Hyprland's geometry, read through `hyprctl`.

Quickshell 0.3.2's toplevel API gives us app ids and activation but no
geometry, so Omi's desktop comes from Hyprland's own IPC (`hyprctl` JSON).
This is Omarchy-on-Hyprland by design; elsewhere the daemon simply has no
desktop to read and Omi stays where the user put him.

Only *reading* lives here: the snapshot the placement layer works on, the
monitor, and the cursor. The cursor is read by the gaze loop and by the one
placement that steers with it (smart follow); it is not a general placement
input.
"""

from __future__ import annotations

import json
import subprocess

# The overlay's default box, in pixels (Overlay.qml's omiSize).
OMI_BOX = 240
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


def cursor() -> tuple[int, int] | None:
    """The global pointer, for the gaze and for cursor-steered smart follow."""
    try:
        result = subprocess.run(
            ["hyprctl", "cursorpos"], capture_output=True, text=True, timeout=5
        )
        x, y = (part.strip() for part in result.stdout.strip().split(","))
        return (int(x), int(y))
    except (OSError, ValueError, subprocess.SubprocessError):
        return None


def monitor_boxes() -> list[tuple[int, int, int, int]]:
    """Every monitor as (x, y, width, height) in logical, global pixels.

    The layout (and the pointer, and window geometry) is logical while
    `hyprctl monitors` reports the mode in physical pixels, so the size comes
    from `logical_size` (scale and 90/270 degree transform included). Empty
    when Hyprland cannot be asked.
    """
    boxes = []
    for entry in _json("monitors", "-j") or []:
        try:
            width, height = logical_size(entry)
            box = (int(entry.get("x", 0)), int(entry.get("y", 0)), width, height)
        except (AttributeError, TypeError, ValueError):
            continue
        if box[2] > 0 and box[3] > 0:
            boxes.append(box)
    return boxes


def clamp_to_monitors(x: int, y: int, box: int) -> tuple[int, int]:
    """Bring a top-left corner onto the nearest monitor, the whole box inside.

    Unchanged when no monitor is known, so a missing compositor never blocks
    a move.
    """
    best = None
    for mx, my, mw, mh in monitor_boxes():
        cx = max(mx, min(mx + max(0, mw - box), x))
        cy = max(my, min(my + max(0, mh - box), y))
        distance = (cx - x) ** 2 + (cy - y) ** 2
        if best is None or distance < best[0]:
            best = (distance, cx, cy)
    return (x, y) if best is None else (best[1], best[2])


def snapshot() -> dict:
    """The desktop snapshot the placement layer reads: windows, monitors, active."""
    return {
        "clients": _json("clients", "-j") or [],
        "monitors": _json("monitors", "-j") or [],
        "active": _json("activewindow", "-j") or {},
    }


def logical_size(entry: dict) -> tuple[int, int]:
    """The monitor's size in layout pixels: what windows and the cursor use.

    `hyprctl monitors` reports `width`/`height` in *physical* pixels, while
    client geometry, `cursorpos` and the overlay surface are logical. At any
    scale other than 1 the physical size runs past the real screen edge (an
    XPS at 2880x1800 @1.6 is 1800x1125 logical), so every edge is computed from
    this instead. A rotated output (odd `transform`) swaps the sides.
    """
    width = int(entry.get("width", 0))
    height = int(entry.get("height", 0))
    try:
        scale = float(entry.get("scale") or 1.0)
    except (TypeError, ValueError):
        scale = 1.0
    if scale <= 0:
        scale = 1.0
    width, height = round(width / scale), round(height / scale)
    try:
        rotated = int(entry.get("transform") or 0) % 2 == 1
    except (TypeError, ValueError):
        rotated = False
    return (height, width) if rotated else (width, height)


def _workspace_id(workspace: object) -> int:
    if not isinstance(workspace, dict):
        return 0
    try:
        return int(workspace.get("id") or 0)
    except (TypeError, ValueError):
        return 0


def visible_clients(snap: dict, entry: dict) -> list[dict]:
    """The windows that are really on this monitor's screen right now.

    `mapped` and `hidden` are not enough: Hyprland keeps a window on a
    workspace that is not shown `mapped: true, hidden: false`, so every
    window on every workspace (and every monitor) would block the empty one
    you are looking at. Keep the monitor's active workspace, its open special
    workspace, and pinned windows. A snapshot without workspace data (an old
    Hyprland, a test) keeps every mapped window, as before.
    """
    shown = {
        _workspace_id(entry.get("activeWorkspace")),
        _workspace_id(entry.get("specialWorkspace")),
    } - {0}
    visible = []
    for client in snap.get("clients") or []:
        if not client.get("mapped") or client.get("hidden"):
            continue
        workspace = _workspace_id(client.get("workspace"))
        if shown and workspace and workspace not in shown and not client.get("pinned"):
            continue
        visible.append(client)
    return visible


def monitor(snap: dict) -> dict | None:
    """The focused monitor, else the first one."""
    for entry in snap.get("monitors") or []:
        if entry.get("focused"):
            return entry
    monitors = snap.get("monitors") or []
    return monitors[0] if monitors else None


def inside(omi: tuple[int, int], box: int, point: tuple[int, int] | None) -> bool:
    """Whether a point is inside the character's box.

    Movement no longer uses this to avoid the pointer; it is the click-safe
    guard: while the pointer is on Omi, a cursor-steered move waits so the
    mouth and the menu stay reachable.
    """
    if point is None:
        return False
    x, y = omi
    return x <= point[0] <= x + box and y <= point[1] <= y + box
