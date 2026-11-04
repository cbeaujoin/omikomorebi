"""Wander: the idle kind.

A free screen corner or the floor, whichever is least occupied. Unlike a
sticky follow (which stays near the window), wandering should be seen: among
the free spots it takes the farthest from where Omi is.
"""

from __future__ import annotations

from ..stage import inside
from . import common


def spot(
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> tuple[int, int]:
    spots = common.screen_corners(mx, my, mw, mh, box)
    spots.append(common.floor_spot(mx, my, mw, mh, box, others, cursor, current))
    best: tuple[tuple[int, int], int, int] | None = None
    for x, y in spots:
        if x < mx + 8 or x + box > mx + mw - 8:
            continue
        if y < my + 52 or y + box > my + mh - 8:
            continue
        area = common.overlap_area((x, y), box, others)
        if inside((x, y), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(y - current[1]) if current else 0
        score = (area, -distance)
        if best is None or score < best[0]:
            best = (score, x, y)
    if best is not None:
        return (best[1], best[2])
    return common.floor_spot(mx, my, mw, mh, box, others, cursor, current)
