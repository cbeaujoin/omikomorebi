"""The shell that hosts the plugin, and the launch record that names it."""

from omikomorebi import session

PROFILE = ["quickshell", "-n", "-p", "/usr/share/omarchy/shell"]


def _facts(monkeypatch, table):
    """exe/args/in_session/start_time, all from one table of pid -> facts."""
    monkeypatch.setattr(session, "_profile", lambda pid: table[pid][2])
    monkeypatch.setattr(session, "exe", lambda pid: table[pid][0])
    monkeypatch.setattr(session, "in_session", lambda pid: table[pid][1])
    monkeypatch.setattr(session, "start_time", lambda pid: table[pid][3])


def test_a_session_shell_is_what_we_trust(monkeypatch):
    _facts(monkeypatch, {
        10: ("quickshell", True, True, 5),
        11: ("quickshell", True, False, 5),   # another Quickshell (voxtype's)
        12: ("python3", True, True, 5),       # another program
        13: ("quickshell", False, True, 5),   # outside session.slice
        14: ("omarchy-shell", True, True, 5), # older releases
        15: ("quickshell", True, True, 0),    # gone
    })
    assert session.is_shell(10) is True
    assert session.is_shell(11) is False
    assert session.is_shell(12) is False
    assert session.is_shell(13) is False
    assert session.is_shell(14) is True
    assert session.is_shell(15) is False
    assert session.is_shell(0) is False


def test_record_launch_names_a_shell_and_ignores_anything_else(monkeypatch):
    _facts(monkeypatch, {
        20: ("quickshell", True, True, 7),
        21: ("bash", True, True, 7),
    })
    assert session.record_launch(21) == {}
    assert session.read_launch() == {}

    record = session.record_launch(20)
    assert record == {"pid": 20, "started": 7}
    assert session.read_launch() == {"pid": 20, "started": 7}


def test_a_manual_run_does_not_move_the_trust(monkeypatch):
    _facts(monkeypatch, {
        20: ("quickshell", True, True, 7),
        21: ("bash", True, True, 7),
    })
    session.record_launch(20)
    session.record_launch(21)
    assert session.read_launch()["pid"] == 20


def test_an_unreadable_record_is_no_record():
    path = session._record_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json\n")
    assert session.read_launch() == {}


def test_the_launch_argument_names_the_shell(monkeypatch):
    # The overlay names its own pid because a detached helper is reparented.
    monkeypatch.setattr(session, "shell_pid", 30)
    monkeypatch.setattr(session, "is_shell", lambda pid: pid == 30)
    monkeypatch.setattr(session, "start_time", lambda pid: 11)
    assert session.record_launch() == {"pid": 30, "started": 11}
    assert session.read_launch() == {"pid": 30, "started": 11}
