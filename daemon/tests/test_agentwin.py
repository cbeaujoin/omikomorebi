"""Opening the agent's window: once, and focused.

The window is identified by the address we launched and remembered: the
terminal ignores every marker we could pass (this ghostty build drops
`--app-id`), so the only honest identifier is the window itself. A remembered
address that is still in Hyprland's list is focused; anything else launches a
window, and the new address is remembered for the next click.

No test reaches the live machine: `hyprland.snapshot`, the dispatch and the
launch are all monkeypatched, and the state file lives in the sandbox.
"""

import json

import pytest

from omikomorebi.desktop import agentwin, hyprland


@pytest.fixture(autouse=True)
def no_state(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return tmp_path


class Hyprland:
    """A stand-in for Hyprland: a set of addresses and a record of calls."""

    def __init__(self, addresses):
        self.addresses = list(addresses)
        self.dispatched = []
        self.new_after = None

    def snapshot(self):
        return {"clients": [{"address": a} for a in self.addresses],
                "monitors": [], "active": {}, "cursor": None}

    def dispatch(self, expr):
        self.dispatched.append(expr)
        return True


@pytest.fixture
def launch(monkeypatch):
    calls = []
    monkeypatch.setattr(
        agentwin, "_launch", lambda argv, cwd=None: calls.append((argv, cwd))
    )
    return calls


def test_a_remembered_window_is_focused_not_reopened(monkeypatch, launch):
    h = Hyprland(["0xaaa", "0xbbb"])
    monkeypatch.setattr(hyprland, "snapshot", h.snapshot)
    monkeypatch.setattr(hyprland, "available", lambda: True)
    monkeypatch.setattr(agentwin, "_dispatch", h.dispatch)
    agentwin.remember("session", "0xbbb")

    reply = agentwin.focus_or_launch("session", ["true"])

    assert reply == {"ok": True, "launched": False, "focused": True}
    assert h.dispatched == ["hl.dsp.focus({window = hl.get_window('address:0xbbb')})"]
    assert launch == []


def test_a_new_window_is_launched_focused_and_remembered(monkeypatch, launch):
    h = Hyprland(["0xaaa"])
    monkeypatch.setattr(hyprland, "snapshot", h.snapshot)
    monkeypatch.setattr(hyprland, "available", lambda: True)
    monkeypatch.setattr(agentwin, "_dispatch", h.dispatch)
    monkeypatch.setattr(
        agentwin, "_await_new", lambda before, timeout=None: "0xnew"
    )

    reply = agentwin.focus_or_launch("session", ["true"])

    assert reply["ok"] is True
    assert reply["launched"] is True
    assert launch == [(["true"], None)]
    assert h.dispatched == ["hl.dsp.focus({window = hl.get_window('address:0xnew')})"]
    assert agentwin.remembered("session") == "0xnew"


def test_the_launch_starts_in_the_given_workspace(monkeypatch, launch):
    """The argv carries no directory, so the window's cwd is the only place
    the handoff's workspace can go."""
    monkeypatch.setattr(hyprland, "available", lambda: False)

    agentwin.focus_or_launch("terminal", ["/usr/bin/omarchy-agent"], "/tmp/omi-work")

    assert launch == [(["/usr/bin/omarchy-agent"], "/tmp/omi-work")]


def test_without_hyprland_it_launches_and_remembers_nothing(monkeypatch, launch):
    def broken():
        raise RuntimeError("no hyprland")

    monkeypatch.setattr(hyprland, "snapshot", broken)
    monkeypatch.setattr(hyprland, "available", lambda: False)

    reply = agentwin.focus_or_launch("terminal", ["/usr/bin/omarchy-agent"])

    assert reply["ok"] is True
    assert reply["launched"] is True
    assert launch == [(["/usr/bin/omarchy-agent"], None)]
    assert agentwin.remembered("terminal") == ""


def test_a_dead_address_launches_again(monkeypatch, launch):
    h = Hyprland(["0xaaa"])
    monkeypatch.setattr(hyprland, "snapshot", h.snapshot)
    monkeypatch.setattr(hyprland, "available", lambda: True)
    monkeypatch.setattr(agentwin, "_dispatch", h.dispatch)
    monkeypatch.setattr(agentwin, "_await_new", lambda before, timeout=None: "0xfresh")
    agentwin.remember("session", "0xdead")

    reply = agentwin.focus_or_launch("session", ["true"])

    assert reply["launched"] is True
    assert agentwin.remembered("session") == "0xfresh"


def test_the_state_survives_a_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    agentwin.remember("terminal", "0xkeep")
    assert agentwin.remembered("terminal") == "0xkeep"
    assert json.loads(
        (tmp_path / "state" / "omikomorebi" / "agentwin.json").read_text()
    ) == {"terminal": "0xkeep"}
