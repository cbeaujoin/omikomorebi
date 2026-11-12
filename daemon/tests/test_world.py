"""The desktop: pure position math over snapshots, the change-tracking step,
the motion policy that decides when to move, and the activity levels.

Monitor: 1920x1080 at (0,0). Omi box 240 unless stated otherwise.
"""

from omikomorebi import avatars, schema
from omikomorebi.desktop import activity, hyprland, motion, position
from omikomorebi.desktop.motion import Motion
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


def test_free_placement_never_moves():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    assert position.spot(s, BOX, "free_placement") is None
    assert position.tick(s, BOX, "free_placement") is None


def test_no_monitor_means_no_world():
    assert position.spot(snap(monitors=[]), BOX, "smart_follow") is None
    assert position.tick(snap(monitors=[]), BOX, "smart_follow") is None


def test_smart_follow_perches_above_the_active_window():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    # Above the top-right corner: wx + ww - box - margin, wy - box.
    assert position.spot(s, BOX, "smart_follow", (100, 100)) == (936, 160)


def test_smart_follow_falls_to_the_side_when_there_is_no_room_above():
    active = {"address": "c:1", "at": [400, 100], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 100], [800, 400])])
    assert position.spot(s, BOX, "smart_follow", (100, 100)) == (1216, 260)


def test_smart_follow_avoids_the_cursor():
    # No room above; the right perch is under the pointer, so the left wins.
    active = {"address": "c:1", "at": [860, 100], "size": [200, 400]}
    s = snap(
        active=active,
        clients=[win("c:1", "A", [860, 100], [200, 400])],
        cursor=(1150, 300),
    )
    assert position.spot(s, BOX, "smart_follow", (100, 100)) == (604, 260)


def test_smart_follow_fullscreen_falls_to_the_floor():
    active = {"address": "c:1", "at": [0, 0], "size": [1920, 1080], "fullscreen": 2}
    s = snap(active=active, clients=[win("c:1", "A", [0, 0], [1920, 1080])])
    # Every floor spot overlaps the window equally; the first one wins.
    assert position.spot(s, BOX, "smart_follow", (100, 100)) == (8, 832)


def test_smart_follow_tick_re_perches():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    assert position.tick(s, BOX, "smart_follow", (100, 100)) == (936, 160)
    # Already there: the same spot, so the motion layer sees no distance.
    assert position.tick(s, BOX, "smart_follow", (936, 160)) == (936, 160)


def test_window_corners_mode_takes_the_nearest_free_window_corner():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    # Already parked above the top-right corner: it stays.
    assert position.spot(s, BOX, "window_corners", (936, 160)) == (936, 160)


def test_window_corners_walk_clockwise_from_above_right():
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 400], [800, 400])])
    corners = common.window_corners(active, BOX)
    assert corners == [
        (936, 160),    # above the top-right corner
        (1216, 400),   # beside the top-right corner
        (1216, 560),   # beside the bottom-right corner
        (144, 560),    # beside the bottom-left corner
        (144, 400),    # beside the top-left corner
        (424, 160),    # above the top-left corner
    ]


def test_screen_corners_spot_takes_the_nearest_free_corner():
    s = snap()
    assert position.spot(s, BOX, "screen_corners", (100, 100)) == (8, 56)
    assert position.spot(s, BOX, "screen_corners", (1800, 900)) == (1672, 832)


def test_screen_corners_tick_steps_clockwise():
    s = snap(cursor=(100, 900))
    # From the top-left, the next free corner clockwise is the top-right.
    assert position.tick(s, BOX, "screen_corners", (100, 100)) == (1672, 56)
    # From the bottom-left the walk wraps to the top-left.
    assert position.tick(s, BOX, "screen_corners", (8, 832)) == (8, 56)


def test_screen_corners_tick_skips_a_blocked_corner():
    # A window covers the top-right corner; the walk skips to the bottom-right.
    s = snap(clients=[win("c:1", "A", [1500, 0], [420, 300])])
    assert position.tick(s, BOX, "screen_corners", (100, 100)) == (1672, 832)


