"""Whitespace: park in the empty space between the windows.

Every maximal empty rectangle that can hold the box is a candidate. Inside
the winning rectangle Omi sits at `current` clamped into it, so he stays put
while his gap still fits; the rectangle closest to him wins, the biggest gap
breaking ties, and a gap whose anchor covers the cursor loses to any clean
one. A tick re-runs the same choice, so a parked Omi stays parked.
"""

from __future__ import annotations

from ..hyprland import BAR, inside
from . import common


def _obstacles(
    others: list[dict], mx: int, my: int, mw: int, mh: int
) -> list[tuple[int, int, int, int]]:
    """The mapped windows, clipped to the monitor, plus the bar."""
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
    wins.append((mx, my, mx + mw, my + BAR))
    return wins


def _gaps(
    wins: list[tuple[int, int, int, int]],
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
) -> list[tuple[int, int, int, int]]:
    """The empty rectangles that can hold the box, as (x, y, w, h).

    A maximal empty rectangle rests on a window's (or the bar's) bottom edge
    and stops at a window's top edge or the screen's bottom, so the bands
    between those lines hold them all.
    """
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


def _best(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> tuple[int, int] | None:
    gaps = _gaps(_obstacles(others, mx, my, mw, mh), mx, my, mw, mh, box)
    if not gaps:
        return common.floor_spot(mx, my, mw, mh, box, others, cursor, current)
    aim = current
    if aim is None:
        # First placement: aim for the active window's centre, else the
        # monitor's.
        at = active.get("at") or []
        size = active.get("size") or []
        if len(at) == 2 and len(size) == 2:
            aim = (int(at[0]) + int(size[0]) // 2, int(at[1]) + int(size[1]) // 2)
        else:
            aim = (mx + mw // 2, my + mh // 2)
    best: tuple[tuple[int, int, int], tuple[int, int]] | None = None
    for x0, y0, w, h in gaps:
        x = max(x0, min(aim[0], x0 + w - box))
        y = max(y0, min(aim[1], y0 + h - box))
        blocked = 1 if inside((x, y), box, cursor) else 0
        distance = abs(x - aim[0]) + abs(y - aim[1])
        score = (blocked, distance, -(w * h))
        if best is None or score < best[0]:
            best = (score, (x, y))
    return best[1] if best else None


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
    return _best(active, box, mx, my, mw, mh, others, cursor, current)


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
    return _best(active, box, mx, my, mw, mh, others, cursor, current)
