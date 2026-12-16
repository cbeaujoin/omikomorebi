"""End-to-end over the real socket: the hello replay, avatar verbs, ctl
round-trips, and config pushes arriving before their reply.

The daemon's background loops are stubbed to stay quiet (no Hyprland, no
MPRIS in the test sandbox), so the only traffic on the wire is the protocol.
"""

import json
import socket
import threading
import time

import pytest

from omikomorebi import config, server
from omikomorebi.agent import agentchat
from omikomorebi.desktop import hyprland, media
from omikomorebi.server import Daemon, socket_path

HELLO_LINES = [
    "state idle",
    "size 240",
    "ink theme",
    "avatar omi",
    "mute listen 0",
    "mute voice 0",
    "media none",
    "vanish 0",
    "motion calm",
    "motionon 1",
    "always 0",
    "wake 0",
    "musicmode party",
    "starthidden 0",
    "omarchy 4.6.0-1",
]


@pytest.fixture(autouse=True)
def stub_agent(monkeypatch):
    """The ctl `ask` round-trip must not wait on a real agent."""
    monkeypatch.setattr(
        agentchat,
        "ask",
        lambda text, **kwargs: {"ok": True, "text": "hi", "sent": True},
    )


@pytest.fixture
def daemon(monkeypatch):
    monkeypatch.setattr(hyprland, "available", lambda: False)
    monkeypatch.setattr(
        media,
        "status",
        lambda: {"kind": "none", "fullscreen": False, "players": []},
    )
    # The test process is not the shell, so the peer check would refuse the
    # hello replay; the check itself has its own tests.
    monkeypatch.setattr(server, "_peer_is_overlay", lambda conn: True)
    d = Daemon()
    # The activity loop runs unconditionally; these tests read exact lines,
    # so no idle mood may land on the wire while they run.
    monkeypatch.setattr(d.activity, "step", lambda *args: None)
    d.start()
    yield d
    d.stop()


def connect():
    conn = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    conn.settimeout(5)
    conn.connect(str(socket_path()))
    return conn


def open_client(hello=False):
    conn = connect()
    stream = conn.makefile("r")
    if hello:
        conn.sendall(b"hello\n")
    return conn, stream


def read_lines(stream, n):
    return [stream.readline().strip() for _ in range(n)]


# --------------------------------------------------------------------- avatar


def test_a_fresh_daemon_leaves_setup_pending(daemon):
    assert config.config_path().exists()
    assert config.config()["onboarded"] is False


def test_hello_replays_the_full_state(daemon):
    conn, stream = open_client(hello=True)
    assert read_lines(stream, len(HELLO_LINES)) == HELLO_LINES
    conn.close()


def test_hello_from_another_process_gets_no_state(daemon, monkeypatch):
    # Any process of the user can connect; only the shell's own connection is
    # the overlay, and the rest get an error instead of the state replay.
    monkeypatch.setattr(server, "_peer_is_overlay", lambda conn: False)
    conn, stream = open_client(hello=True)
    reply = json.loads(stream.readline())
    assert reply["ok"] is False and "overlay" in reply["error"]
    assert read_lines(stream, 1) == [""]
    conn.close()


def test_one_shell_instance_holds_the_overlay(daemon, monkeypatch):
    # The process check says "a Quickshell running Omarchy's shell profile",
    # which any process of the user can be: the role is bound to the first
    # verified shell instance, by pid and start time, and only moves when it
    # is gone (a shell restart).
    alive = {111: 5, 222: 9}
    monkeypatch.setattr(server, "_shell_start_time", lambda pid: alive.get(pid, 0))
    assert daemon._claim_overlay(111, 5) is True
    assert daemon._claim_overlay(222, 9) is False
    alive.pop(111)
    assert daemon._claim_overlay(222, 9) is True