def test_perimeter_waypoints_are_the_eight_stops_clockwise():
    assert common.perimeter_waypoints(0, 0, 1920, 1080, BOX) == [
        (8, 60),
        (840, 60),
        (1672, 60),
        (1672, 446),
        (1672, 832),
        (840, 832),
        (8, 832),
        (8, 446),
    ]


def test_screen_perimeter_spot_takes_the_nearest_stop():
    s = snap()
    assert position.spot(s, BOX, "screen_perimeter", (100, 100)) == (8, 60)
    assert position.spot(s, BOX, "screen_perimeter", (1000, 500)) == (840, 832)


def test_screen_perimeter_tick_steps_clockwise():
    s = snap()
    assert position.tick(s, BOX, "screen_perimeter", (8, 60)) == (840, 60)
    # From the left-middle the walk wraps to the top-left.
    assert position.tick(s, BOX, "screen_perimeter", (8, 446)) == (8, 60)


def test_whitespace_parks_in_the_channel_between_two_windows():
    active = {"address": "c:1", "at": [100, 100], "size": [400, 600]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [100, 100], [400, 600]),
            win("c:2", "B", [800, 100], [400, 600]),
        ],
    )
    # The 300px channel between A and B slides him in from the left.
    assert position.spot(s, BOX, "whitespace", (100, 100)) == (500, 100)
    # Already in the channel: he stays put.
    assert position.spot(s, BOX, "whitespace", (500, 400)) == (500, 400)


def test_whitespace_avoids_the_cursor():
    active = {"address": "c:1", "at": [100, 100], "size": [400, 600]}
    clients = [
        win("c:1", "A", [100, 100], [400, 600]),
        win("c:2", "B", [800, 100], [400, 600]),
        win("c:3", "C", [1600, 100], [320, 600]),
        win("c:4", "D", [0, 900], [1920, 180]),
    ]
    # The pointer sits in his own channel: the wider one between B and C wins.
    s = snap(active=active, clients=clients, cursor=(550, 250))
    assert position.spot(s, BOX, "whitespace", (520, 200)) == (1200, 200)
    # Pointer elsewhere: the nearer gap wins.
    s = snap(active=active, clients=clients)
    assert position.spot(s, BOX, "whitespace", (520, 200)) == (520, 200)


def test_whitespace_falls_to_the_floor_when_no_gap_fits():
    active = {"address": "c:1", "at": [0, 52], "size": [900, 1028]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [0, 52], [900, 1028]),
            win("c:2", "B", [1100, 52], [820, 1028]),
        ],
    )
    # The 200px middle is too narrow for the box: the floor scan takes over.
    assert position.spot(s, BOX, "whitespace", (100, 100)) == (168, 832)


def test_whitespace_first_placement_aims_at_the_active_window():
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
    assert position.spot(s, BOX, "whitespace", None) == (1260, 400)


def test_whitespace_with_no_windows_is_just_the_free_screen():
    s = snap()
    # The free screen holds him at his current spot.
    assert position.spot(s, BOX, "whitespace", (100, 100)) == (100, 100)
    # No box yet: the monitor's centre.
    assert position.spot(s, BOX, "whitespace", None) == (960, 540)


def test_sleep_tucks_to_the_farthest_empty_corner():
    s = snap(cursor=(960, 540))
    # Nothing mapped: every corner is empty, so the farthest from Omi wins.
    assert common.empty_corner(s, BOX, (900, 500)) == (8, 56)


def test_sleep_tucks_around_a_window():
    s = snap(
        clients=[win("c:1", "A", [0, 0], [400, 400])],
        cursor=(960, 540),
    )
    # The top-left corner is covered: of the free ones, the farthest wins.
    assert common.empty_corner(s, BOX, (900, 500)) == (8, 832)


def test_sleep_tucks_around_the_cursor():
    s = snap(cursor=(100, 100))
    # The top-left corner holds the pointer: the next farthest free corner.
    assert common.empty_corner(s, BOX, (900, 500)) == (8, 832)


