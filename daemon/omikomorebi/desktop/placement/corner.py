"""The corner choice: side-aligned or edge-aligned, weighted.

Both smart follow and window corners have two outside choices at a corner
(Left-Bottom or Bottom-Left, and so on). This module is the one scorer:

    overlap% = box area overlapping every mapped window / box²
    free%    = free-screen gap containing the box / monitor area
    score    = overlap% * CORNER_OVERLAP_WEIGHT - free% * CORNER_FREE_WEIGHT

Lower wins. A tie prefers the position that is **outside** the active window
over one clamped inside it (no room at a screen edge), and only then the pointer
distance (smart follow) or the declared pair order (window corners).
"""

from __future__ import annotations

from . import common, whitespace


def choose(
    pair: list[tuple[int, int]],
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    *,
    active: dict | None = None,
    current: tuple[int, int] | None = None,
    cursor: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    if not pair:
        return None
    reference = cursor if cursor is not None else current

    def key(spot: tuple[int, int]) -> tuple[float, int, float]:
        overlap = common.overlap_area(spot, box, others) / float(box * box)
        free = whitespace.free_area_at(
            spot, box, mx, my, mw, mh, others
        ) / float(mw * mh)
        # 1 when the spot is clamped inside the active window; 0 when it is
        # outside it. On a tie the outside position is the intended one.
        inside = (
            1
            if active is not None
            and common.overlap_area(spot, box, [active]) > 0
            else 0
        )
        distance = (
            common.distance(spot, reference) / float(mw + mh)
            if reference is not None
            else 0.0
        )
        return (
            overlap * common.CORNER_OVERLAP_WEIGHT
            - free * common.CORNER_FREE_WEIGHT,
            inside,
            distance,
        )

    return min(pair, key=key)
