"""State transitions and their side effects: sleeping closes the ears and the
mouth, media holds the mutes the settings ask for, and the two compose by key
over the user's baseline — which never moves under them."""

import json
import threading
import time

import pytest

from omikomorebi import commands, config, loops, notify
from omikomorebi.agent import agentchat
from omikomorebi.desktop import hyprland
from omikomorebi.server import Daemon, bubble_seconds

MUSIC = {"kind": "music", "fullscreen": False, "players": ["org.mpris.MediaPlayer2.Fake"]}
VIDEO = {"kind": "video", "fullscreen": False, "players": ["org.mpris.MediaPlayer2.mpv"]}
FULLSCREEN = {"kind": "music", "fullscreen": True, "players": ["org.mpris.MediaPlayer2.Fake"]}
STOP = {"kind": "none", "fullscreen": False, "players": []}


class StubBrain:
    backend = None

    def ask(self, text, history=None):
        return {"bubble": "hi"}


@pytest.fixture(autouse=True)
def stub_agent(monkeypatch):
    """`ask` now waits on the agent; tests must not reach a real one."""
    monkeypatch.setattr(
        agentchat,
        "ask",
        lambda text, **kwargs: {"ok": True, "text": "hi", "sent": True},
    )


@pytest.fixture(autouse=True)
def no_live_desktop(monkeypatch):
    """No test may read the real Hyprland: the sleep tuck uses a pinned snapshot."""
    monkeypatch.setattr(
        hyprland,
        "snapshot",
        lambda: {"clients": [], "monitors": [], "active": {}, "cursor": None},
    )


@pytest.fixture
def d(tmp_path):
    daemon = Daemon(sock=tmp_path / "t.sock", state=None)
    daemon.brain = StubBrain()
    daemon.pushes = []
    daemon.push = daemon.pushes.append
    return daemon


# ------------------------------------------------------------------------ sleep


def test_sleep_mutes_and_wake_restores(d):
    d.set_state("sleeping")
    assert d.state == "sleeping"
    assert d.effective_muted() == {"listen": True, "voice": True}
    assert config.config()["muted"] == {"listen": False, "voice": False}  # the baseline never moves
    d.set_state("idle")
    assert d.state == "idle"
    assert d.effective_muted() == {"listen": False, "voice": False}
    assert d.pushes[-2:] == ["mute listen 0", "mute voice 0"]


def test_sleep_restores_a_preexisting_user_voice_mute(d):
    config.update({"muted": {"voice": True}})
    d.set_state("sleeping")
    assert d.effective_muted() == {"listen": True, "voice": True}
    d.set_state("idle")
    assert d.effective_muted() == {"listen": False, "voice": True}
    assert config.config()["muted"] == {"listen": False, "voice": True}


def test_user_mute_during_sleep_survives_the_wake(d):
    d.set_state("sleeping")
    reply = commands.handle(d, '{"cmd": "mute", "voice": true}')
    assert reply["muted"] == {"listen": True, "voice": True}  # the effective, both held
    d.set_state("idle")
    assert d.effective_muted() == {"listen": False, "voice": True}
    assert config.config()["muted"] == {"listen": False, "voice": True}


def test_user_unmute_during_sleep_survives_the_wake(d):
    config.update({"muted": {"listen": True}})
    d.set_state("sleeping")
    commands.handle(d, '{"cmd": "mute", "listen": false}')
    d.set_state("idle")
    assert d.effective_muted() == {"listen": False, "voice": False}
    assert config.config()["muted"] == {"listen": False, "voice": False}


def test_invalid_state_is_ignored(d):
    d.set_state("bogus")
    assert d.state == "offline"


def test_state_is_mirrored_to_the_state_file(tmp_path):
    state_file = tmp_path / "state.json"
    daemon = Daemon(sock=tmp_path / "s.sock", state=state_file)
    daemon.push = lambda line: None
    daemon.set_bubble("thinking")
    daemon.set_state("thinking")
    payload = json.loads(state_file.read_text())
    assert payload["state"] == "thinking"
    assert payload["bubble"] == "thinking"
    assert payload["avatar"] == "omi"
    assert payload["ink"] == "#9ece6a"
    # The bubble is the agent's reply: private, like the transcript.
    assert state_file.stat().st_mode & 0o777 == 0o600


