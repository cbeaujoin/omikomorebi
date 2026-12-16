"""Who is on the other end of the socket: only the shell gets the overlay role.

`hello` is a client-declared role, so the daemon asks the kernel for the peer's
pid and the process table where it lives: the shell is the one Omarchy-profile
Quickshell inside the graphical session's cgroup, and ambiguity is refused.
"""

import os

from omikomorebi import server

PROFILE = ["quickshell", "-n", "-p", "/usr/share/omarchy/shell"]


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


def test_only_one_candidate_in_the_session_is_the_overlay(monkeypatch):
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 42)
    monkeypatch.setattr(server, "_overlay_candidates", lambda: frozenset({42}))
    monkeypatch.setattr(server, "_anchor_owner", lambda: 42)
    assert server._peer_is_overlay(object()) is True
    # The compositor names another pid as the anchor's owner: not the shell.
    monkeypatch.setattr(server, "_anchor_owner", lambda: 7)
    assert server._peer_is_overlay(object()) is False
    # A second shell-like process in the session makes it ambiguous: refuse,
    # never guess which one is the shell.
    monkeypatch.setattr(server, "_overlay_candidates", lambda: frozenset({42, 7}))
    assert server._peer_is_overlay(object()) is False
    monkeypatch.setattr(server, "_overlay_candidates", lambda: frozenset({7}))
    assert server._peer_is_overlay(object()) is False
    monkeypatch.setattr(server, "_overlay_candidates", lambda: frozenset())
    assert server._peer_is_overlay(object()) is False
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 0)
    assert server._peer_is_overlay(object()) is False


def test_no_anchor_means_no_overlay(monkeypatch):
    # The compositor has not mapped the anchor yet (startup, restart): fail
    # closed instead of trusting the process that claims to be the shell.
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 42)
    monkeypatch.setattr(server, "_overlay_candidates", lambda: frozenset({42}))
    monkeypatch.setattr(server, "_anchor_owner", lambda: 0)
    monkeypatch.setattr(server, "ANCHOR_WAIT", 0.0)
    assert server._peer_is_overlay(object()) is False


def test_a_candidate_is_a_session_shell_and_not_another_quickshell(monkeypatch):
    table = {
        10: ("quickshell", PROFILE, True),
        11: ("quickshell", ["qs", "-p", "/usr/share/voxtype/quickshell"], True),
        12: ("python3", ["python3"], True),
        13: ("quickshell", PROFILE, False),
        14: ("omarchy-shell", ["/usr/bin/omarchy-shell"], True),
    }
    monkeypatch.setattr(server, "_proc_entries", lambda: [str(pid) for pid in table] + ["self", "sys"])
    monkeypatch.setattr(server, "_peer_exe", lambda pid: table[pid][0])
    monkeypatch.setattr(server, "_peer_args", lambda pid: table[pid][1])
    monkeypatch.setattr(server, "_in_session", lambda pid: table[pid][2])
    # The Omarchy-profile Quickshell and the older omarchy-shell, in the
    # session; not voxtype's Quickshell, not another program, not app.slice.
    assert server._overlay_candidates() == frozenset({10, 14})
