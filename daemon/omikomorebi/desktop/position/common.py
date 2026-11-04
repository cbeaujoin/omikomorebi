"""The geometry every position mode shares.

Candidate spots, overlap measurement, cursor avoidance, and the clamp that
keeps Omi's box on the monitor. The mode modules (`auto`, `corners`, `gaps`,
`still`, `wander`) describe *which* candidates to try; this module describes
how they are scored.
"""

from __future__ import annotations

from ..stage import BUBBLE_ROOM, MARGIN, inside

__all__ = [
    "BUBBLE_ROOM",
    "MARGIN",
    "best_spot",
    "clamp",
    "floor_spot",
    "inside",
    "overlap_area",
    "overlaps",
    "screen_corners",
    "window_corners",
]


def overlap_area(omi: tuple[int, int], box: int, others: list[dict]) -> int:
    px, py = omi
    area = 0
    for client in others:
        at = client.get("at") or []
        size = client.get("size") or []
        if len(at) != 2 or len(size) != 2:
            continue
        wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
        w = max(0, min(px + box, wx + ww) - max(px, wx))
        h = max(0, min(py + box, wy + wh) - max(py, wy))
        area += w * h
    return area


def overlaps(omi: tuple[int, int], box: int, others: list[dict]) -> bool:
    return overlap_area(omi, box, others) > 0


def screen_corners(
    mx: int, my: int, mw: int, mh: int, box: int
) -> list[tuple[int, int]]:
    """The four screen angles, clear of the bar and the edges."""
    return [
        (mx + 8, my + 56),
        (mx + mw - box - 8, my + 56),
        (mx + 8, my + mh - box - 8),
        (mx + mw - box - 8, my + mh - box - 8),
    ]


def window_corners(active: dict, box: int) -> list[tuple[int, int]]:
    """Just outside the active window's corners (the sticky corner perches)."""
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return []
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    return [
        (wx + ww - box - MARGIN, wy - box),  # above the top-right corner
        (wx + MARGIN, wy - box),              # above the top-left corner
        (wx + ww + 16, wy + wh - box),        # at the bottom-right corner
        (wx - box - 16, wy + wh - box),       # at the bottom-left corner
        (wx + ww + 16, wy),                    # at the top-right corner
        (wx - box - 16, wy),                   # at the top-left corner
    ]


def clamp(
    spot: tuple[int, int], mx: int, my: int, mw: int, mh: int, box: int
) -> tuple[int, int]:
    x, y = spot
    x = max(mx + 8, min(x, mx + mw - box - 8))
    y = max(my + 52, min(y, my + mh - box - 8))
    return (x, y)


def best_spot(
    candidates: list[tuple[int, int]],
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """The candidate with the least overlap, then the nearest to `current`."""
    best: tuple[tuple[int, int], int, int] | None = None
    for x, y in candidates:
        if x < mx + 8 or x + box > mx + mw - 8:
            continue
        if y < my + 52 or y + box > my + mh - 8:
            continue
        area = overlap_area((x, y), box, others)
        if inside((x, y), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(y - current[1]) if current else 0
        score = (area, distance)
        if best is None or score < best[0]:
            best = (score, x, y)
    return (best[1], best[2]) if best else None


def floor_spot(
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> tuple[int, int]:
    """The least-occupied spot along the screen's bottom edge."""
    bottom = my + mh - box - 8
    mid_lo = mx + mw * 0.35
    mid_hi = mx + mw * 0.65
    best: tuple[tuple[int, int], int, int] | None = None
    x = mx + 8
    while x <= mx + mw - box - 8:
        area = overlap_area((x, bottom), box, others)
        # Keep the centre bottom free unless every side is taken.
        if mid_lo < x + box / 2 < mid_hi:
            area += box * box
        # Never park under the pointer.
        if inside((x, bottom), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(bottom - current[1]) if current else 0
        score = (area, distance)
        if best is None or score < best[0]:
            best = (score, x, bottom)
        x += 160
    return (best[1], best[2]) if best else (mx + MARGIN, bottom)