def test_sleep_without_a_known_position_uses_the_nearest_corner():
    s = snap(cursor=(960, 540))
    # No current position: all corners tie on emptiness, the first wins.
    assert common.empty_corner(s, BOX, None) == (8, 56)


def test_sleep_without_a_monitor_keeps_him_where_he_is():
    assert common.empty_corner(snap(monitors=[]), BOX, (900, 500)) is None


def test_sleep_with_no_room_keeps_him_where_he_is():
    s = snap(monitors=[{"x": 0, "y": 0, "width": 200, "height": 200}])
    # The box does not fit the monitor anywhere: stay put, not shoved.
    assert common.empty_corner(s, BOX, (10, 10)) is None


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
    assert hyprland.window_at(s, (50, 50)) == "c:1"  # over the active window
    assert hyprland.window_at(s, (250, 250)) == "c:2"  # over another: the fallback
    assert hyprland.window_at(s, None) == ""


# ----------------------------------------------------------------- hyprland


def test_hyprland_state_tracks_opened_and_closed(monkeypatch):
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

    monkeypatch.setattr(hyprland, "snapshot", fake_snapshot)
    w = hyprland.HyprlandState()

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
        self.panel_open = False


def settings(**over):
    values = {
        "size": BOX,
        "position_mode": "smart_follow",
        "motion_profile": "normal",
    }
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
    m = Motion()
    move = m.decide(
        d, look_for(window_snapshot(), active="c:1"), settings(), now=100.0
    )
    assert move == ((936, 160), "follow")
    assert m.spot == (936, 160)


def test_motion_does_not_move_while_sleeping():
    d = FakeDaemon()
    d.state = "sleeping"
    m = Motion()
    assert m.decide(
        d, look_for(window_snapshot(), active="c:1"), settings(), now=100.0
    ) is None


def test_motion_does_not_move_with_a_bubble_up():
    d = FakeDaemon()
    d.bubble = "hello"
    m = Motion()
    assert m.decide(
        d, look_for(window_snapshot(), active="c:1"), settings(), now=100.0
    ) is None


def test_motion_does_not_move_while_a_panel_is_open():
    d = FakeDaemon()
    d.panel_open = True
    m = Motion()
    assert m.decide(
        d, look_for(window_snapshot(), active="c:1"), settings(), now=100.0
    ) is None


def test_motion_free_placement_never_moves():
    d = FakeDaemon()
    m = Motion()
    assert m.decide(
        d,
        look_for(window_snapshot(), active="c:1"),
        settings(position_mode="free_placement"),
        now=100.0,
    ) is None


def test_motion_waits_for_the_dwell_when_nothing_changed():
    d = FakeDaemon()
    m = Motion()
    m.spot = (100, 100)
    m._move_at = 100.0
    m._active = "c:1"
    m._cursor_window = ""
    s = window_snapshot()
    assert m.decide(d, look_for(s, active="c:1"), settings(), now=110.0) is None
    move = m.decide(d, look_for(s, active="c:1"), settings(), now=130.0)
    assert move is not None
    assert move[1] == "roam"  # an idle move, not a follow


def test_motion_profile_sets_the_dwell():
    s = window_snapshot()

    calm = Motion()
    calm.spot = (100, 100)
    calm._move_at = 100.0
    calm._active = "c:1"
    assert calm.decide(
        FakeDaemon(), look_for(s, active="c:1"),
        settings(motion_profile="calm"), now=150.0,
    ) is None
    assert calm.decide(
        FakeDaemon(), look_for(s, active="c:1"),
        settings(motion_profile="calm"), now=170.0,
    ) is not None

    energetic = Motion()
    energetic.spot = (100, 100)
    energetic._move_at = 100.0
    energetic._active = "c:1"
    assert energetic.decide(
        FakeDaemon(), look_for(s, active="c:1"),
        settings(motion_profile="energetic"), now=105.0,
    ) is None
    assert energetic.decide(
        FakeDaemon(), look_for(s, active="c:1"),
        settings(motion_profile="energetic"), now=110.0,
    ) is not None


