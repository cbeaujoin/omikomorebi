"""Push to talk: the held-key capture, its lifecycle, and its Hyprland key.

No test opens a microphone, reloads a compositor, or runs `hyprctl`: the ear
and the hotkey module are the boundary and both are stubbed.
"""

import json
import shlex
import time
from pathlib import Path

import pytest

from omikomorebi import commands, config
from omikomorebi.desktop import hotkey
from omikomorebi.server import Daemon


class StubBrain:
    backend = None

    def ask(self, text, history=None):
        return {"bubble": "hi"}


@pytest.fixture
def daemon(tmp_path):
    instance = Daemon(sock=tmp_path / "ptt.sock", state=None)
    instance.brain = StubBrain()
    instance.pushes = []
    instance.push = instance.pushes.append
    instance.asked = []
    def ask(text):
        instance.asked.append(text)
        instance.set_state("idle")
        return {"ok": True}

    instance.ask = ask
    instance.set_state("idle")
    instance.pushes.clear()
    return instance


@pytest.fixture(autouse=True)
def no_hyprland(monkeypatch):
    """No test may read or write the live compositor."""
    monkeypatch.setattr(hotkey, "_binds", lambda: [])
    monkeypatch.setattr(hotkey, "_eval", lambda code: True)


@pytest.fixture(autouse=True)
def fake_ear(monkeypatch, tmp_path):
    """`record` waits for the release, then hands back an empty WAV path."""
    heard = {"text": "bonjour", "sources": []}

    def record(seconds, cancel, source=""):
        heard["sources"].append(source)
        while not cancel():
            time.sleep(0.005)
        path = tmp_path / "ptt.wav"
        path.write_bytes(b"")
        return str(path)

    monkeypatch.setattr("omikomorebi.voice.ptt.ear.record", record)
    monkeypatch.setattr(
        "omikomorebi.voice.ptt.ear.transcribe",
        lambda path, language="": heard["text"],
    )
    return heard


def wait_idle(instance, timeout=2.0):
    thread = instance.ptt._thread
    assert thread is not None
    thread.join(timeout)
    assert not thread.is_alive()


def call(instance, payload):
    return commands.handle(instance, json.dumps(payload))


def test_the_release_transcribes_and_asks(daemon):
    config.update({"listen": {"ptt": True}})
    assert daemon.ptt.start() == {"ok": True, "recording": True}
    assert daemon.state == "listening"
    assert daemon._always_busy is True

    assert daemon.ptt.stop() == {"ok": True, "recording": False}
    wait_idle(daemon)

    assert daemon.asked == ["bonjour"]
    assert daemon._always_busy is False


def test_the_capture_uses_the_microphone_picked_in_settings(daemon, fake_ear):
    # Push to talk is the same ear as the chat microphone: `listen.source`
    # names the mic, not the system default.
    config.update({"listen": {"ptt": True, "source": "alsa_input.usb-mic"}})
    daemon.ptt.start()
    daemon.ptt.stop()
    wait_idle(daemon)
    assert fake_ear["sources"] == ["alsa_input.usb-mic"]


def test_a_noise_transcript_leaves_no_turn(daemon, fake_ear):
    fake_ear["text"] = "Thank you."
    config.update({"listen": {"ptt": True}})
    daemon.ptt.start()
    daemon.ptt.stop()
    wait_idle(daemon)

    assert daemon.asked == []
    assert daemon.state == "idle"
    assert daemon._always_busy is False


def test_the_chat_cancel_drops_the_phrase(daemon):
    config.update({"listen": {"ptt": True}})
    daemon.ptt.start()
    daemon.cancel_event.set()
    wait_idle(daemon)

    assert daemon.asked == []
    assert daemon.cancel_event.is_set() is False
    assert daemon.state == "idle"
    assert daemon._always_busy is False


def test_start_refuses_when_the_mode_is_off(daemon):
    assert daemon.ptt.start() == {"ok": False, "error": "push to talk is off"}
    assert daemon._always_busy is False


def test_start_refuses_while_listening_is_muted(daemon):
    config.update({"listen": {"ptt": True}, "muted": {"listen": True}})
    assert daemon.ptt.start() == {"ok": False, "error": "listening is muted"}


