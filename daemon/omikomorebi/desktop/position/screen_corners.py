"""Screen corners: live in the screen's free corners.

A follow takes the least-occupied corner nearest to Omi, with the floor as
the extra fallback candidate (the spec's "corners alongside floor spots").
A tick steps to the next free corner clockwise, so an idle Omi walks the
screen's rim instead of sitting in one place forever.
"""

from __future__ import annotations

from . import common


def _candidates(
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> list[tuple[int, int]]:
    corners = common.screen_corners(mx, my, mw, mh, box)
    corners.append(common.floor_spot(mx, my, mw, mh, box, others, cursor, current))
    return corners


def spot(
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
        _candidates(box, mx, my, mw, mh, others, cursor, current),
        mx,
        my,
        mw,
        mh,
        box,
        others,
        cursor,
        current,
    )


def tick(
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
    corners = common.screen_corners(mx, my, mw, mh, box)
    next_spot = common.next_free(
        corners, current, mx, my, mw, mh, box, others, cursor
    )
    if next_spot is not None:
        return next_spot
    return common.best_spot(
        _candidates(box, mx, my, mw, mh, others, cursor, current),
        mx,
        my,
        mw,
        mh,
        box,
        others,
        cursor,
        current,
    )
