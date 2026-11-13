"""The geometry every placement shares.

A placement says *which* spots exist, in order. This module says how they are
clamped, which ones are usable, how a follow picks one, and how a roam steps to
the next. There is no pointer avoidance here: the only pointer rule in
movement is the click-safe guard in ``roaming.py``.

The active window may be overlapped (smart follow perches around it, and the
screen modes may cross it); every other mapped window is a hard obstacle when
a clear candidate exists, and the least-overlapped one is the fallback.
"""

from __future__ import annotations

from ..hyprland import BAR, MARGIN, OMI_BOX, monitor

# The gap every candidate keeps from the screen's sides and bottom.
EDGE = 8
# The distance a window perch keeps from the window's frame.
PERCH = 16

# How much a candidate may lose to the current stop and still keep it.
HYSTERESIS = 24
# Smart follow's corner choice: lower overlap wins, a larger free gap helps,
# and the pointer distance only breaks a tie. Adjust the weights to bias it.
CORNER_OVERLAP_WEIGHT = 1.0
CORNER_FREE_WEIGHT = 1.0

__all__ = [
    "BAR",
    "EDGE",
    "HYSTERESIS",
    "MARGIN",
    "OMI_BOX",
    "PERCH",
    "clamp",
    "distance",
    "empty_corner",
    "floor_spot",
    "nearest_index",
    "on_screen",
    "overlap_area",
    "perimeter_waypoints",
    "horizontal_zone",
    "stop_row",
    "vertical_zone",
    "pick_cursor",
    "pick_follow",
    "pick_nearest",
    "stop_zone",
    "pick_next",
    "pick_next_any",
    "screen_corners",
    "side_middle",
    "usable",
    "CORNER_FREE_WEIGHT",
    "CORNER_OVERLAP_WEIGHT",
    "FRAME_ORDER",
    "clamped_window_frame",
    "corner_pair",
    "corner_side",
    "window_corners",
    "window_frame",
]


# -------------------------------------------------------------------- geometry


def overlap_area(omi: tuple[int, int], box: int, others: list[dict]) -> int:
    px, py = omi
    area = 0
    for client in others:
        at = client.get("at") or []
        size = client.get("size") or []
        if len(at) != 2 or len(size) != 2:
            continue
        wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
        w = max(0, min(px + box, wx + ww) - max(px, wx))
        h = max(0, min(py + box, wy + wh) - max(py, wy))
        area += w * h
    return area


def non_active_overlap_area(
    omi: tuple[int, int], box: int, others: list[dict], active_address: str
) -> int:
    """How much of the box covers a window that is not the active one."""
    return overlap_area(
        omi,
        box,
        [
            client
            for client in others
            if str(client.get("address") or "") != active_address
        ],
    )


def screen_corners(
    mx: int, my: int, mw: int, mh: int, box: int
) -> list[tuple[int, int]]:
    """The four screen corners, clockwise from the top-left.

    The top pair clears the bar; every pair keeps `EDGE` pixels from the
    screen's edges.
    """
    top = my + BAR + 4
    bottom = my + mh - box - EDGE
    left = mx + EDGE
    right = mx + mw - box - EDGE
    return [(left, top), (right, top), (right, bottom), (left, bottom)]


# The eight frame stops, in `window_frame`'s clockwise order. Names exist so a
# caller can keep a subset without counting indexes.
FRAME_ORDER = ("tl", "tm", "tr", "rm", "br", "bm", "bl", "lm")


def window_frame(active: dict, box: int) -> list[tuple[int, int]]:
    """The eight perches around the active window, clockwise from the top-left.

    TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle. Each
    sits `PERCH` pixels outside the window's frame (the top/bottom middle
    clear the box, not just the frame). These are the pure outside positions;
    `clamped_window_frame` turns them into smart follow's inside fallback.
    """
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return []
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    mid_x = wx + ww // 2 - box // 2
    mid_y = wy + wh // 2 - box // 2
    return [
        (wx - box - PERCH, wy),                       # TL
        (mid_x, wy - box - PERCH),                    # top middle
        (wx + ww + PERCH, wy),                        # TR
        (wx + ww + PERCH, mid_y),                     # right middle
        (wx + ww + PERCH, wy + wh - box),             # BR
        (mid_x, wy + wh + PERCH),                     # bottom middle
        (wx - box - PERCH, wy + wh - box),            # BL
        (wx - box - PERCH, mid_y),                    # left middle
    ]