def test_start_refuses_while_an_ear_blocking_panel_is_open(daemon):
    config.update({"listen": {"ptt": True}})
    daemon.panels[1] = {"settings"}
    assert daemon.ptt.start() == {
        "ok": False,
        "error": "the ear panel owns the microphone",
    }


def test_an_armed_wake_ear_is_paused_for_the_hold(daemon, monkeypatch):
    # `wake on` leaves the PTT key bound: pressing it pauses the ear for the
    # hold instead of being refused, and the release resumes it.
    config.update({"listen": {"ptt": True}})
    calls = []
    monkeypatch.setattr(daemon.wake, "armed", lambda: True)
    monkeypatch.setattr(daemon.wake, "pause", lambda reason: calls.append(("pause", reason)))
    monkeypatch.setattr(daemon.wake, "resume", lambda reason: calls.append(("resume", reason)))
    assert daemon.ptt.start() == {"ok": True, "recording": True}
    assert calls == [("pause", "ptt")]
    daemon.ptt.stop()
    wait_idle(daemon)
    assert calls == [("pause", "ptt"), ("resume", "ptt")]
    assert daemon.asked == ["bonjour"]
    assert daemon._always_busy is False


def test_a_wake_turn_in_flight_still_refuses_the_key(daemon, monkeypatch):
    # The ear heard its name and holds the slot: the key must not start a
    # second capture, and the ear is not paused under its own turn.
    config.update({"listen": {"ptt": True}})
    paused = []
    monkeypatch.setattr(daemon.wake, "armed", lambda: True)
    monkeypatch.setattr(daemon.wake, "pause", paused.append)
    assert daemon.begin_wake_turn() is True
    daemon.set_state("idle")  # the slot alone must be enough to refuse
    assert daemon.ptt.start() == {
        "ok": False,
        "error": "a turn is already in progress",
    }
    assert paused == []
    daemon.end_wake_turn()


def test_a_paused_ear_drops_a_wake_that_lands_mid_hold(daemon, monkeypatch):
    # A wake event already on its way when the key went down finds the PTT
    # turn: it is dropped, not started on top of the capture.
    config.update({"listen": {"ptt": True}})
    daemon.ptt.start()
    sent = []
    monkeypatch.setattr(daemon.wake, "_send", sent.append)
    daemon.wake._on_wake({"model": "alexa", "score": 0.9})
    assert sent == [{"op": "drop"}]
    assert daemon._turn_owner == "ptt"
    daemon.ptt.stop()
    wait_idle(daemon)


def test_start_refuses_while_another_turn_holds_the_slot(daemon):
    config.update({"listen": {"ptt": True}})
    daemon._always_busy = True
    try:
        assert daemon.ptt.start() == {
            "ok": False,
            "error": "a turn is already in progress",
        }
    finally:
        daemon._always_busy = False


def test_start_refuses_while_the_agent_is_busy(daemon):
    config.update({"listen": {"ptt": True}})
    daemon.set_state("thinking")
    assert daemon.ptt.start() == {"ok": False, "error": "Omi is busy"}


def test_a_wake_tick_cannot_end_a_ptt_capture(daemon):
    config.update({"listen": {"ptt": True}, "wakeword": {"enabled": False}})
    daemon.ptt.start()
    # The wake loop's stand-down runs every 0.5 s while its ear is off.
    daemon.end_wake_turn()
    assert daemon._always_busy is True
    assert daemon.state == "listening"

    daemon.ptt.stop()
    wait_idle(daemon)
    assert daemon.state == "idle"
    assert daemon._always_busy is False


def test_a_turn_belongs_to_its_owner(daemon):
    assert daemon.hold_turn("always") is True
    assert daemon.hold_turn("ptt") is False
    daemon.release_turn("wake")  # not the owner: the slot stays held
    assert daemon._always_busy is True
    daemon.release_turn("always")
    assert daemon._always_busy is False


def test_the_key_setting_names_the_bound_key(daemon, monkeypatch):
    config.update({"listen": {"ptt": True, "ptt_key": "ALT + F8"}})
    calls = []
    monkeypatch.setattr(
        hotkey, "install", lambda key: calls.append(("install", key)) or True
    )
    monkeypatch.setattr(hotkey, "remove", lambda key: calls.append(("remove", key)))

    daemon.ptt.tick(force=True)
    assert calls == [("install", "ALT + F8")]
    assert daemon.ptt.status()["key"] == "ALT + F8"

    # Changing the setting takes the old binding out before the new one goes in.
    config.update({"listen": {"ptt_key": "SUPER + space"}})
    daemon.ptt.tick(force=True)
    assert calls[-2:] == [("remove", "ALT + F8"), ("install", "SUPER + space")]


