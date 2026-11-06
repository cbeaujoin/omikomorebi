"""The geometry every position mode shares.

Candidate spots, overlap measurement, cursor avoidance, the clockwise walk
the rim modes use, and the clamp that keeps Omi's box on the monitor. The
mode modules describe *which* candidates to try; this module describes how
they are scored.
"""

from __future__ import annotations

from ..hyprland import BAR, BUBBLE_ROOM, MARGIN, OMI_BOX, inside, monitor

# The gap every candidate keeps from the screen's sides and bottom.
EDGE = 8

__all__ = [
    "BAR",
    "BUBBLE_ROOM",
    "EDGE",
    "MARGIN",
    "best_spot",
    "clamp",
    "empty_corner",
    "floor_spot",
    "free",
    "inside",
    "nearest",
    "next_free",
    "on_screen",
    "overlap_area",
    "overlaps",
    "perimeter_waypoints",
    "screen_corners",
    "window_corners",
]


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


def overlaps(omi: tuple[int, int], box: int, others: list[dict]) -> bool:
    return overlap_area(omi, box, others) > 0


def screen_corners(
    mx: int, my: int, mw: int, mh: int, box: int
) -> list[tuple[int, int]]:
    """The four screen corners, clockwise from the top-left.

    The top pair clears the bar; every pair keeps `EDGE` pixels from the
    screen's edges.
    """
    # 4px of air under the bar, like the original perches.
    top = my + BAR + 4
    bottom = my + mh - box - EDGE
    left = mx + EDGE
    right = mx + mw - box - EDGE
    return [(left, top), (right, top), (right, bottom), (left, bottom)]


def window_corners(active: dict, box: int) -> list[tuple[int, int]]:
    """Just outside the active window's corners, clockwise from above-right."""
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return []
    wx, wy, ww, wh = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    return [
        (wx + ww - box - MARGIN, wy - box),   # above the top-right corner
        (wx + ww + 16, wy),                    # beside the top-right corner
        (wx + ww + 16, wy + wh - box),         # beside the bottom-right corner
        (wx - box - 16, wy + wh - box),        # beside the bottom-left corner
        (wx - box - 16, wy),                   # beside the top-left corner
        (wx + MARGIN, wy - box),               # above the top-left corner
    ]


def perimeter_waypoints(
    mx: int, my: int, mw: int, mh: int, box: int
) -> list[tuple[int, int]]:
    """The eight perimeter stops, clockwise from the top-left corner.

    The walk is a needle-clock: TL, top-middle, TR, right-middle, BR,
    bottom-middle, BL, left-middle. Every stop keeps `EDGE` pixels from the
    screen's edges and sits below the bar.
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
    """Whether the box fits at `spot` below the bar and inside the edges."""
    x, y = spot
    return (
        x >= mx + EDGE
        and x + box <= mx + mw - EDGE
        and y >= my + BAR
        and y + box <= my + mh - EDGE
    )


def free(
    spot: tuple[int, int],
    box: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
) -> bool:
    """Whether a spot is clear of every window and of the pointer."""
    return not overlaps(spot, box, others) and not inside(spot, box, cursor)


def clamp(
    spot: tuple[int, int], mx: int, my: int, mw: int, mh: int, box: int
) -> tuple[int, int]:
    x, y = spot
    x = max(mx + EDGE, min(x, mx + mw - box - EDGE))
    y = max(my + BAR, min(y, my + mh - box - EDGE))
    return (x, y)


def best_spot(
    candidates: list[tuple[int, int]],
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """The candidate with the least overlap, then the nearest to `current`."""
    best: tuple[tuple[int, int], int, int] | None = None
    for x, y in candidates:
        if not on_screen((x, y), mx, my, mw, mh, box):
            continue
        area = overlap_area((x, y), box, others)
        if inside((x, y), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(y - current[1]) if current else 0
        score = (area, distance)
        if best is None or score < best[0]:
            best = (score, x, y)
    return (best[1], best[2]) if best else None


def nearest(
    candidates: list[tuple[int, int]], current: tuple[int, int] | None
) -> int:
    """The index of the candidate closest to `current` (0 when unknown)."""
    if current is None or not candidates:
        return 0
    best = 0
    best_distance: int | None = None
    for index, (x, y) in enumerate(candidates):
        distance = abs(x - current[0]) + abs(y - current[1])
        if best_distance is None or distance < best_distance:
            best = index
            best_distance = distance
    return best


def next_free(
    candidates: list[tuple[int, int]],
    current: tuple[int, int] | None,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
) -> tuple[int, int] | None:
    """The first candidate clockwise from `current` that is clear, else None."""
    if not candidates:
        return None
    start = nearest(candidates, current)
    for step in range(1, len(candidates) + 1):
        spot = candidates[(start + step) % len(candidates)]
        if on_screen(spot, mx, my, mw, mh, box) and free(spot, box, others, cursor):
            return spot
    return None


def floor_spot(
    mx: int,
    my: int,
    mw: int,
    mh: int,
    box: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None,
) -> tuple[int, int]:
    """The least-occupied spot along the screen's bottom edge."""
    bottom = my + mh - box - EDGE
    mid_lo = mx + mw * 0.35
    mid_hi = mx + mw * 0.65
    best: tuple[tuple[int, int], int, int] | None = None
    x = mx + EDGE
    while x <= mx + mw - box - EDGE:
        area = overlap_area((x, bottom), box, others)
        # Keep the centre bottom free unless every side is taken.
        if mid_lo < x + box / 2 < mid_hi:
            area += box * box
        # Never park under the pointer.
        if inside((x, bottom), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(bottom - current[1]) if current else 0
        score = (area, distance)
        if best is None or score < best[0]:
            best = (score, x, bottom)
        x += 160
    return (best[1], best[2]) if best else (mx + MARGIN, bottom)


def empty_corner(
    snap: dict,
    box: int = OMI_BOX,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """The emptiest corner (or floor), farthest from where Omi is.

    The one-shot tuck when Omi falls asleep: every mapped window is avoided,
    including the active one, so the sleeping face leaves the window it is
    ignoring. `None` when the snapshot has no usable monitor, or when no
    candidate clears the screen: the caller then leaves Omi where he is.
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
    cursor = snap.get("cursor")

    spots = screen_corners(mx, my, mw, mh, box)
    spots.append(floor_spot(mx, my, mw, mh, box, others, cursor, current))
    best: tuple[tuple[int, int], int, int] | None = None
    for x, y in spots:
        if not on_screen((x, y), mx, my, mw, mh, box):
            continue
        area = overlap_area((x, y), box, others)
        if inside((x, y), box, cursor):
            area += box * box * 2
        distance = abs(x - current[0]) + abs(y - current[1]) if current else 0
        score = (area, -distance)
        if best is None or score < best[0]:
            best = (score, x, y)
    return (best[1], best[2]) if best else None
