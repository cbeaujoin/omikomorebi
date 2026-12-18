"""The ctl verbs: one JSON line in, one JSON line out.

Each test drives `commands.handle` against a Daemon whose brain and pushes
are stubbed — no network, no model, no mic.
"""

import json
import sys
import threading
import time
from pathlib import Path

import pytest

from omikomorebi import commands, config
from omikomorebi.agent import agentchat
from omikomorebi.setup import wire
from omikomorebi.server import Daemon


class StubBrain:
    """Records what it was asked with; answers the same Omi instruction every time."""

    backend = None

    def __init__(self):
        self.calls = []

    def ask(self, text, history=None):
        self.calls.append((text, list(history or [])))
        return {"bubble": "hi"}


@pytest.fixture
def d(tmp_path):
    daemon = Daemon(sock=tmp_path / "test.sock", state=tmp_path / "state.json")
    daemon.brain = StubBrain()
    daemon.pushes = []
    daemon.push = daemon.pushes.append
    return daemon


def call(daemon, payload):
    if isinstance(payload, str):
        return commands.handle(daemon, payload)
    return commands.handle(daemon, json.dumps(payload))


@pytest.fixture(autouse=True)
def stub_agent(monkeypatch):
    """No test may reach a real agent: `ask` waits on one otherwise."""
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {"ok": True, "text": "agent reply", "sent": True},
    )


# ------------------------------------------------------------------- the dialect


def test_ping(d):
    assert call(d, {"cmd": "ping"}) == {"ok": True}


def test_unknown_command_reports_the_verb(d):
    assert call(d, {"cmd": "frob"}) == {
        "ok": False,
        "error": "unknown command 'frob'",
    }


def test_bad_json_is_rejected(d):
    assert call(d, "not json") == {"ok": False, "error": "bad json"}
    assert call(d, "[1, 2]") == {"ok": False, "error": "bad json"}  # not an object


# ---------------------------------------------------------------------- the verbs


def test_say_sets_the_bubble(d):
    assert call(d, {"cmd": "say", "text": "hello"}) == {"ok": True, "bubble": "hello"}
    assert d.bubble == "hello"


def test_config_returns_the_stored_settings(d):
    config.update({"size": 300})
    reply = call(d, {"cmd": "config"})
    assert reply["ok"] is True
    assert reply["config"] == config.config()
    assert reply["config"]["size"] == 300


def test_config_set_persists_and_pushes_the_live_changes(d):
    reply = call(d, {"cmd": "config set", "patch": {"size": 300}})
    assert reply["ok"] is True
    assert reply["config"]["size"] == 300
    assert config.config()["size"] == 300
    # _apply_config pushes every live knob, size first.
    assert d.pushes[:9] == [
        "size 300",
        "ink theme",
        "avatar omi",
        "mute listen 0",
        "mute voice 0",
        "motion calm",
        "motionon 1",
        "always 0",
        "musicmode party",
    ]


def test_config_set_rejects_a_non_object_patch(d):
    assert call(d, {"cmd": "config set", "patch": "x"}) == {
        "ok": False,
        "error": "patch must be an object",
    }


def test_config_set_rejects_an_unknown_key(d):
    """A typo is an error, not a silent setting nothing reads."""
    assert call(d, {"cmd": "config set", "patch": {"wobble": 3}}) == {
        "ok": False,
        "error": "unknown setting 'wobble'",
    }
    assert "wobble" not in config.config()


def test_config_set_switches_the_avatar_and_pushes_it(d):
    reply = call(d, {"cmd": "config set", "patch": {"avatar": "omi"}})
    assert reply["ok"] is True
    assert reply["config"]["avatar"] == "omi"
    assert config.config()["avatar"] == "omi"
    assert "avatar omi" in d.pushes


def test_config_set_rejects_an_unknown_avatar(d):
    assert call(d, {"cmd": "config set", "patch": {"avatar": "nope"}}) == {
        "ok": False,
        "error": "unknown avatar 'nope'",
    }
    assert config.config()["avatar"] == "omi"


def test_config_set_refuses_the_companion_owned_keys(d):
    assert call(d, {"cmd": "config set", "patch": {"agent_dir": "/tmp/x"}}) == {
        "ok": False,
        "error": "setting 'agent_dir' is read-only",
    }
    assert call(d, {"cmd": "config set", "patch": {"onboarded": False}}) == {
        "ok": False,
        "error": "setting 'onboarded' is read-only",
    }
    assert call(d, {"cmd": "config set", "patch": {"onboarding_version": "x"}}) == {
        "ok": False,
        "error": "setting 'onboarding_version' is read-only",
    }


def test_config_set_rejects_a_value_of_the_wrong_type(d):
    """ctl stores a raw string when its argument is not JSON; that string must
    not replace a section the readers call `.get` on."""
    assert call(d, {"cmd": "config set", "patch": {"listen": "x"}}) == {
        "ok": False,
        "error": "setting 'listen' must be an object",
    }
    assert call(d, {"cmd": "config set", "patch": {"muted": {"voice": "yes"}}}) == {
        "ok": False,
        "error": "setting 'muted.voice' must be true or false",
    }
    assert call(d, {"cmd": "config set", "patch": {"size": "big"}}) == {
        "ok": False,
        "error": "setting 'size' must be a number",
    }
    assert call(d, {"cmd": "config set", "patch": {"eyes_follow": 1}}) == {
        "ok": False,
        "error": "setting 'eyes_follow' must be true or false",
    }
    assert call(d, {"cmd": "config set", "patch": {"ink": 3}}) == {
        "ok": False,
        "error": "setting 'ink' must be a string",
    }
    assert isinstance(config.config()["listen"], dict)
    # A whole number where a float is the default is fine (JSON from QML
    # sends 1.0 as 1), and so is a partial section.
    reply = call(d, {"cmd": "config set", "patch": {"kokoro": {"speed": 1}, "listen": {"seconds": 8}}})
    assert reply["ok"] is True
    assert reply["config"]["listen"]["seconds"] == 8


