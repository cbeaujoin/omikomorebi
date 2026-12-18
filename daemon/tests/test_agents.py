"""The agent roster: the system menu, the user extension, the overlay.

Plus the one-time adoption of Omarchy's default and the stub-aware
installed check. Everything runs against fixture files inside the sandbox:
a fake OMARCHY_PATH for the system menu, and the sandbox's XDG_CONFIG_HOME
for the user extension and the custom overlay.
"""

import json
import os
import re
from pathlib import Path

import pytest

from omikomorebi import config as configmod
from omikomorebi.agent import agents


@pytest.fixture
def bin_dir(monkeypatch, sandbox):
    """An empty directory as the whole PATH: installed() can only find
    what a test puts there."""
    d = sandbox / "bin"
    d.mkdir()
    monkeypatch.setenv("PATH", str(d))
    return d


def _write_overlay(rows):
    path = agents.overlay_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"version": 1, "agents": rows}))


def _roster_by_id():
    return {a.id: a for a in agents.roster()}


# ------------------------------------------------------------------- the menu


def test_menu_paths_follow_omarchy_path(monkeypatch, sandbox):
    monkeypatch.setenv("OMARCHY_PATH", "/opt/omarchy")
    system, user = agents.menu_paths()
    assert system == Path("/opt/omarchy/default/omarchy/omarchy-menu.jsonc")
    assert user == sandbox / "config" / "omarchy" / "extensions" / "omarchy-menu.jsonc"


def test_menu_paths_fall_back_to_the_standard_location(monkeypatch, sandbox):
    monkeypatch.delenv("OMARCHY_PATH", raising=False)
    system, user = agents.menu_paths()
    assert system == Path("/usr/share/omarchy/default/omarchy/omarchy-menu.jsonc")
    assert user == sandbox / "config" / "omarchy" / "extensions" / "omarchy-menu.jsonc"


def test_strip_jsonc_handles_comments_and_trailing_commas():
    raw = '{\n// a full-line comment\n  "a": 1,\n}\n'
    assert json.loads(agents._strip_jsonc(raw)) == {"a": 1}


def test_roster_reads_the_system_menu(menu):
    ids = [a.id for a in agents.roster()]
    assert ids == ["pi", "opencode", "hermes", "claude"]
    by_id = _roster_by_id()
    assert by_id["opencode"].name == "OpenCode"
    # Built-in capabilities, from the local table.
    assert by_id["pi"].headless == ("pi", "-p", "{prompt}")
    assert by_id["opencode"].service is True
    # A TUI-only agent is listed but not drivable.
    assert by_id["hermes"].drivable is False
    assert by_id["pi"].custom is False


def test_the_roster_falls_back_to_omarchy_default_agent(menu, bin_dir):
    """Omarchy 4.6 dropped the menu's agent section: its own catalogue is it.

    `omarchy-default-agent` pairs every harness id with the label Omarchy
    shows; `local` is a model recipe, not an agent, so it is not listed.
    """
    system, _ = menu
    menu_text = system.read_text()
    system.write_text('{\n  "setup": {"label": "Setup"}\n}\n')
    script = bin_dir / "omarchy-default-agent"
    script.write_text(
        '#!/bin/bash\ncase "$1" in\n'
        'pi) agent="pi"; name="Pi" ;;\n'
        'omp | oh-my-pi) agent="omp"; name="Oh My Pi" ;;\n'
        'local) agent="local"; name="Local model" ;;\n'
        "esac\n"
    )
    script.chmod(0o755)
    assert [(a.id, a.name) for a in agents.roster()] == [
        ("pi", "Pi"),
        ("omp", "Oh My Pi"),
    ]
    # The menu still wins when it does carry the section.
    system.write_text(menu_text)
    assert [a.id for a in agents.roster()] == ["pi", "opencode", "hermes", "claude"]


def test_roster_ignores_submenus_and_other_sections(menu):
    ids = [a.id for a in agents.roster()]
    assert "agent" not in ids  # the setup.default.agent parent
    assert "other" not in ids  # an unrelated section


