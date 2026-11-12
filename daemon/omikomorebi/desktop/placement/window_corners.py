"""Window corners: the active window's four corners, TL → TR → BR → BL.

Each corner has two outside choices (side-aligned or edge-aligned); the same
weighted choice as smart follow picks one per corner. A follow always goes to
TL; roaming steps through the four chosen corners on the current active window.
"""

from __future__ import annotations

from . import common, corner

FOLLOWS_WINDOWS = True
FOLLOWS_CURSOR = False
ROAMS = True


def candidates(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    current: tuple[int, int] | None = None,
) -> list[tuple[int, int]]:
    chosen: list[tuple[int, int]] = []
    for zone, row in (
        ("left", "top"),
        ("right", "top"),
        ("right", "bottom"),
        ("left", "bottom"),
    ):
        pair = common.corner_pair(active, box, mx, my, mw, mh, zone, row)
        spot = corner.choose(
            pair, box, mx, my, mw, mh, others, current=current
        )
        if spot is not None:
            chosen.append(spot)
    return chosen
