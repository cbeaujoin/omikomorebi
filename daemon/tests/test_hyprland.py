"""Hyprland IPC: the request socket first, `hyprctl` as the fallback, and the
loops that read it only when someone is looking.

The socket is a fake one inside the sandbox's XDG_RUNTIME_DIR; no test talks to
the real compositor.
"""

from __future__ import annotations

import socket
import subprocess
import threading
from types import SimpleNamespace

import pytest

from omikomorebi import loops
from omikomorebi.desktop import hyprland

REPLIES = {
    "cursorpos": "900, 300",
    "j/clients": '[{"address": "0x1"}]',
    "j/monitors": '[{"name": "eDP-1"}]',
    "j/activewindow": '{"address": "0x1"}',
    "j/version": '{"version": "0.56.2"}',
}


@pytest.fixture
def fake_hyprland(sandbox, monkeypatch):
    """A request socket that answers like Hyprland's, one request per connection."""
    signature = "test_sig"
    folder = sandbox / "run" / "hypr" / signature
    folder.mkdir(parents=True)
    path = str(folder / ".socket.sock")
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(path)
    server.listen()
    seen: list[str] = []

    def serve() -> None:
        while True:
            try:
                conn, _ = server.accept()
            except OSError:
                return
            with conn:
                request = conn.recv(4096).decode()
                seen.append(request)
                conn.sendall(REPLIES.get(request, "unknown request").encode())

    threading.Thread(target=serve, daemon=True).start()
    monkeypatch.setenv("HYPRLAND_INSTANCE_SIGNATURE", signature)

    def no_spawn(*args, **kwargs):
        raise AssertionError(f"spawned {args[0]!r} although the socket is up")

    monkeypatch.setattr(subprocess, "run", no_spawn)
    yield seen
    server.close()


def test_queries_go_over_the_socket_without_spawning(fake_hyprland):
    assert hyprland.cursor() == (900, 300)
    assert hyprland.snapshot() == {
        "clients": [{"address": "0x1"}],
        "monitors": [{"name": "eDP-1"}],
        "active": {"address": "0x1"},
    }
    assert hyprland.available() is True
    assert fake_hyprland == [
        "cursorpos", "j/clients", "j/monitors", "j/activewindow", "j/version",
    ]


def test_without_the_socket_hyprctl_is_the_fallback(monkeypatch):
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)
    calls = []

    def run(args, **kwargs):
        calls.append(args)
        out = "12, 34" if args[1] == "cursorpos" else '{"address": "0x2"}'
        return subprocess.CompletedProcess(args, 0, out, "")

    monkeypatch.setattr(subprocess, "run", run)
    assert hyprland.cursor() == (12, 34)
    assert hyprland.active() == {"address": "0x2"}
    assert calls == [["hyprctl", "cursorpos"], ["hyprctl", "activewindow", "-j"]]


def test_a_missing_hyprland_reads_as_nothing(monkeypatch):
    monkeypatch.delenv("HYPRLAND_INSTANCE_SIGNATURE", raising=False)

    def run(args, **kwargs):
        raise FileNotFoundError(args[0])

    monkeypatch.setattr(subprocess, "run", run)
    assert hyprland.cursor() is None
    assert hyprland.available() is False
    assert hyprland.snapshot() == {"clients": [], "monitors": [], "active": {}}


# ------------------------------------------------------------- idle loops


class OneTick:
    """A stop event that ends the loop after its first wait."""

    def __init__(self) -> None:
        self._set = False

    def is_set(self) -> bool:
        return self._set

    def wait(self, timeout: float) -> bool:
        self._set = True
        return True


def fake_daemon(**over):
    values = dict(
        stop_event=OneTick(),
        state="idle",
        vanish=False,
        pushed=[],
        has_panel=lambda name: False,
        overlay_connected=lambda: True,
        movement_allowed=lambda: True,
    )
    values.update(over)
    d = SimpleNamespace(**values)
    d.push = d.pushed.append
    return d


@pytest.fixture
def reads(monkeypatch):
    counted = {"cursor": 0, "snapshot": 0}

    def cursor():
        counted["cursor"] += 1
        return (1, 2)

    def snapshot():
        counted["snapshot"] += 1
        return {"clients": [], "monitors": [], "active": {}}

    monkeypatch.setattr(hyprland, "cursor", cursor)
    monkeypatch.setattr(hyprland, "snapshot", snapshot)
    return counted


def test_the_gaze_reads_the_cursor_for_a_connected_overlay(reads):
    d = fake_daemon()
    loops.gaze_loop(d)
    assert reads["cursor"] == 1
    assert d.pushed == ["pointer 1 2"]


@pytest.mark.parametrize(
    "over",
    [
        {"overlay_connected": lambda: False},  # plugin disabled / shell down
        {"vanish": True},  # hidden for a video or a fullscreen window
        {"state": "sleeping"},
    ],
)
def test_the_gaze_does_not_read_when_nobody_sees_the_eyes(reads, over):
    d = fake_daemon(**over)
    loops.gaze_loop(d)
    assert reads["cursor"] == 0
    assert d.pushed == []


@pytest.mark.parametrize(
    "over",
    [
        {"overlay_connected": lambda: False},
        {"movement_allowed": lambda: False},  # busy, bubble or a panel
    ],
)
def test_the_desktop_is_not_read_when_nothing_can_move(reads, over):
    d = fake_daemon(**over)
    loops.desktop_loop(d)
    assert reads == {"cursor": 0, "snapshot": 0}
