"""Sleep: the one-shot tuck into an empty corner.

Not a position mode — it runs once, when Omi falls asleep, and ignores the
user's chosen mode entirely (`still` included): the sleeping face should
leave the window it is ignoring. The candidates and the scoring are the
wander kind's; the floor's spot of last resort is not, so when nothing is
free Omi stays where he is rather than being shoved onto a window.
"""

from __future__ import annotations

from ..stage import OMI_BOX, inside, monitor
from . import common


def sleep_spot(
    snap: dict,
    box: int = OMI_BOX,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """The emptiest corner (or floor), farthest from where Omi is.

    `None` when the snapshot has no usable monitor, or no candidate clears
    the screen bounds: the caller then leaves Omi where he is.
    """
    entry = monitor(snap)
    if not entry:
        return None
    mx = int(entry.get("x", 0))
    my = int(entry.get("y", 0))
    mw = int(entry.get("width", 0))
    mh = int(entry.get("height", 0))
    if mw <= 0 or mh <= 0:
        return None
    # Every mapped window is avoided, including the active one.
    others = [
        client
        for client in snap.get("clients") or []
        if client.get("mapped") and not client.get("hidden")
    ]
    cursor = snap.get("cursor")

    spots = common.screen_corners(mx, my, mw, mh, box)
    spots.append(common.floor_spot(mx, my, mw, mh, box, others, cursor, current))
    best: tuple[tuple[int, int], int, int] | None = None
    for x, y in spots:
        if x < mx + 8 or x + box > mx + mw - 8:
            continue
        if y < my + 52 or y + box > my + mh - 8:
            continue
        area = common.overlap_area((x, y), box, others)
        if inside((x, y), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(y - current[1]) if current else 0
        score = (area, -distance)
        if best is None or score < best[0]:
            best = (score, x, y)
    return (best[1], best[2]) if best else None
