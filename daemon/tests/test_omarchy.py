"""The desktop's own release: read once, shown in About, named to the agent."""

import subprocess
import types

from omikomorebi import omarchy


def _fake_run(stdout="4.6.0-1\n", returncode=0):
    def run(argv, **kwargs):
        return subprocess.CompletedProcess(argv, returncode, stdout, "")

    return run


def _with_run(monkeypatch, run):
    monkeypatch.setattr(
        omarchy, "subprocess",
        types.SimpleNamespace(
            run=run,
            SubprocessError=subprocess.SubprocessError,
            CompletedProcess=subprocess.CompletedProcess,
        ),
    )


def test_the_version_is_the_first_line(monkeypatch):
    _with_run(monkeypatch, _fake_run("4.6.0-1\nsomething else\n"))
    assert omarchy._read() == "4.6.0-1"


def test_a_failed_or_empty_answer_is_unknown(monkeypatch):
    _with_run(monkeypatch, _fake_run("", 1))
    assert omarchy._read() == ""
    _with_run(monkeypatch, _fake_run("\n"))
    assert omarchy._read() == ""


def test_a_missing_command_is_unknown(monkeypatch):
    def missing(argv, **kwargs):
        raise FileNotFoundError("omarchy")

    _with_run(monkeypatch, missing)
    assert omarchy._read() == ""


def test_the_agent_is_told_the_release(monkeypatch):
    monkeypatch.setattr(omarchy, "version", lambda: "4.6.0-1")
    block = omarchy.context()
    assert "runs Omarchy 4.6.0-1" in block
    assert "omarchy version" in block


def test_an_unknown_release_adds_no_block(monkeypatch):
    monkeypatch.setattr(omarchy, "version", lambda: "")
    assert omarchy.context() == ""
