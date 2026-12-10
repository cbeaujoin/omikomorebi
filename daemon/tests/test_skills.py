"""The skill links: ours, Omarchy's (read-only), and Mocchi's optional pack.

HOME is the sandbox here because `~/.agents/skills` is not XDG-based; the
plugin checkouts live under the sandbox's XDG config home. No test runs
`omarchy` or touches the machine.
"""

import json
import os
from pathlib import Path

import pytest

from omikomorebi import config as configmod
from omikomorebi.agent import agentchat, skills


@pytest.fixture(autouse=True)
def no_system(monkeypatch):
    """No real `omarchy plugin list`, no real plugin install."""
    monkeypatch.setattr(skills.shutil, "which", lambda name: None)
    monkeypatch.setattr(skills, "_plugin_enabled", lambda plugin_id: False)


@pytest.fixture
def home(sandbox, monkeypatch):
    home = sandbox / "home"
    (home / ".agents" / "skills").mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    return home


def _install_mocchi(plugin: Path, *, enabled: bool = False) -> Path:
    plugin.mkdir(parents=True, exist_ok=True)
    (plugin / "manifest.json").write_text(json.dumps({
        "id": skills.MOCCHI_ID,
        "name": "Mocchi",
        "version": "1.1.0",
        "kinds": ["bar-widget"],
        "entryPoints": {"barWidget": "BarWidget.qml"},
    }))
    skill = plugin / "skills" / "mocchi"
    skill.mkdir(parents=True)
    (skill / "SKILL.md").write_text("---\nname: Mocchi\n---\n")
    return plugin


def _mocchi_plugin() -> Path:
    return skills._plugins_dir() / skills.MOCCHI_ID


def test_heal_links_our_own_skill(home):
    result = skills.heal(True)
    assert result["ok"] is True
    link = home / ".agents" / "skills" / "omikomorebi"
    assert link.is_symlink()
    assert link.resolve() == skills.OURS.resolve()
    # A second heal is a no-op, not a replacement.
    assert skills.heal(True)["linked"] == ["omikomorebi"]


def test_heal_links_mocchi_when_its_checkout_is_present(home):
    _install_mocchi(_mocchi_plugin())
    result = skills.heal(True)
    assert result["ok"] is True
    assert "mocchi" in result["linked"]
    link = home / ".agents" / "skills" / "mocchi"
    assert link.is_symlink()
    assert link.resolve() == (_mocchi_plugin() / "skills" / "mocchi").resolve()


def test_heal_respects_the_off_setting(home):
    configmod.update({"skills": "off"})
    result = skills.heal()
    assert result["linked"] == []
    assert not (home / ".agents" / "skills" / "omikomorebi").exists()


def test_skills_are_off_until_the_user_opts_in(home):
    assert configmod.config()["skills"] == "off"
    assert skills.heal()["linked"] == []
    assert not (home / ".agents" / "skills" / "omikomorebi").exists()
    assert skills.context() == ""


def test_heal_never_replaces_a_real_folder(home):
    folder = home / ".agents" / "skills" / "omikomorebi"
    folder.mkdir()
    (folder / "mine.md").write_text("mine\n")
    result = skills.heal(True)
    assert result["ok"] is False
    assert "real folder" in result["problems"][0]
    assert (folder / "mine.md").read_text() == "mine\n"


def test_heal_leaves_someone_elses_link(home, sandbox):
    elsewhere = sandbox / "elsewhere"
    elsewhere.mkdir()
    link = home / ".agents" / "skills" / "omikomorebi"
    link.symlink_to(elsewhere)
    result = skills.heal(True)
    assert result["ok"] is False
    assert "leaving it alone" in result["problems"][0]
    assert link.resolve() == elsewhere.resolve()