def test_user_extension_overrides_and_appends(menu):
    system, user = menu
    user.write_text(
        "{\n"
        '  "setup.default.agent.pi": {"label": "Pi (renamed)"},\n'
        '  "setup.default.agent.codex": {"icon": "", "label": "Codex",\n'
        '                                "action": "omarchy-default-agent codex"}\n'
        "}\n"
    )
    ids = [a.id for a in agents.roster()]
    assert ids == ["pi", "opencode", "hermes", "claude", "codex"]
    by_id = _roster_by_id()
    # Field-by-field override: the label changes, the action stays, and the
    # built-in capability is untouched.
    assert by_id["pi"].name == "Pi (renamed)"
    assert by_id["pi"].headless == ("pi", "-p", "{prompt}")
    assert by_id["codex"].name == "Codex"


def test_roster_survives_a_broken_extension(menu):
    system, user = menu
    user.write_text("this is not json")
    assert [a.id for a in agents.roster()] == ["pi", "opencode", "hermes", "claude"]


# ------------------------------------------------------------------- the overlay


def test_overlay_shadows_a_builtin_with_a_new_command(menu):
    _write_overlay([{"id": "opencode", "command": ["oc", "--print", "{prompt}"]}])
    by_id = _roster_by_id()
    agent = by_id["opencode"]
    # The row keeps its place and its name, but Omi reaches it the new way.
    assert [a.id for a in agents.roster()].index("opencode") == 1
    assert agent.name == "OpenCode"
    assert agent.headless == ("oc", "--print", "{prompt}")
    assert agent.service is False
    assert agent.custom is True


def test_overlay_without_a_command_only_renames(menu):
    _write_overlay([{"id": "claude", "name": "Claude Pro"}])
    by_id = _roster_by_id()
    assert by_id["claude"].name == "Claude Pro"
    assert by_id["claude"].headless == ("claude", "-p", "--no-session-persistence", "{prompt}")
    assert by_id["claude"].custom is True


def test_overlay_command_without_a_prompt_greys_the_row(menu):
    _write_overlay([{"id": "pi", "command": ["pi", "--interactive"]}])
    assert _roster_by_id()["pi"].drivable is False


def test_overlay_appends_new_agents(menu):
    _write_overlay([
        {"id": "myagent", "name": "My Agent", "command": ["myagent", "-p", "{prompt}"]},
    ])
    roster = agents.roster()
    assert [a.id for a in roster] == ["pi", "opencode", "hermes", "claude", "myagent"]
    last = roster[-1]
    assert last.name == "My Agent"
    assert last.custom is True
    assert last.drivable is True


def test_overlay_accepts_a_bare_array_and_skips_bad_ids(menu):
    path = agents.overlay_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps([
        {"id": "ok-id", "command": ["ok-id", "{prompt}"]},
        {"id": "bad id", "name": "Nope"},
    ]))
    ids = [a.id for a in agents.roster()]
    assert ids[-1] == "ok-id"
    assert "bad id" not in ids


def test_overlay_ignores_a_broken_file(menu):
    path = agents.overlay_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("not json")
    assert [a.id for a in agents.roster()] == ["pi", "opencode", "hermes", "claude"]


# -------------------------------------------------------------------- the default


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