def test_a_second_shell_cannot_open_the_overlay(daemon, monkeypatch):
    monkeypatch.setattr(server, "_shell_start_time", lambda pid: {111: 5, 222: 9}.get(pid, 0))
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 111)
    conn, stream = open_client(hello=True)
    assert read_lines(stream, len(HELLO_LINES)) == HELLO_LINES
    conn.close()

    monkeypatch.setattr(server, "_peer_pid", lambda conn: 222)
    other, other_stream = open_client(hello=True)
    reply = json.loads(other_stream.readline())
    assert reply["ok"] is False and "overlay" in reply["error"]
    other.close()


def test_hello_replays_the_move_but_not_an_old_bubble(daemon):
    daemon.set_bubble("hey")
    daemon.roaming.spot = (123, 45)
    conn, stream = open_client(hello=True)
    got = read_lines(stream, len(HELLO_LINES) + 1)
    assert got[0] == "state idle"
    assert got[1] == "move 123 45"
    assert got[2:] == HELLO_LINES[1:]
    assert not any(line.startswith("bubble:") for line in got)
    conn.close()


def test_the_bubble_clears_when_the_last_overlay_disconnects(daemon):
    daemon.set_bubble("hey")
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    stream.close()
    conn.close()
    deadline = time.time() + 1.0
    while daemon.bubble and time.time() < deadline:
        time.sleep(0.01)
    assert daemon.bubble == ""


def test_avatar_ping_replies_and_poke_pushes_a_mood(daemon):
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "ping"}\n')
    assert json.loads(stream.readline()) == {"ok": True}
    conn.sendall(b"poke\n")
    assert stream.readline().strip() == "mood wink"
    conn.close()


def test_config_set_pushes_before_the_json_reply(daemon):
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "config set", "patch": {"size": 320}}\n')
    # _apply_config runs inside _handle, so its pushes hit the wire first.
    assert stream.readline().strip() == "size 320"
    assert read_lines(stream, 8) == [
        "ink theme",
        "avatar omi",
        "mute listen 0",
        "mute voice 0",
        "motion calm",
        "motionon 1",
        "always 0",
        "musicmode party",
    ]
    reply = json.loads(stream.readline())
    assert reply["ok"] is True
    assert reply["config"]["size"] == 320
    conn.close()


def test_setup_done_persists_onboarding_over_the_socket(daemon):
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "setup done"}\n')
    # Same live push as any other config write, then the JSON reply.
    assert stream.readline().strip() == "size 240"
    assert read_lines(stream, 8) == [
        "ink theme",
        "avatar omi",
        "mute listen 0",
        "mute voice 0",
        "motion calm",
        "motionon 1",
        "always 0",
        "musicmode party",
    ]
    reply = json.loads(stream.readline())
    assert reply["ok"] is True
    assert reply["config"]["onboarded"] is True
    assert reply["config"]["onboarding_version"] == config.ONBOARDING_VERSION
    assert config.config()["onboarded"] is True
    conn.close()


def test_config_set_avatar_pushes_the_live_avatar(daemon):
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "config set", "patch": {"avatar": "omi"}}\n')
    assert stream.readline().strip() == "size 240"
    assert stream.readline().strip() == "ink theme"
    assert stream.readline().strip() == "avatar omi"
    conn.close()


def test_panel_verb_pauses_and_resumes_the_daemon(daemon):
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "panel", "name": "settings", "open": true}\n')
    assert json.loads(stream.readline()) == {
        "ok": True,
        "panel": "settings",
        "open": True,
    }
    assert daemon.panel_open is True
    conn.sendall(b'{"cmd": "panel", "name": "settings", "open": false}\n')
    assert json.loads(stream.readline())["open"] is False
    assert daemon.panel_open is False
    conn.close()


# ------------------------------------------------------------------------ ctl


def test_only_the_overlay_connection_turns_ask_before_acting_off(daemon):
    # A ctl connection (what the agent's omikomorebi-ctl opens) is refused...
    conn = connect()
    stream = conn.makefile("r")
    conn.sendall(b'{"cmd": "config set", "patch": {"agent_ask": false}}\n')
    reply = json.loads(stream.readline())
    assert reply["ok"] is False
    assert config.config()["agent_ask"] is True
    conn.close()

    # ...the Settings card, on the avatar connection, is not.
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "config set", "patch": {"agent_ask": false}}\n')
    line = stream.readline().strip()
    while not line.startswith("{"):  # the config pushes come first
        line = stream.readline().strip()
    assert json.loads(line)["ok"] is True
    assert config.config()["agent_ask"] is False
    conn.close()


