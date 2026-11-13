"""Smart follow: sit outside the active window's frame, on the cursor's stop.

The stops are the eight window-perimeter positions (TL, top-middle, TR,
right-middle, BR, bottom-middle, BL, left-middle), but a stop is only offered
when its box sits **fully outside** the active window. That is the hard rule:
the character never covers the window it follows. When a window leaves no room
outside (maximised, or touching every edge), smart follow holds its spot
instead of crawling along the edge.

`DISABLED_STOPS` is empty today: every stop is a candidate. It stays as the
hook for a future grid UI that lets the user accept or disable stops.

The reactive follow chooses the offered stop nearest the pointer, with a little
hysteresis, so the character stays on the side the user is working. There is no
autonomous roam: the cursor steers.
"""

from __future__ import annotations

from . import common

FOLLOWS_WINDOWS = True
FOLLOWS_CURSOR = True
ROAMS = False

# The frame stops smart follow does not offer, by `common.FRAME_ORDER` name.
# Empty: all eight stops are offered, subject to the outside rule below. A
# future grid UI writes the user's accepted stops here.
DISABLED_STOPS: frozenset[str] = frozenset()

# What is left, in frame order.
STOPS = tuple(name for name in common.FRAME_ORDER if name not in DISABLED_STOPS)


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
    """The offered stops, each clamped to the screen but outside `active`.

    `clamped_window_frame` moves a perch onto the window at a screen edge; that
    is exactly the position this place refuses, so it is filtered out here
    rather than scored.
    """
    frame = common.clamped_window_frame(active, box, mx, my, mw, mh, keep=STOPS)
    return [
        spot
        for spot in frame
        if common.overlap_area(spot, box, [active]) == 0
    ]
