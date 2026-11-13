"""Smart follow: sit on the active window's frame, on the cursor's stop.

The stops are the window perimeter minus the two middle-of-an-edge ones (see
`DISABLED_STOPS`): TL, TR, right-middle, BR, BL, left-middle. The reactive
follow chooses the stop nearest the pointer, with a little hysteresis, so the
character stays on the side the user is working. There is no autonomous roam:
the cursor steers.
"""

from __future__ import annotations

from . import common

FOLLOWS_WINDOWS = True
FOLLOWS_CURSOR = True
ROAMS = False

# The frame stops smart follow does not offer, by `common.FRAME_ORDER` name.
# The top and bottom middles are kept in the geometry but switched off: parked
# dead centre above or below the active window, the character sits under the
# bar or in the way of the next window, and it reads as an obstacle while the
# user works. Keeping them named here (rather than deleting them) is the hook
# for a future grid UI that lets the user choose the accepted stops.
DISABLED_STOPS = frozenset({"tm", "bm"})

# What is left, in frame order; the ring the pointer's cell picks from.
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
    return common.clamped_window_frame(
        active, box, mx, my, mw, mh, keep=STOPS
    )


def disabled_spots(
    active: dict, box: int, mx: int, my: int, mw: int, mh: int
) -> list[tuple[int, int]]:
    """Where the disabled stops would sit: what the follow must not rest on."""
    return common.clamped_window_frame(
        active, box, mx, my, mw, mh, keep=tuple(DISABLED_STOPS)
    )
