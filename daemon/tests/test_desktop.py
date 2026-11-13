"""The desktop: placement candidates, the roaming policy, and idle activity.

Monitor: 1920x1080 at (0,0). Omi box 240 unless stated otherwise.
"""

from omikomorebi import avatars, schema
from omikomorebi.desktop import activity, placement
from omikomorebi.desktop import roaming
from omikomorebi.desktop.placement import common
from omikomorebi.desktop.roaming import Roaming

MONITOR = {"name": "M", "x": 0, "y": 0, "width": 1920, "height": 1080, "focused": True}
BOX = 240


def snap(active=None, clients=None, monitors=(MONITOR,)):
    return {
        "clients": clients or [],
        "monitors": list(monitors),
        "active": active or {},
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


def window():
    return {
        "address": "c:1",
        "at": [400, 400],
        "size": [800, 400],
    }


def window_snap():
    return snap(active=window(), clients=[win("c:1", "A", [400, 400], [800, 400])])


# ------------------------------------------------------------------ placement


def test_manual_has_no_candidates_and_never_moves():
    s = window_snap()
    # `free_placement` is the published config value; `manual` is the alias the
    # Movement UI's name suggests.
    assert placement.get("manual") is placement.get("free_placement")
    for mode in ("free_placement", "manual"):
        assert placement.candidates(s, BOX, mode) == []
        assert placement.follow(s, BOX, mode, (100, 100)) is None
        assert placement.next(s, BOX, mode, (100, 100)) is None


def test_no_monitor_means_no_layout():
    s = snap(monitors=[])
    assert placement.candidates(s, BOX, "smart_follow") == []
    assert placement.follow(s, BOX, "smart_follow") is None
    assert placement.next(s, BOX, "smart_follow") is None


def test_window_frame_is_eight_stops_clockwise():
    assert common.window_frame(window(), BOX) == [
        (144, 400),   # TL
        (680, 144),   # top middle
        (1216, 400),  # TR
        (1216, 480),  # right middle
        (1216, 560),  # BR
        (680, 816),   # bottom middle
        (144, 560),   # BL
        (144, 480),   # left middle
    ]


def test_window_corners_choose_one_spot_per_corner():
    # Each corner has two outside choices (side-aligned or edge-aligned); the
    # weighted choice keeps one. Clockwise from TL: above TL, right TR,
    # right BR, below BL.
    s = window_snap()
    assert placement.candidates(s, BOX, "window_corners") == [
        (400, 144),
        (1216, 400),
        (1216, 560),
        (400, 816),
    ]


def test_window_corners_avoid_a_neighbouring_window():
    # The browser covers the right band, so TR/BR take their free top/bottom
    # positions instead of the right-aligned ones.
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [400, 400], [800, 400]),
            win("c:2", "B", [1200, 400], [400, 400]),
        ],
    )
    assert placement.candidates(s, BOX, "window_corners") == [
        (400, 144),
        (960, 144),
        (960, 816),
        (400, 816),
    ]


def test_window_corners_clamp_at_the_screen_edge():
    # A window against the left edge has no outside left band, so TL/BL take
    # their above/below positions; the right corners keep the right band.
    active = {"address": "c:1", "at": [12, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [12, 400], [800, 400])])
    assert placement.candidates(s, BOX, "window_corners") == [
        (12, 144),
        (828, 400),
        (828, 560),
        (12, 816),
    ]


def test_window_corners_do_not_change_under_the_roam():
    # Tiled, near-full-height windows: no outside position has room, so the
    # corner score ties. The choice must not depend on where the character is,
    # or TL flips between the outside spot and the clamped-inside one mid-loop.
    active = {"address": "c:1", "at": [1314, 36], "size": [598, 1000]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [1314, 36], [598, 1000]),
            win("c:2", "B", [800, 36], [500, 1000]),
        ],
    )
    first = placement.candidates(s, BOX, "window_corners")
    # Outside the active window is a hard rule: TL and BL sit over the
    # neighbour even though the clamped-inside spots overlap less. TR/BR have
    # both choices inside, so the weight decides.
    assert first == [(1058, 52), (1672, 52), (1672, 832), (1058, 796)]
    for current in first:
        assert placement.candidates(s, BOX, "window_corners", current) == first
    # The roam visits all four and wraps to the same TL.
    assert placement.next(s, BOX, "window_corners", (1058, 796)) == (1058, 52)