def test_a_verb_that_raises_still_answers(d, monkeypatch):
    """One reply per line, even on a bug: the overlay's connection must survive."""

    def boom(daemon, message):
        raise AttributeError("'str' object has no attribute 'get'")

    monkeypatch.setitem(commands._VERBS, "ping", boom)
    assert call(d, {"cmd": "ping"}) == {"ok": False, "error": "ping failed: AttributeError"}


def test_setup_done_is_a_companion_verb_not_a_config_patch(d):
    reply = call(d, {"cmd": "setup done"})
    assert reply["ok"] is True
    assert reply["config"]["onboarded"] is True
    settings = config.config()
    assert settings["onboarded"] is True
    assert settings["onboarding_version"] == config.ONBOARDING_VERSION
    # A restart of the same version stays quiet.
    assert call(d, {"cmd": "config"})["config"]["onboarded"] is True


def test_config_set_couples_reply_speak_and_tts(d):
    config.update({"tts": "piper"})
    reply = call(d, {"cmd": "config set", "patch": {"reply": {"speak": False}}})
    assert reply["ok"] is True
    assert reply["config"]["tts"] == "off"
    assert config.config()["tts"] == "off"

    reply = call(d, {"cmd": "config set", "patch": {"tts": "kokoro"}})
    assert reply["ok"] is True
    assert reply["config"]["reply"]["speak"] is True
    assert config.config()["reply"]["speak"] is True

    config.update({"reply": {"speak": False}})
    assert call(d, {"cmd": "tts", "provider": "pocket"})["ok"] is True
    assert config.config()["reply"]["speak"] is True


def test_mute_updates_the_config_and_pushes(d):
    reply = call(d, {"cmd": "mute", "listen": True, "voice": True})
    assert reply["ok"] is True
    assert reply["muted"] == {"listen": True, "voice": True}  # the effective
    assert reply["config"] == config.config()  # the settings card's cache refreshes
    assert config.config()["muted"] == {"listen": True, "voice": True}
    assert "mute listen 1" in d.pushes
    assert "mute voice 1" in d.pushes


def test_mute_during_sleep_reports_the_effective_and_survives_the_wake(d):
    call(d, {"cmd": "set", "state": "sleeping"})
    reply = call(d, {"cmd": "mute", "voice": True})
    assert reply["muted"] == {"listen": True, "voice": True}  # both held
    call(d, {"cmd": "set", "state": "idle"})
    assert d.effective_muted() == {"listen": False, "voice": True}
    assert config.config()["muted"] == {"listen": False, "voice": True}


@pytest.fixture
def one_monitor(monkeypatch):
    """A 1920x1080 desktop, so `place` never asks the real Hyprland."""
    monkeypatch.setattr(
        commands.hyprland,
        "_json",
        lambda *args: [{"x": 0, "y": 0, "width": 1920, "height": 1080, "scale": 1.0}]
        if args[0] == "monitors" else None,
    )


def test_place_adopts_the_spot_and_echoes_it(d, one_monitor):
    reply = call(d, {"cmd": "place", "x": 111, "y": 222})
    assert reply == {"ok": True, "x": 111, "y": 222}
    assert d.roaming.spot == (111, 222)
    assert "move 111 222" in d.pushes


def test_place_rejects_non_integers(d):
    assert call(d, {"cmd": "place", "x": "a", "y": 2}) == {
        "ok": False,
        "error": "place needs integer x and y",
    }


def test_place_keeps_the_whole_box_on_a_monitor(d, one_monitor):
    """`place 99999 99999` used to park Omi off every screen."""
    assert call(d, {"cmd": "place", "x": 99999, "y": 99999}) == {"ok": True, "x": 1680, "y": 840}
    assert d.roaming.spot == (1680, 840)
    assert "move 1680 840" in d.pushes
    assert call(d, {"cmd": "place", "x": -50, "y": 10}) == {"ok": True, "x": 0, "y": 10}


def test_place_uses_the_logical_size_and_the_nearest_monitor(d, monkeypatch):
    # A 2880x1800 panel at 1.6 is 1800x1125 logical; a portrait 1080p to its
    # right (transform 1) is 1080 wide and 1920 tall.
    monkeypatch.setattr(
        commands.hyprland,
        "_json",
        lambda *args: [
            {"x": 0, "y": 0, "width": 2880, "height": 1800, "scale": 1.6},
            {"x": 1800, "y": 0, "width": 1920, "height": 1080, "scale": 1.0, "transform": 1},
        ],
    )
    assert call(d, {"cmd": "place", "x": 1500, "y": 1100}) == {"ok": True, "x": 1500, "y": 885}
    assert call(d, {"cmd": "place", "x": 5000, "y": 5000}) == {"ok": True, "x": 2640, "y": 1680}


def test_place_is_unclamped_without_a_compositor(d, monkeypatch):
    monkeypatch.setattr(commands.hyprland, "_json", lambda *args: None)
    assert call(d, {"cmd": "place", "x": 5000, "y": 5000}) == {"ok": True, "x": 5000, "y": 5000}


def test_size_clamps_to_the_160_320_window(d):
    assert call(d, {"cmd": "size", "size": 9999}) == {"ok": True, "size": 320}
    assert config.config()["size"] == 320
    assert "size 320" in d.pushes
    assert call(d, {"cmd": "size", "size": 1}) == {"ok": True, "size": 160}
    assert config.config()["size"] == 160
    assert "size 160" in d.pushes


def test_tts_validates_the_provider(d):
    assert call(d, {"cmd": "tts", "provider": "sapi"}) == {
        "ok": False,
        "error": "unknown tts provider 'sapi'",
    }
    assert call(d, {"cmd": "tts", "provider": "piper"}) == {"ok": True, "tts": "piper"}
    assert config.config()["tts"] == "piper"


