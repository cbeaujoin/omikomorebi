"""The workspace permission policy: write it whole, remove only our own."""

from omikomorebi.agent import policy


def test_apply_writes_the_ask_policy(tmp_path):
    result = policy.apply(tmp_path, True)

    assert result["ok"] is True
    assert result["policy"] == "ask"
    target = tmp_path / "opencode.json"
    assert target.read_text() == policy.source()
    assert '"action": "shell"' in target.read_text()
    assert '"effect": "ask"' in target.read_text()


def test_apply_removes_only_our_file(tmp_path):
    policy.apply(tmp_path, True)

    result = policy.apply(tmp_path, False)

    assert result["policy"] == "auto"
    assert not (tmp_path / "opencode.json").exists()


def test_a_user_file_is_left_untouched(tmp_path):
    target = tmp_path / "opencode.json"
    theirs = '{"permissions": []}\n'
    target.write_text(theirs)

    result = policy.apply(tmp_path, True)

    assert result["ok"] is False
    assert "left untouched" in result["error"]
    assert target.read_text() == theirs

    policy.apply(tmp_path, False)
    assert target.read_text() == theirs


def test_enabling_twice_is_idempotent(tmp_path):
    policy.apply(tmp_path, True)
    policy.apply(tmp_path, True)

    assert (tmp_path / "opencode.json").read_text() == policy.source()