def test_window_corners_follow_always_goes_to_tl():
    s = window_snap()
    for current in ((400, 144), (1216, 400), (1216, 560), (400, 816), (0, 0)):
        assert placement.follow(s, BOX, "window_corners", current) == (400, 144)


def test_window_perimeter_is_the_eight_stop_frame():
    s = window_snap()
    assert placement.candidates(
        s, BOX, "window_perimeter"
    ) == common.clamped_window_frame(
        window(), BOX, 0, 0, 1920, 1080
    )


def test_window_perimeter_clamps_at_the_screen_edge():
    # A window against the left edge has no outside left stops; they are clamped
    # inside at the screen edge, and the ring keeps all eight.
    active = {"address": "c:1", "at": [12, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [12, 400], [800, 400])])
    assert placement.candidates(s, BOX, "window_perimeter") == [
        (8, 400),
        (292, 144),
        (828, 400),
        (828, 480),
        (828, 560),
        (292, 816),
        (8, 560),
        (8, 480),
    ]


def test_screen_corners_are_four_stops_clockwise():
    s = snap()
    assert placement.candidates(s, BOX, "screen_corners") == [
        (8, 56),
        (1672, 56),
        (1672, 832),
        (8, 832),
    ]


def test_screen_perimeter_is_the_eight_stop_rim():
    s = snap()
    assert placement.candidates(s, BOX, "screen_perimeter") == [
        (8, 60),
        (840, 60),
        (1672, 60),
        (1672, 446),
        (1672, 832),
        (840, 832),
        (8, 832),
        (8, 446),
    ]


def test_smart_follow_corners_use_the_weighted_free_side():
    s = window_snap()
    # Top-left corner: the full-width top gap is larger than the left band, so
    # the above-window (Top-Left) position wins.
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (420, 420)) == (400, 144)
    # Bottom-right corner: the right band is larger than the bottom band with
    # no other window, so the outside right position wins.
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (1180, 760)) == (1216, 560)
    # Centre top: the top middle, one position, no corner pair.
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (800, 420)) == (680, 144)


def test_smart_follow_left_third_center_uses_the_left_column():
    s = window_snap()
    # Middle row of the left third: one position (left middle), no corner pair.
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (500, 600)) == (144, 480)


def test_smart_follow_center_third_uses_the_top_and_bottom_middle():
    s = window_snap()
    # All eight stops are offered: above and below the window are outside it.
    spots = placement.candidates(s, BOX, "smart_follow")
    assert (680, 144) in spots       # top middle
    assert (680, 816) in spots       # bottom middle
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (800, 420)) == (680, 144)
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (800, 780)) == (680, 816)


def test_smart_follow_falls_back_to_the_pointer_row_when_its_column_is_gone():
    # The right side, the top and the left middle are blocked by the rules
    # (right and top clamp onto the window); only TL, LM, BL and BM are left.
    # A pointer in the top-right must not be answered from the bottom row: the
    # row fallback decides over everything offered.
    active = {"address": "c:1", "at": [1100, 36], "size": [800, 689]}
    s = snap(active=active, clients=[win("c:1", "A", [1100, 36], [800, 689])])
    assert placement.follow(s, BOX, "smart_follow", (844, 300), (1800, 100)) == (844, 52)


def test_smart_follow_right_third_uses_the_right_column():
    s = window_snap()
    # Top, centre and bottom rows of the right third.
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (1100, 450)) == (1216, 400)
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (1100, 600)) == (1216, 480)
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (1100, 750)) == (1216, 560)


def test_smart_follow_holds_when_no_stop_is_outside():
    active = {"address": "c:1", "at": [0, 52], "size": [1920, 1028]}
    s = snap(active=active, clients=[win("c:1", "A", [0, 52], [1920, 1028])])
    # The window fills the screen: every stop would cover it, so none is
    # offered and smart follow holds the spot it has instead of crawling.
    assert placement.candidates(s, BOX, "smart_follow") == []
    assert placement.follow(s, BOX, "smart_follow", (8, 446), (200, 400)) == (8, 446)
    assert placement.follow(s, BOX, "smart_follow", (8, 446), (1700, 400)) == (8, 446)
    # A first placement has no spot to hold: the floor fallback still lands.
    assert placement.follow(s, BOX, "smart_follow") is not None