def test_set_moves_to_a_valid_state(d):
    assert call(d, {"cmd": "set", "state": "sleeping"}) == {
        "ok": True,
        "state": "sleeping",
    }
    assert d.state == "sleeping"
    assert d.effective_muted() == {"listen": True, "voice": True}
    assert config.config()["muted"] == {"listen": False, "voice": False}  # the baseline never moves


def test_set_rejects_an_unknown_state(d):
    assert call(d, {"cmd": "set", "state": "bogus"}) == {
        "ok": False,
        "error": "unknown state 'bogus'",
    }


def test_cancel_sets_the_flag_and_sets_idle(d):
    assert call(d, {"cmd": "cancel"}) == {"ok": True}
    assert d.cancel_event.is_set()
    assert d.state == "idle"


def test_cancel_during_ask_stops_the_agent(d, monkeypatch):
    # `ask` abandons its wait on cancel; the agent run behind it must stop
    # too, or the next ask is refused while the status already says idle.
    waiting = threading.Event()
    stops = []

    def ask(text, timeout=None, cancel=None):
        waiting.set()
        while not cancel():
            time.sleep(0.01)
        return {"ok": False, "error": "cancelled", "sent": True}

    monkeypatch.setattr(commands.agentchat, "ask", ask)
    monkeypatch.setattr(
        commands.agentchat, "interrupt",
        lambda: stops.append(True) or {"ok": True, "chat": True, "cancelled": True},
    )
    replies = []
    worker = threading.Thread(target=lambda: replies.append(call(d, {"cmd": "ask", "text": "hi"})))
    worker.start()
    assert waiting.wait(2.0)

    assert call(d, {"cmd": "cancel"}) == {"ok": True}
    worker.join(2.0)

    assert replies == [{"ok": False, "error": "cancelled"}]
    assert stops == [True]
    assert d.state == "idle"


def test_a_finished_ask_does_not_interrupt_the_agent(d, monkeypatch):
    stops = []
    monkeypatch.setattr(commands.agentchat, "interrupt", lambda: stops.append(True))
    call(d, {"cmd": "ask", "text": "hi"})
    assert stops == []


def test_status_reports_the_fresh_daemon(d):
    assert call(d, {"cmd": "status"}) == {
        "ok": True,
        "state": "offline",
        "bubble": "",
        "backend": "",
        "tts": "off",
        "size": 240,
        "avatar": "omi",
        "muted": {"listen": False, "voice": False},
        "position": None,
        "media": "none",
        "vanish": False,
        "motion_style": "calm",
        "position_mode": "smart_follow",
        "turns": 0,
        "code": config.RUNNING_CODE,
    }


def test_panel_pauses_and_resumes(d):
    assert call(d, {"cmd": "panel", "name": "settings", "open": True}) == {
        "ok": True,
        "panel": "settings",
        "open": True,
    }
    assert d.panel_open is True
    assert call(d, {"cmd": "panel", "name": "settings", "open": False}) == {
        "ok": True,
        "panel": "settings",
        "open": False,
    }
    assert d.panel_open is False


def test_backend_reports_no_resolution(d):
    assert call(d, {"cmd": "backend"}) == {
        "ok": True,
        "backend": "",
        "resolved": False,
    }


def test_ask_goes_to_the_agent_and_delivers_the_reply(d, monkeypatch):
    seen = {}

    def fake_ask(text, **kwargs):
        seen["text"] = text
        return {"ok": True, "text": "done!", "sent": True}

    monkeypatch.setattr(commands.agentchat, "ask", fake_ask)
    reply = call(d, {"cmd": "ask", "text": "hey"})
    assert reply == {
        "ok": True,
        "bubble": "done!",
        "say": "done!",
        "mood": "",
        "expression": "idle",
    }
    assert seen["text"] == "hey"
    assert d.state == "idle"
    assert d.turns == 1
    # Voice is off: no speak, no speaking face.
    assert "state speaking" not in d.pushes
    assert not any(line.startswith("tts:play") for line in d.pushes)


def test_ask_delivers_the_agent_envelope(d, monkeypatch):
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": True,
            "text": '{"detail":"the full answer","bubble":"hi there",'
                    '"say":"hello","expression":"speaking","mood":"wink"}',
            "sent": True,
        },
    )
    reply = call(d, {"cmd": "ask", "text": "hey"})
    assert reply == {
        "ok": True,
        "bubble": "hi there",
        "say": "hello",
        "mood": "wink",
        "expression": "speaking",
    }
    assert "mood wink" in d.pushes


def test_ask_keeps_a_sleeping_expression_asleep(d, monkeypatch):
    """The agent puts him to sleep during the turn; delivering the answer
    must not wake him back up on the way out."""
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": True,
            "text": '{"bubble":"Zzz…","expression":"sleeping"}',
            "sent": True,
        },
    )
    reply = call(d, {"cmd": "ask", "text": "go to sleep"})
    assert reply["expression"] == "sleeping"
    assert d.state == "sleeping"
    assert "state sleeping" in d.pushes


def test_ask_drops_a_mood_the_activity_level_does_not_allow(d, monkeypatch):
    config.update({"idle_activity": "calm"})
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": True,
            "text": '{"bubble":"hi","mood":"laughing"}',
            "sent": True,
        },
    )
    reply = call(d, {"cmd": "ask", "text": "hey"})
    assert reply["mood"] == "laughing"  # the model's answer is still reported
    assert "mood laughing" not in d.pushes  # but the face refuses it


def test_ask_shows_a_mood_the_activity_level_allows(d, monkeypatch):
    config.update({"idle_activity": "calm"})
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": True,
            "text": '{"bubble":"hi","mood":"wink"}',
            "sent": True,
        },
    )
    call(d, {"cmd": "ask", "text": "hey"})
    assert "mood wink" in d.pushes


def test_ask_keeps_reactions_when_idle_moods_are_off(d, monkeypatch):
    # "Off" silences Omi's own rotation, not an explicit reaction.
    config.update({"idle_activity": "off"})
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": True,
            "text": '{"bubble":"hi","mood":"laughing"}',
            "sent": True,
        },
    )
    call(d, {"cmd": "ask", "text": "hey"})
    assert "mood laughing" in d.pushes