def clamped_window_frame(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    keep: tuple[str, ...] | None = None,
) -> list[tuple[int, int]]:
    """Smart follow's frame: outside where it fits, inside at the screen edge.

    A position whose outside box leaves the usable screen is clamped to the
    screen for the same position. There is no separate free-gap or neighbour
    preference: the 3 x 3 cell picks the position, and this only decides
    whether it sits outside the window or inside it at the edge.

    `keep` names a subset of `FRAME_ORDER` (default: all eight), so a place can
    leave a stop in the geometry and still not offer it.
    """
    spots: list[tuple[int, int]] = []
    for name, spot in zip(FRAME_ORDER, window_frame(active, box)):
        if keep is not None and name not in keep:
            continue
        spots.append(clamp(spot, mx, my, mw, mh, box))
    return spots


def corner_pair(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    zone: str,
    row: str,
) -> list[tuple[int, int]]:
    """The two outside choices at a corner: side-aligned or edge-aligned.

    For BL this is Left-Bottom (beside the left edge) and Bottom-Left (below
    the bottom edge). Both are clamped to the screen; the smart follow picks
    one by the corner score.
    """
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return []
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    pair: list[tuple[int, int]]
    if zone == "left" and row == "top":
        pair = [(wx - box - PERCH, wy), (wx, wy - box - PERCH)]
    elif zone == "right" and row == "top":
        pair = [(wx + ww + PERCH, wy), (wx + ww - box, wy - box - PERCH)]
    elif zone == "left" and row == "bottom":
        pair = [(wx - box - PERCH, wy + wh - box), (wx, wy + wh + PERCH)]
    elif zone == "right" and row == "bottom":
        pair = [(wx + ww + PERCH, wy + wh - box), (wx + ww - box, wy + wh + PERCH)]
    else:
        return []
    return [clamp(spot, mx, my, mw, mh, box) for spot in pair]


def corner_side(
    current: tuple[int, int] | None,
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
) -> str | None:
    """The side of the corner the character is on, if `current` is a corner.

    Used when the pointer enters the centre cell from a diagonal: the character
    moves to the middle of the same side (ML from BL/TL, MR from BR/TR).
    """
    if current is None:
        return None
    for zone, row in (
        ("left", "top"),
        ("right", "top"),
        ("left", "bottom"),
        ("right", "bottom"),
    ):
        if current in corner_pair(active, box, mx, my, mw, mh, zone, row):
            return zone
    return None


def side_middle(
    side: str,
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
) -> tuple[int, int] | None:
    """The middle-left or middle-right perch, clamped to the screen."""
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return None
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    mid_y = wy + wh // 2 - box // 2
    if side == "left":
        return clamp((wx - box - PERCH, mid_y), mx, my, mw, mh, box)
    if side == "right":
        return clamp((wx + ww + PERCH, mid_y), mx, my, mw, mh, box)
    return None


def window_corners(active: dict, box: int) -> list[tuple[int, int]]:
    """The four window perches, clockwise: TL, TR, BR, BL."""
    frame = window_frame(active, box)
    return [frame[0], frame[2], frame[4], frame[6]] if frame else []


def perimeter_waypoints(
    mx: int, my: int, mw: int, mh: int, box: int
) -> list[tuple[int, int]]:
    """The eight screen stops, clockwise from the top-left.

    TL, top-middle, TR, right-middle, BR, bottom-middle, BL, left-middle.
    """
    left = mx + EDGE
    right = mx + mw - box - EDGE
    top = my + BAR + EDGE
    bottom = my + mh - box - EDGE
    middle_x = (left + right) // 2
    middle_y = (top + bottom) // 2
    return [
        (left, top),
        (middle_x, top),
        (right, top),
        (right, middle_y),
        (right, bottom),
        (middle_x, bottom),
        (left, bottom),
        (left, middle_y),
    ]


