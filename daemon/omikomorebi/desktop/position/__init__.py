"""The position_modes layer: where Omi sits.

A mode module exposes two hooks with the same signature:

- `spot(active, box, mx, my, mw, mh, others, cursor, current)` — the spot to
  take when following the active window or the cursor.
- `tick(...)` — the spot for the mode's own autonomous move, on the world
  clock's dwell.

`spot()` and `tick()` here add the parts every mode shares: the focused
monitor, the mapped windows, the cursor, and the final clamp. Each mode
defines its own tick; there is no shared "wander" default.

Adding a mode is one file, one entry in `MODES`, and one settings button.

Sleeping is not a mode: `empty_corner()` is the one-shot tuck into an empty
corner that runs when Omi falls asleep, whatever mode the user chose.
"""

from __future__ import annotations

from ..hyprland import OMI_BOX, monitor
from . import (
    common,
    free_placement,
    screen_corners,
    screen_perimeter,
    smart_follow,
    whitespace,
    window_corners,
)
from .common import empty_corner

MODES = {
    "smart_follow": smart_follow,
    "window_corners": window_corners,
    "screen_corners": screen_corners,
    "screen_perimeter": screen_perimeter,
    "whitespace": whitespace,
    "free_placement": free_placement,
}


def spot(
    snap: dict,
    box: int = OMI_BOX,
    mode: str = "smart_follow",
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """Where Omi should sit now: the follow decision for `mode`."""
    return _resolve("spot", snap, box, mode, current)


def tick(
    snap: dict,
    box: int = OMI_BOX,
    mode: str = "smart_follow",
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """Where Omi moves on his next autonomous tick: the mode's own move."""
    return _resolve("tick", snap, box, mode, current)


def _resolve(
    kind: str,
    snap: dict,
    box: int,
    mode: str,
    current: tuple[int, int] | None,
) -> tuple[int, int] | None:
    entry = monitor(snap)
    if not entry:
        return None
    mx = int(entry.get("x", 0))
    my = int(entry.get("y", 0))
    mw = int(entry.get("width", 0))
    mh = int(entry.get("height", 0))
    if mw <= 0 or mh <= 0:
        return None
    active = snap.get("active") or {}
    others = [
        client
        for client in snap.get("clients") or []
        if client.get("mapped") and not client.get("hidden")
    ]
    cursor = snap.get("cursor")
    module = MODES.get(mode, MODES["smart_follow"])
    found = getattr(module, kind)(
        active, box, mx, my, mw, mh, others, cursor, current
    )
    if found is None:
        return None
    return common.clamp(found, mx, my, mw, mh, box)
