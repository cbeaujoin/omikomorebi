"""Screen perimeter: the screen's eight rim stops, clockwise.

TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle.
"""

from __future__ import annotations

from . import common

FOLLOWS_WINDOWS = False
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
    return common.perimeter_waypoints(mx, my, mw, mh, box)
