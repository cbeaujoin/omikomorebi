"""Hyprland's geometry, read through its IPC socket (`hyprctl` as fallback).

Quickshell 0.3.2's toplevel API gives us app ids and activation but no
geometry, so Omi's desktop comes from Hyprland's own IPC. The daemon asks the
request socket directly, the way `hyprctl` does: the gaze reads the cursor
four times a second, and a `hyprctl` process per read cost ~3.4 ms of CPU
(about 420 spawns a minute while idle) against ~0.01 ms on the socket.
`hyprctl` is the fallback when the socket cannot be found.
This is Omarchy-on-Hyprland by design; elsewhere the daemon simply has no
desktop to read and Omi stays where the user put him.

Only *reading* lives here: the snapshot the placement layer works on, the
monitor, and the cursor. The cursor is read by the gaze loop and by the one
placement that steers with it (smart follow); it is not a general placement
input.
"""

from __future__ import annotations

import json
import os
import socket
import subprocess

# The overlay's default box, in pixels (Overlay.qml's omiSize).
OMI_BOX = 240
# How far a window perch sits from the window's edge.
MARGIN = 24
# The shell bar's strip when Hyprland reports no reserved area: the very top
# of the screen is not free. A monitor's `reserved` (the bar's and any other
# layer's exclusive zone) replaces it; see `work_area`.
BAR = 52
# The gap every placement keeps inside the work area (sides, bottom, and under
# the bar). Mirrors placement.common.EDGE.
_EDGE = 8


def _socket_path() -> str | None:
    """Hyprland's request socket for this session, if it is there."""
    signature = os.environ.get("HYPRLAND_INSTANCE_SIGNATURE") or ""
    runtime = os.environ.get("XDG_RUNTIME_DIR") or ""
    if not signature or not runtime:
        return None
    path = os.path.join(runtime, "hypr", signature, ".socket.sock")
    return path if os.path.exists(path) else None


def _request(command: str) -> str | None:
    """One request on the socket (`j/clients`, `cursorpos`, …), or None."""
    path = _socket_path()
    if path is None:
        return None
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as sock:
            sock.settimeout(5)
            sock.connect(path)
            sock.sendall(command.encode())
            chunks = []
            while chunk := sock.recv(65536):
                chunks.append(chunk)
        return b"".join(chunks).decode("utf-8", "replace")
    except OSError:
        return None


def _query(command: str, json_out: bool) -> str:
    """The reply to one Hyprland request: the socket, else a `hyprctl` run."""
    reply = _request(("j/" if json_out else "") + command)
    if reply is not None:
        return reply
    try:
        result = subprocess.run(
            ["hyprctl", command, *(["-j"] if json_out else [])],
            capture_output=True,
            text=True,
            timeout=5,
        )
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _json(command: str) -> object:
    try:
        return json.loads(_query(command, json_out=True) or "null")
    except ValueError:
        return None


def available() -> bool:
    return _json("version") is not None


def cursor() -> tuple[int, int] | None:
    """The global pointer, for the gaze and for cursor-steered smart follow."""
    try:
        x, y = (part.strip() for part in _query("cursorpos", False).strip().split(","))
        return (int(x), int(y))
    except ValueError:
        return None


def active() -> dict:
    """The focused window (`activewindow`), or {} when there is none."""
    found = _json("activewindow")
    return found if isinstance(found, dict) else {}


def monitor_boxes() -> list[tuple[int, int, int, int]]:
    """Every monitor as (x, y, width, height) in logical, global pixels.

    The layout (and the pointer, and window geometry) is logical while
    `hyprctl monitors` reports the mode in physical pixels, so the size comes
    from `logical_size` (scale and 90/270 degree transform included). Empty
    when Hyprland cannot be asked.
    """
    boxes = []
    for entry in _json("monitors") or []:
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
        "clients": _json("clients") or [],
        "monitors": _json("monitors") or [],
        "active": _json("activewindow") or {},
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


def layer_pid(namespace: str) -> int:
    """The pid the compositor says owns the layer surface called `namespace`.

    The compositor is the authority on who painted a surface: it is the one
    that accepted it from a client. When more than one process owns a surface
    of that name, the answer is ambiguous and 0 is returned — the caller
    refuses rather than pick one. 0 also means the surface is not mapped.
    """
    surfaces = _json("layers")
    if not isinstance(surfaces, dict):
        return 0
    pids: set[int] = set()
    for monitor in surfaces.values():
        levels = monitor.get("levels") if isinstance(monitor, dict) else None
        if not isinstance(levels, dict):
            continue
        for stack in levels.values():
            for surface in stack or []:
                if not isinstance(surface, dict):
                    continue
                if str(surface.get("namespace") or "") != namespace:
                    continue
                try:
                    pid = int(surface.get("pid") or 0)
                except (TypeError, ValueError):
                    continue
                if pid:
                    pids.add(pid)
    return pids.pop() if len(pids) == 1 else 0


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
def work_area(entry: dict) -> tuple[int, int, int, int]:
    """The monitor minus the bars' exclusive zones: `(x, y, width, height)`.

    Hyprland reports every layer's exclusive zone per monitor as
    `reserved: [left, top, right, bottom]`, so a taller or thinner bar, a
    bar at the bottom or side, or a dock that reserves space is avoided as it
    really is. The size comes from `logical_size`: `reserved` is in the same
    logical layout the overlay and the windows use. Without that field (an old
    Hyprland, a test snapshot) the top keeps the old fixed `BAR` strip, so the
    free area starts where it always did.
    """
    x = int(entry.get("x", 0))
    y = int(entry.get("y", 0))
    width, height = logical_size(entry)
    reserved = entry.get("reserved")
    try:
        if not isinstance(reserved, (list, tuple)) or len(reserved) != 4:
            raise ValueError(reserved)
        left, top, right, bottom = (max(0, int(v)) for v in reserved)
    except (TypeError, ValueError):
        left, top, right, bottom = 0, BAR - _EDGE, 0, 0
    return (x + left, y + top, width - left - right, height - top - bottom)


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
