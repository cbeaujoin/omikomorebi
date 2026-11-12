"""Screen corners: the screen's four corners, clockwise TL TR BR BL.

Screen-anchored: window switches never move it, only a monitor change does, and
that lands on TL. Roaming walks the four corners in order, including a corner a
window covers, on the current monitor.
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
    # `current` is unused: the corners depend on the monitor alone.
    return common.screen_corners(mx, my, mw, mh, box)