def test_smart_follow_drops_a_stop_clamped_onto_the_window():
    # The window has no room above it and is not at the bar: the top-middle
    # perch clamps down onto the window, so it is not offered. The corners
    # beside it still are.
    active = {"address": "c:1", "at": [400, 100], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [400, 100], [800, 400])])
    spots = placement.candidates(s, BOX, "smart_follow")
    assert (680, 52) not in spots
    assert (144, 100) in spots


def test_smart_follow_never_offers_a_stop_over_the_window():
    active = {"address": "c:1", "at": [0, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [0, 400], [800, 400])])
    spots = placement.candidates(s, BOX, "smart_follow")
    # The window is against the left edge: its outside left perches clamp onto
    # the window, so the whole column is gone. Above and right stay outside.
    assert (8, 400) not in spots
    assert (8, 480) not in spots
    assert (8, 560) not in spots
    assert (280, 144) in spots     # top middle, above the window
    assert (816, 400) in spots     # TR


def test_smart_follow_drops_the_left_column_twelve_pixels_from_the_edge():
    # 12 px from the left edge: the outside left perches clamp onto the
    # window, and the outside rule drops them.
    active = {"address": "c:1", "at": [12, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [12, 400], [800, 400])])
    spots = placement.candidates(s, BOX, "smart_follow")
    assert (8, 400) not in spots
    assert (8, 480) not in spots
    assert (828, 400) in spots


def test_smart_follow_leaves_a_full_screen_window_alone():
    # Same window as the hold test: a pointer over a different cell does not
    # drag the character onto the window either.
    active = {"address": "c:1", "at": [0, 52], "size": [1920, 1028]}
    s = snap(active=active, clients=[win("c:1", "A", [0, 52], [1920, 1028])])
    for cursor in ((200, 200), (900, 500), (1700, 900)):
        assert placement.follow(s, BOX, "smart_follow", (8, 446), cursor) == (8, 446)


def test_smart_follow_screen_edge_corner_goes_outside():
    # The window is against the left edge. At a corner, the vertical outside
    # position is free even though the left horizontal one is clamped inside,
    # so the corner weight picks above/below.
    active = {"address": "c:1", "at": [12, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [12, 400], [800, 400])])
    assert placement.follow(s, BOX, "smart_follow", (144, 480), (100, 450)) == (12, 144)
    assert placement.follow(s, BOX, "smart_follow", (144, 480), (100, 750)) == (12, 816)


def test_smart_follow_corner_prefers_free_space_over_a_neighbours_window():
    # The browser covers the right side; at the bottom-right corner the
    # bottom-right outside position is free and wins over the right one.
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [400, 400], [800, 400]),
            win("c:2", "B", [1200, 400], [400, 400]),
        ],
    )
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (1180, 760)) == (960, 816)


def test_smart_follow_goes_beside_the_window_when_one_edge_has_no_room():
    # A left-edge, full-height window with a neighbour filling the rest. The
    # left and top perches clamp onto the window, so the stop moves to the
    # right side instead of covering it (the neighbour is not the active one).
    active = {"address": "c:1", "at": [0, 52], "size": [600, 1028]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [0, 52], [600, 1028]),
            win("c:2", "B", [600, 52], [1320, 1028]),
        ],
    )
    assert placement.follow(s, BOX, "smart_follow", (8, 446), (100, 600)) == (616, 446)


def test_smart_follow_uses_the_frame_over_a_neighbouring_window():
    # The active window is surrounded by four windows. The frame positions are
    # over the neighbours; there is no separate free-space priority.
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [400, 400], [800, 400]),
            win("c:2", "L", [0, 0], [400, 1080]),
            win("c:3", "R", [1200, 0], [720, 1080]),
            win("c:4", "T", [400, 0], [800, 400]),
            win("c:5", "B", [400, 800], [800, 280]),
        ],
    )
    assert placement.follow(s, BOX, "smart_follow", (144, 480), (500, 600)) == (144, 480)


