"""Window corners: the active window's four corners, clockwise TL TR BR BL."""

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
    return common.window_corners(active, box)
