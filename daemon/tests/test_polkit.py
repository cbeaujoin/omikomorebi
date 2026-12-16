"""The approval boundary is the system's agent, not the socket."""

import subprocess

from omikomorebi import polkit


def _ready(monkeypatch, tmp_path, result=None, raises=None):
    policy = tmp_path / polkit.POLICY
    policy.write_text("<policyconfig/>")
    monkeypatch.setattr(polkit, "POLICY_DIR", tmp_path)
    monkeypatch.setattr(polkit.shutil, "which", lambda name: "/usr/bin/gdbus")
    monkeypatch.setattr(polkit.os.path, "exists", lambda path: True)
    seen = {}

    def run(argv, **kwargs):
        seen["argv"] = argv
        if raises is not None:
            raise raises
        return result

    monkeypatch.setattr(polkit.subprocess, "run", run)
    return seen


def test_an_authorized_answer_comes_from_the_agent(monkeypatch, tmp_path):
    seen = _ready(monkeypatch, tmp_path,
                  subprocess.CompletedProcess([], 0, "((true, false, {}),)\n", ""))
    allowed, reason = polkit.authorize({"request": "omi1", "decision": "once"})
    assert allowed is True and reason == ""
    argv = seen["argv"]
    assert any("CheckAuthorization" in part for part in argv)
    assert polkit.ACTION in argv
    assert "unix-process" in " ".join(argv)
    assert "--details" not in argv


def test_a_refusal_carries_its_reason(monkeypatch, tmp_path):
    # gdbus prints the result; a challenge is not an approval.
    _ready(monkeypatch, tmp_path,
           subprocess.CompletedProcess([], 0, "((false, true, {}),)\n", ""))
    allowed, reason = polkit.authorize({})
    assert allowed is False and "false" in reason


def test_a_helper_error_refuses(monkeypatch, tmp_path):
    _ready(monkeypatch, tmp_path,
           subprocess.CompletedProcess([], 1, "", "Error: no agent\n"))
    allowed, reason = polkit.authorize({})
    assert allowed is False and "no agent" in reason


def test_an_uninstalled_action_refuses(monkeypatch, tmp_path):
    monkeypatch.setattr(polkit, "POLICY_DIR", tmp_path)
    assert polkit.installed() is False
    allowed, reason = polkit.authorize({})
    assert allowed is False and "polkit install" in reason


def test_a_missing_pkcheck_refuses(monkeypatch, tmp_path):
    _ready(monkeypatch, tmp_path, subprocess.CompletedProcess([], 0, "", ""))
    monkeypatch.setattr(polkit.os.path, "exists", lambda path: False)
    allowed, reason = polkit.authorize({})
    assert allowed is False and "gdbus" in reason


def test_a_prompt_that_cannot_open_refuses(monkeypatch, tmp_path):
    _ready(monkeypatch, tmp_path, raises=OSError("no agent"))
    allowed, reason = polkit.authorize({})
    assert allowed is False and "no agent" in reason


def test_the_status_names_what_is_missing(monkeypatch, tmp_path):
    monkeypatch.setattr(polkit, "POLICY_DIR", tmp_path)
    monkeypatch.setattr(polkit.shutil, "which", lambda name: "")
    info = polkit.status()
    assert info["installed"] is False
    assert info["gdbus"] == ""
    assert info["policy"].endswith(polkit.POLICY)