def test_an_empty_or_padded_key_falls_back_to_the_default(daemon, monkeypatch):
    config.update({"listen": {"ptt": True, "ptt_key": "  F8  "}})
    calls = []
    monkeypatch.setattr(hotkey, "install", lambda key: calls.append(key) or True)
    monkeypatch.setattr(hotkey, "remove", lambda key: None)
    daemon.ptt.tick(force=True)
    assert calls == ["F8"]

    config.update({"listen": {"ptt_key": "   "}})
    daemon.ptt.tick(force=True)
    assert calls[-1] == "F8"  # still the default, and no rebind churn


def test_the_ctl_verb_drives_the_capture(daemon):
    config.update({"listen": {"ptt": True}})
    assert call(daemon, {"cmd": "ptt", "action": "status"})["ptt"] == {
        "enabled": True,
        "recording": False,
        "key": "F8",
        "bound": False,
    }
    assert call(daemon, {"cmd": "ptt", "action": "start"})["recording"] is True
    assert call(daemon, {"cmd": "ptt", "action": "stop"})["recording"] is False
    wait_idle(daemon)
    assert daemon.asked == ["bonjour"]
    assert call(daemon, {"cmd": "ptt", "action": "nope"}) == {
        "ok": False,
        "error": "unknown ptt action 'nope'",
    }


def test_tick_installs_only_when_the_mode_is_on(daemon, monkeypatch):
    calls = []
    monkeypatch.setattr(
        hotkey, "install", lambda key: calls.append(("install", key)) or True
    )
    monkeypatch.setattr(hotkey, "remove", lambda key: calls.append(("remove", key)))

    daemon.ptt.tick(force=True)
    assert calls == []  # off from the start: never touch Hyprland

    config.update({"listen": {"ptt": True}})
    daemon.ptt.tick(force=True)
    assert calls == [("install", "F8")]

    config.update({"listen": {"ptt": False}})
    daemon.ptt.tick(force=True)
    assert calls == [("install", "F8"), ("remove", "F8")]


def test_shutdown_takes_back_a_key_it_installed(daemon, monkeypatch):
    config.update({"listen": {"ptt": True}})
    calls = []
    monkeypatch.setattr(hotkey, "install", lambda key: True)
    monkeypatch.setattr(hotkey, "remove", lambda key: calls.append(key))
    daemon.ptt.tick(force=True)
    daemon.ptt.shutdown()
    assert calls == ["F8"]


def test_key_and_modifiers_split_the_way_hyprland_matches_them():
    assert hotkey.split_key("F8") == ("F8", 0)
    assert hotkey.split_key("ALT + F8") == ("F8", 8)
    assert hotkey.split_key("SUPER + SHIFT + mouse:275") == ("mouse:275", 65)
    assert hotkey.split_key("mouse:272") == ("mouse:272", 0)
    assert hotkey.split_key("  ") == ("", 0)
    assert hotkey.is_mouse("ALT + mouse:272") is True
    assert hotkey.is_mouse("F8") is False


def test_a_mouse_press_does_not_swallow_the_click():
    # A keyboard key may be consumed (F8 has nothing else to do); a mouse
    # button must reach the window under the pointer, or a bare mouse:272
    # would break every left click on the desktop.
    assert hotkey.script("/bin/ctl", "F8").count("non_consuming=true") == 1
    assert hotkey.script("/bin/ctl", "mouse:275").count("non_consuming=true") == 2


def test_a_foreign_bind_with_other_modifiers_leaves_the_key_alone(monkeypatch):
    foreign = [{"key": "mouse:272", "modmask": "64", "description": "Move window"}]
    monkeypatch.setattr(hotkey, "_binds", lambda: foreign)
    assert hotkey.occupied("SUPER + mouse:272") is True
    assert hotkey.occupied("mouse:272") is False


def test_our_halves_count_only_for_the_same_modifiers(monkeypatch):
    ours = [
        {"key": "F8", "modmask": "8", "description": hotkey.PRESS_DESC},
        {"key": "F8", "modmask": "8", "description": hotkey.RELEASE_DESC},
    ]
    monkeypatch.setattr(hotkey, "_binds", lambda: ours)
    assert hotkey.installed("ALT + F8") is True
    assert hotkey.installed("F8") is False