def test_stopping_mirrors_offline_with_the_chosen_character(tmp_path):
    # The bar draws whatever the state file names; a stop must not swap the
    # user's character and ink for the file's defaults.
    config.update({"avatar": "ghostmi", "ink": "#ff8800"})
    state_file = tmp_path / "state.json"
    daemon = Daemon(sock=tmp_path / "s.sock", state=state_file)
    daemon.push = lambda line: None
    daemon.set_bubble("thinking")
    daemon.set_state("thinking")
    daemon.set_permission_pending(True)
    config.update({"avatar": "omi", "ink": "#123456"})
    daemon.stop()
    payload = json.loads(state_file.read_text())
    assert payload["state"] == "offline"
    assert payload["bubble"] == ""
    assert payload["avatar"] == "omi"
    assert payload["ink"] == "#123456"
    # A permission the dead daemon could still answer front is not left
    # pulsing on the bar.
    assert payload["permission"] is False


# --------------------------------------------------------------- sleep tuck


MONITOR = {"x": 0, "y": 0, "width": 1920, "height": 1080, "focused": True}


def empty_snap(monitors=()):
    # `_tuck` reads the desktop live; the tests pin it to a known empty screen.
    return {
        "clients": [],
        "monitors": list(monitors or (MONITOR,)),
        "active": {},
        "cursor": (960, 540),
    }


def test_sleep_tucks_omi_into_a_free_corner(d, monkeypatch):
    monkeypatch.setattr(hyprland, "snapshot", lambda: empty_snap())
    d.set_state("sleeping")
    assert d.pushes[-1] == "move 8 56"
    assert d.roaming.spot == (8, 56)


def test_resleeping_pushes_nothing_new(d, monkeypatch):
    monkeypatch.setattr(hyprland, "snapshot", lambda: empty_snap())
    d.set_state("sleeping")
    before = len(d.pushes)
    d.set_state("sleeping")
    # The sleep's mutes are already held and the tuck ran once: only the
    # state echo goes out.
    assert d.pushes[before:] == ["state sleeping"]


def test_waking_does_not_tuck(d, monkeypatch):
    monkeypatch.setattr(hyprland, "snapshot", lambda: empty_snap())
    d.set_state("sleeping")
    before = len(d.pushes)
    d.set_state("idle")
    assert d.pushes[before:] == ["state idle", "mute listen 0", "mute voice 0"]


def test_sleep_without_room_does_not_push_a_move(d, monkeypatch):
    tiny = [{"x": 0, "y": 0, "width": 200, "height": 200, "focused": True}]
    monkeypatch.setattr(hyprland, "snapshot", lambda: empty_snap(monitors=tiny))
    d.set_state("sleeping")
    assert d.state == "sleeping"
    assert d.effective_muted() == {"listen": True, "voice": True}
    assert not any(line.startswith("move ") for line in d.pushes)


def test_editing_settings_keeps_a_sleeping_omi_asleep(d, monkeypatch):
    monkeypatch.setattr(hyprland, "snapshot", lambda: empty_snap())
    d.set_state("sleeping")
    before = len(d.pushes)
    reply = commands.handle(d, '{"cmd": "config set", "patch": {"size": 300}}')
    assert reply["ok"] is True
    # Editing never wakes: the gear is a face the QML side draws, not a
    # state, so the state and the sleep's mutes survive the edit, and
    # closing the window returns to the sleeping face.
    assert d.state == "sleeping"
    assert d.effective_muted() == {"listen": True, "voice": True}
    assert d.pushes[before:] == [
        "size 300", "ink #9ece6a", "avatar omi",
        "mute listen 1", "mute voice 1",  # live-apply while the sleep holds
        "motion calm", "motionon 1", "always 0", "musicmode party",
    ]


# ---------------------------------------------------------------- sleep + media


def test_sleep_then_music_then_music_stops_keeps_the_sleep(d):
    config.update({"media": {"mute_voice": True, "mute_listen": True}})
    d.set_state("sleeping")
    loops.apply_media(d, MUSIC)
    loops.apply_media(d, STOP)
    assert d.effective_muted() == {"listen": True, "voice": True}  # sleep still holds
    assert config.config()["muted"] == {"listen": False, "voice": False}  # the baseline never moves
    d.set_state("idle")
    assert d.effective_muted() == {"listen": False, "voice": False}


