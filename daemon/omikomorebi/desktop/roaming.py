"""The roaming policy: whether and when the character moves.

Placements decide *where*; this module decides *when*. It owns the one-shot
follows (active window, monitor, and the cursor for smart follow), the
motion-profile dwell for autonomous moves, and the click-safe rule that keeps
the character under the pointer while the user is reaching for it.

A change that happens while a panel is open, while asleep, or while a bubble is
up is left pending: the policy does not consume it. The next eligible tick
follows it, after the panel's deferred dwell.
"""

from __future__ import annotations

import time
from dataclasses import dataclass

from . import hyprland, placement

MIN_MOVE = 48

# Seconds between autonomous moves, by motion_profile. `off` has no dwell:
# Omi never moves on his own, but he still follows the desktop.
DWELLS = {
    "off": None,
    "calm": 60.0,
    "normal": 20.0,
    "energetic": 8.0,
}


@dataclass(frozen=True)
class Move:
    spot: tuple[int, int]
    reason: str


def _inside_window(active: dict, point: tuple[int, int] | None) -> bool:
    """Whether the pointer is inside the active window's own rectangle."""
    if point is None:
        return False
    at = active.get("at") or []
    size = active.get("size") or []
    if len(at) != 2 or len(size) != 2:
        return False
    x, y, w, h = int(at[0]), int(at[1]), int(size[0]), int(size[1])
    return x <= point[0] <= x + w and y <= point[1] <= y + h


def _on_a_monitor(snap: dict, spot: tuple[int, int], box: int) -> bool:
    """Whether the box's centre sits inside any monitor's logical area."""
    cx = spot[0] + box / 2
    cy = spot[1] + box / 2
    for entry in snap.get("monitors") or []:
        width, height = hyprland.logical_size(entry)
        x = int(entry.get("x", 0))
        y = int(entry.get("y", 0))
        if x <= cx < x + width and y <= cy < y + height:
            return True
    return False


def _monitor_key(snap: dict) -> tuple[str, int, int, int, int] | None:
    entry = hyprland.monitor(snap)
    if not entry:
        return None
    width, height = hyprland.logical_size(entry)
    return (
        str(entry.get("name") or ""),
        int(entry.get("x", 0)),
        int(entry.get("y", 0)),
        width,
        height,
    )


class Roaming:
    """The current spot and the clocks/triggers that decide the next one."""

    def __init__(self) -> None:
        self.spot: tuple[int, int] | None = None
        self._move_at = 0.0
        self._active = ""
        self._monitor: tuple[str, int, int, int, int] | None = None
        self._cursor_target: tuple[int, int] | None = None
        self._cursor: tuple[int, int] | None = None

    def on_move(self, x: int, y: int) -> None:
        """Adopt a spot Omi was put at by someone else (a drag, a delivery)."""
        self.spot = (x, y)
        self._move_at = time.time()

    def reset_dwell(self) -> None:
        """Make the next tick eligible to move Omi (a settings change)."""
        self._move_at = 0.0

    def defer(self) -> None:
        """Start a fresh full dwell from now (after a panel closes)."""
        self._move_at = time.time()

    def decide(
        self,
        snap: dict,
        settings: dict,
        now: float,
        can_move: bool,
        cursor: tuple[int, int] | None = None,
    ) -> Move | None:
        """The move this tick should make, or None.

        ``can_move`` is the daemon's gate (idle, no bubble, no panel). It is
        checked before any tracking is consumed, so a window switch during a
        panel is followed when the panel closes.
        """
        if not can_move:
            return None

        box = int(settings.get("size") or 240)
        mode = str(settings.get("position_mode") or "smart_follow")
        entry = placement.get(mode)
        active_entry = snap.get("active") or {}
        active = str(active_entry.get("address") or "")
        monitor = _monitor_key(snap)

        # A spot outside every monitor (the output it was on was removed)
        # comes back to the focused one even when the placement has no
        # candidate to offer (no active window to follow). It is clamped
        # from the snapshot, so this needs no extra Hyprland read.
        if self.spot is not None and not _on_a_monitor(snap, self.spot, box):
            if monitor is not None:
                _, mx, my, mw, mh = monitor
                spot = (
                    max(mx, min(mx + max(0, mw - box), self.spot[0])),
                    max(my, min(my + max(0, mh - box), self.spot[1])),
                )
                if spot != self.spot:
                    self.spot = spot
                    self._move_at = now
                    return Move(spot, "follow:monitor")

        window_changed = active != self._active
        monitor_changed = monitor != self._monitor
        # A spot outside every monitor means the output it was on was
        # removed. The focused monitor can be the one this object already
        # knew, so the monitor key alone would not bring him back.
        off_monitors = self.spot is not None and not _on_a_monitor(
            snap, self.spot, box
        )
        follow_window = (
            entry.follows_windows
            and bool(settings.get("follow_active", True))
            and window_changed
        )
        follow_monitor = monitor_changed or off_monitors

        if entry.follows_cursor:
            if cursor is not None and self.spot is not None and hyprland.inside(
                self.spot, box, cursor
            ):
                # Click-safe: the pointer is on Omi, so nothing moves. The
                # window/monitor changes stay pending until the pointer leaves.
                return None
            cursor_moved = cursor != self._cursor
            self._cursor = cursor
            # Cursor steering applies only while the pointer is inside the
            # active window. Outside it, a follow uses the nearest frame stop
            # to the current spot; the pointer itself does not steer.
            steer = cursor if _inside_window(active_entry, cursor) else None
            target = placement.follow(
                snap,
                box,
                mode,
                self.spot,
                steer,
                reanchor=follow_window or follow_monitor,
            )
            cursor_changed = target is not None and target != self._cursor_target
            self._active = active
            self._monitor = monitor
            self._cursor_target = target
            # With Follow window switches off, a window change alone must not
            # move the cursor-steered place. It still follows the cursor when
            # the pointer actually moves against the new frame.
            if (
                window_changed
                and not settings.get("follow_active", True)
                and not cursor_moved
                and not off_monitors
            ):
                return None
            if not (cursor_changed or follow_window or follow_monitor):
                return None
            spot = target
            if spot is None:
                spot = placement.follow(snap, box, mode, self.spot, None)
            if spot is None:
                return None
            reason = (
                "follow:cursor"
                if cursor_changed and steer is not None
                else ("follow:window" if follow_window else "follow:monitor")
            )
        else:
            dwell = DWELLS.get(
                str(settings.get("motion_profile") or "normal"), DWELLS["normal"]
            )
            # Window corners and the window perimeter follow to TL, then roam
            # the current active window even with Follow window switches on.
            roams = entry.roams
            if follow_window or follow_monitor:
                spot = placement.follow(snap, box, mode, self.spot)
                reason = "follow:window" if follow_window else "follow:monitor"
            elif roams and dwell is not None and now - self._move_at > dwell:
                spot = placement.next(snap, box, mode, self.spot)
                reason = "roam"
            else:
                self._active = active
                self._monitor = monitor
                return None
            self._active = active
            self._monitor = monitor
            if spot is None:
                return None

        if self.spot is not None and (
            abs(spot[0] - self.spot[0]) <= MIN_MOVE
            and abs(spot[1] - self.spot[1]) <= MIN_MOVE
        ):
            return None

        self.spot = spot
        self._move_at = now
        return Move(spot, reason)
