"""Whitespace: park in the empty space between the windows.

Every maximal empty rectangle that can hold the box is a candidate. Inside a
rectangle the character sits at `current` clamped into it, so he stays put
while his gap still fits. The rectangles are ordered by distance to him (or to
the active window's centre on first placement), then by size, so a follow
takes the nearest gap and a roam steps to the next one.
"""

from __future__ import annotations

from .common import EDGE
from . import common

FOLLOWS_WINDOWS = True
FOLLOWS_CURSOR = False
ROAMS = True


def _obstacles(
    others: list[dict], mx: int, my: int, mw: int, mh: int
) -> list[tuple[int, int, int, int]]:
    """The mapped windows, clipped to the work area, plus the gap under the bar."""
    wins: list[tuple[int, int, int, int]] = []
    for client in others:
        at = client.get("at") or []
        size = client.get("size") or []
        if len(at) != 2 or len(size) != 2:
            continue
        x0 = max(mx, int(at[0]))
        y0 = max(my, int(at[1]))
        x1 = min(mx + mw, int(at[0]) + int(size[0]))
        y1 = min(my + mh, int(at[1]) + int(size[1]))
        if x1 > x0 and y1 > y0:
            wins.append((x0, y0, x1, y1))
    wins.append((mx, my, mx + mw, my + EDGE))
    return wins


def _gaps(
    wins: list[tuple[int, int, int, int]],
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
) -> list[tuple[int, int, int, int]]:
    """The empty rectangles that can hold the box, as (x, y, w, h)."""
    left, right = mx, mx + mw
    gaps: list[tuple[int, int, int, int]] = []
    tops = sorted({y1 for _, _, _, y1 in wins})
    floors = sorted({y0 for _, y0, _, _ in wins} | {my + mh})
    for top in tops:
        for floor_y in floors:
            height = floor_y - top
            if height < box:
                continue
            spans = sorted(
                (max(x0, left), min(x1, right))
                for x0, y0, x1, y1 in wins
                if y0 < floor_y and y1 > top
            )
            edge = left
            for x0, x1 in spans:
                if x0 > edge and x0 - edge >= box:
                    gaps.append((edge, top, x0 - edge, height))
                edge = max(edge, x1)
            if right - edge >= box:
                gaps.append((edge, top, right - edge, height))
    return gaps


def free_area_at(
    spot: tuple[int, int],
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
) -> int:
    """Area of the free rectangle that contains the box at ``spot``.

    Smart follow uses this only to break the corner choice between the two
    outside positions: a larger empty rectangle means more free space around
    the corner. Zero when the box is not fully in a free gap.
    """
    for x0, y0, w, h in _gaps(_obstacles(others, mx, my, mw, mh), mx, my, mw, mh, box):
        if (
            x0 <= spot[0]
            and spot[0] + box <= x0 + w
            and y0 <= spot[1]
            and spot[1] + box <= y0 + h
        ):
            return w * h
    return 0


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
    gaps = _gaps(_obstacles(others, mx, my, mw, mh), mx, my, mw, mh, box)
    if not gaps:
        # No free gap fits the box: behave as screen corners instead of the
        # floor, so the character still has a ring to follow and roam.
        return common.screen_corners(mx, my, mw, mh, box)
    aim = current
    if aim is None:
        at = active.get("at") or []
        size = active.get("size") or []
        if len(at) == 2 and len(size) == 2:
            aim = (int(at[0]) + int(size[0]) // 2, int(at[1]) + int(size[1]) // 2)
        else:
            aim = (mx + mw // 2, my + mh // 2)
    scored: list[tuple[tuple[int, int], tuple[int, int]]] = []
    for x0, y0, w, h in gaps:
        x = max(x0, min(aim[0], x0 + w - box))
        y = max(y0, min(aim[1], y0 + h - box))
        scored.append(((common.distance((x, y), aim), -(w * h)), (x, y)))
    scored.sort()
    return [spot for _, spot in scored]