def test_smart_follow_center_cell_stays_put():
    s = window_snap()
    current = (144, 480)  # left middle
    # The centre cell has no stop: keep the current spot while the pointer
    # stays in it.
    assert placement.follow(s, BOX, "smart_follow", current, (800, 600)) == current


def test_smart_follow_center_from_a_corner_moves_to_that_side_middle():
    s = window_snap()
    # BL/TL diagonal -> ML; BR/TR -> MR.
    assert placement.follow(s, BOX, "smart_follow", (144, 560), (800, 600)) == (144, 480)
    assert placement.follow(s, BOX, "smart_follow", (144, 400), (800, 600)) == (144, 480)
    assert placement.follow(s, BOX, "smart_follow", (1216, 560), (800, 600)) == (1216, 480)
    assert placement.follow(s, BOX, "smart_follow", (1216, 400), (800, 600)) == (1216, 480)
    # The vertical corner alternatives use the same side.
    assert placement.follow(s, BOX, "smart_follow", (400, 816), (800, 600)) == (144, 480)
    assert placement.follow(s, BOX, "smart_follow", (960, 144), (800, 600)) == (1216, 480)


def test_smart_follow_center_from_a_side_middle_stays():
    s = window_snap()
    assert placement.follow(s, BOX, "smart_follow", (144, 480), (800, 600)) == (144, 480)
    assert placement.follow(s, BOX, "smart_follow", (1216, 480), (800, 600)) == (1216, 480)


def test_smart_follow_center_cell_leaves_a_spot_inside_the_window():
    # 12 px from the left edge: the clamped left middle (8, 480) covers the
    # window, so it is not offered. The dead zone must not keep it either.
    active = {"address": "c:1", "at": [12, 400], "size": [800, 400]}
    s = snap(active=active, clients=[win("c:1", "A", [12, 400], [800, 400])])
    spots = placement.candidates(s, BOX, "smart_follow")
    assert (8, 480) not in spots
    assert placement.follow(s, BOX, "smart_follow", (8, 480), (800, 600)) == (828, 480)


def test_smart_follow_center_cell_uses_the_nearest_side_when_forced():
    s = window_snap()
    # A first placement or a window/monitor change has no current to keep; the
    # centre cell borrows the nearest of the four side middles (BM here).
    assert placement.follow(
        s, BOX, "smart_follow", (144, 480), (800, 600), reanchor=True
    ) == (680, 816)


def test_smart_follow_center_cell_does_not_move_a_steady_character():
    m = primed(mode="smart_follow", active="c:1", spot=(144, 480))
    m._cursor_target = (144, 480)
    m._cursor = (800, 600)
    assert m.decide(
        window_snap(), settings(position_mode="smart_follow"), 100.0, True,
        cursor=(800, 600),
    ) is None


def test_smart_follow_does_not_steer_from_outside_the_active_window():
    m = primed(mode="smart_follow", active="c:1", spot=(144, 400))
    m._cursor_target = (144, 400)
    # The pointer is outside the active window: the nearest stop stays TL.
    assert m.decide(
        window_snap(), settings(position_mode="smart_follow"), 100.0, True,
        cursor=(0, 0),
    ) is None


def test_smart_follow_follows_a_window_change_with_the_cursor_outside():
    m = primed(mode="smart_follow", active="", spot=(1000, 900))
    move = m.decide(
        window_snap(), settings(position_mode="smart_follow"), 100.0, True,
        cursor=(0, 0),
    )
    assert move is not None
    assert move.reason == "follow:window"


def test_window_perimeter_follow_always_goes_to_tl():
    s = window_snap()
    for current in ((1216, 560), (680, 816), (100, 100)):
        assert placement.follow(s, BOX, "window_perimeter", current) == (144, 400)


def test_screen_corners_follow_always_goes_to_tl():
    s = snap()
    for current in ((100, 100), (1800, 900), (1672, 832)):
        assert placement.follow(s, BOX, "screen_corners", current) == (8, 56)


def test_roam_steps_to_the_next_stop_clockwise():
    s = snap()
    assert placement.next(s, BOX, "screen_corners", (8, 56)) == (1672, 56)
    assert placement.next(s, BOX, "screen_corners", (8, 832)) == (8, 56)
    assert placement.next(s, BOX, "screen_perimeter", (8, 60)) == (840, 60)
    assert placement.next(s, BOX, "screen_perimeter", (1672, 832)) == (840, 832)
    assert placement.next(s, BOX, "screen_perimeter", (8, 832)) == (8, 446)
    assert placement.next(s, BOX, "screen_perimeter", (8, 446)) == (8, 60)


