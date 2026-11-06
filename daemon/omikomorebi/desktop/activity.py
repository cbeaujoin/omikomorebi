"""The idle_activity layer: the idle mood rotation and the sleeping quiet.

Two activities, picked by the daemon's state every poll:

- `IdleActivity` rotates the moods the current `idle_activity` level allows,
  one showing at a time. The client reverts each mood to the state face after
  the kit's hold plus the reaction's settle, so the loop waits that long
  between pushes.
- `SleepingActivity` shows nothing: sleeping is the one state where Omi
  neither moves nor changes face on his own (the tuck happens once, in
  `Daemon.set_state`).

The levels are cumulative: calm shows the calm list, balanced adds the
balanced one, lively adds the lively one. The kit file
(`vendor/omi-kit/omi.json`) is the animation library: its `idle_moods` table
names the moods each level adds, and its `faces` list carries each mood's
`hold`. `state_faces` binds faces to daemon states; a state face is never an
idle mood.
"""

from __future__ import annotations

import json
import math
import random
from functools import lru_cache
from pathlib import Path

# The activity levels, calmest first. A higher level includes the lower ones.
LEVELS = ("calm", "balanced", "lively")
# The explicit "no idle moods" setting: Omi keeps his state face.
NO_ROTATION = "off"
DEFAULT_LEVEL = "balanced"

# The client reverts a mood to its state face after the hold plus the
# reaction's settle (OmiAvatar's REVERT is 0.62 s) and a short breath.
REVERT = 0.62
BREATH = 0.22

# Fallback showing time when the kit does not carry a hold (Animations.hold).
KNOWN_HOLD = 1.6
UNKNOWN_HOLD = 1.5


@lru_cache(maxsize=1)
def _kit() -> dict:
    """The parsed kit authoring file, or an empty dict when it is missing."""
    path = Path(__file__).resolve().parents[3] / "vendor" / "omi-kit" / "omi.json"
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@lru_cache(maxsize=1)
def faces() -> dict[str, dict]:
    """id → {hold} for the kit's faces."""
    table: dict[str, dict] = {}
    for face in _kit().get("faces") or []:
        if not isinstance(face, dict) or not face.get("id"):
            continue
        table[str(face["id"])] = {"hold": face.get("hold")}
    return table


@lru_cache(maxsize=1)
def idle_moods() -> dict[str, tuple[str, ...]]:
    """The kit's level → moods table, each level naming only what it adds."""
    table = _kit().get("idle_moods") or {}
    return {level: tuple(table.get(level) or ()) for level in LEVELS}


def hold(face_id: str) -> float:
    """How long one showing lasts, mirroring `Animations.hold()`."""
    face = faces().get(face_id)
    if face is None:
        return UNKNOWN_HOLD
    held = face["hold"]
    if isinstance(held, (int, float)) and math.isfinite(held) and held > 0:
        return float(held)
    return KNOWN_HOLD


def rotation_pool(level: str) -> list[str]:
    """The moods the idle rotation may show at `level`, cumulative.

    `off` is not a level: it has no rotation pool at all.
    """
    if level == NO_ROTATION:
        return []
    at = LEVELS.index(level) if level in LEVELS else LEVELS.index(DEFAULT_LEVEL)
    pools = idle_moods()
    return [mood for name in LEVELS[: at + 1] for mood in pools[name]]


def reaction_pool(level: str) -> list[str]:
    """The moods an explicit reaction (an agent envelope) may show.

    `off` silences Omi's own rotation, not his answers: an explicit reaction
    keeps the default level's set rather than disappearing.
    """
    return rotation_pool(DEFAULT_LEVEL if level == NO_ROTATION else level)


class IdleActivity:
    """Show the level's moods one at a time while Omi is idle."""

    def __init__(self, rng: random.Random | None = None) -> None:
        self._rng = rng or random.Random()
        self._armed = False
        self._next_at = 0.0

    def disarm(self) -> None:
        """Stop the current run; the next idle step arms a fresh beat."""
        self._armed = False

    def step(self, daemon, settings: dict, now: float) -> None:
        """Push the next mood when its turn comes; the first step only arms."""
        level = str(settings.get("idle_activity") or DEFAULT_LEVEL)
        if level == NO_ROTATION:
            # The user asked for no idle moods: the state face is the face.
            self.disarm()
            return
        if daemon.state != "idle":
            # A turn ends the rotation; the next idle starts with a fresh
            # beat instead of an overdue push.
            self.disarm()
            return
        if not self._armed:
            # Arm instead of showing: the daemon starts before the first
            # client's hello replay, and the first mood must not land mid-protocol.
            self._armed = True
            self._next_at = now
            return
        if now < self._next_at:
            return
        pool = rotation_pool(level)
        choices = [mood for mood in pool if mood != daemon.mood]
        if not choices:
            return
        mood = self._rng.choice(choices)
        daemon.show_mood(mood)
        self._next_at = now + hold(mood) + REVERT + BREATH


class SleepingActivity:
    """Sleeping is quiet: the tuck already ran, and the face is the state's."""

    def step(self, daemon, settings: dict, now: float) -> None:
        return None


class Activity:
    """The daemon's autonomous behaviour, one activity per state."""

    def __init__(self) -> None:
        self.idle = IdleActivity()
        self.sleeping = SleepingActivity()

    def step(self, daemon, settings: dict, now: float) -> None:
        """One poll: idle rotates moods; sleeping and open panels stay quiet."""
        if daemon.state == "sleeping":
            # Sleeping also ends the rotation: waking gets a fresh beat, not
            # a mood that came due while the eyes were closed.
            self.idle.disarm()
            self.sleeping.step(daemon, settings, now)
        elif daemon.panel_open:
            # Settings is a face, not a state: while it is up, Omi neither
            # roams (the motion layer) nor changes his idle face.
            self.idle.disarm()
        else:
            self.idle.step(daemon, settings, now)