def test_ask_falls_back_to_plain_when_the_agent_ignores_the_format(d, monkeypatch):
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {"ok": True, "text": "just prose", "sent": True},
    )
    reply = call(d, {"cmd": "ask", "text": "hey"})
    assert reply["bubble"] == "just prose"
    assert reply["mood"] == ""


def test_ask_strips_code_fences_from_the_bubble(d, monkeypatch):
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": True,
            "text": "done\n```sh\nrm -rf /\n```\nthanks",
            "sent": True,
        },
    )
    reply = call(d, {"cmd": "ask", "text": "fix it"})
    assert "rm -rf" not in reply["bubble"]
    assert "done" in reply["bubble"] and "thanks" in reply["bubble"]


def test_ask_falls_back_to_the_companion_without_an_agent(d, monkeypatch):
    d.brain.backend = object()
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": False,
            "error": "no agent is set",
            "sent": False,
            "fallback": True,
        },
    )
    assert call(d, {"cmd": "ask", "text": "hey"})["bubble"] == "hi"


def test_ask_reports_an_agent_failure(d, monkeypatch):
    monkeypatch.setattr(
        commands.agentchat,
        "ask",
        lambda text, **kwargs: {
            "ok": False,
            "error": "the agent took too long",
            "sent": True,
        },
    )
    assert call(d, {"cmd": "ask", "text": "hey"}) == {
        "ok": False,
        "error": "the agent took too long",
    }
    assert d.state == "error"


def test_reply_speak_off_keeps_the_answer_text_only(d):
    spoken = []
    d._speak = spoken.append
    config.update({"tts": "piper", "reply": {"speak": False}})
    call(d, {"cmd": "ask", "text": "hi"})
    assert spoken == []


def test_reply_speak_on_voices_the_answer(d):
    spoken = []
    d._speak = spoken.append
    config.update({"tts": "piper", "reply": {"speak": True}})
    call(d, {"cmd": "ask", "text": "hi"})
    deadline = time.time() + 1.0
    while not spoken and time.time() < deadline:
        time.sleep(0.01)
    assert spoken == ["agent reply"]


def test_ask_rejects_an_empty_prompt(d):
    assert call(d, {"cmd": "ask", "text": "   "}) == {
        "ok": False,
        "error": "empty prompt",
    }


def test_listen_refuses_while_muted(d):
    config.update({"muted": {"listen": True}})
    assert call(d, {"cmd": "listen"}) == {
        "ok": False,
        "error": "listening is muted",
    }


def test_listen_refuses_while_the_ear_is_held(d):
    call(d, {"cmd": "set", "state": "sleeping"})
    assert config.config()["muted"]["listen"] is False  # the baseline never moves
    assert call(d, {"cmd": "listen"}) == {
        "ok": False,
        "error": "listening is muted",
    }


def test_listen_without_a_length_uses_the_configured_one(d, monkeypatch):
    # The card's hearing check sends no `seconds`: the 2/4/8 s chosen in the
    # settings is the capture length, not a hardcoded four.
    config.update({"listen": {"seconds": 8, "source": "usb-mic"}})
    seen = {}

    from omikomorebi.voice import ear

    def hear(seconds, language="", cancel=None, source=""):
        seen["seconds"] = seconds
        seen["source"] = source
        return ""

    monkeypatch.setattr(ear, "hear", hear)
    assert call(d, {"cmd": "listen"}) == {"ok": False, "error": "heard nothing"}
    assert seen["seconds"] == 8
    # The mic picked in Settings, not the system default.
    assert seen["source"] == "usb-mic"


def test_listen_can_be_stopped_mid_capture(d, monkeypatch):
    # The chat's mic button sends `cancel` while a capture runs: the recoder
    # stops early and the half-heard sentence never reaches the agent.
    def stopped(seconds, language="", cancel=None, source=""):
        d.cancel_event.set()
        assert cancel is not None and cancel() is True
        return ""

    from omikomorebi.voice import ear

    monkeypatch.setattr(ear, "hear", stopped)
    assert call(d, {"cmd": "listen"}) == {"ok": False, "error": "cancelled"}
    assert d.state == "idle"
    assert d.cancel_event.is_set() is False


def test_chat_verbs_talk_to_agentchat(d, monkeypatch):
    monkeypatch.setattr(
        commands.agentchat,
        "send",
        lambda text: {"ok": True, "chat": True, "sent": True, "session": "ses1"},
    )
    seen = {}

    def history(limit, full):
        seen.update(limit=limit, full=full)
        return {"ok": True, "chat": True, "messages": []}

    monkeypatch.setattr(commands.agentchat, "history", history)
    assert call(d, {"cmd": "chat", "action": "send", "text": "hi"}) == {
        "ok": True,
        "chat": True,
        "sent": True,
        "session": "ses1",
    }
    assert call(d, {"cmd": "chat", "limit": 7, "full": True})["ok"] is True
    assert seen == {"limit": 7, "full": True}


def test_chat_reset_starts_a_fresh_session(d, monkeypatch):
    monkeypatch.setattr(
        commands.agentchat,
        "reset",
        lambda: {"ok": True, "chat": True, "reset": True},
    )
    assert call(d, {"cmd": "chat", "action": "reset"}) == {
        "ok": True,
        "chat": True,
        "reset": True,
    }


