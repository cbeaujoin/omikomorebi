"""When Omi moves: the dwell, the follow, and the idle alternation.

The position modes decide *where*; this module decides *whether* and *when*:
a window switch or a cursor move follows within the next tick, idle moves
alternate sticky/wander, and nothing moves while asleep, talking, thinking,
or with a bubble up. A move under `MIN_MOVE` pixels is not worth a push.
"""

from __future__ import annotations

from . import position
from .stage import inside

MIN_DWELL = 20.0
MIN_MOVE = 48


def decide(
    daemon, look: dict, settings: dict, now: float
) -> tuple[tuple[int, int], str] | None:
    """`(spot, reason)` when Omi should move this tick, else `None`.

    Also updates the daemon's follow tracking every tick, whether it moves or
    not, so a change is only followed once.
    """
    box = int(settings.get("size") or 240)
    active_changed = look["active"] != daemon._world_active
    cursor_changed = look["cursor_window"] != daemon._world_cursor_window
    cursor_on_omi = (
        daemon._world_spot is not None
        and inside(daemon._world_spot, box, look["cursor"])
    )
    daemon._world_active = look["active"]
    daemon._world_cursor_window = look["cursor_window"]

    idle = daemon.state == "idle" and not daemon.bubble
    dwell = float(settings.get("world_dwell") or MIN_DWELL)
    due = now - daemon._world_move_at > dwell
    follow = active_changed or cursor_changed or cursor_on_omi
    if not (idle and (follow or due)):
        return None

    mode = str(settings.get("position") or "auto")
    if follow:
        spot = position.spot(look["snap"], box, mode, daemon._world_spot, True)
        if spot is None:
            spot = position.spot(look["snap"], box, mode, daemon._world_spot, False)
    else:
        spot = position.spot(
            look["snap"], box, mode, daemon._world_spot, daemon._sticky_next
        )
    moved = spot is not None and (
        daemon._world_spot is None
        or abs(spot[0] - daemon._world_spot[0]) > MIN_MOVE
        or abs(spot[1] - daemon._world_spot[1]) > MIN_MOVE
    )
    if not moved:
        return None

    daemon._world_spot = spot
    daemon._world_move_at = now
    daemon._sticky_next = (not daemon._sticky_next) if not follow else False
    return spot, ("follow" if follow else "wander")