def on_screen(
    spot: tuple[int, int], mx: int, my: int, mw: int, mh: int, box: int
) -> bool:
    """Whether the box fits below the bar and inside the screen edges."""
    x, y = spot
    return (
        x >= mx + EDGE
        and x + box <= mx + mw - EDGE
        and y >= my + BAR
        and y + box <= my + mh - EDGE
    )


def usable(
    spot: tuple[int, int],
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    active_address: str,
) -> bool:
    """On screen and clear of every window that is not the active one."""
    return on_screen(spot, mx, my, mw, mh, box) and (
        non_active_overlap_area(spot, box, others, active_address) == 0
    )


def clamp(
    spot: tuple[int, int], mx: int, my: int, mw: int, mh: int, box: int
) -> tuple[int, int]:
    x, y = spot
    x = max(mx + EDGE, min(x, mx + mw - box - EDGE))
    y = max(my + BAR, min(y, my + mh - box - EDGE))
    return (x, y)


def distance(a: tuple[int, int], b: tuple[int, int]) -> int:
    return abs(a[0] - b[0]) + abs(a[1] - b[1])


def nearest_index(
    candidates: list[tuple[int, int]], current: tuple[int, int] | None
) -> int:
    """The index of the candidate closest to `current` (0 when unknown)."""
    if current is None or not candidates:
        return 0
    best = 0
    best_distance: int | None = None
    for index, spot in enumerate(candidates):
        value = distance(spot, current)
        if best_distance is None or value < best_distance:
            best = index
            best_distance = value
    return best


# ----------------------------------------------------------------- the picks


def _clear(
    candidates: list[tuple[int, int]],
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    active_address: str,
) -> list[tuple[int, int]]:
    return [
        spot
        for spot in candidates
        if on_screen(spot, mx, my, mw, mh, box)
        and non_active_overlap_area(spot, box, others, active_address) == 0
    ]


