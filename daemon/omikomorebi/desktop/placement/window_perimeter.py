"""Window perimeter: orbit the active window's frame.

The eight stops are the corners and edge midpoints around the window, walked
clockwise: TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle.
Follows re-anchor to the nearest stop; roaming steps to the next one.
"""

from __future__ import annotations

from . import common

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
    return common.window_frame(active, box)
