"""Screen perimeter: patrol the screen's rim.

The eight stops are the four corners and four edge midpoints, clockwise. A
follow takes the nearest clear stop; a tick steps to the next one clockwise,
so the patrol keeps moving around the screen's edge.
"""

from __future__ import annotations

from . import common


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
        common.perimeter_waypoints(mx, my, mw, mh, box),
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
    waypoints = common.perimeter_waypoints(mx, my, mw, mh, box)
    return common.next_free(
        waypoints, current, mx, my, mw, mh, box, others, cursor
    ) or common.best_spot(waypoints, mx, my, mw, mh, box, others, cursor, current)
