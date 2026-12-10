"""The CLI shim: argument parsing and what it prints.

`bin/omikomorebi-ctl` is a script, not a module, so it is loaded from its path
and its one socket seam, `call`, is replaced: no test opens the real socket.
"""

import importlib.machinery
import importlib.util
import json
from pathlib import Path

import pytest

CTL_PATH = Path(__file__).resolve().parents[2] / "bin" / "omikomorebi-ctl"


@pytest.fixture
def ctl(monkeypatch):
    loader = importlib.machinery.SourceFileLoader("omikomorebi_ctl", str(CTL_PATH))
    spec = importlib.util.spec_from_loader("omikomorebi_ctl", loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    module.sent = []
    status = {
        "ok": True, "state": "idle", "bubble": "", "tts": "kokoro",
        "muted": {"listen": True, "voice": False}, "position": [10, 20],
    }

    def call(payload):
        module.sent.append(payload)
        if payload["cmd"] == "status":
            return dict(status)
        return {"ok": True, "skills": []}

    monkeypatch.setattr(module, "call", call)
    return module


def test_version_prints_the_manifest_version(ctl, capsys):
    """`--version` never needs the daemon: it reads the manifest next to it."""
    manifest = json.loads((CTL_PATH.parents[1] / "manifest.json").read_text())
    assert ctl.main(["--version"]) == 0
    assert capsys.readouterr().out.strip() == "omikomorebi " + manifest["version"]
    assert ctl.sent == []


def test_skills_json_flag_is_not_the_action(ctl, capsys):
    """`skills --json`, as the help and the docs print it, used to be a usage error."""
    assert ctl.main(["skills", "--json"]) == 0
    assert ctl.sent == [{"cmd": "skills", "action": "status"}]
    assert capsys.readouterr().out.lstrip().startswith("{")
    assert ctl.main(["skills", "--json", "link", "mocchi"]) == 0
    assert ctl.sent[-1] == {"cmd": "skills", "action": "link", "id": "mocchi"}


def test_tts_status_prints_the_voice(ctl, capsys):
    """It used to print the daemon status (`idle`, `at 10,20`)."""
    assert ctl.main(["tts", "status"]) == 0
    assert capsys.readouterr().out == "voice: kokoro\n"


def test_mute_status_prints_the_mutes(ctl, capsys):
    assert ctl.main(["mute"]) == 0
    assert capsys.readouterr().out == "muted — listening: on, voice: off\n"


def test_help_lists_every_verb(ctl, capsys):
    assert ctl.main(["help"]) == 0
    out = capsys.readouterr().out
    for verb in ("mute", "size", "forget", "listen", "place", "skills", "tts", "wake", "ptt", "--version"):
        assert f"omikomorebi-ctl {verb}" in out or f"| {verb}" in out, verb
