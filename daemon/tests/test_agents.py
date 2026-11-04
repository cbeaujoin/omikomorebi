"""The Omarchy agent catalogue: the default, the setting, and drivability."""

from omikomorebi.chat import agents


class Result:
    def __init__(self, stdout=""):
        self.stdout = stdout


def test_default_agent_reads_omarchy(monkeypatch):
    monkeypatch.setattr(
        agents.subprocess, "run", lambda *a, **k: Result("opencode\n")
    )
    assert agents.default_agent() == "opencode"


def test_default_agent_missing_binary_is_empty(monkeypatch):
    def missing(*args, **kwargs):
        raise OSError("not found")

    monkeypatch.setattr(agents.subprocess, "run", missing)
    assert agents.default_agent() == ""


def test_default_agent_without_a_choice_is_empty(monkeypatch):
    monkeypatch.setattr(agents.subprocess, "run", lambda *a, **k: Result("\n"))
    assert agents.default_agent() == ""


def test_resolve_prefers_the_setting_over_the_default(monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    assert agents.resolve("") == "opencode"
    assert agents.resolve("claude") == "claude"
    assert agents.resolve("  codex ") == "codex"


def test_catalogue_marks_default_selected_installed_and_drivable(monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(
        agents, "installed", lambda agent_id: agent_id in {"opencode", "claude"}
    )
    rows = agents.catalogue("claude")
    by_id = {row["id"]: row for row in rows}

    assert by_id["opencode"]["default"] is True
    assert by_id["claude"]["default"] is False
    assert by_id["claude"]["selected"] is True
    assert by_id["claude"]["installed"] is True
    assert by_id["codex"]["installed"] is False
    assert by_id["opencode"]["drivable"] is True
    assert by_id["claude"]["drivable"] is True
    # A TUI-only agent is listed but not drivable.
    assert by_id["hermes"]["drivable"] is False
    assert by_id["openclaw"]["drivable"] is False


def test_catalogue_keeps_omarchys_agent_order(monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "")
    assert [row["id"] for row in agents.catalogue("")][:3] == [
        "pi",
        "omp",
        "opencode",
    ]


def test_every_headless_template_takes_the_prompt():
    for agent in agents.AGENTS.values():
        if agent.headless is not None:
            assert "{prompt}" in agent.headless, agent.id
