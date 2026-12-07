"""Screen perimeter: the screen's eight rim stops, clockwise.

TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle.
Screen-anchored: window switches never move it, only a monitor change does, and
that lands on TL. Roaming walks the eight stops in order, including a stop a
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
    # `current` is unused: the rim depends on the monitor alone.
    return common.perimeter_waypoints(mx, my, mw, mh, box)
