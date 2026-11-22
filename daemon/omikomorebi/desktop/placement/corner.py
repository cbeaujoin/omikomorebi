"""The corner choice: side-aligned or edge-aligned, weighted.

Both smart follow and window corners have two outside choices at a corner
(Left-Bottom or Bottom-Left, and so on). This module is the one scorer:

    overlap% = box area overlapping every mapped window / box²
    free%    = free-screen gap containing the box / monitor area
    score    = overlap% * CORNER_OVERLAP_WEIGHT - free% * CORNER_FREE_WEIGHT

Lower wins, then the position **outside** the active window beats one clamped
inside it (no room at a screen edge), then the pointer distance (smart follow)
or the declared pair order (window corners).

`outside_first` makes that outside preference the first key instead of a
tie-break: window corners uses it, so a clamped-inside spot only wins when both
members of the pair are inside the window (the right/left edge of a full-height
window has no other option). Smart follow scores only members that are outside
the active window; when both are inside it uses the score only to pick the
*wanted* point, then falls back to the nearest outside stop. The window
perimeter pass can opt into the same flag.

It stays its own module rather than living in ``common.py``: it needs
``whitespace.free_area_at`` and ``whitespace`` already imports ``common``, so
merging the two would close an import cycle — and the choice is a policy, not
geometry.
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
    outside_first: bool = False,
) -> tuple[int, int] | None:
    if not pair:
        return None
    reference = cursor if cursor is not None else current

    def key(spot: tuple[int, int]) -> tuple[int, float, float] | tuple[float, int, float]:
        overlap = common.overlap_area(spot, box, others) / float(box * box)
        free = whitespace.free_area_at(
            spot, box, mx, my, mw, mh, others
        ) / float(mw * mh)
        # 1 when the spot is clamped inside the active window; 0 when it is
        # outside it. Window corners makes this the first key; the other
        # places only use it to break a tie.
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
        score = (
            overlap * common.CORNER_OVERLAP_WEIGHT
            - free * common.CORNER_FREE_WEIGHT
        )
        if outside_first:
            return (inside, score, distance)
        return (score, inside, distance)

    return min(pair, key=key)
