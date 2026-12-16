"""The approval boundary is the system's agent, not the socket."""

import subprocess

from omikomorebi import polkit


def _ready(monkeypatch, tmp_path, result=None, raises=None):
    # The installed file is the shipped one: an upgrade's old action is stale.
    policy = tmp_path / polkit.POLICY
    policy.write_bytes(polkit.SOURCE.read_bytes())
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


def test_the_shipped_action_asks_every_time():
    # A `_keep` action caches the answer, so a later allow would not be a fresh
    # consent: the reviewer's point.
    text = polkit.SOURCE.read_text()
    assert "<allow_active>auth_self</allow_active>" in text
    assert "_keep" not in text


def test_a_stale_install_is_not_current(monkeypatch, tmp_path):
    source = tmp_path / "src" / polkit.POLICY
    source.parent.mkdir(parents=True)
    source.write_text("<policyconfig/>")
    monkeypatch.setattr(polkit, "SOURCE", source)
    monkeypatch.setattr(polkit, "POLICY_DIR", tmp_path / "actions")
    assert polkit.current() is False
    (tmp_path / "actions").mkdir()
    (tmp_path / "actions" / polkit.POLICY).write_text("<policyconfig>\n")
    assert polkit.current() is False
    (tmp_path / "actions" / polkit.POLICY).write_text("<policyconfig/>")
    assert polkit.current() is True


def test_a_stale_action_is_refused(monkeypatch, tmp_path):
    # An upgrade keeps the old file installed until the user re-runs the
    # install; accepting it would silently authorise on the old policy.
    policy = tmp_path / polkit.POLICY
    policy.write_text("<policyconfig>auth_self_keep</policyconfig>")
    source = tmp_path / "src" / polkit.POLICY
    source.parent.mkdir(parents=True, exist_ok=True)
    source.write_text("<policyconfig>auth_self</policyconfig>")
    monkeypatch.setattr(polkit, "POLICY_DIR", tmp_path)
    monkeypatch.setattr(polkit, "SOURCE", source)
    allowed, reason = polkit.authorize({})
    assert allowed is False and "not this version" in reason
