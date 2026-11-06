"""Smart follow: perch on the active window's edges, then the floor.

A follow tries, in order: above the window's top-right corner when there is
room for a bubble, beside the bottom-right, beside the bottom-left, and
finally the floor. An autonomous tick re-runs the same choice: the active
window has not changed on its own, so a settled Omi stays put.
"""

from __future__ import annotations

from ..hyprland import BUBBLE_ROOM, MARGIN, inside
from . import common


def spot(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return common.floor_spot(mx, my, mw, mh, box, others, cursor, None)
    if int(active.get("fullscreen", 0) or 0) > 0:
        return common.floor_spot(mx, my, mw, mh, box, others, cursor, None)
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    candidates = []
    if wy - box - BUBBLE_ROOM >= my + 8:
        candidates.append((wx + ww - box - MARGIN, wy - box))
    candidates.append((wx + ww + 16, wy + wh - box))
    candidates.append((wx - box - 16, wy + wh - box))
    for x, y in candidates:
        if not common.on_screen((x, y), mx, my, mw, mh, box):
            continue
        if common.overlaps((x, y), box, others):
            continue
        if inside((x, y), box, cursor):
            continue
        return (x, y)
    return common.floor_spot(mx, my, mw, mh, box, others, cursor, None)


def tick(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    return spot(active, box, mx, my, mw, mh, others, cursor, current)