def pick_follow(
    candidates: list[tuple[int, int]],
    current: tuple[int, int] | None,
    policy: str,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    active_address: str,
    cursor: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """The spot for a reactive follow.

    ``ordered`` takes the first clear candidate (the mode's preference).
    ``nearest`` keeps movement small. ``cursor`` takes the clear candidate
    nearest the pointer, with hysteresis around the current stop.
    """
    clear = _clear(candidates, box, mx, my, mw, mh, others, active_address)
    if not clear:
        return None

    if policy == "cursor" and cursor is not None:
        best = min(clear, key=lambda spot: distance(spot, cursor))
        if current is not None and current in clear:
            if distance(current, cursor) <= distance(best, cursor) + HYSTERESIS:
                return current
        return best

    if policy == "ordered":
        return clear[0]

    if current is None:
        return clear[0]
    return min(clear, key=lambda spot: distance(spot, current))


def horizontal_zone(active: dict, cursor: tuple[int, int] | None) -> str | None:
    """Left, centre or right third of the active window under the cursor."""
    if cursor is None:
        return None
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return None
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    if not (wx <= cursor[0] <= wx + ww and wy <= cursor[1] <= wy + wh):
        return None
    if cursor[0] < wx + ww / 3:
        return "left"
    if cursor[0] < wx + 2 * ww / 3:
        return "center"
    return "right"


def stop_zone(spot: tuple[int, int], active: dict, box: int) -> str:
    """Which horizontal third of the window a perch belongs to.

    The character's centre is compared with the window's own thirds, so a
    clamped stop on a screen-edge window keeps the side it was meant for (the
    left column is still the left column when it sits at x=8).
    """
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return "center"
    wx, ww = int(at[0]), int(size[0])
    centre = spot[0] + box / 2
    if centre < wx + ww / 3:
        return "left"
    if centre < wx + 2 * ww / 3:
        return "center"
    return "right"


def vertical_zone(active: dict, cursor: tuple[int, int] | None) -> str | None:
    """Top, centre or bottom third of the active window under the cursor."""
    if cursor is None:
        return None
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return None
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    if not (wx <= cursor[0] <= wx + ww and wy <= cursor[1] <= wy + wh):
        return None
    if cursor[1] < wy + wh / 3:
        return "top"
    if cursor[1] < wy + 2 * wh / 3:
        return "center"
    return "bottom"


def stop_row(spot: tuple[int, int], active: dict, box: int) -> str:
    """Which vertical third of the window a perch belongs to."""
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return "center"
    wy, wh = int(at[1]), int(size[1])
    centre = spot[1] + box / 2
    if centre < wy + wh / 3:
        return "top"
    if centre < wy + 2 * wh / 3:
        return "center"
    return "bottom"


def pick_cursor(
    candidates: list[tuple[int, int]],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """The frame stop nearest the pointer, keeping the current within hysteresis.

    Smart follow's frame is the anchor, so other windows do not filter these
    candidates: the character may sit over a neighbouring window.
    """
    if not candidates or cursor is None:
        return None
    best = min(candidates, key=lambda spot: distance(spot, cursor))
    if current is not None and current in candidates:
        if distance(current, cursor) <= distance(best, cursor) + HYSTERESIS:
            return current
    return best


def pick_nearest(
    candidates: list[tuple[int, int]],
    current: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """The frame stop nearest the current spot (cursor outside the window)."""
    if not candidates:
        return None
    if current is None:
        return candidates[0]
    return min(candidates, key=lambda spot: distance(spot, current))


def pick_next_any(
    candidates: list[tuple[int, int]],
    current: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """The next candidate in order, wrapping, without the window clear filter."""
    if not candidates:
        return None
    start = nearest_index(candidates, current) if current is not None else -1
    return candidates[(start + 1) % len(candidates)]


def pick_next(
    candidates: list[tuple[int, int]],
    current: tuple[int, int] | None,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    active_address: str,
) -> tuple[int, int] | None:
    """The next clear candidate in the declared order, wrapping."""
    on = [spot for spot in candidates if on_screen(spot, mx, my, mw, mh, box)]
    if not on:
        return None
    start = nearest_index(on, current) if current is not None else -1
    for step in range(1, len(on) + 1):
        spot = on[(start + step) % len(on)]
        if non_active_overlap_area(spot, box, others, active_address) == 0:
            return spot
    return None


# --------------------------------------------------------------- the floor


def floor_spot(
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
    others: list[dict],
    active_address: str = "",
    current: tuple[int, int] | None = None,
) -> tuple[int, int]:
    """The least-occupied spot along the screen's bottom edge.

    Other windows are avoided; the active window may be crossed. The centre
    third is penalised so the floor's middle stays available for the bubble.
    """
    bottom = my + mh - box - EDGE
    mid_lo = mx + mw * 0.35
    mid_hi = mx + mw * 0.65
    best: tuple[tuple[int, int], int] | None = None
    x = mx + EDGE
    while x <= mx + mw - box - EDGE:
        area = non_active_overlap_area((x, bottom), box, others, active_address)
        if mid_lo < x + box / 2 < mid_hi:
            area += box * box
        score = (area, distance((x, bottom), current) if current else 0)
        if best is None or score < best[0]:
            best = (score, x)
        x += 160
    return (best[1], bottom) if best else (mx + MARGIN, bottom)


def empty_corner(
    snap: dict,
    box: int = OMI_BOX,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """The emptiest corner (or floor), farthest from where Omi is.

    The one-shot tuck when Omi falls asleep: every mapped window is avoided,
    including the active one, so the sleeping face leaves the window it is
    ignoring. `None` when the snapshot has no usable monitor, or when no
    candidate clears the screen.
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
    others = [
        client
        for client in snap.get("clients") or []
        if client.get("mapped") and not client.get("hidden")
    ]

    spots = screen_corners(mx, my, mw, mh, box)
    spots.append(floor_spot(mx, my, mw, mh, box, others, "", current))
    best: tuple[tuple[int, int], tuple[int, int]] | None = None
    for spot in spots:
        if not on_screen(spot, mx, my, mw, mh, box):
            continue
        area = overlap_area(spot, box, others)
        away = -distance(spot, current) if current else 0
        score = (area, away)
        if best is None or score < best[0]:
            best = (score, spot)
    return best[1] if best else None