def test_motion_off_never_moves_on_its_own():
    d = FakeDaemon()
    m = Motion()
    m.spot = (100, 100)
    m._move_at = 0.0
    m._active = "c:1"
    s = window_snapshot()
    assert m.decide(
        d, look_for(s, active="c:1"), settings(motion_profile="off"), now=1e9
    ) is None


def test_motion_off_still_follows_a_window_switch():
    d = FakeDaemon()
    m = Motion()
    move = m.decide(
        d,
        look_for(window_snapshot(), active="c:1"),
        settings(motion_profile="off"),
        now=100.0,
    )
    assert move == ((936, 160), "follow")


def test_motion_does_not_push_a_move_under_min_move():
    d = FakeDaemon()
    m = Motion()
    m.spot = (936, 160)
    m._move_at = 100.0
    m._active = "c:1"
    s = window_snapshot()
    # smart_follow's tick re-perches at the same spot: no distance, no push.
    assert m.decide(d, look_for(s, active="c:1"), settings(), now=130.0) is None


def test_motion_tracks_the_desktop_even_when_it_does_not_move():
    d = FakeDaemon()
    d.state = "sleeping"
    m = Motion()
    m.decide(
        d,
        look_for(window_snapshot(), active="c:1", cursor_window="c:1"),
        settings(),
        now=100.0,
    )
    assert m._active == "c:1"
    assert m._cursor_window == "c:1"


def test_motion_adopts_a_user_drag():
    m = Motion()
    m.on_move(111, 222)
    assert m.spot == (111, 222)
    assert m._move_at > 0


# ------------------------------------------------------------------ activity


def test_rotation_pools_are_cumulative_by_level():
    # Ghostmi is the default pack: 4 calm, 10 balanced, 12 lively.
    assert len(activity.rotation_pool("calm")) == 4
    assert len(activity.rotation_pool("balanced")) == 10
    assert len(activity.rotation_pool("lively")) == 12
    assert activity.rotation_pool("calm") == [
        "thinking-dots", "wink", "peek", "shy",
    ]
    # The official Omi pack keeps its 4 / 13 / 23 tiers.
    assert len(activity.rotation_pool("calm", "omi")) == 4
    assert len(activity.rotation_pool("balanced", "omi")) == 13
    assert len(activity.rotation_pool("lively", "omi")) == 23


def test_the_kit_tables_agree():
    for avatar in avatars.ids():
        kit = avatars.kit(avatar)
        app = avatars.app(avatar)
        modes = {mode["id"] for mode in kit["modes"]}
        state_faces = set((app.get("state_faces") or {}).values())
        seen = set()
        for level, moods in (app.get("idle_moods") or {}).items():
            assert level in activity.LEVELS
            for mood in moods:
                assert mood in modes
                assert mood not in state_faces
                assert mood not in seen  # each mood appears at exactly one level
                seen.add(mood)
        assert state_faces <= modes
        assert set(app.get("state_faces") or {}) <= schema.STATES


def test_idle_moods_off_has_no_rotation_pool():
    assert activity.rotation_pool("off") == []
    # An explicit reaction still works: off silences the rotation, not answers.
    assert activity.reaction_pool("off") == activity.rotation_pool("balanced")


def test_kit_holds_match_the_avatar():
    assert activity.hold("success") == 1.2
    assert activity.hold("laughing") == 1.6
    assert activity.hold("excited") == 1.8
    assert activity.hold("love") == 2.0
    assert activity.hold("wink") == 1.2
    assert activity.hold("shy") == 2.0
    assert activity.hold("logo") == 1.6  # a known mode with no hold
    assert activity.hold("not-a-face") == 1.5  # unknown id
    # The official pack still carries its own holds.
    assert activity.hold("mind-blown", "omi") == 2.4
    assert activity.hold("success", "omi") == 1.2
