"""Window perimeter: orbit the active window's frame.

The eight stops are the corners and edge midpoints around the window, walked
clockwise: TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle.
Each is used outside the window when it fits on the screen and clamped inside
at the screen edge when it does not. A follow lands on TL; roaming walks the
ring on the current active window, including while Follow window switches is on.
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
    # `current` is unused: the eight stops depend on the snapshot alone.
    return common.clamped_window_frame(active, box, mx, my, mw, mh)