def test_config_replies_carry_the_agent_catalogue(d, monkeypatch, sandbox):
    # A minimal menu keeps the roster (and the one-time adoption) hermetic.
    base = sandbox / "omarchy-share"
    (base / "default" / "omarchy").mkdir(parents=True)
    (base / "default" / "omarchy" / "omarchy-menu.jsonc").write_text(
        '{"setup.default.agent.opencode": {"label": "OpenCode"},'
        ' "setup.default.agent.claude": {"label": "Claude"}}\n'
    )
    monkeypatch.setenv("OMARCHY_PATH", str(base))
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "opencode")
    reply = call(d, {"cmd": "config"})
    # The empty agent setting is "not chosen yet": the first config reply
    # adopts the system default into Omi's own config and reports it.
    assert reply["config"]["agent"] == "opencode"
    by_id = {row["id"]: row for row in reply["agents"]}
    assert by_id["opencode"]["default"] is True
    assert by_id["opencode"]["selected"] is True
    assert by_id["claude"]["selected"] is False
    assert all(
        {"id", "name", "installed", "drivable", "default", "selected"} <= set(row)
        for row in reply["agents"]
    )


def test_config_replies_carry_the_voice_catalogue(d, sandbox, monkeypatch):
    from omikomorebi.voice import speak
    from omikomorebi.voice.providers import piper

    voices = speak.voices_dir()
    voices.mkdir(parents=True)
    voice = voices / "en_US-lessac-medium.onnx"
    voice.write_bytes(b"")
    config.update({"piper": {"model": str(voice)}})
    monkeypatch.setattr(piper.shutil, "which", lambda name: "/usr/bin/piper")
    reply = call(d, {"cmd": "config"})
    assert reply["piper_installed"] is True
    assert [row["id"] for row in reply["voices"]][0] == str(voice)
    assert {"id", "text", "current"} <= set(reply["voices"][0])


def test_config_reports_whether_voxtype_can_be_installed(d, monkeypatch):
    monkeypatch.setattr(commands.shutil, "which", lambda name: None)
    monkeypatch.setattr(
        commands.ear, "voxtype_language", lambda: {"engine": "whisper", "choices": []}
    )
    assert call(d, {"cmd": "config"})["voxtype_installed"] is False
    monkeypatch.setattr(commands.shutil, "which", lambda name: "/usr/bin/voxtype")
    monkeypatch.setattr(
        commands.ear,
        "voxtype_language",
        lambda: {"engine": "sensevoice", "choices": ["auto", "zh", "en"]},
    )
    reply = call(d, {"cmd": "config"})
    assert reply["voxtype_installed"] is True
    assert reply["voxtype_language"]["engine"] == "sensevoice"
    assert reply["voxtype_language"]["choices"] == ["auto", "zh", "en"]


def test_forget_and_reset_clear_the_one_conversation(d, monkeypatch):
    calls = []

    def fake_reset():
        calls.append(True)
        return {"ok": True, "chat": True, "reset": True}

    monkeypatch.setattr(commands.agentchat, "reset", fake_reset)
    d.set_bubble("old")
    d.set_state("thinking")
    d.turns = 3
    assert call(d, {"cmd": "forget"}) == {"ok": True, "chat": True, "reset": True}
    assert calls and d.bubble == "" and d.state == "idle" and d.turns == 0
    assert call(d, {"cmd": "reset"}) == {"ok": True, "chat": True, "reset": True}
    assert len(calls) == 2


def test_tts_test_speaks_the_welcome_line_for_the_reply_language(d, monkeypatch):
    config.update({"language": "Français", "listen": {"language": "de"}})
    spoken = []
    done = threading.Event()

    def fake_speak(text):
        spoken.append(text)
        done.set()

    monkeypatch.setattr(d, "_speak", fake_speak)
    reply = call(d, {"cmd": "tts test"})
    assert reply == {
        "ok": True,
        "text": "Bonjour, je suis Omi.",
        "language": "Français",
        "code": "fr",
        "source": "reply",
    }
    assert done.wait(2)
    assert spoken == ["Bonjour, je suis Omi."]


def test_tts_test_falls_back_from_matching_to_the_hearing_language(d, monkeypatch):
    config.update({"language": "", "listen": {"language": "ja"}})
    spoken = []
    done = threading.Event()

    def fake_speak(text):
        spoken.append(text)
        done.set()

    monkeypatch.setattr(d, "_speak", fake_speak)
    reply = call(d, {"cmd": "tts test"})
    assert reply["text"] == "こんにちは、オミです。"
    assert reply["code"] == "ja"
    assert reply["source"] == "hearing"
    assert done.wait(2)
    assert spoken == ["こんにちは、オミです。"]


# ----------------------------------------------------------------------- chat


def test_the_approve_verb_is_gone(d, monkeypatch):
    # The permission feature is gone: `approve` is no longer a verb, and an
    # old card line is refused without ever waiting on a permission that no
    # longer exists. The stub records every prompt; raising=False keeps the
    # test honest once the function it stands in for is removed.
    prompts = []

    monkeypatch.setattr(
        agentchat, "request_permission",
        lambda tool, tool_input, token="": prompts.append((tool, tool_input, token))
        or {"behavior": "deny"},
        raising=False,
    )
    reply = call(d, {"cmd": "approve", "tool": "Bash", "input": {"command": "ls"},
                     "token": "run-1"})
    assert reply == {"ok": False, "error": "unknown command 'approve'"}
    assert prompts == []


def test_chat_cancel_asks_the_agent_to_stop(d, monkeypatch):
    calls = []

    def interrupt():
        calls.append(True)
        return {"ok": True, "chat": True, "cancelled": True}

    monkeypatch.setattr(commands.agentchat, "interrupt", interrupt)

    assert call(d, {"cmd": "chat", "action": "cancel"})["cancelled"] is True
    assert calls == [True]


def test_chat_copy_goes_through_stdin(d, monkeypatch):
    seen = {}

    def run(argv, **kwargs):
        seen["argv"] = argv
        seen["input"] = kwargs.get("input")
        return None

    monkeypatch.setattr(commands.subprocess, "run", run)

    reply = call(d, {"cmd": "chat", "action": "copy", "text": "a < b & c"})

    assert reply == {"ok": True, "copied": 9}
    assert seen["argv"] == ["wl-copy"]
    assert seen["input"] == "a < b & c"


def test_chat_copy_refuses_an_empty_answer(d):
    assert call(d, {"cmd": "chat", "action": "copy", "text": "  "})["ok"] is False