def test_heal_repoints_a_link_to_another_copy_of_our_skill(home, sandbox):
    """The dev checkout and the installed plugin are both `omikomorebi/agent/skills/…`."""
    other = sandbox / "omikomorebi" / "agent" / "skills" / "omikomorebi"
    other.mkdir(parents=True)
    link = home / ".agents" / "skills" / "omikomorebi"
    link.symlink_to(other)
    result = skills.heal(True)
    assert result["ok"] is True
    assert link.resolve() == skills.OURS.resolve()


def test_heal_removes_our_dead_mocchi_link(home):
    link = home / ".agents" / "skills" / "mocchi"
    link.symlink_to(skills._plugins_dir() / "gone" / "skills" / "mocchi")
    skills.heal(True)
    assert not link.is_symlink()


def test_unlink_removes_only_our_links(home, sandbox):
    skills.heal(True)
    assert skills.unlink("omikomorebi")["ok"] is True
    assert not (home / ".agents" / "skills" / "omikomorebi").is_symlink()

    elsewhere = sandbox / "elsewhere"
    elsewhere.mkdir()
    link = home / ".agents" / "skills" / "mocchi"
    link.symlink_to(elsewhere)
    assert skills.unlink("mocchi")["ok"] is False
    assert link.is_symlink()


def test_link_verb_links_an_installed_mocchi(home):
    _install_mocchi(_mocchi_plugin())
    result = skills.link("mocchi")
    assert result["ok"] is True
    assert (home / ".agents" / "skills" / "mocchi").resolve() == (
        _mocchi_plugin() / "skills" / "mocchi"
    ).resolve()
    assert skills.link("ghost")["ok"] is False


SEVEN = [
    "omarchy",
    "omarchy-contribute",
    "omarchy-diagnose-crash",
    "omarchy-make-app",
    "omarchy-make-game",
    "omarchy-make-plugin",
    "omarchy-make-theme",
]


@pytest.fixture
def omarchy_tree(tmp_path, monkeypatch):
    """A stand-in for `/usr/share/omarchy`'s skills tree: the seven, one
    unknown skill, and a directory that is not a skill."""
    share = tmp_path / "omarchy"
    root = share / "default" / "agents" / "skills"
    for name in SEVEN + ["omarchy-make-noise"]:
        (root / name).mkdir(parents=True)
        (root / name / "SKILL.md").write_text(
            "---\nname: " + name + "\n---\n", encoding="utf-8"
        )
    (root / "not-a-skill").mkdir()
    monkeypatch.setenv("OMARCHY_PATH", str(share))
    return root


def test_native_roster_is_discovered(home, omarchy_tree):
    rows = skills.status()["skills"]
    ids = [row["id"] for row in rows if row["id"].startswith("omarchy")]
    assert ids == SEVEN + ["omarchy-make-noise"]
    by_id = {row["id"]: row for row in rows}
    assert by_id["omarchy-make-theme"]["label"] == "Make a theme"
    assert by_id["omarchy-make-theme"]["note"] == (
        "a colors.toml palette and two wallpapers"
    )
    assert by_id["omarchy-make-theme"]["managed"] is False
    assert by_id["omarchy-make-noise"]["label"] == "Make noise"
    assert by_id["omarchy-make-noise"]["note"] == "Omarchy skill"


def test_roster_falls_back_when_the_tree_is_absent(home, tmp_path, monkeypatch):
    monkeypatch.setenv("OMARCHY_PATH", str(tmp_path / "absent"))
    assert skills.omarchy_skills() == list(skills.OMARCHY_FALLBACK)


