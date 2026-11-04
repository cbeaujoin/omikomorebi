"""Corners: follow the active window's nearest free corner.

The candidate corners sit just outside the window (above or beside each
corner); the least-overlapped one wins, nearest to where Omi already is. When
no corner fits, the shared wander kind takes over.
"""

from __future__ import annotations

from . import common


def sticky(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    return common.best_spot(
        common.window_corners(active, box),
        mx,
        my,
        mw,
        mh,
        box,
        others,
        cursor,
        current,
    )