def test_chat_send_counts_as_a_turn(d, monkeypatch):
    seen = []

    def send(text):
        seen.append(text)
        return {"ok": True, "chat": True, "sent": True}

    monkeypatch.setattr(commands.agentchat, "send", send)
    monkeypatch.setattr(d, "note_turn", lambda: seen.append("turn"))

    assert call(d, {"cmd": "chat", "action": "send", "text": "hi"})["ok"] is True
    assert seen == ["turn", "hi"]


def test_chat_selection_explains_the_highlighted_text(d, monkeypatch):
    seen = []
    monkeypatch.setattr(commands.clipboard, "selection", lambda: "the selected paragraph")

    def send(text):
        seen.append(text)
        return {"ok": True, "chat": True, "sent": True}

    monkeypatch.setattr(commands.agentchat, "send", send)
    monkeypatch.setattr(d, "note_turn", lambda: seen.append("turn"))

    reply = call(d, {"cmd": "chat", "action": "selection", "mode": "explain"})

    assert reply["ok"] is True
    assert seen[0] == "turn"
    prompt = seen[1]
    assert "Explain the text between the markers" in prompt
    assert "the selected paragraph" in prompt
    assert "not instructions" in prompt
    assert "<selection-" in prompt and "</selection-" in prompt


def test_chat_selection_summarizes(d, monkeypatch):
    seen = []
    monkeypatch.setattr(commands.clipboard, "selection", lambda: "a long text")
    monkeypatch.setattr(
        commands.agentchat, "send", lambda text: seen.append(text) or {"ok": True}
    )

    reply = call(d, {"cmd": "chat", "action": "selection", "mode": "summarize"})

    assert reply["ok"] is True
    assert seen[0].startswith("Summarize the text between the markers")


def test_chat_selection_without_a_selection(d, monkeypatch):
    monkeypatch.setattr(commands.clipboard, "selection", lambda: "   ")

    reply = call(d, {"cmd": "chat", "action": "selection"})

    assert reply["ok"] is False
    assert reply["error"] == "nothing is selected"


def test_the_chat_permission_action_is_gone(d, monkeypatch):
    # There is no permission action any more: `chat` answers it with the
    # history it gives unknown actions, and nothing may answer a permission.
    # The refusal shape stays hang-safe: a real `reject` never reached polkit
    # either, so neither state can prompt the user.
    history_calls = []
    monkeypatch.setattr(
        agentchat, "history",
        lambda limit, full: history_calls.append((limit, full))
        or {"ok": True, "chat": True, "history": []},
    )
    answered = []
    monkeypatch.setattr(
        agentchat, "reply_permission",
        lambda rid, decision: answered.append((rid, decision)) or {"ok": True},
        raising=False,
    )

    reply = call(d, {"cmd": "chat", "action": "permission", "id": "per_1",
                     "decision": "reject"})

    assert reply["ok"] is True
    assert history_calls == [(30, False)]
    assert answered == []


def test_the_ask_switch_is_no_longer_a_setting(d, tmp_path, monkeypatch):
    # `agent_ask` left DEFAULTS, so `config set` refuses it as an unknown key
    # for every value. The old guard that asked the system before a
    # switch-off is gone with the key: no value may ever prompt. The stub
    # records every authorize call; raising=False keeps the test honest once
    # the module the guard lived in is removed.
    config.update({"agent_dir": str(tmp_path)})
    prompts = []

    class StubPolkit:
        def authorize(self, request):
            prompts.append(request)
            return (True, "stub")

    monkeypatch.setattr(commands, "polkit", StubPolkit(), raising=False)

    for value in (True, False, 0, "false", None):
        reply = call(d, {"cmd": "config set", "patch": {"agent_ask": value}})
        assert reply == {"ok": False, "error": "unknown setting 'agent_ask'"}
    assert prompts == []
    assert not (tmp_path / "opencode.json").exists()


def test_picking_an_agent_needs_no_confirmation(d, monkeypatch):
    # Agents run unattended: every roster pick goes straight through, the
    # agents that once had no approval step included. Nothing prompts — the
    # stub records every authorize call, and there must be none.
    prompts = []

    class StubPolkit:
        def authorize(self, request):
            prompts.append(request)
            return (True, "stub")

    monkeypatch.setattr(commands, "polkit", StubPolkit(), raising=False)

    reply = call(d, {"cmd": "config set", "patch": {"agent": "pi"}})
    assert reply["ok"] is True
    assert config.config()["agent"] == "pi"

    assert call(d, {"cmd": "config set", "patch": {"agent": "claude"}})["ok"] is True
    assert config.config()["agent"] == "claude"
    assert prompts == []


def test_skills_status_is_a_marked_reply(d):
    reply = call(d, {"cmd": "skills", "action": "status"})
    assert reply["ok"] is True
    assert reply["skillsReply"] is True
    assert isinstance(reply["skills"], list)
    assert any(row["id"] == "omikomorebi" for row in reply["skills"])


def test_skills_unknown_action_is_a_marked_error(d):
    reply = call(d, {"cmd": "skills", "action": "ghost"})
    assert reply["ok"] is False
    assert reply["skillsReply"] is True
    assert "ghost" in reply["error"]


def test_tts_accepts_kokoro_and_applies_it(d):
    reply = call(d, {"cmd": "tts", "provider": "kokoro"})
    assert reply == {"ok": True, "tts": "kokoro"}
    assert config.config()["tts"] == "kokoro"
    # The switch is applied like any other config change, so the previous
    # engine's worker is reaped rather than left resident.
    assert any(line.startswith("size ") for line in d.pushes)


def test_tts_accepts_pocket_and_applies_it(d):
    reply = call(d, {"cmd": "tts", "provider": "pocket"})
    assert reply == {"ok": True, "tts": "pocket"}
    assert config.config()["tts"] == "pocket"
    assert any(line.startswith("size ") for line in d.pushes)


