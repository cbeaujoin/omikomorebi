"""Who is on the other end of the socket: only the shell gets the overlay role.

`hello` is a client-declared role, so the daemon asks the kernel for the peer's
pid instead and checks what that process is.
"""

import os

from omikomorebi import server


class _Conn:
    def __init__(self, pid, uid):
        self.pid = pid
        self.uid = uid

    def getsockopt(self, level, option, size):
        return server._PEER_CRED.pack(self.pid, self.uid, 0)


def _peer(monkeypatch, exe, args):
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 42)
    monkeypatch.setattr(server, "_peer_exe", lambda pid: exe)
    monkeypatch.setattr(server, "_peer_args", lambda pid: args)


def test_the_kernel_credentials_name_the_pid(monkeypatch):
    monkeypatch.setattr(server, "_SO_PEERCRED", 17)
    assert server._peer_pid(_Conn(os.getpid(), os.getuid())) == os.getpid()
    # Another user's process is never the overlay, even with a known pid.
    assert server._peer_pid(_Conn(os.getpid(), os.getuid() + 1)) == 0


def test_the_omarchy_shell_is_the_overlay(monkeypatch):
    _peer(monkeypatch, "quickshell",
          ["quickshell", "-n", "-p", "/usr/share/omarchy/shell"])
    assert server._peer_is_overlay(object()) is True
    # An older release names it omarchy-shell, and that needs no profile.
    _peer(monkeypatch, "omarchy-shell", ["/usr/bin/omarchy-shell"])
    assert server._peer_is_overlay(object()) is True


def test_another_quickshell_app_is_not_the_overlay(monkeypatch):
    # voxtype's on-screen display is a Quickshell too.
    _peer(monkeypatch, "quickshell", ["/usr/bin/qs", "-p", "/usr/share/voxtype/quickshell"])
    assert server._peer_is_overlay(object()) is False


def test_another_program_is_not_the_overlay(monkeypatch):
    _peer(monkeypatch, "python3", ["python3", "omikomorebi-ctl"])
    assert server._peer_is_overlay(object()) is False


def test_an_unknowable_peer_is_not_the_overlay(monkeypatch):
    monkeypatch.setattr(server, "_peer_pid", lambda conn: 0)
    assert server._peer_is_overlay(object()) is False