def test_ctl_ping_roundtrip(daemon):
    conn = connect()
    stream = conn.makefile("r")
    conn.sendall(b'{"cmd": "ping"}\n')
    assert json.loads(stream.readline()) == {"ok": True}
    conn.close()


def test_ctl_closes_the_connection_after_one_reply(daemon):
    conn = connect()
    stream = conn.makefile("r")
    conn.sendall(b'{"cmd": "ping"}\n')
    json.loads(stream.readline())
    assert stream.readline() == ""  # EOF: one request per connection
    conn.close()


def test_ctl_status_reports_the_running_daemon(daemon):
    conn = connect()
    stream = conn.makefile("r")
    conn.sendall(b'{"cmd": "status"}\n')
    status = json.loads(stream.readline())
    assert status["ok"] is True
    assert status["state"] == "idle"
    conn.close()


def test_listen_does_not_block_the_avatar_connection(daemon, monkeypatch):
    release = threading.Event()

    def slow_listen(seconds=4.0):
        release.wait(2)
        return {"ok": True, "bubble": "heard"}

    monkeypatch.setattr(daemon, "listen", slow_listen)
    conn, stream = open_client(hello=True)
    read_lines(stream, len(HELLO_LINES))
    conn.sendall(b'{"cmd": "listen", "seconds": 1}\n')
    conn.sendall(b'{"cmd": "ping"}\n')
    # The ping is answered while the dictation is still running.
    assert json.loads(stream.readline()) == {"ok": True}
    release.set()
    assert json.loads(stream.readline()) == {"ok": True, "bubble": "heard"}
    conn.close()


def test_ctl_ask_roundtrip(daemon):
    conn = connect()
    stream = conn.makefile("r")
    conn.sendall(b'{"cmd": "ask", "text": "hey"}\n')
    reply = json.loads(stream.readline())
    assert reply == {
        "ok": True,
        "bubble": "hi",
        "say": "hi",
        "mood": "",
        "expression": "idle",
    }
    assert daemon.state == "idle"
    conn.close()


def test_ctl_unknown_command_replies_an_error(daemon):
    conn = connect()
    stream = conn.makefile("r")
    conn.sendall(b'{"cmd": "frob"}\n')
    assert json.loads(stream.readline()) == {
        "ok": False,
        "error": "unknown command 'frob'",
    }
    conn.close()


# ------------------------------------------------------------ the socket's home


def test_the_socket_never_falls_back_to_tmp(monkeypatch):
    """Without XDG_RUNTIME_DIR the old fallback was a squattable /tmp path."""
    import os

    from omikomorebi import server

    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    assert socket_path() == server.Path(f"/run/user/{os.getuid()}") / "omikomorebi.sock"


def test_ctl_looks_for_the_socket_where_the_daemon_puts_it(monkeypatch, sandbox):
    import importlib.machinery
    import importlib.util
    from pathlib import Path

    ctl_path = Path(__file__).resolve().parents[2] / "bin" / "omikomorebi-ctl"
    loader = importlib.machinery.SourceFileLoader("omikomorebi_ctl", str(ctl_path))
    ctl = importlib.util.module_from_spec(importlib.util.spec_from_loader("omikomorebi_ctl", loader))
    loader.exec_module(ctl)
    assert ctl.socket_path() == str(socket_path())
    monkeypatch.delenv("XDG_RUNTIME_DIR", raising=False)
    assert ctl.socket_path() == str(socket_path())
    assert not ctl.socket_path().startswith("/tmp")


def test_the_daemon_refuses_to_start_without_a_runtime_folder(tmp_path):
    d = Daemon(sock=tmp_path / "missing" / "omikomorebi.sock")
    with pytest.raises(SystemExit, match="no runtime folder"):
        d.start()
    assert not (tmp_path / "missing").exists()
