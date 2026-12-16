"""Who is on the other end of the socket: only the shell the launch names.

`hello` is a client-declared role, so the daemon asks the kernel for the peer's
pid and the launch record for the shell that runs the plugin.
"""

import os

from omikomorebi import server, session


class _Conn:
    def __init__(self, pid, uid):
        self.pid = pid
        self.uid = uid

    def getsockopt(self, level, option, size):
        return server._PEER_CRED.pack(self.pid, self.uid, 0)


def test_the_kernel_credentials_name_the_pid(monkeypatch):
    monkeypatch.setattr(server, "_SO_PEERCRED", 17)
    assert server._peer_pid(_Conn(os.getpid(), os.getuid())) == os.getpid()
    # Another user's process is never the overlay, even with a known pid.
    assert server._peer_pid(_Conn(os.getpid(), os.getuid() + 1)) == 0


def _world(monkeypatch, record, starts, shell=True, candidates=None):
    monkeypatch.setattr(server, "LAUNCH_WAIT", 0.0)
    monkeypatch.setattr(session, "read_launch", lambda: record)
    monkeypatch.setattr(session, "start_time", lambda pid: starts.get(pid, 0))
    monkeypatch.setattr(session, "is_shell", lambda pid: shell)
    monkeypatch.setattr(
        session, "candidates",
        lambda: frozenset(candidates if candidates is not None else [42]),
    )
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 42)


def test_the_launch_record_names_the_overlay(monkeypatch):
    _world(monkeypatch, {"pid": 42, "started": 5}, {42: 5})
    assert server._peer_is_overlay(object()) is True


def test_a_stale_record_is_refused(monkeypatch):
    # The shell restarted and the load has not written the new record yet.
    _world(monkeypatch, {"pid": 7, "started": 3}, {42: 5})
    assert server._peer_is_overlay(object()) is False


def test_another_live_shell_holds_the_launch(monkeypatch):
    _world(monkeypatch, {"pid": 7, "started": 3}, {7: 3, 42: 5})
    assert server._peer_is_overlay(object()) is False


def test_a_reused_pid_is_not_the_shell(monkeypatch):
    _world(monkeypatch, {"pid": 42, "started": 3}, {42: 5})
    assert server._peer_is_overlay(object()) is False


def test_a_record_that_names_a_non_shell_is_refused(monkeypatch):
    _world(monkeypatch, {"pid": 42, "started": 5}, {42: 5}, shell=False)
    assert server._peer_is_overlay(object()) is False


def test_two_shells_are_ambiguous(monkeypatch):
    _world(monkeypatch, {"pid": 42, "started": 5}, {42: 5}, candidates=[42, 7])
    assert server._peer_is_overlay(object()) is False


def test_no_record_means_no_overlay(monkeypatch):
    _world(monkeypatch, {}, {42: 5})
    assert server._peer_is_overlay(object()) is False
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 0)
    assert server._peer_is_overlay(object()) is False
