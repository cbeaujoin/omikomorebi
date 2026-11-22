"""What counts as "step aside": the Hyprland fullscreen enum, and only it.

Mode 1 is maximize — the window fills the monitor but the bar and the desktop
are still there, which is what the user calls tiled fullscreen. The companion
belongs on top of that. Modes 2 and 3 are real fullscreen surfaces.
"""

from omikomorebi.desktop import media


def test_none_and_maximize_keep_the_companion():
    assert media.is_fullscreen({"fullscreen": 0}) is False
    assert media.is_fullscreen({"fullscreen": 1}) is False
    assert media.is_fullscreen({}) is False


def test_real_fullscreen_makes_it_step_aside():
    assert media.is_fullscreen({"fullscreen": 2}) is True
    assert media.is_fullscreen({"fullscreen": 3}) is True


def test_the_enum_is_read_leniently():
    assert media.is_fullscreen({"fullscreen": "2"}) is True
    assert media.is_fullscreen({"fullscreen": "1"}) is False
    assert media.is_fullscreen({"fullscreen": None}) is False
    assert media.is_fullscreen({"fullscreen": "nonsense"}) is False
