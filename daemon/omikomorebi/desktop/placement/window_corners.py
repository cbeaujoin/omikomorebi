"""Window corners: the active window's four corners, TL → TR → BR → BL.

Each corner has two outside choices (side-aligned or edge-aligned); the same
weighted choice as smart follow picks one per corner. The choice depends only
on the snapshot, never on the character's current spot: the four corners must not
move under a roam. Outside the active window is a **hard rule** here: a spot
clamped inside it is used only when both choices are inside (the edge of a
full-height window). A follow always goes to TL; roaming steps through the four
chosen corners on the current active window.
"""

from __future__ import annotations

from . import common, corner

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
    # `current` is unused on purpose: the corner choice is stable for a given
    # snapshot, so the roam always visits the same four spots.
    chosen: list[tuple[int, int]] = []
    for zone, row in (
        ("left", "top"),
        ("right", "top"),
        ("right", "bottom"),
        ("left", "bottom"),
    ):
        pair = common.corner_pair(active, box, mx, my, mw, mh, zone, row)
        spot = corner.choose(
            pair,
            box,
            mx,
            my,
            mw,
            mh,
            others,
            active=active,
            outside_first=True,
        )
        if spot is not None:
            chosen.append(spot)
    return chosen
