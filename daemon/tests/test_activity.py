"""The idle activity: arming, the level pools, the showing time, and sleep."""

from omikomorebi.desktop import activity


class FakeDaemon:
    def __init__(self, state="idle"):
        self.state = state
        self.mood = ""
        self.panel_open = False
        self.pushes = []
        self.permission_pending = False

    def show_mood(self, name):
        self.mood = name
        self.pushes.append("mood " + name)


SETTINGS = {"idle_activity": "balanced"}


def test_the_first_step_only_arms():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    idle.step(d, SETTINGS, 100.0)
    assert d.pushes == []
    assert idle._armed is True


def test_the_rotation_shows_a_level_mood_after_the_first_beat():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    idle.step(d, SETTINGS, 100.0)  # arm
    idle.step(d, SETTINGS, 101.0)  # first showing
    assert len(d.pushes) == 1
    assert d.mood in activity.rotation_pool("balanced")
    assert idle._next_at == 101.0 + activity.hold(d.mood) + activity.REVERT + activity.BREATH


def test_the_rotation_never_repeats_the_current_mood():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    idle.step(d, SETTINGS, 0.0)
    now = 1.0
    seen = []
    for _ in range(12):
        idle.step(d, SETTINGS, now)
        seen.append(d.mood)
        now = idle._next_at + 0.01
    assert len(seen) == 12
    assert all(a != b for a, b in zip(seen, seen[1:]))


def test_calm_only_shows_calm_modes():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    settings = {"idle_activity": "calm"}
    idle.step(d, settings, 0.0)
    now = 1.0
    for _ in range(12):
        idle.step(d, settings, now)
        assert d.mood in activity.rotation_pool("calm")
        now = idle._next_at + 0.01


def test_a_turn_pauses_the_rotation_and_it_restarts_after():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    idle.step(d, SETTINGS, 0.0)   # arm
    idle.step(d, SETTINGS, 1.0)   # show
    assert len(d.pushes) == 1

    d.state = "thinking"
    idle.step(d, SETTINGS, 2.0)
    assert idle._armed is False

    d.state = "idle"
    idle.step(d, SETTINGS, 3.0)   # arm again
    assert len(d.pushes) == 1
    idle.step(d, SETTINGS, 4.0)   # a fresh showing
    assert len(d.pushes) == 2


def test_sleeping_never_shows_a_mood():
    d = FakeDaemon("sleeping")
    act = activity.Activity()
    for tick in range(20):
        act.step(d, SETTINGS, float(tick))
    assert d.pushes == []


def test_idle_moods_off_shows_nothing():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    settings = {"idle_activity": "off"}
    for tick in range(12):
        idle.step(d, settings, float(tick))
    assert d.pushes == []


def test_an_open_panel_pauses_the_rotation():
    d = FakeDaemon()
    act = activity.Activity()
    act.step(d, SETTINGS, 0.0)   # arm
    act.step(d, SETTINGS, 1.0)   # show
    assert len(d.pushes) == 1
    d.panel_open = True
    act.step(d, SETTINGS, 2.0)   # the panel disarms
    assert act.idle._armed is False
    act.step(d, SETTINGS, 3.0)
    assert len(d.pushes) == 1


def test_turning_idle_moods_off_stops_the_rotation():
    d = FakeDaemon()
    idle = activity.IdleActivity()
    idle.step(d, SETTINGS, 0.0)
    idle.step(d, SETTINGS, 1.0)
    assert len(d.pushes) == 1
    idle.step(d, {"idle_activity": "off"}, 2.0)
    assert idle._armed is False
    idle.step(d, {"idle_activity": "off"}, 3.0)
    assert len(d.pushes) == 1


def test_waking_after_sleep_arms_a_fresh_beat():
    d = FakeDaemon()
    act = activity.Activity()
    act.step(d, SETTINGS, 0.0)   # arm
    act.step(d, SETTINGS, 1.0)   # show
    d.state = "sleeping"
    act.step(d, SETTINGS, 2.0)   # sleep disarms
    assert act.idle._armed is False
    d.state = "idle"
    act.step(d, SETTINGS, 3.0)   # arm
    assert len(d.pushes) == 1
    act.step(d, SETTINGS, 4.0)   # a fresh showing
    assert len(d.pushes) == 2


def test_activity_dispatches_to_the_idle_rotation():
    d = FakeDaemon("idle")
    act = activity.Activity()
    act.step(d, SETTINGS, 0.0)
    act.step(d, SETTINGS, 1.0)
    assert len(d.pushes) == 1


def test_a_pending_permission_holds_the_face():
    """Waiting on the user is not idling: no mood rotates under the cue."""
    d = FakeDaemon()
    d.permission_pending = True
    act = activity.Activity()
    act.step(d, SETTINGS, 100.0)
    act.step(d, SETTINGS, 10_000.0)
    assert d.pushes == []
