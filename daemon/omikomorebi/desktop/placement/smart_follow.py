"""Smart follow: sit on the active window's frame, on the cursor's stop.

The eight stops are the window perimeter (TL, top-middle, TR, right-middle,
BR, bottom-middle, BL, left-middle). The reactive follow chooses the stop
nearest the pointer, with a little hysteresis, so the character stays on the
side the user is working. There is no autonomous roam: the cursor steers.
"""

from __future__ import annotations

from . import common

FOLLOWS_WINDOWS = True
FOLLOWS_CURSOR = True
ROAMS = False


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
    return common.window_frame(
        active, box, mx, my, mw, mh, edge_clamped=True
    )
