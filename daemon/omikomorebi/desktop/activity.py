"""The idle_activity layer: the idle mood rotation and the sleeping quiet.

Two activities, picked by the daemon's state every poll:

- `IdleActivity` rotates the moods the current `idle_activity` level allows,
  one showing at a time. The client reverts each mood to the state face after
  the kit's hold plus the reaction's settle, so the loop waits that long
  between pushes.
- `SleepingActivity` shows nothing: sleeping is the one state where the
  character neither moves nor changes face on its own (the tuck happens once,
  in `Daemon.set_state`).

The levels are cumulative: calm shows the calm list, balanced adds the
balanced one, lively adds the lively one. The active pack's `app.json`
(`vendor/avatars/<id>/app.json`) is the animation library's app table: its
`idle_moods` names the moods each level adds, and its `kit.json` carries each
mode's `hold`. `state_faces` binds modes to daemon states; a state face is
never an idle mood.
"""

from __future__ import annotations

import random

from . import avatars

# The activity levels, calmest first. A higher level includes the lower ones.
LEVELS = ("calm", "balanced", "lively")
# The explicit "no idle moods" setting: the character keeps its state face.
NO_ROTATION = "off"
DEFAULT_LEVEL = "balanced"

# The client reverts a mood to its state face after the hold plus the
# reaction's settle (OmiAvatar's REVERT is 0.62 s) and a short breath.
REVERT = 0.62
BREATH = 0.22


def faces(avatar: str | None = None) -> dict[str, dict]:
    """id → mode metadata for the active pack."""
    return avatars.modes(avatars.normalize(avatar))


def idle_moods(avatar: str | None = None) -> dict[str, tuple[str, ...]]:
    """The pack's level → moods table, each level naming only what it adds."""
    table = avatars.idle_moods(avatars.normalize(avatar))
    return {level: tuple(table.get(level) or ()) for level in LEVELS}


def hold(face_id: str, avatar: str | None = None) -> float:
    """How long one showing lasts, mirroring `Animations.hold()`."""
    return avatars.hold(avatars.normalize(avatar), face_id)


def rotation_pool(level: str, avatar: str | None = None) -> list[str]:
    """The moods the idle rotation may show at `level`, cumulative.

    `off` is not a level: it has no rotation pool at all.
    """
    if level == NO_ROTATION:
        return []
    at = LEVELS.index(level) if level in LEVELS else LEVELS.index(DEFAULT_LEVEL)
    pools = idle_moods(avatar)
    return [mood for name in LEVELS[: at + 1] for mood in pools[name]]


def reaction_pool(level: str, avatar: str | None = None) -> list[str]:
    """The moods an explicit reaction (an agent envelope) may show.

    `off` silences the character's own rotation, not its answers: an explicit
    reaction keeps the default level's set rather than disappearing.
    """
    return rotation_pool(DEFAULT_LEVEL if level == NO_ROTATION else level, avatar)


class IdleActivity:
    """Show the level's moods one at a time while the character is idle."""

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
        avatar = settings.get("avatar")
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
        pool = rotation_pool(level, avatar)
        choices = [mood for mood in pool if mood != daemon.mood]
        if not choices:
            return
        mood = self._rng.choice(choices)
        daemon.show_mood(mood)
        self._next_at = now + hold(mood, avatar) + REVERT + BREATH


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
        elif daemon.panel_open or daemon.permission_pending:
            # Settings is a face, not a state: while it is up, the character
            # neither roams (the motion layer) nor changes his idle face. A
            # pending permission is the same: the warning face holds until it
            # is answered, and the rotation resumes after it.
            self.idle.disarm()
        else:
            self.idle.step(daemon, settings, now)
