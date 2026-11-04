"""The desktop: pure position math over snapshots, the change-tracking step,
and the motion policy that decides when to move.

Monitor: 1920x1080 at (0,0). Omi box 240 unless stated otherwise.
"""

from omikomorebi.desktop import behavior, motion, position, stage
from omikomorebi.desktop.position import common

MONITOR = {"x": 0, "y": 0, "width": 1920, "height": 1080, "focused": True}
BOX = 240


def snap(active=None, clients=None, cursor=None, monitors=(MONITOR,)):
    return {
        "clients": clients or [],
        "monitors": list(monitors),
        "active": active or {},
        "cursor": cursor,
    }


def win(address, title, at, size, **extra):
    client = {
        "address": address,
        "title": title,
        "at": at,
        "size": size,
        "mapped": True,
        "hidden": False,
    }
    client.update(extra)
    return client


# ------------------------------------------------------------------ position


def test_still_never_moves():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    assert position.spot(s, BOX, "still") is None


def test_no_monitor_means_no_world():
    assert position.spot(snap(monitors=[]), BOX, "auto") is None


def test_auto_sticky_perches_above_the_active_window():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    # Above the top-right corner: wx + ww - box - margin, wy - box.
    assert position.spot(s, BOX, "auto", (100, 100), True) == (936, 160)


def test_auto_sticky_falls_to_the_side_when_there_is_no_room_above():
    active = {"address": "c:1", "at": [400, 100], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 100], [800, 400])])
    assert position.spot(s, BOX, "auto", (100, 100), True) == (1216, 260)


def test_sticky_avoids_the_cursor():
    # No room above; the right perch is under the pointer, so the left wins.
    active = {"address": "c:1", "at": [860, 100], "size": [200, 400]}
    s = snap(
        active=active,
        clients=[win("c:1", "A", [860, 100], [200, 400])],
        cursor=(1150, 300),
    )
    assert position.spot(s, BOX, "auto", (100, 100), True) == (604, 260)


def test_fullscreen_falls_to_the_floor():
    active = {"address": "c:1", "at": [0, 0], "size": [1920, 1080], "fullscreen": 2}
    s = snap(active=active, clients=[win("c:1", "A", [0, 0], [1920, 1080])])
    # Every floor spot overlaps the window equally; the first one wins.
    assert position.spot(s, BOX, "auto", (100, 100), True) == (8, 832)


def test_wander_takes_the_farthest_free_corner():
    s = snap(cursor=(100, 900))
    assert position.spot(s, BOX, "auto", (100, 100), False) == (1672, 832)


def test_corners_mode_takes_the_nearest_free_window_corner():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    # Already parked above the top-right corner: it stays.
    assert position.spot(s, BOX, "corners", (936, 160), True) == (936, 160)


def test_gaps_parks_in_the_channel_between_two_windows():
    active = {"address": "c:1", "at": [100, 100], "size": [400, 600]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [100, 100], [400, 600]),
            win("c:2", "B", [800, 100], [400, 600]),
        ],
    )
    # The 300px channel between A and B slides him in from the left.
    assert position.spot(s, BOX, "gaps", (100, 100), True) == (500, 100)
    # Already in the channel: he stays put.
    assert position.spot(s, BOX, "gaps", (500, 400), True) == (500, 400)


def test_gaps_avoids_the_cursor():
    active = {"address": "c:1", "at": [100, 100], "size": [400, 600]}
    clients = [
        win("c:1", "A", [100, 100], [400, 600]),
        win("c:2", "B", [800, 100], [400, 600]),
        win("c:3", "C", [1600, 100], [320, 600]),
        win("c:4", "D", [0, 900], [1920, 180]),
    ]
    # The pointer sits in his own channel: the wider one between B and C wins.
    s = snap(active=active, clients=clients, cursor=(550, 250))
    assert position.spot(s, BOX, "gaps", (520, 200), True) == (1200, 200)
    # Pointer elsewhere: the nearer gap wins.
    s = snap(active=active, clients=clients)
    assert position.spot(s, BOX, "gaps", (520, 200), True) == (520, 200)


def test_gaps_falls_to_the_floor_when_no_gap_fits():
    active = {"address": "c:1", "at": [0, 52], "size": [900, 1028]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [0, 52], [900, 1028]),
            win("c:2", "B", [1100, 52], [820, 1028]),
        ],
    )
    # The 200px middle is too narrow for the box: the floor scan takes over.
    assert position.spot(s, BOX, "gaps", (100, 100), True) == (168, 832)


def test_gaps_first_placement_aims_at_the_active_window():
    active = {"address": "c:1", "at": [1500, 100], "size": [400, 600]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [1500, 100], [400, 600]),
            win("c:2", "D", [0, 900], [1920, 180]),
        ],
    )
    # No box of his own yet: aim at the active window's centre, clamped into
    # the one free rectangle.
    assert position.spot(s, BOX, "gaps", None, True) == (1260, 400)


def test_gaps_with_no_windows_is_just_the_free_screen():
    s = snap()
    # The free screen holds him at his current spot.
    assert position.spot(s, BOX, "gaps", (100, 100), True) == (100, 100)
    # No box yet: the monitor's centre.
    assert position.spot(s, BOX, "gaps", None, True) == (960, 540)


def test_sleep_tucks_to_the_farthest_empty_corner():
    s = snap(cursor=(960, 540))
    # Nothing mapped: every corner is empty, so the farthest from Omi wins.
    assert position.sleep_spot(s, BOX, (900, 500)) == (8, 56)