def test_music_then_sleep_then_wake_keeps_the_media(d):
    config.update({"media": {"mute_voice": True, "mute_listen": True}})
    loops.apply_media(d, MUSIC)
    d.set_state("sleeping")
    d.set_state("idle")
    assert d.effective_muted() == {"listen": True, "voice": True}  # media still holds
    assert config.config()["muted"] == {"listen": False, "voice": False}
    loops.apply_media(d, STOP)
    assert d.effective_muted() == {"listen": False, "voice": False}


def test_media_held_keys_follow_the_settings(d):
    config.update({"media": {"mute_voice": True}})
    loops.apply_media(d, MUSIC)
    assert d.effective_muted() == {"listen": False, "voice": True}
    config.update({"media": {"mute_listen": True}})
    loops.apply_media(d, MUSIC)  # the next tick re-engages with the new keys
    assert d.effective_muted() == {"listen": True, "voice": True}
    loops.apply_media(d, STOP)
    assert d.effective_muted() == {"listen": False, "voice": False}


def test_media_mutes_toggled_off_mid_playback_release_the_holder(d):
    config.update({"media": {"mute_voice": True, "mute_listen": True}})
    loops.apply_media(d, MUSIC)
    assert d.effective_muted() == {"listen": True, "voice": True}
    config.update({"media": {"mute_listen": False}})
    loops.apply_media(d, MUSIC)  # the next tick drops the key
    assert d.effective_muted() == {"listen": False, "voice": True}
    config.update({"media": {"mute_voice": False}})
    loops.apply_media(d, MUSIC)  # the last key off: the holder releases
    assert d.effective_muted() == {"listen": False, "voice": False}
    assert d.mutes.is_active("media") is False


def test_music_without_mute_keys_touches_no_mutes(d):
    loops.apply_media(d, MUSIC)
    assert config.config()["muted"] == {"listen": False, "voice": False}
    assert "mute listen 1" not in d.pushes
    assert "mute voice 1" not in d.pushes


# ------------------------------------------------------------------------ media


def test_video_pushes_vanish_and_the_kind(d):
    loops.apply_media(d, VIDEO)
    assert d.vanish is True
    assert d.media == "video"
    assert "vanish 1" in d.pushes
    assert "media video" in d.pushes
    loops.apply_media(d, STOP)
    assert d.vanish is False
    assert d.media == "none"
    assert "vanish 0" in d.pushes
    assert "media none" in d.pushes


def test_fullscreen_vanishes_even_for_music(d):
    loops.apply_media(d, FULLSCREEN)
    assert d.vanish is True
    assert d.media == "music"


def test_hide_video_off_keeps_omi_visible(d):
    config.update({"media": {"hide_video": False}})
    loops.apply_media(d, VIDEO)
    assert d.vanish is False
    assert "vanish 1" not in d.pushes
    assert d.media == "video"


def test_media_changes_push_only_when_they_change(d):
    loops.apply_media(d, MUSIC)
    before = list(d.pushes)
    loops.apply_media(d, MUSIC)  # same kind: nothing is pushed again
    assert d.pushes == before


# --------------------------------------------------------------- wake on ask


def test_ask_while_sleeping_wakes(d):
    d.set_state("sleeping")
    assert d.effective_muted() == {"listen": True, "voice": True}
    reply = d.ask("hi")
    assert reply["ok"] is True
    assert d.state == "idle"
    assert d.effective_muted() == {"listen": False, "voice": False}


def test_set_verb_wakes(d):
    d.set_state("sleeping")
    assert commands.handle(d, '{"cmd": "set", "state": "idle"}')["ok"] is True
    assert d.state == "idle"
    assert d.effective_muted() == {"listen": False, "voice": False}


# -------------------------------------------------------------------- voice gate


def test_voice_on_needs_a_provider_and_an_unmuted_voice(d):
    assert d._voice_on() is False  # the tts is off by default
    config.update({"tts": "piper"})
    assert d._voice_on() is True
    d.set_state("sleeping")  # the sleep hold mutes the mouth
    assert d._voice_on() is False
    d.set_state("idle")
    assert d._voice_on() is True


def test_voice_on_is_off_while_media_holds_voice(d):
    config.update({"tts": "piper", "media": {"mute_voice": True}})
    loops.apply_media(d, MUSIC)
    assert d._voice_on() is False
    assert config.config()["muted"]["voice"] is False  # the baseline never moves
    loops.apply_media(d, STOP)
    assert d._voice_on() is True


# ------------------------------------------------------------------- the quiet timer