def test_screen_perimeter_follow_always_goes_to_tl():
    s = snap()
    for current in ((840, 60), (1672, 832), (8, 446)):
        assert placement.follow(s, BOX, "screen_perimeter", current) == (8, 60)


def test_screen_perimeter_visits_a_stop_a_window_covers():
    # A window covers the top-right rim; the walk still goes there next.
    s = snap(clients=[win("c:2", "B", [1500, 40], [420, 300])])
    assert placement.next(s, BOX, "screen_perimeter", (840, 60)) == (1672, 60)


def test_window_roam_steps_clockwise():
    s = window_snap()
    assert placement.next(s, BOX, "window_corners", (400, 144)) == (1216, 400)
    assert placement.next(s, BOX, "window_corners", (1216, 400)) == (1216, 560)
    assert placement.next(s, BOX, "window_corners", (1216, 560)) == (400, 816)
    assert placement.next(s, BOX, "window_corners", (400, 816)) == (400, 144)
    assert placement.next(s, BOX, "window_perimeter", (144, 400)) == (680, 144)
    assert placement.next(s, BOX, "window_perimeter", (144, 480)) == (144, 400)


def test_screen_corners_visit_a_corner_covered_by_another_window():
    # A window covers the top-right corner; the ring still goes there next.
    s = snap(
        active={"address": "c:1", "at": [1000, 0], "size": [400, 200]},
        clients=[
            win("c:1", "A", [1000, 0], [400, 200]),
            win("c:2", "B", [1500, 0], [420, 300]),
        ],
    )
    assert placement.next(s, BOX, "screen_corners", (8, 56)) == (1672, 56)
    # And the wrap goes BL -> TL.
    assert placement.next(s, BOX, "screen_corners", (8, 832)) == (8, 56)


def test_screen_corners_ignore_a_window_on_every_corner():
    # The active window is small; other windows cover every screen corner. The
    # screen corners are screen-anchored and do not avoid windows: TL is TL.
    active = {"address": "c:1", "at": [400, 400], "size": [800, 400]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [400, 400], [800, 400]),
            win("c:2", "TL", [0, 52], [300, 300]),
            win("c:3", "TR", [1600, 52], [320, 300]),
            win("c:4", "BL", [0, 800], [300, 280]),
            win("c:5", "BR", [1600, 800], [320, 280]),
        ],
    )
    assert placement.follow(s, BOX, "screen_corners", (1672, 832)) == (8, 56)
    assert placement.next(s, BOX, "screen_corners", (8, 56)) == (1672, 56)


def test_whitespace_orders_the_free_gaps_by_distance():
    active = {"address": "c:1", "at": [100, 100], "size": [400, 600]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [100, 100], [400, 600]),
            win("c:2", "B", [800, 100], [400, 600]),
        ],
    )
    spots = placement.candidates(s, BOX, "whitespace", (100, 100))
    assert spots[0] == (500, 100)
    # The first follow takes the nearest gap.
    assert placement.follow(s, BOX, "whitespace", (100, 100)) == (500, 100)


def test_whitespace_uses_screen_corners_when_no_gap_fits():
    # Two full-height windows leave only a 200 px gap: no box fits, so the
    # placement behaves as screen corners instead of falling to the floor.
    active = {"address": "c:1", "at": [0, 52], "size": [900, 1028]}
    s = snap(
        active=active,
        clients=[
            win("c:1", "A", [0, 52], [900, 1028]),
            win("c:2", "B", [1100, 52], [820, 1028]),
        ],
    )
    assert placement.candidates(s, BOX, "whitespace") == [
        (8, 56),
        (1672, 56),
        (1672, 832),
        (8, 832),
    ]
    # Follow lands on TL, then the roam walks the corner ring clockwise.
    assert placement.follow(s, BOX, "whitespace", (900, 500)) == (8, 56)
    assert placement.next(s, BOX, "whitespace", (8, 56)) == (1672, 56)
    assert placement.next(s, BOX, "whitespace", (8, 832)) == (8, 56)


