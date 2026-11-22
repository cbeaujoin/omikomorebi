"""Smart follow: sit outside the active window's frame, nearest the pointer.

The hard rule is that the character **never covers the active window**. The
pointer's 3x3 cell asks for a frame stop (a weighted pair at the corners); when
that stop has no outside room — a perch clamped onto the window at a screen
edge — the follow takes the **nearest outside stop** to it instead, ignoring
the cell. ML falls back to MR, TL to TR, and so on: the position mirrors or
slides rather than the character sitting on the window. The cell still says
what the user meant; the room decides what is possible.

When the window leaves no outside stop at all (a full-screen window), the
follow takes the stop that covers it least, nearest the current spot: he sits
at the rim instead of wherever he happened to be, and does not crawl around as
the pointer moves. There is no autonomous roam either way: the pointer is the
clock.
"""

from __future__ import annotations

from . import common, corner

FOLLOWS_WINDOWS = True
FOLLOWS_CURSOR = True
ROAMS = False

# The middle stops by name in `common.window_frame`'s documented clockwise
# order (TL, tm, TR, rm, BR, bm, BL, lm), so the code names a stop instead of
# counting it. A corner goes through `common.corner_pair` instead.
MIDDLE_INDEX = {"tm": 1, "rm": 3, "bm": 5, "lm": 7}


def frame(
    active: dict, box: int, mx: int, my: int, mw: int, mh: int
) -> list[tuple[int, int]]:
    """The eight perches, clamped to the screen (some may cover the window)."""
    return common.clamped_window_frame(active, box, mx, my, mw, mh)


def outside(
    active: dict, box: int, mx: int, my: int, mw: int, mh: int
) -> list[tuple[int, int]]:
    """The perches that sit fully outside the active window."""
    return [
        spot
        for spot in frame(active, box, mx, my, mw, mh)
        if common.overlap_area(spot, box, [active]) == 0
    ]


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
    return outside(active, box, mx, my, mw, mh)


def follow(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
    reanchor: bool = False,
) -> tuple[int, int] | None:
    """The stop for this pointer: outside whenever the window leaves room."""
    perches = frame(active, box, mx, my, mw, mh)
    spots = [spot for spot in perches if common.overlap_area(spot, box, [active]) == 0]
    zone = row = None
    if cursor is not None:
        zone = common.horizontal_zone(active, cursor)
        row = common.vertical_zone(active, cursor)

    # The centre cell has no stop of its own. From a corner it steps to that
    # side's middle; otherwise it keeps the spot it has. A middle that would
    # be inside the window takes the nearest outside stop instead.
    if cursor is not None and zone == "center" and row == "center" and not reanchor:
        if current is not None:
            side = common.corner_side(current, active, box, mx, my, mw, mh)
            if side is not None:
                middle = common.side_middle(side, active, box, mx, my, mw, mh)
                if middle is not None and middle != current:
                    if common.overlap_area(middle, box, [active]) == 0:
                        return middle
                    if not spots:
                        return _least_covering(perches, active, box, middle)
                    return _nearest(spots, middle, current)
            if current in spots:
                return current
            if not spots:
                return _least_covering(perches, active, box, current)
            return _nearest(spots, current, current)
        if not spots:
            return _least_covering(perches, active, box, cursor)
        return common.pick_cursor(spots, cursor, None)

    if cursor is None:
        return common.pick_nearest(spots or perches, current)

    wanted = _cell_wanted(active, box, mx, my, mw, mh, others, perches, cursor, zone, row)
    if wanted is None:
        return common.pick_cursor(spots or perches, cursor, current)
    if common.overlap_area(wanted, box, [active]) == 0:
        # A middle outside, or a corner choice that is outside: use it.
        return wanted
    if not spots:
        # No outside stop at all (full-screen): the least-covering stop, and
        # the current spot wins a tie so the rim does not crawl with the mouse.
        return _least_covering(perches, active, box, current or wanted)
    return _nearest(spots, wanted, current)


def _cell_wanted(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    perches: list[tuple[int, int]],
    cursor: tuple[int, int] | None,
    zone: str | None,
    row: str | None,
) -> tuple[int, int] | None:
    """What the pointer's cell asks for, before the outside rule."""
    if cursor is None or zone is None or row is None:
        return None
    if zone in ("left", "right") and row in ("top", "bottom"):
        pair = common.corner_pair(active, box, mx, my, mw, mh, zone, row)
        usable = [
            spot
            for spot in pair
            if common.overlap_area(spot, box, [active]) == 0
        ]
        if usable:
            return corner.choose(
                usable, box, mx, my, mw, mh, others, active=active, cursor=cursor
            )
        return corner.choose(
            pair, box, mx, my, mw, mh, others, active=active, cursor=cursor
        )
    name = {
        ("center", "top"): "tm",
        ("right", "center"): "rm",
        ("center", "bottom"): "bm",
        ("left", "center"): "lm",
    }.get((zone, row))
    if name is None:
        return None
    return perches[MIDDLE_INDEX[name]]


def _nearest(
    spots: list[tuple[int, int]],
    wanted: tuple[int, int],
    current: tuple[int, int] | None,
) -> tuple[int, int]:
    """The outside stop closest to what the cell asked for, with hysteresis."""
    best = min(spots, key=lambda spot: common.distance(spot, wanted))
    if (
        current in spots
        and common.distance(current, wanted)
        <= common.distance(best, wanted) + common.HYSTERESIS
    ):
        return current
    return best


def _least_covering(
    perches: list[tuple[int, int]],
    active: dict,
    box: int,
    anchor: tuple[int, int] | None,
) -> tuple[int, int]:
    """The stop that covers the window least, nearest the anchor on a tie."""
    return min(
        perches,
        key=lambda spot: (
            common.overlap_area(spot, box, [active]),
            common.distance(spot, anchor) if anchor is not None else 0,
        ),
    )