def test_the_key_is_bound_for_press_and_release():
    text = hotkey.script("/opt/my plugin/omikomorebi-ctl", "F8")
    assert hotkey.PRESS_DESC in text and hotkey.RELEASE_DESC in text
    assert "release=true" in text and "non_consuming=true" in text
    assert "'/opt/my plugin/omikomorebi-ctl' ptt start" in text
    assert "'/opt/my plugin/omikomorebi-ctl' ptt stop" in text


@pytest.mark.parametrize("lua", ["lua5.4", "lua", "luajit"])
def test_the_script_is_valid_lua_for_a_non_ascii_path_and_key(lua, tmp_path):
    # `json.dumps` used to write `é` as `\u00e9`, which Lua 5.4/5.5 rejects,
    # so a plugin under /home/clément never got its key. Load the chunk in a
    # real Lua against a stub `hl` and check what reaches `hl.exec_cmd`.
    import shutil
    import subprocess

    binary = shutil.which(lua)
    if binary is None:
        pytest.skip(f"{lua} is not installed")
    ctl = '/home/clément/omi "q"\\x/omikomorebi-ctl'
    probe = tmp_path / "probe.lua"
    probe.write_text(
        "local seen = {}\n"
        "hl = {unbind = function(k) seen[#seen + 1] = 'unbind ' .. k end,\n"
        "      bind = function(k, f, o) seen[#seen + 1] = 'bind ' .. k; f() end,\n"
        "      exec_cmd = function(c) seen[#seen + 1] = 'exec ' .. c end}\n"
        + hotkey.script(ctl, "SUPER, é")
        + "\nio.write(table.concat(seen, '\\n'))\n",
        encoding="utf-8",
    )
    result = subprocess.run(
        [binary, str(probe)], capture_output=True, timeout=10
    )
    assert result.returncode == 0, result.stderr.decode(errors="replace")
    lines = result.stdout.decode("utf-8").splitlines()
    assert lines[0] == "unbind SUPER, é"
    assert "exec " + shlex.quote(ctl) + " ptt start" in lines


def test_lua_strings_escape_quotes_backslashes_and_control_bytes():
    assert hotkey._lua_str('a"b\\c') == '"a\\"b\\\\c"'
    assert hotkey._lua_str("x\ny\x7f") == '"x\\010y\\127"'
    assert hotkey._lua_str("clément") == '"clément"'


def test_the_ctl_path_is_the_checkouts_own_binary():
    path = Path(hotkey.ctl_path())
    assert path.is_file()
    assert path.name == "omikomorebi-ctl"


def test_our_half_is_recognised_and_a_foreign_bind_is_left_alone(monkeypatch):
    ours = [
        {"key": "F8", "description": hotkey.PRESS_DESC},
        {"key": "F8", "description": hotkey.RELEASE_DESC},
    ]
    monkeypatch.setattr(hotkey, "_binds", lambda: ours)
    assert hotkey.installed("F8") is True
    assert hotkey.occupied("F8") is False
    assert hotkey.occupied("F9") is False

    foreign = [{"key": "F8", "description": "Someone else's key"}]
    monkeypatch.setattr(hotkey, "_binds", lambda: foreign)
    assert hotkey.installed("F8") is False
    assert hotkey.occupied("F8") is True


def test_remove_unbinds_a_half_left_behind(monkeypatch):
    evaluated = []
    monkeypatch.setattr(hotkey, "_eval", lambda code: evaluated.append(code) or True)
    monkeypatch.setattr(
        hotkey, "_binds", lambda: [{"key": "F8", "description": hotkey.PRESS_DESC}]
    )
    hotkey.remove("F8")
    assert evaluated == ['hl.unbind("F8")']


def test_a_stopped_daemon_removes_its_binding(tmp_path, monkeypatch):
    instance = Daemon(sock=tmp_path / "stop.sock", state=None)
    calls = []
    monkeypatch.setattr(hotkey, "install", lambda key: True)
    monkeypatch.setattr(hotkey, "remove", lambda key: calls.append(key))
    config.update({"listen": {"ptt": True}})
    instance.ptt.tick(force=True)
    instance.stop()
    assert calls == ["F8"]
