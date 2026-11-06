"""The motion_profile layer: the dwell clock, the follow triggers, and the idle tick.

The position modes decide *where*; this module decides *whether* and *when*.
A window switch, a cursor moving onto Omi, or a cursor switching windows is
followed on the next tick. Otherwise Omi moves on his own only after the
dwell that the user's `motion_profile` sets; `off` disables those autonomous
moves but never the follow. Nothing moves while Omi is asleep, talking,
thinking, or with a bubble up, and a move under `MIN_MOVE` pixels on both
axes is not worth a push.
"""

from __future__ import annotations

import time

from . import position
from .hyprland import inside

MIN_MOVE = 48

# Seconds between autonomous moves, by motion_profile. `off` has no dwell:
# Omi never moves on his own, but he still follows the desktop.
DWELLS = {
    "off": None,
    "calm": 60.0,
    "normal": 20.0,
    "energetic": 8.0,
}


class Motion:
    """Omi's current spot and the clocks that decide when it changes."""

    def __init__(self) -> None:
        self.spot: tuple[int, int] | None = None
        self._move_at = 0.0
        self._active = ""
        self._cursor_window = ""

    def on_move(self, x: int, y: int) -> None:
        """Adopt a spot Omi was put at by someone else (a drag, a delivery)."""
        self.spot = (x, y)
        self._move_at = time.time()

    def reset_dwell(self) -> None:
        """Make the next world tick eligible to move Omi (a settings change)."""
        self._move_at = 0.0

    def defer(self) -> None:
        """Start a fresh full dwell from now (after a panel closes)."""
        self._move_at = time.time()

    def decide(
        self, daemon, look: dict, settings: dict, now: float
    ) -> tuple[tuple[int, int], str] | None:
        """`(spot, reason)` when Omi should move this tick, else `None`.

        Also updates the follow tracking every tick, whether it moves or not,
        so a change is only followed once.
        """
        box = int(settings.get("size") or 240)
        active_changed = look["active"] != self._active
        cursor_changed = look["cursor_window"] != self._cursor_window
        cursor_on_omi = self.spot is not None and inside(
            self.spot, box, look["cursor"]
        )
        self._active = look["active"]
        self._cursor_window = look["cursor_window"]

        idle = daemon.state == "idle" and not daemon.bubble and not daemon.panel_open
        follow = active_changed or cursor_changed or cursor_on_omi
        dwell = DWELLS.get(
            str(settings.get("motion_profile") or "normal"), DWELLS["normal"]
        )
        due = follow or (dwell is not None and now - self._move_at > dwell)
        if not (idle and due):
            return None

        mode = str(settings.get("position_mode") or "smart_follow")
        if follow:
            spot = position.spot(look["snap"], box, mode, self.spot)
        else:
            spot = position.tick(look["snap"], box, mode, self.spot)
        if spot is None:
            return None
        if self.spot is not None and (
            abs(spot[0] - self.spot[0]) <= MIN_MOVE
            and abs(spot[1] - self.spot[1]) <= MIN_MOVE
        ):
            return None

        self.spot = spot
        self._move_at = now
        return spot, ("follow" if follow else "roam")
