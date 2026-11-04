"""What the stage did since the last look: windows opening and closing.

`World` is the change tracker and `react` turns a change into a mood. The
position and timing decisions live in `position` and `motion`; this module
only answers "what happened?".
"""

from __future__ import annotations

from . import stage


class World:
    """Polls the desktop and remembers what changed since last look."""

    def __init__(self) -> None:
        self.ready = False
        self.windows: dict[str, str] = {}

    def step(self) -> dict:
        """One look: the window diff, the active/cursor windows, and the snapshot."""
        snap = stage.snapshot()
        windows = stage.windows(snap)
        was_ready = self.ready
        opened = [title for key, title in windows.items() if key not in self.windows]
        closed = [title for key, title in self.windows.items() if key not in windows]
        self.windows = windows
        self.ready = True
        active = snap.get("active") or {}
        return {
            "opened": opened if was_ready else [],
            "closed": closed,
            "active": str(active.get("address") or ""),
            "cursor_window": stage.window_at(snap, snap.get("cursor")),
            "cursor": snap.get("cursor"),
            "snap": snap,
        }


def react(daemon, look: dict, now: float) -> None:
    """A window opening is a peek; a window closing is a startle."""
    sleeping = daemon.state == "sleeping"
    if look["opened"]:
        daemon._world_event_at = now
        print(f"omikomorebi: window opened {look['opened']}", flush=True)
        if not sleeping:
            daemon.push("mood peek")
    if look["closed"]:
        daemon._world_event_at = now
        print(f"omikomorebi: window closed {look['closed']}", flush=True)
        if not sleeping:
            daemon.push("mood mind-blown")
