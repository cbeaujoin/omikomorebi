"""The placement layer: where the character can sit, in order.

A placement is a module with a ``candidates`` function and three flags. It
says *where* the spots are; ``roaming.py`` says *when* to take one.

- ``FOLLOWS_WINDOWS`` — an active-window change is a reactive trigger.
- ``FOLLOWS_CURSOR`` — the stop is chosen by the pointer (smart follow).
- ``ROAMS`` — the motion profile can step to the next stop.

The dispatcher resolves the monitor and the windows, keeps only on-screen
candidates, and clamps the final spot. A follow takes the clear candidate
nearest the current spot (or the pointer), then falls back to the floor; a
roam takes the next clear candidate in the declared order.
"""

from __future__ import annotations

from dataclasses import dataclass
from types import ModuleType

from .. import hyprland
from . import (
    common,
    manual,
    screen_corners,
    screen_perimeter,
    smart_follow,
    whitespace,
    window_corners,
    window_perimeter,
)


@dataclass(frozen=True)
class Placement:
    id: str
    module: ModuleType
    follows_windows: bool
    follows_cursor: bool
    roams: bool

    @property
    def floor_fallback(self) -> bool:
        """Whether the floor is used when the place has no candidate.

        Manual is the only place with no follow trigger and no roam, so it has
        nowhere to fall back to.
        """
        return self.follows_windows or self.follows_cursor or self.roams

    @property
    def follow_policy(self) -> str:
        if self.follows_cursor:
            return "cursor"
        if self.id in (
            "window_corners",
            "window_perimeter",
            "screen_corners",
            "screen_perimeter",
            # Whitespace orders its gaps by distance to the current spot, so the
            # first candidate is the nearest gap; with no gap it is TL of the
            # screen-corner fallback.
            "whitespace",
        ):
            return "ordered"
        return "nearest"


def _placement(module: ModuleType, mode: str) -> Placement:
    return Placement(
        id=mode,
        module=module,
        follows_windows=bool(getattr(module, "FOLLOWS_WINDOWS", False)),
        follows_cursor=bool(getattr(module, "FOLLOWS_CURSOR", False)),
        roams=bool(getattr(module, "ROAMS", True)),
    )


_MANUAL = _placement(manual, "free_placement")

PLACEMENTS: dict[str, Placement] = {
    "smart_follow": _placement(smart_follow, "smart_follow"),
    "window_corners": _placement(window_corners, "window_corners"),
    "window_perimeter": _placement(window_perimeter, "window_perimeter"),
    "screen_corners": _placement(screen_corners, "screen_corners"),
    "screen_perimeter": _placement(screen_perimeter, "screen_perimeter"),
    "whitespace": _placement(whitespace, "whitespace"),
    # `free_placement` is the published config value; `manual` is accepted too
    # so a hand-edited config can use the name shown in the Movement UI.
    "free_placement": _MANUAL,
    "manual": _MANUAL,
}


def get(mode: str) -> Placement:
    """The placement, falling back to smart follow for an unknown value."""
    return PLACEMENTS.get(str(mode or ""), PLACEMENTS["smart_follow"])


def _layout(snap: dict) -> tuple[dict, list[dict], int, int, int, int, str] | None:
    """The focused monitor, the mapped windows and the active window."""
    entry = hyprland.monitor(snap)
    if not entry:
        return None
    mx = int(entry.get("x", 0))
    my = int(entry.get("y", 0))
    mw = int(entry.get("width", 0))
    mh = int(entry.get("height", 0))
    if mw <= 0 or mh <= 0:
        return None
    active = snap.get("active") or {}
    others = [
        client
        for client in snap.get("clients") or []
        if client.get("mapped") and not client.get("hidden")
    ]
    active_address = str(active.get("address") or "")
    return active, others, mx, my, mw, mh, active_address


def candidates(
    snap: dict,
    box: int = hyprland.OMI_BOX,
    mode: str = "smart_follow",
    current: tuple[int, int] | None = None,
) -> list[tuple[int, int]]:
    """The placement's spots, on this monitor and on screen, in order."""
    layout = _layout(snap)
    if layout is None:
        return []
    active, others, mx, my, mw, mh, _ = layout
    module = get(mode).module
    found = module.candidates(active, box, mx, my, mw, mh, others, current)
    # Gaps can share an anchor (two free rectangles touching the same clamped
    # point); keep the first occurrence so a roam always has a real next stop.
    seen: set[tuple[int, int]] = set()
    spots: list[tuple[int, int]] = []
    for spot in found:
        if spot in seen or not common.on_screen(spot, mx, my, mw, mh, box):
            continue
        seen.add(spot)
        spots.append(spot)
    return spots


def follow(
    snap: dict,
    box: int = hyprland.OMI_BOX,
    mode: str = "smart_follow",
    current: tuple[int, int] | None = None,
    cursor: tuple[int, int] | None = None,
    reanchor: bool = False,
) -> tuple[int, int] | None:
    """The spot for a reactive follow, or the floor fallback."""
    layout = _layout(snap)
    if layout is None:
        return None
    active, others, mx, my, mw, mh, active_address = layout
    placement = get(mode)
    spots = candidates(snap, box, mode, current)
    if placement.follows_cursor:
        # Smart follow never covers the window it follows. The place owns the
        # choice (its cell, its mirroring); the dispatcher owns the hold: a
        # window with no outside stop at all keeps the current spot.
        choose = getattr(placement.module, "follow", None)
        found = (
            choose(
                active, box, mx, my, mw, mh, others, cursor, current, reanchor
            )
            if choose is not None
            else common.pick_cursor(spots, cursor, current)
        )
        if found is None and current is not None:
            return current
    elif placement.follow_policy == "ordered":
        # Corners/perimeter window places and screen corners: a follow always
        # goes to TL. The first spot is the placement's own choice, so no
        # window filter here.
        found = spots[0] if spots else None
    else:
        found = common.pick_follow(
            spots,
            current,
            placement.follow_policy,
            box,
            mx,
            my,
            mw,
            mh,
            others,
            active_address,
            cursor,
        )
    if found is None:
        if not placement.floor_fallback:
            return None
        found = common.floor_spot(
            mx, my, mw, mh, box, others, active_address, current
        )
    return common.clamp(found, mx, my, mw, mh, box)


def next(
    snap: dict,
    box: int = hyprland.OMI_BOX,
    mode: str = "smart_follow",
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    """The next spot for an autonomous move, or None."""
    placement = get(mode)
    if not placement.roams:
        return None
    layout = _layout(snap)
    if layout is None:
        return None
    _, others, mx, my, mw, mh, active_address = layout
    spots = candidates(snap, box, mode, current)
    if mode in (
        "window_corners",
        "window_perimeter",
        "screen_corners",
        "screen_perimeter",
        # Whitespace gaps are clear by construction, so stepping without the
        # clear filter is the same walk; in the no-gap fallback it walks the
        # screen-corner ring.
        "whitespace",
    ):
        # The chosen stops are the ring; step to the next one even when a
        # neighbouring window touches it (the placement chose it).
        found = common.pick_next_any(spots, current)
    else:
        found = common.pick_next(
            spots, current, box, mx, my, mw, mh, others, active_address
        )
    if found is None:
        found = common.floor_spot(
            mx, my, mw, mh, box, others, active_address, current
        )
    return common.clamp(found, mx, my, mw, mh, box)


from .common import empty_corner  # noqa: E402,F401