def test_context_names_the_discovered_skills(home, omarchy_tree):
    (home / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
    for name in SEVEN + ["omarchy-make-noise"]:
        os.symlink(omarchy_tree / name, home / ".agents" / "skills" / name)
    text = skills.context(True)
    assert "omarchy-make-theme" in text
    assert "omarchy-make-noise" in text
    assert "diagnose-crash " not in text


def test_status_names_the_four_tiers(home, omarchy_tree):
    _install_mocchi(_mocchi_plugin())
    skills.heal(True)
    (home / ".agents" / "skills").mkdir(parents=True, exist_ok=True)
    os.symlink(
        omarchy_tree / "omarchy-make-theme",
        home / ".agents" / "skills" / "omarchy-make-theme",
    )
    info = skills.status()
    by_id = {row["id"]: row for row in info["skills"]}
    assert by_id["omikomorebi"]["managed"] is True
    assert by_id["omikomorebi"]["linked"] is True
    assert by_id["mocchi"]["installed"] is True
    assert by_id["mocchi"]["linked"] is True
    assert by_id["mocchi"]["enabled"] is False
    assert by_id["omarchy"]["managed"] is False
    assert by_id["omarchy-make-theme"]["linked"] is True
    assert info["lines"][0].startswith("skills in ")


def _fake_terminal(monkeypatch, *, fail: bool = False):
    opened = []

    def popen(argv, **kwargs):
        if fail:
            raise OSError("no terminal")
        opened.append(list(argv))

    monkeypatch.setattr(skills.shutil, "which", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(skills.subprocess, "Popen", popen)
    return opened


def test_install_mocchi_asks_the_user_in_a_terminal(home, monkeypatch):
    opened = _fake_terminal(monkeypatch)
    result = skills.install_mocchi()
    assert result["ok"] is True and result["pending"] is True
    assert result["installed"] is False
    assert opened[0][0] == skills.TERMINAL
    command = opened[0][1]
    # Omarchy's own trust warning and confirmation: never --yes, never --enable.
    assert command.startswith(f"omarchy plugin add {skills.MOCCHI_URL} && ")
    assert "--yes" not in command and "--enable" not in command
    assert command.endswith(" skills link mocchi")
    # Nothing is linked until the user has said yes in that terminal.
    assert not (home / ".agents" / "skills" / "mocchi").exists()


def test_install_mocchi_links_an_already_added_checkout(home, monkeypatch):
    opened = _fake_terminal(monkeypatch)
    _install_mocchi(_mocchi_plugin())
    result = skills.install_mocchi()
    assert result["ok"] is True and result["installed"] is True
    assert opened == []
    assert (home / ".agents" / "skills" / "mocchi").is_symlink()
    assert result["enabled"] is False


def test_install_mocchi_reports_a_terminal_that_will_not_open(home, monkeypatch):
    _fake_terminal(monkeypatch, fail=True)
    result = skills.install_mocchi()
    assert result["ok"] is False
    assert "no terminal" in result["error"]


def test_install_mocchi_requires_the_omarchy_command(home):
    result = skills.install_mocchi()
    assert result["ok"] is False
    assert "omarchy" in result["error"]


def test_context_offers_mocchi_only_when_it_is_missing(home):
    configmod.update({"skills": "auto"})
    block = skills.context()
    assert "Mocchi's triage skill is not installed" in block
    assert "omikomorebi-ctl settings agent" in block
    assert "Do not install it yourself" in block

    _install_mocchi(_mocchi_plugin())
    skills.heal(True)
    block = skills.context(True)
    assert "Mocchi's triage skill is available at" in block
    assert "not installed" not in block


def test_context_lists_the_omarchy_skills_that_exist(home):
    link = home / ".agents" / "skills" / "omarchy"
    link.symlink_to("/usr/share/omarchy/default/agents/skills/omarchy")
    block = skills.context(True)
    assert "`omarchy`" in block
    assert "`mocchi`" not in block  # not installed


def test_context_is_empty_when_skills_are_off(home):
    configmod.update({"skills": "off"})
    assert skills.context() == ""


def test_instructions_carry_the_skills_block(home):
    configmod.update({"skills": "auto"})
    text = agentchat.instructions()
    assert "## Desktop help and skills" in text
    assert "{{skills}}" not in text
    assert "{{character}}" not in text

    configmod.update({"skills": "off"})
    assert "## Desktop help and skills" not in agentchat.instructions()