def test_sleep_tucks_to_the_farthest_empty_corner():
    assert common.empty_corner(snap(), BOX, (900, 500)) == (8, 56)


def test_sleep_tucks_around_a_window():
    s = snap(clients=[win("c:1", "A", [0, 0], [400, 400])])
    assert common.empty_corner(s, BOX, (900, 500)) == (8, 832)


def test_sleep_without_a_known_position_uses_the_nearest_corner():
    assert common.empty_corner(snap(), BOX, None) == (8, 56)


def test_sleep_without_a_monitor_keeps_him_where_he_is():
    assert common.empty_corner(snap(monitors=[]), BOX, (900, 500)) is None


def test_sleep_with_no_room_keeps_him_where_he_is():
    s = snap(monitors=[{"x": 0, "y": 0, "width": 200, "height": 200}])
    assert common.empty_corner(s, BOX, (10, 10)) is None


def test_clamp_keeps_the_box_on_screen():
    assert common.clamp((-500, -500), 0, 0, 1920, 1080, BOX) == (8, 52)
    assert common.clamp((5000, 5000), 0, 0, 1920, 1080, BOX) == (1672, 832)


# -------------------------------------------------------------------- roaming


def settings(**over):
    values = {
        "size": BOX,
        "position_mode": "window_perimeter",
        "motion_profile": "normal",
        "follow_active": True,
    }
    values.update(over)
    return values


def monitor_key():
    return ("M", 0, 0, 1920, 1080)


def primed(mode="window_perimeter", spot=(144, 400), active="c:1", at=100.0):
    m = Roaming()
    m.spot = spot
    m._move_at = at
    m._active = active
    m._monitor = monitor_key()
    return m


def test_a_window_change_follows_the_window():
    m = primed(active="", spot=(0, 0))
    move = m.decide(window_snap(), settings(), 100.0, True)
    assert move is not None
    assert move.reason == "follow:window"
    assert move.spot == (144, 400)


def test_a_window_change_does_nothing_when_follow_is_off():
    m = primed(active="")
    assert m.decide(
        window_snap(), settings(follow_active=False), 100.0, True
    ) is None


def test_screen_placements_ignore_window_changes():
    m = primed(mode="screen_corners", active="")
    assert m.decide(window_snap(), settings(position_mode="screen_corners"), 100.0, True) is None


def test_a_monitor_change_follows_any_placement():
    m = primed(mode="screen_corners")
    narrow = {"name": "M", "x": 0, "y": 0, "width": 1280, "height": 720, "focused": True}
    s = snap(monitors=[narrow])
    move = m.decide(s, settings(position_mode="screen_corners"), 100.0, True)
    assert move is not None
    assert move.reason == "follow:monitor"


def test_the_dwell_roams_to_the_next_stop():
    m = primed(mode="screen_perimeter", spot=(8, 60))
    s = window_snap()
    assert m.decide(
        s, settings(position_mode="screen_perimeter"), 110.0, True
    ) is None
    move = m.decide(
        s, settings(position_mode="screen_perimeter"), 130.0, True
    )
    assert move is not None
    assert move.reason == "roam"
    assert move.spot == (840, 60)


def test_window_perimeter_roams_while_following():
    m = primed(spot=(144, 400))
    s = window_snap()
    # Follow is on: the perimeter still roams the current active window.
    move = m.decide(s, settings(), 1e9, True)
    assert move is not None
    assert move.reason == "roam"
    assert move.spot == (680, 144)
    # Follow off: it roams the frame too.
    m._move_at = 0.0
    move = m.decide(s, settings(follow_active=False), 1e9, True)
    assert move is not None
    assert move.reason == "roam"


def test_a_window_switch_follows_window_perimeter_to_tl_then_roams():
    m = primed(mode="window_perimeter", spot=(680, 816), active="")
    s = window_snap()
    move = m.decide(s, settings(position_mode="window_perimeter"), 100.0, True)
    assert move is not None
    assert move.reason == "follow:window"
    assert move.spot == (144, 400)
    # Next dwell: the frame walk continues on the new active window.
    move = m.decide(s, settings(position_mode="window_perimeter"), 1e9, True)
    assert move is not None
    assert move.reason == "roam"
    assert move.spot == (680, 144)