def test_rest_is_off_by_default(d):
    d.set_state("idle")
    d.last_turn = time.time() - 3600

    d.rest_step(time.time())

    assert d.state == "idle"


def test_rest_sleeps_after_the_quiet_spell(d):
    config.update({"sleep_after": 5})
    d.set_state("idle")
    d.last_turn = time.time() - (5 * 60 + 1)

    d.rest_step(time.time())

    assert d.state == "sleeping"


def test_rest_waits_for_panels_and_media(d):
    config.update({"sleep_after": 5})
    d.set_state("idle")
    d.last_turn = time.time() - (5 * 60 + 1)
    d.set_panel("settings", True)

    d.rest_step(time.time())
    assert d.state == "idle"

    d.set_panel("settings", False)
    d.media = "music"
    d.rest_step(time.time())
    assert d.state == "idle"

    d.media = "none"
    d.rest_step(time.time())
    assert d.state == "sleeping"


def test_a_turn_wakes_and_restarts_the_clock(d):
    d.set_state("sleeping")
    d.last_turn = time.time() - 3600

    d.note_turn()

    assert d.state == "idle"
    assert time.time() - d.last_turn < 2


def test_bubble_seconds_matches_the_overlay_read_pause():
    assert bubble_seconds("") == 2.2
    assert bubble_seconds("hello") == 2.475
    assert bubble_seconds("x" * 1000) == 15.0


