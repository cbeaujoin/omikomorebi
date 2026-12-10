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


# ------------------------------------------------------- music vs video

MPV = "org.mpris.MediaPlayer2.mpv.instance-gAfFRWsB"


def never():
    raise AssertionError("probe should not run")


def test_a_video_player_playing_a_song_is_music():
    # The repro: `mpv --vo=null song.wav` hid Omi as "video".
    assert media.is_video(MPV, lambda: "file:///music/song.wav", never) is False
    # Cover art opens a window; the file still says music.
    assert media.is_video(MPV, lambda: "file:///music/a%20b.flac", lambda: True) is False


def test_a_video_file_is_video_with_or_without_a_window():
    assert media.is_video(MPV, lambda: "file:///films/clip.MKV", never) is True
    assert media.is_video("org.mpris.MediaPlayer2.vlc", lambda: "/v/a.mp4", never) is True


def test_a_stream_is_video_only_with_a_window():
    url = "https://www.youtube.com/watch?v=abc"
    assert media.is_video(MPV, lambda: url, lambda: True) is True
    assert media.is_video(MPV, lambda: url, lambda: False) is False
    assert media.is_video(MPV, lambda: "", lambda: False) is False


def test_other_players_are_music_without_probing():
    assert media.is_video("org.mpris.MediaPlayer2.spotify", never, never) is False
    assert media.is_video("org.mpris.MediaPlayer2.firefox.instance_1_2", never, never) is False


def fake_machine(monkeypatch, url, windows):
    import json

    listing = (
        "NAME PID PROCESS USER CONNECTION UNIT SESSION DESCRIPTION\n"
        f"{MPV} 4242 mpv user :1.0 user@1000.service - -\n"
        "org.mpris.MediaPlayer2.playerctld - - - (activatable) - - -\n"
    )
    meta = {"type": "a{sv}", "data": {"xesam:url": {"type": "s", "data": url}}}
    clients = [{"pid": pid, "mapped": True, "hidden": False} for pid in windows]

    def run(args):
        if args[:2] == ["hyprctl", "activewindow"]:
            return "{}"
        if args[:2] == ["hyprctl", "clients"]:
            return json.dumps(clients)
        if "list" in args:
            return listing
        if args[-1] == "PlaybackStatus":
            return 's "Playing"' if MPV in args else ""
        if args[-1] == "Metadata":
            return json.dumps(meta)
        raise AssertionError(args)

    monkeypatch.setattr(media, "_run", run)


def test_status_audio_only_mpv_is_music(monkeypatch):
    fake_machine(monkeypatch, "file:///tmp/song.wav", windows=[])
    assert media.status() == {"kind": "music", "fullscreen": False, "players": [MPV]}


def test_status_mpv_window_on_a_stream_is_video(monkeypatch):
    fake_machine(monkeypatch, "https://example.org/live", windows=[4242])
    assert media.status()["kind"] == "video"
    fake_machine(monkeypatch, "https://example.org/live", windows=[1])
    assert media.status()["kind"] == "music"
