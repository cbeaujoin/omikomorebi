"""The corner choice: side-aligned or edge-aligned, weighted.

Both smart follow and window corners have two outside choices at a corner
(Left-Bottom or Bottom-Left, and so on). This module is the one scorer:

    overlap% = box area overlapping every mapped window / box²
    free%    = free-screen gap containing the box / monitor area
    score    = overlap% * CORNER_OVERLAP_WEIGHT - free% * CORNER_FREE_WEIGHT

Lower wins. The pointer distance (smart follow) or the current spot (window
corners) only breaks a tie.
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
    current: tuple[int, int] | None = None,
    cursor: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    if not pair:
        return None
    reference = cursor if cursor is not None else current

    def key(spot: tuple[int, int]) -> tuple[float, float]:
        overlap = common.overlap_area(spot, box, others) / float(box * box)
        free = whitespace.free_area_at(
            spot, box, mx, my, mw, mh, others
        ) / float(mw * mh)
        distance = (
            common.distance(spot, reference) / float(mw + mh)
            if reference is not None
            else 0.0
        )
        return (
            overlap * common.CORNER_OVERLAP_WEIGHT
            - free * common.CORNER_FREE_WEIGHT,
            distance,
        )

    return min(pair, key=key)