def test_a_delivered_move_is_kept_on_a_monitor(d, monkeypatch):
    # The agent also names a spot ("omi move to ..."): the same clamp as
    # `place`, so a wild coordinate cannot park him off every screen.
    monkeypatch.setattr(
        hyprland,
        "_json",
        lambda *args: [{"x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1.0}],
    )
    d._deliver({"actions": [{"type": "move", "x": 99999, "y": 99999}]})
    assert "move 1680 840" in d.pushes


def test_a_spoken_reply_keeps_its_bubble_until_the_voice_ends(d, monkeypatch):
    # Speech is asynchronous and the reading clock is short: the line must
    # survive the audio, not fade out mid-sentence.
    started = threading.Event()
    release = threading.Event()

    def slow_speak(text):
        started.set()
        release.wait(2.0)

    monkeypatch.setattr(d, "_speak", slow_speak)
    config.update({"tts": "piper"})
    d._deliver({"bubble": "a line that is being read aloud", "say": "same"})

    assert started.wait(1.0)
    assert d._speaking is True
    assert d.bubble == "a line that is being read aloud"

    # The clock fires while the voice is still talking: the line stays.
    d._expire_bubble(d._bubble_token)
    assert d.bubble == "a line that is being read aloud"

    release.set()
    deadline = time.time() + 2.0
    while time.time() < deadline and d._speaking:
        time.sleep(0.01)
    assert d._speaking is False
    # And it is still up for its reading pause once the audio is done.
    assert d.bubble == "a line that is being read aloud"


def test_any_open_panel_pauses_movement(d):
    d.set_state("idle")
    assert d.movement_allowed()
    d.set_panel("chat", True)
    assert not d.movement_allowed()
    d.set_panel("menu", True)
    assert not d.movement_allowed()
    d.set_panel("chat", False)
    assert not d.movement_allowed()  # the menu is still up
    d.set_panel("menu", False)
    assert d.movement_allowed()


# ------------------------------------------------------- the permission notice


def test_pending_permission_is_mirrored_and_pushed(tmp_path):
    state_file = tmp_path / "state.json"
    daemon = Daemon(sock=tmp_path / "s.sock", state=state_file)
    daemon.pushes = []
    daemon.push = daemon.pushes.append

    daemon.set_permission_pending(True)

    assert daemon.permission_pending is True
    assert "permission 1" in daemon.pushes
    assert json.loads(state_file.read_text())["permission"] is True

    daemon.set_permission_pending(True)  # the same request, still waiting
    assert daemon.pushes.count("permission 1") == 1

    daemon.set_permission_pending(False)
    assert "permission 0" in daemon.pushes
    assert json.loads(state_file.read_text())["permission"] is False


def test_a_pending_permission_keeps_omi_awake(d, monkeypatch):
    monkeypatch.setattr(config, "config", lambda: {**config.DEFAULTS, "sleep_after": 5})
    d.set_state("idle")
    d.permission_pending = True
    d.last_turn = 0.0
    d.rest_step(now=10_000.0)
    assert d.state != "sleeping"


def test_the_notice_fires_once_and_waits_for_the_chat_to_close(d, monkeypatch):
    calls = []
    monkeypatch.setattr(notify, "ask", lambda **kwargs: calls.append(kwargs))
    d.set_permission_pending(True)
    d.set_panel("chat", True)

    loops.permission_notify(d)  # the chat has the user's attention
    loops.permission_notify(d)
    assert calls == []

    d.set_panel("chat", False)
    loops.permission_notify(d)
    assert len(calls) == 1     # closed unattended: now the notification is the cue

    loops.permission_notify(d)
    assert len(calls) == 1     # and it is announced once, not every tick

    d.set_permission_pending(False)
    d.set_permission_pending(True)  # a new request asks again
    loops.permission_notify(d)
    assert len(calls) == 2


def test_permission_step_follows_a_live_turn(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": True, "permissions": [{"id": "p1"}]},
    )
    loops.permission_step(d)
    assert d.permission_pending is True

    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    loops.permission_step(d)
    assert d.permission_pending is False


def test_permission_step_clears_when_the_service_goes_away(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    d.permission_pending = True
    monkeypatch.setattr(agentchat, "watch", lambda: {"ok": False})
    loops.permission_step(d)
    assert d.permission_pending is False


def test_a_request_arriving_after_an_idle_spell_is_seen(d, monkeypatch):
    """The watcher never disarms: a request between two polls must not vanish.

    Answering one request and asking for another leaves the session idle for
    a moment; an armed-only watcher would have disarmed there and missed the
    next request entirely.
    """
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    loops.permission_step(d)
    assert d.permission_pending is False

    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": True, "permissions": [{"id": "p2"}]},
    )
    loops.permission_step(d)
    assert d.permission_pending is True


def test_a_pending_request_is_re_sent_while_it_holds(d, monkeypatch):
    """A reconnected overlay catches up without the hello replay growing."""
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": True, "permissions": [{"id": "p1"}]},
    )
    d.pushes = []
    d.push = d.pushes.append
    d.set_permission_pending(True)
    d.pushes.clear()

    loops.permission_step(d)
    loops.permission_step(d)

    assert d.pushes.count("permission 1") == 2


def test_a_busy_session_is_a_thinking_session(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    d.set_state("idle")
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": True, "permissions": []},
    )
    loops.permission_step(d)
    assert d.state == "thinking"


def test_a_finished_session_returns_to_idle(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    d.set_state("thinking")
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    loops.permission_step(d)
    assert d.state == "idle"


def test_the_watcher_does_not_touch_other_states(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    d.set_state("speaking")
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": True, "permissions": []},
    )
    loops.permission_step(d)
    assert d.state == "speaking"


def test_an_unreachable_service_changes_no_state(d, monkeypatch):
    d.set_state("idle")
    monkeypatch.setattr(agentchat, "watch", lambda: {"ok": False})
    loops.permission_step(d)
    assert d.state == "idle"


def test_a_finished_chat_turn_bubbles_its_reply(d, monkeypatch):
    """The reply lands in the session behind the panel's back: bubble it."""
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    monkeypatch.setattr(
        agentchat, "history",
        lambda limit=30, full=False: {"ok": True, "chat": True, "messages": [
            {"role": "assistant", "id": "m1",
             "text": '{"detail":"done","bubble":"Google Chat is open.",'
                     '"say":"Google Chat is open.","expression":"idle","mood":""}'}
        ]},
    )
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    d.set_state("thinking")
    loops.permission_step(d)
    assert d.bubble == "Google Chat is open."
    assert d.state == "idle"


def test_a_turn_without_a_reply_only_returns_to_idle(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    monkeypatch.setattr(
        agentchat, "history",
        lambda limit=30, full=False: {"ok": True, "chat": True, "messages": []},
    )
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    d.set_state("thinking")
    loops.permission_step(d)
    assert d.state == "idle"
    assert d.bubble == ""


def test_a_delivered_turn_is_not_bubbled_twice(d, monkeypatch):
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    monkeypatch.setattr(
        agentchat, "history",
        lambda limit=30, full=False: {"ok": True, "chat": True, "messages": [
            {"role": "assistant", "id": "m1", "text": '{"bubble":"once.","say":"once."}'}
        ]},
    )
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    d.deliver('{"bubble":"once.","say":"once."}')
    assert d.bubble == "once."
    loops.permission_step(d)   # state is already idle: no second delivery
    assert d.pushes.count("bubble: once.") <= 1


def test_the_bubble_is_the_envelope_not_its_detail(d, monkeypatch):
    """A shaped message carries the display text and the raw envelope.

    The bubble must be the envelope's `bubble`, not the detail the panel
    shows: reading the display text would bubble the long answer.
    """
    monkeypatch.setattr(notify, "ask", lambda **kwargs: None)
    envelope = '{"detail":"a long answer","bubble":"short.","say":"short."}'
    monkeypatch.setattr(
        agentchat, "history",
        lambda limit=30, full=False: {"ok": True, "chat": True, "messages": [
            {"role": "assistant", "id": "m1",
             "text": "a long answer", "raw": envelope}
        ]},
    )
    monkeypatch.setattr(
        agentchat, "watch",
        lambda: {"ok": True, "busy": False, "permissions": []},
    )
    d.set_state("thinking")
    loops.permission_step(d)
    assert d.bubble == "short."
# ------------------------------------------------------------- loops survive


def _run_loop(loop, d, monkeypatch, until, timeout=2.0):
    """Run one background loop on a thread until `until()` holds, then stop it."""
    monkeypatch.setattr(loops, "RETRY_SECONDS", 0.01)
    thread = threading.Thread(target=loop, args=(d,), daemon=True)
    thread.start()
    deadline = time.time() + timeout
    while time.time() < deadline and not until():
        time.sleep(0.01)
    d.stop_event.set()
    thread.join(2.0)
    return until()


def test_the_gaze_loop_survives_an_error(d, monkeypatch, capsys):
    """One transient failure used to end eye tracking for the session."""
    calls = []

    def cursor():
        calls.append(1)
        if len(calls) == 1:
            raise RuntimeError("torn hyprctl reply")
        return (10, 20)

    monkeypatch.setattr(hyprland, "cursor", cursor)
    # The gaze only reads for a connected overlay; the other tests here do
    # not need one, so the two loop tests opt in.
    monkeypatch.setattr(d, "overlay_connected", lambda: True)
    assert _run_loop(loops.gaze_loop, d, monkeypatch, lambda: "pointer 10 20" in d.pushes)
    out = capsys.readouterr().out
    assert out.count("gaze failed (torn hyprctl reply); retrying") == 1
    assert "gaze recovered" in out


def test_the_desktop_loop_survives_a_roaming_error(d, monkeypatch):
    """`roaming.decide` ran outside the try: an exception there killed roaming."""
    calls = []

    def decide(*args):
        calls.append(1)
        if len(calls) == 1:
            raise KeyError("monitors")
        return None

    monkeypatch.setattr(d.roaming, "decide", decide)
    # The desktop loop reads only when a tick could move him and someone is
    # there to see it.
    monkeypatch.setattr(d, "movement_allowed", lambda: True)
    monkeypatch.setattr(d, "overlay_connected", lambda: True)
    assert _run_loop(loops.desktop_loop, d, monkeypatch, lambda: len(calls) >= 2)


def test_the_activity_loop_survives_an_error(d, monkeypatch):
    """The sleep timer lives in this loop; it must outlive one bad tick."""
    calls = []

    def rest_step(now):
        calls.append(now)
        if len(calls) == 1:
            raise RuntimeError("boom")

    monkeypatch.setattr(d, "rest_step", rest_step)
    monkeypatch.setattr(d.stop_event, "wait", lambda seconds=None: time.sleep(0.01))
    assert _run_loop(loops.activity_loop, d, monkeypatch, lambda: len(calls) >= 2)


def test_panels_can_change_while_the_loops_read_them(d):
    """Client threads open and close panels while the loops ask about them."""
    stop = threading.Event()
    errors = []

    def churn(name):
        while not stop.is_set():
            d.set_panel(name, True)
            d.set_panel(name, False)
            d.clear_panels()

    def read():
        try:
            while not stop.is_set():
                d.panel_open
                d.has_panel("settings")
                d.ear_panel_open()
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    threads = [threading.Thread(target=churn, args=(n,)) for n in ("settings", "menu", "chat")]
    threads += [threading.Thread(target=read) for _ in range(2)]
    for thread in threads:
        thread.start()
    time.sleep(0.5)
    stop.set()
    for thread in threads:
        thread.join()
    assert errors == []