def test_sleep_tucks_around_a_window():
    s = snap(
        clients=[win("c:1", "A", [0, 0], [400, 400])],
        cursor=(960, 540),
    )
    # The top-left corner is covered: of the free ones, the farthest wins.
    assert position.sleep_spot(s, BOX, (900, 500)) == (8, 832)


def test_sleep_tucks_around_the_cursor():
    s = snap(cursor=(100, 100))
    # The top-left corner holds the pointer: the next farthest free corner.
    assert position.sleep_spot(s, BOX, (900, 500)) == (8, 832)


def test_sleep_without_a_known_position_uses_the_nearest_corner():
    s = snap(cursor=(960, 540))
    # No current position: all corners tie on emptiness, the first wins.
    assert position.sleep_spot(s, BOX, None) == (8, 56)


def test_sleep_without_a_monitor_keeps_him_where_he_is():
    assert position.sleep_spot(snap(monitors=[]), BOX, (900, 500)) is None


def test_sleep_with_no_room_keeps_him_where_he_is():
    s = snap(monitors=[{"x": 0, "y": 0, "width": 200, "height": 200}])
    # The box does not fit the monitor anywhere: stay put, not shoved.
    assert position.sleep_spot(s, BOX, (10, 10)) is None


def test_clamp_keeps_the_box_on_screen():
    assert common.clamp((-500, -500), 0, 0, 1920, 1080, BOX) == (8, 52)
    assert common.clamp((5000, 5000), 0, 0, 1920, 1080, BOX) == (1672, 832)


def test_window_at_reports_the_window_under_the_cursor():
    s = snap(
        active={"address": "c:1"},
        clients=[
            win("c:1", "A", [0, 0], [100, 100]),
            win("c:2", "B", [200, 200], [100, 100]),
        ],
        cursor=(250, 250),
    )
    assert stage.window_at(s, (50, 50)) == "c:1"  # over the active window
    assert stage.window_at(s, (250, 250)) == "c:2"  # over another: the fallback
    assert stage.window_at(s, None) == ""


# ------------------------------------------------------------------ behavior


def test_world_step_tracks_opened_and_closed(monkeypatch):
    calls = {"n": 0}

    def fake_snapshot():
        calls["n"] += 1
        if calls["n"] == 1:
            return snap()
        if calls["n"] == 2:
            return snap(
                active={"address": "c:1", "title": "Editor",
                        "at": [400, 400], "size": [800, 400]},
                clients=[win("c:1", "Editor", [400, 400], [800, 400])],
                cursor=(500, 500),
            )
        return snap()

    monkeypatch.setattr(stage, "snapshot", fake_snapshot)
    w = behavior.World()

    first = w.step()
    assert first["opened"] == []  # the first look only arms the watcher
    assert first["active"] == ""
    assert first["snap"]

    second = w.step()
    assert second["opened"] == ["Editor"]
    assert second["closed"] == []
    assert second["active"] == "c:1"
    assert second["cursor_window"] == "c:1"

    third = w.step()
    assert third["closed"] == ["Editor"]


# -------------------------------------------------------------------- motion


class FakeDaemon:
    def __init__(self):
        self.state = "idle"
        self.bubble = ""
        self._world_spot = None
        self._world_move_at = 0.0
        self._world_event_at = 0.0
        self._world_active = ""
        self._world_cursor_window = ""
        self._sticky_next = True
        self.pushes = []

    def push(self, line):
        self.pushes.append(line)


def settings(**over):
    values = {"size": BOX, "position": "auto", "world_dwell": 20.0}
    values.update(over)
    return values


def look_for(s, active="", cursor_window="", opened=None, closed=None):
    return {
        "opened": opened or [],
        "closed": closed or [],
        "active": active,
        "cursor_window": cursor_window,
        "cursor": s.get("cursor"),
        "snap": s,
    }


def window_snapshot():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    return snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])


def test_motion_follows_a_window_switch():
    d = FakeDaemon()
    move = motion.decide(d, look_for(window_snapshot(), active="c:1"),
                         settings(), now=100.0)
    assert move == ((936, 160), "follow")
    assert d._world_spot == (936, 160)
    assert d._sticky_next is False  # a follow resets the alternation


def test_motion_does_not_move_while_sleeping():
    d = FakeDaemon()
    d.state = "sleeping"
    assert motion.decide(d, look_for(window_snapshot(), active="c:1"),
                         settings(), now=100.0) is None


def test_motion_does_not_move_with_a_bubble_up():
    d = FakeDaemon()
    d.bubble = "hello"
    assert motion.decide(d, look_for(window_snapshot(), active="c:1"),
                         settings(), now=100.0) is None


def test_motion_still_never_moves():
    d = FakeDaemon()
    assert motion.decide(d, look_for(window_snapshot(), active="c:1"),
                         settings(position="still"), now=100.0) is None


def test_motion_waits_for_the_dwell_when_nothing_changed():
    d = FakeDaemon()
    d._world_spot = (100, 100)
    d._world_move_at = 100.0
    d._world_active = "c:1"
    d._world_cursor_window = ""
    s = window_snapshot()
    assert motion.decide(d, look_for(s, active="c:1"), settings(), now=110.0) is None
    move = motion.decide(d, look_for(s, active="c:1"), settings(), now=130.0)
    assert move is not None
    assert move[1] == "wander"  # an idle move, not a follow