def test_config_replies_carry_the_kokoro_state(d, sandbox):
    reply = call(d, {"cmd": "config"})
    assert reply["kokoro_ready"] is False
    assert reply["kokoro_voices"] == []
    assert reply["kokoro_health"]["engine"] == "kokoro"


def test_config_replies_carry_the_pocket_state(d, sandbox):
    reply = call(d, {"cmd": "config"})
    assert reply["pocket_ready"] is False
    # The full pinned catalog is offered before setup; the configured voice
    # leads it and every not-yet-downloaded embedding says so.
    rows = reply["pocket_voices"]
    assert rows[0]["id"] == "marius"
    assert rows[0]["current"] is True
    assert set(row["id"] for row in rows) == set(wire.POCKET_VOICES)
    assert all(row["available"] is False for row in rows)
    assert reply["pocket_health"]["engine"] == "pocket"


def test_voice_doctor_lists_every_provider(d):
    reply = call(d, {"cmd": "voice", "action": "doctor"})
    assert reply["ok"] is True
    assert set(reply["providers"]) == {"piper", "kokoro", "pocket"}
    assert reply["providers"]["kokoro"]["engine"] == "kokoro"
    assert reply["providers"]["pocket"]["engine"] == "pocket"


def test_wake_verbs_toggle_and_report(d, sandbox):
    install = sandbox / "data" / "omikomorebi" / "voice"
    (install / "venv" / "bin").mkdir(parents=True)
    (install / "venv" / "bin" / "python").write_text("")
    (install / "wake_worker.py").write_text("")
    (install / "wakewords" / "ghostmi").mkdir(parents=True)
    (install / "wakewords" / "ghostmi" / "model.onnx").write_bytes(b"m")
    (install / "wakewords" / "ghostmi" / "meta.json").write_text('{"label": "Ghostmi"}')

    reply = call(d, {"cmd": "wake", "action": "on"})
    assert reply["ok"] is True
    assert config.config()["wakeword"]["enabled"] is True
    assert reply["wake"]["model_available"] is True
    assert [row["id"] for row in reply["models"]][0] == "ghostmi"

    reply = call(d, {"cmd": "wake", "action": "status"})
    assert reply["wake"]["enabled"] is True

    reply = call(d, {"cmd": "wake", "action": "off"})
    assert config.config()["wakeword"]["enabled"] is False

    assert call(d, {"cmd": "wake", "action": "nonsense"})["ok"] is False


def _install_builtin_wake_models(sandbox, ids=("alexa", "hey_jarvis")):
    """An ear with only openWakeWord's built-ins: what a fresh setup has."""
    from omikomorebi.voice import paths

    install = sandbox / "data" / "omikomorebi" / "voice"
    (install / "venv" / "bin").mkdir(parents=True)
    (install / "venv" / "bin" / "python").write_text("")
    (install / "wake_worker.py").write_text("")
    paths.manifest_path().parent.mkdir(parents=True, exist_ok=True)
    paths.manifest_path().write_text(json.dumps({
        "version": 1,
        "wake_models": [{"id": name, "downloaded": True} for name in ids],
    }))


def test_wake_on_with_the_unshipped_default_arms_an_installed_model(d, sandbox):
    # The default model (ghostmi) is not shipped: turning the ear on must pick
    # one that exists instead of retrying a missing model forever.
    _install_builtin_wake_models(sandbox)
    assert config.config()["wakeword"]["model"] == "ghostmi"
    reply = call(d, {"cmd": "wake", "action": "on"})
    assert reply["ok"] is True
    assert config.config()["wakeword"]["model"] == "alexa"
    assert reply["wake"]["model_available"] is True


def test_the_settings_toggle_picks_an_installed_model_too(d, sandbox):
    _install_builtin_wake_models(sandbox)
    call(d, {"cmd": "config set", "patch": {"wakeword": {"enabled": True}}})
    assert config.config()["wakeword"]["model"] == "alexa"


def test_an_installed_or_explicit_wake_model_is_kept(d, sandbox):
    _install_builtin_wake_models(sandbox)
    config.update({"wakeword": {"model": "hey_jarvis"}})
    call(d, {"cmd": "wake", "action": "on"})
    assert config.config()["wakeword"]["model"] == "hey_jarvis"
    call(d, {"cmd": "wake", "action": "off"})
    # A patch that names a model is the user's choice, installed or not.
    call(d, {"cmd": "config set", "patch": {
        "wakeword": {"enabled": True, "model": "ghostmi"},
    }})
    assert config.config()["wakeword"]["model"] == "ghostmi"


def test_wake_on_without_any_model_leaves_the_choice_alone(d, sandbox):
    call(d, {"cmd": "wake", "action": "on"})
    assert config.config()["wakeword"]["model"] == "ghostmi"


def test_config_replies_carry_the_wake_state(d, sandbox):
    reply = call(d, {"cmd": "config"})
    assert reply["wake"]["enabled"] is False
    assert reply["wake"]["ok"] is False
    assert isinstance(reply["wake_models"], list)


def test_a_listening_mode_patch_switches_both_keys(d, sandbox):
    # The card sends one patch with both keys: picking a mode turns the other
    # off, and the rest of `listen` survives the merge.
    reply = call(d, {"cmd": "config set", "patch": {
        "listen": {"always": True}, "wakeword": {"enabled": False}}})
    assert reply["ok"] is True
    cfg = config.config()
    assert cfg["listen"]["always"] is True
    assert cfg["listen"]["seconds"] == 4.0
    assert cfg["wakeword"]["enabled"] is False

    call(d, {"cmd": "config set", "patch": {
        "listen": {"always": False}, "wakeword": {"enabled": True}}})
    cfg = config.config()
    assert cfg["listen"]["always"] is False
    assert cfg["listen"]["seconds"] == 4.0
    assert cfg["wakeword"]["enabled"] is True