def test_window_corners_roam_while_following():
    m = primed(mode="window_corners", spot=(400, 144))
    s = window_snap()
    # Follow is on: the corners still roam the current active window.
    move = m.decide(
        s, settings(position_mode="window_corners"), 1e9, True
    )
    assert move is not None
    assert move.reason == "roam"
    assert move.spot == (1216, 400)


def test_a_window_switch_follows_window_corners_to_tl_then_roams():
    m = primed(mode="window_corners", spot=(400, 816), active="")
    s = window_snap()
    move = m.decide(
        s, settings(position_mode="window_corners"), 100.0, True
    )
    assert move is not None
    assert move.reason == "follow:window"
    assert move.spot == (400, 144)
    # Next dwell: the corners roam on the new active window with follow on.
    move = m.decide(
        s, settings(position_mode="window_corners"), 1e9, True
    )
    assert move is not None
    assert move.reason == "roam"
    assert move.spot == (1216, 400)


def test_off_never_roams_on_its_own():
    m = primed()
    assert m.decide(
        window_snap(), settings(motion_profile="off"), 1e9, True
    ) is None


def test_a_noop_follow_does_not_starve_the_roam():
    """The follow lands on the current spot; the dwell stays due."""
    m = primed(mode="whitespace", spot=(8, 56), active="")
    m._move_at = 0.0
    s = window_snap()
    # The first follow picks the nearest gap, where he already is: no move,
    # and the dwell stays due.
    assert m.decide(s, settings(position_mode="whitespace"), 100.0, True) is None
    assert m._move_at == 0.0
    # The next tick is not a follow and the dwell is still due: roam.
    move = m.decide(s, settings(position_mode="whitespace"), 102.0, True)
    assert move is not None
    assert move.reason == "roam"


def test_panels_leave_the_change_pending():
    m = primed(active="", spot=(0, 0))
    s = window_snap()
    assert m.decide(s, settings(), 100.0, False) is None
    assert m._active == ""
    # The panel closes; the same change is followed now.
    move = m.decide(s, settings(), 100.0, True)
    assert move is not None
    assert move.reason == "follow:window"


def test_smart_follow_ignores_a_window_change_when_follow_is_off():
    m = primed(mode="smart_follow", active="", spot=(144, 400))
    m._cursor_target = (144, 400)
    m._cursor = (420, 420)
    # A window switch with the same pointer must not re-anchor.
    assert m.decide(
        window_snap(), settings(position_mode="smart_follow", follow_active=False),
        100.0, True, cursor=(420, 420),
    ) is None
    # Moving the pointer against the new frame still steers.
    move = m.decide(
        window_snap(), settings(position_mode="smart_follow", follow_active=False),
        102.0, True, cursor=(1180, 760),
    )
    assert move is not None
    assert move.spot == (1216, 560)


def test_smart_follow_moves_to_the_cursor_stop():
    m = primed(mode="smart_follow", active="c:1")
    s = window_snap()
    move = m.decide(
        s, settings(position_mode="smart_follow"), 100.0, True, cursor=(1180, 760)
    )
    assert move is not None
    assert move.reason == "follow:cursor"
    assert move.spot == (1216, 560)


def test_smart_follow_does_not_roam():
    m = primed(mode="smart_follow", active="c:1")
    m._cursor_target = (400, 144)  # the weighted top-left corner
    assert m.decide(
        window_snap(), settings(position_mode="smart_follow"), 1e9, True,
        cursor=(420, 420),
    ) is None


def test_smart_follow_waits_while_the_pointer_is_on_him():
    m = primed(mode="smart_follow", active="c:1", spot=(144, 400))
    m._cursor_target = (144, 400)
    # The pointer is inside the character's box: no move, no triggers consumed.
    assert m.decide(
        window_snap(), settings(position_mode="smart_follow"), 100.0, True,
        cursor=(200, 500),
    ) is None
    assert m._active == "c:1"
    # The pointer leaves toward the bottom-right: the stop changes.
    move = m.decide(
        window_snap(), settings(position_mode="smart_follow"), 102.0, True,
        cursor=(1180, 760),
    )
    assert move is not None
    assert move.spot == (1216, 560)


def test_a_user_drag_is_adopted():
    m = Roaming()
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