def test_resolve_keeps_a_set_setting(menu, monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    assert agents.resolve("claude") == "claude"
    assert agents.resolve("  codex ") == "codex"


def test_resolve_adopts_the_system_default_once(menu, monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(agents, "_installed", lambda agent: True)
    assert configmod.config()["agent"] == ""
    assert agents.resolve("") == "opencode"
    # The adoption landed in Omi's own config: he owns the choice now.
    assert configmod.config()["agent"] == "opencode"
    # A later default change does not move him.
    monkeypatch.setattr(agents, "default_agent", lambda: "claude")
    assert agents.resolve(configmod.config()["agent"]) == "opencode"
    assert configmod.config()["agent"] == "opencode"


def test_resolve_does_not_adopt_an_uninstalled_default(menu, monkeypatch):
    """Omarchy lets a default be set before its install finishes (or after it
    was removed). Adopting that name would only dead-end the first turn."""
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(agents, "_installed", lambda agent: False)
    assert agents.resolve("") == ""
    assert configmod.config()["agent"] == ""
    # The pick is still visible as the machine's default, just not adopted.
    rows = agents.catalogue("")
    by_id = {row["id"]: row for row in rows}
    assert by_id["opencode"]["default"] is True
    assert by_id["opencode"]["installed"] is False
    assert not any(row["selected"] for row in rows)


def test_interactive_only_agents_are_listed_but_not_drivable(menu):
    """The reasoned gap: the row exists, the chat cannot drive it, and the
    terminal hand-off covers it."""
    assert "hermes" in agents.INTERACTIVE_ONLY
    hermes = _roster_by_id()["hermes"]
    assert hermes.drivable is False
    assert hermes.headless is None
    assert agents.INTERACTIVE_ONLY["hermes"].strip() != ""


def test_resolve_without_a_system_default_stays_empty(menu, monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "")
    assert agents.resolve("") == ""
    assert configmod.config()["agent"] == ""


def test_resolve_ignores_a_default_outside_the_roster(menu, monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "ghost")
    assert agents.resolve("") == ""
    assert configmod.config()["agent"] == ""


# -------------------------------------------------------------------- installed


def test_installed_real_binary(monkeypatch, menu, bin_dir):
    binary = bin_dir / "claude"
    binary.write_bytes(b"\x7fELF not really")
    binary.chmod(0o755)
    assert agents.installed("claude") is True


def test_installed_unknown_agent_is_no(menu, bin_dir):
    assert agents.installed("ghost") is False


def test_installed_first_run_stub_is_no(monkeypatch, menu, bin_dir):
    stub = bin_dir / "claude"
    stub.write_text("#!/usr/bin/env bash\nmise use -g claude\nexec claude \"$@\"\n")
    stub.chmod(0o755)
    assert agents.installed("claude") is False


def test_installed_marker_stub_checks_mise(monkeypatch, menu, bin_dir, sandbox):
    marker = bin_dir / "claude"
    marker.write_text(
        "#!/usr/bin/env bash\n"
        "# Written by omarchy-install-claude\n"
        "exec claude \"$@\"\n"
    )
    marker.chmod(0o755)
    home = sandbox / "home"
    monkeypatch.setenv("HOME", str(home))
    # No mise install behind the marker: not installed.
    assert agents.installed("claude") is False
    (home / ".local" / "share" / "mise" / "installs" / "claude-1.0.0").mkdir(parents=True)
    assert agents.installed("claude") is True


def test_installed_other_script_is_yes(monkeypatch, menu, bin_dir):
    script = bin_dir / "claude"
    script.write_text("#!/usr/bin/env node\nconsole.log('hi')\n")
    script.chmod(0o755)
    assert agents.installed("claude") is True


def test_installed_service_agent_uses_its_own_name(monkeypatch, menu, bin_dir):
    binary = bin_dir / "opencode"
    binary.write_bytes(b"\x7fELF not really")
    binary.chmod(0o755)
    assert agents.installed("opencode") is True


# ------------------------------------------------------------------- the catalogue


def test_catalogue_marks_default_selected_installed_and_drivable(
    monkeypatch, menu, bin_dir
):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    binary = bin_dir / "opencode"
    binary.write_bytes(b"\x7fELF not really")
    binary.chmod(0o755)
    rows = agents.catalogue("claude")
    by_id = {row["id"]: row for row in rows}

    assert by_id["opencode"]["default"] is True
    assert by_id["claude"]["default"] is False
    assert by_id["claude"]["selected"] is True
    assert by_id["opencode"]["installed"] is True
    assert by_id["claude"]["installed"] is False
    assert by_id["opencode"]["drivable"] is True
    assert by_id["hermes"]["drivable"] is False
    # Menu order, first-seen.
    assert [row["id"] for row in rows] == ["pi", "opencode", "hermes", "claude"]


def test_catalogue_with_an_empty_setting_adopts(monkeypatch, menu):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(agents, "_installed", lambda agent: True)
    rows = agents.catalogue("")
    assert configmod.config()["agent"] == "opencode"
    by_id = {row["id"]: row for row in rows}
    assert by_id["opencode"]["selected"] is True


def test_catalogue_rows_have_no_asks_field(monkeypatch, menu):
    # The approval feature is gone: no row says whether "Ask before acting"
    # applies, because nothing asks anymore.
    monkeypatch.setattr(agents, "default_agent", lambda: "")
    rows = agents.catalogue("")
    assert rows
    for row in rows:
        assert "asks" not in row, row["id"]


def test_no_approval_table_is_gone():
    # The agents that already acted without asking were the guarded half of
    # the old ask policy; with the policy removed the table has no meaning.
    assert not hasattr(agents, "NO_APPROVAL")


def test_catalogue_without_a_default_selects_nothing(monkeypatch, menu):
    monkeypatch.setattr(agents, "default_agent", lambda: "")
    rows = agents.catalogue("")
    assert not any(row["selected"] for row in rows)


def test_every_headless_template_delivers_the_prompt():
    for agent_id, argv in agents.CAPABILITIES.items():
        assert argv is not None and argv[-1].startswith("{prompt"), agent_id


def test_headless_runs_unattended_with_the_allow_all_flags(menu):
    # One argument only: the unattended flags are the only behavior now.
    checked = 0
    for agent in agents.roster():
        spec = agents.CAPABILITIES.get(agent.id)
        if spec is None:
            continue
        checked += 1
        argv = agents.headless(agent.id)
        flags = agents.ALLOW_ALL.get(agent.id, ())
        if not flags:
            assert argv == spec, agent.id
            continue
        # The bypass flags land before the prompt token (and before the
        # option that owns it), never after it.
        owned = 2 if spec[-1] == "{prompt_file}" and spec[-2].startswith("-") else 1
        assert argv == spec[:-owned] + flags + spec[-owned:], agent.id
    assert checked > 0


def test_headless_takes_one_argument():
    import inspect

    assert list(inspect.signature(agents.headless).parameters) == ["agent_id"]


@pytest.mark.parametrize("agent_id", sorted(agents.CAPABILITIES))
def test_allow_all_flags_never_split_an_option_from_its_value(monkeypatch, agent_id):
    # Not every adapter is in the fixture menu (muse is not), so build the
    # row from the table itself.
    spec = agents.CAPABILITIES[agent_id]
    monkeypatch.setattr(
        agents, "get", lambda wanted: agents.Agent(id=agent_id, name=agent_id, headless=spec)
    )
    argv = agents.headless(agent_id)
    if "{prompt_file}" in spec:
        option = spec[spec.index("{prompt_file}") - 1]
        if option.startswith("-"):
            assert argv[argv.index("{prompt_file}") - 1] == option, argv
    flags = agents.ALLOW_ALL.get(agent_id, ())
    assert set(flags) <= set(argv)


def test_muse_keeps_prompt_file_next_to_its_path(monkeypatch):
    monkeypatch.setattr(
        agents, "get",
        lambda wanted: agents.Agent(id="muse", name="Muse", headless=agents.CAPABILITIES["muse"]),
    )
    assert agents.headless("muse") == (
        "muse", "exec", "--approval-mode", "never", "--prompt-file", "{prompt_file}",
    )



# ------------------------------------------------- the live Omarchy agreement

OMARCHY_SHARE = Path("/usr/share/omarchy")
LIVE_MENU = OMARCHY_SHARE / "default" / "omarchy" / "omarchy-menu.jsonc"
LIVE_LAUNCHER = OMARCHY_SHARE / "bin" / "omarchy-agent"


def _launcher_ids() -> set[str]:
    """The agent names Omarchy's own launcher knows, from its case labels.

    `omarchy-agent` is the machine's authority on which agents exist and how
    each is launched; this reads only the labels, never runs it.
    """
    text = LIVE_LAUNCHER.read_text()
    block = text.split('case "$agent" in', 1)[1].split("esac", 1)[0]
    ids: set[str] = set()
    for line in block.splitlines():
        line = line.strip()
        if ")" not in line or line.startswith("*"):
            continue
        for label in line.split(")", 1)[0].split("|"):
            label = label.strip().strip('"')
            if re.fullmatch(r"[a-z0-9][a-z0-9-]*", label):
                ids.add(label)
    return ids


def _launcher_resume_ids() -> set[str]:
    """The launcher's `resume_supported=true` labels, from its case block.

    Passing `--session` for any agent the launcher does not mark resumable
    makes it exit 2, so this set is the authority on resume capability.
    """
    text = LIVE_LAUNCHER.read_text()
    block = text.split('case "$agent" in', 1)[1].split("esac", 1)[0]
    ids: set[str] = set()
    labels: set[str] = set()
    for line in block.splitlines():
        stripped = line.strip()
        if stripped == "resume_supported=true":
            ids |= labels
            labels = set()
        elif stripped.endswith(")") and not stripped.startswith("*"):
            labels = {part.strip().strip('"') for part in stripped[:-1].split("|")}
    return ids


@pytest.mark.skipif(not LIVE_MENU.exists(), reason="no Omarchy install on this machine")
def test_every_menu_agent_is_drivable_or_reasoned(monkeypatch):
    """A new Omarchy agent must not silently become a grey button.

    Every row is either in the adapter table or in INTERACTIVE_ONLY with a
    written reason, and nothing in either table is an agent Omarchy no longer
    ships (the `gemini` alias died with its CLI). An agent Omarchy retired
    upstream (RETIRED_UPSTREAM) may be present or absent, so the suite passes
    on the releases before and after the retirement.
    """
    monkeypatch.delenv("OMARCHY_PATH", raising=False)
    menu_ids = {a.id for a in agents.roster() if not a.custom}
    implemented = set(agents.CAPABILITIES) | agents._SERVICE
    reasoned = set(agents.INTERACTIVE_ONLY)
    retired = set(agents.RETIRED_UPSTREAM)

    assert not (implemented & reasoned), (
        "an agent cannot be both drivable and interactive-only: "
        f"{sorted(implemented & reasoned)}"
    )
    assert not (retired & (implemented | reasoned)), (
        "a retired agent cannot also be drivable or interactive-only: "
        f"{sorted(retired & (implemented | reasoned))}"
    )
    assert not (menu_ids - implemented - reasoned - retired), (
        "new Omarchy agent(s) missing from agents.py: "
        f"{sorted(menu_ids - implemented - reasoned - retired)}"
    )
    assert not ((implemented | reasoned) - menu_ids), (
        "agents.py lists agents Omarchy no longer ships: "
        f"{sorted((implemented | reasoned) - menu_ids)}"
    )


@pytest.mark.skipif(
    not (LIVE_MENU.exists() and LIVE_LAUNCHER.exists()),
    reason="no Omarchy install on this machine",
)
def test_the_adapter_names_match_omarchys_launcher(monkeypatch):
    """A typo or a retired name in CAPABILITIES is a grey button too."""
    monkeypatch.delenv("OMARCHY_PATH", raising=False)
    launcher = _launcher_ids()
    menu_ids = {a.id for a in agents.roster() if not a.custom}
    assert menu_ids <= launcher, (
        f"menu rows Omarchy's launcher does not know: {sorted(menu_ids - launcher)}"
    )
    assert set(agents.CAPABILITIES) | agents._SERVICE <= launcher, (
        "CAPABILITIES names that omarchy-agent does not launch: "
        f"{sorted((set(agents.CAPABILITIES) | agents._SERVICE) - launcher)}"
    )


def test_resume_supported_is_the_only_decision_point():
    """One table answers "may this agent take --session", for every id."""
    assert agents.resume_supported("opencode") is True
    assert agents.resume_supported("kilo") is True
    assert agents.resume_supported("grok") is False
    assert agents.resume_supported("not-an-agent") is False


@pytest.mark.skipif(
    not LIVE_LAUNCHER.exists(),
    reason="no Omarchy install on this machine",
)
def test_resume_supported_matches_the_live_launcher():
    """The resume table mirrors the launcher's own labels exactly: a name we
    mark resumable that it rejects is an exit 2 on the user's click."""
    assert {name for name, yes in agents.RESUME_SUPPORTED.items() if yes} == _launcher_resume_ids()