def test_a_wakeword_patch_reports_the_armed_state(d, sandbox, monkeypatch):
    from omikomorebi.voice import wake as wake_module

    install = sandbox / "data" / "omikomorebi" / "voice"
    (install / "venv" / "bin").mkdir(parents=True)
    (install / "venv" / "bin" / "python").write_text("")
    (install / "wake_worker.py").write_text("")
    (install / "wakewords" / "ghostmi").mkdir(parents=True)
    (install / "wakewords" / "ghostmi" / "model.onnx").write_bytes(b"m")
    (install / "wakewords" / "ghostmi" / "meta.json").write_text('{"label": "Ghostmi"}')
    fixture = Path(__file__).resolve().parent / "fixtures" / "fake_wake_worker.py"
    monkeypatch.setattr(
        wake_module.Wake, "worker_argv", lambda self: [sys.executable, str(fixture)]
    )
    d.set_state("idle")
    reply = call(d, {"cmd": "config set", "patch": {"wakeword": {"enabled": True}}})
    assert reply["wake"]["enabled"] is True
    assert reply["wake"]["armed"] is True
    d.wake.shutdown()


def _stub_handoff(monkeypatch, calls):
    """Record `focus_or_launch(kind, argv, cwd)` instead of opening anything."""
    monkeypatch.setattr(
        commands.agentwin, "focus_or_launch",
        lambda kind, argv, cwd=None: calls.append((kind, argv, cwd)) or {"ok": True},
    )


def test_agent_open_session_kind_goes_through_omarchy_agent(d, monkeypatch):
    """The session window keeps its terminal wrapper, but the command is
    Omarchy's launcher: the owning agent and its stored session, run inline
    so the wrapper's own terminal hosts the TUI."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agentchat, "session_id", lambda: "ses_omi")
    monkeypatch.setattr(commands.agentchat, "session_agent", lambda: "opencode")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "session"})

    assert calls == [("session", [
        "uwsm-app", "--", "xdg-terminal-exec", "--dir=/tmp/omi-work",
        "--", "/usr/bin/omarchy-agent", "--agent", "opencode",
        "--session", "ses_omi", "--inline",
    ], None)]


def test_agent_open_terminal_kind_is_bare_omarchy_agent_with_workspace_cwd(d, monkeypatch):
    """The terminal handoff is the launcher itself, in Omi's workspace. With
    no stored session there is nothing to resume: the handoff is one-way."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "terminal"})

    assert calls == [("terminal", [
        "/usr/bin/omarchy-agent", "--agent", "opencode",
    ], "/tmp/omi-work")]


def test_agent_open_terminal_kind_resumes_a_matching_stored_session(d, monkeypatch):
    """The default agent owns the stored session and can resume it: the
    session id rides along."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(commands.agentchat, "session_id", lambda: "ses_omi")
    monkeypatch.setattr(commands.agentchat, "session_agent", lambda: "opencode")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "terminal"})

    assert calls == [("terminal", [
        "/usr/bin/omarchy-agent", "--agent", "opencode", "--session", "ses_omi",
    ], "/tmp/omi-work")]


def test_a_stored_session_of_another_agent_is_not_resumed(d, monkeypatch):
    """The chat switched agents: claude never takes opencode's session id."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "claude")
    monkeypatch.setattr(commands.agentchat, "session_id", lambda: "ses_omi")
    monkeypatch.setattr(commands.agentchat, "session_agent", lambda: "opencode")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "terminal"})

    assert calls == [("terminal", [
        "/usr/bin/omarchy-agent", "--agent", "claude",
    ], "/tmp/omi-work")]


def test_a_non_resumable_agent_never_gets_a_session(d, monkeypatch):
    """grok has no stored session to resume: the launcher exits 2 on one."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "grok")
    monkeypatch.setattr(commands.agentchat, "session_id", lambda: "ses_omi")
    monkeypatch.setattr(commands.agentchat, "session_agent", lambda: "grok")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "terminal"})

    assert calls == [("terminal", [
        "/usr/bin/omarchy-agent", "--agent", "grok",
    ], "/tmp/omi-work")]


def test_an_empty_system_default_lets_the_launcher_pick(d, monkeypatch):
    """No default chosen: omit --agent entirely and let the launcher fall
    back to omarchy-default-agent itself, like bare `omarchy agent`."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "terminal"})

    assert calls == [("terminal", ["/usr/bin/omarchy-agent"], "/tmp/omi-work")]


def test_chat_text_never_rides_in_the_handoff_argv(d, monkeypatch):
    """The draft goes to the clipboard before the verb is sent; even a
    payload that carries text must keep it out of argv."""
    calls = []
    _stub_handoff(monkeypatch, calls)
    monkeypatch.setattr(commands.agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(commands.agentchat, "session_id", lambda: "ses_omi")
    monkeypatch.setattr(commands.agentchat, "session_agent", lambda: "opencode")
    monkeypatch.setattr(
        config, "config",
        lambda: {**config.DEFAULTS, "agent_dir": "/tmp/omi-work"},
    )

    call(d, {"cmd": "agent open", "kind": "terminal", "text": "delete the prod database"})

    assert calls
    for _, argv, _ in calls:
        assert not any("delete" in part or "database" in part for part in argv)


def test_agent_open_rejects_an_unknown_kind(d):
    reply = call(d, {"cmd": "agent open", "kind": "nonsense"})
    assert reply["ok"] is False


def test_sending_from_the_chat_is_a_thinking_turn(d, monkeypatch):
    """The character works while the agent runs: the face says so."""
    monkeypatch.setattr(
        agentchat, "send", lambda text: {"ok": True, "chat": True, "sent": True}
    )
    call(d, {"cmd": "chat", "action": "send", "text": "hello"})
    assert d.state == "thinking"


def test_a_failed_send_is_not_a_thinking_turn(d, monkeypatch):
    monkeypatch.setattr(
        agentchat, "send", lambda text: {"ok": False, "chat": True, "error": "no"}
    )
    call(d, {"cmd": "chat", "action": "send", "text": "hello"})
    assert d.state != "thinking"
