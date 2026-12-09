"""The companion's skills: Omarchy's, ours, and Mocchi's optional triage.

Omarchy plugins have no dependency mechanism, so this is a discovery layer,
not a resolver. It links the plugin's own skill and any installed skill pack
into ``~/.agents/skills`` — the shared directory OpenCode and other agents
scan — never copies, never overwrites, and heals its own dangling links on
every start.

Mocchi is the one optional pack: it ships a desktop triage skill. When its
plugin is installed — even disabled, which is the "files only, no bar icon"
state — the skill is linked. When it is missing, the reply contract offers
Settings → Agent → Skills instead of installing anything from a conversation.
The install button opens Omarchy's own ``plugin add`` in a terminal, without
``--yes``: the user reads Omarchy's "only add repos you trust" warning and the
URL, and confirms there. Nothing on the socket can add a third-party plugin
by itself.
"""

from __future__ import annotations

import json
import os
import shlex
import shutil
import subprocess
from pathlib import Path

from .. import config as configmod

# daemon/omikomorebi/agent/skills.py -> the plugin folder.
PLUGIN = Path(__file__).resolve().parents[3]
OURS = PLUGIN / "agent" / "skills" / "omikomorebi"
CTL = PLUGIN / "bin" / "omikomorebi-ctl"
# Omarchy's own way to run a command the user should watch and answer.
TERMINAL = "omarchy-launch-floating-terminal-with-presentation"

OWN = "omikomorebi"
MOCCHI = "mocchi"
MOCCHI_ID = "io.github.signaldirective.mocchi"
MOCCHI_URL = "https://github.com/signaldirective/mocchi.git"
# Omarchy wires these itself; listed for the settings card, never managed
# here. The roster is discovered from its installed tree, so a skill a later
# release adds shows up without an Omi release; the table is the fallback and
# the curated copy.
OMARCHY_COPY: dict[str, tuple[str, str]] = {
    "omarchy": ("Omarchy desktop", "the desktop's own manual: settings, bar, themes, shell"),
    "omarchy-contribute": ("Contribute to Omarchy", "report a bug, suggest a feature, open a PR"),
    "omarchy-diagnose-crash": ("Diagnose a crash", "read a core dump and say why it crashed"),
    "omarchy-make-app": ("Make an app", "a Qt Quick app, built and packaged"),
    "omarchy-make-game": ("Make a game", "a single-file browser game or 3D toy"),
    "omarchy-make-plugin": ("Make a plugin", "a bar widget, popup card or keyboard panel"),
    "omarchy-make-theme": ("Make a theme", "a colors.toml palette and two wallpapers"),
}
OMARCHY_FALLBACK = tuple(OMARCHY_COPY)


# ------------------------------------------------------------------- the paths


def skills_home() -> Path:
    return Path.home() / ".agents" / "skills"


def _config_home() -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME")
    return Path(raw) if raw else Path.home() / ".config"


def _plugins_dir() -> Path:
    return _config_home() / "omarchy" / "plugins"


def link_for(name: str) -> Path:
    return skills_home() / name


def omarchy_skills_dir() -> Path:
    """Omarchy's installed skills tree, under the same root `agents.py` reads."""
    base = Path(os.environ.get("OMARCHY_PATH") or "/usr/share/omarchy")
    return base / "default" / "agents" / "skills"


def omarchy_skills() -> list[str]:
    """The ids Omarchy links into ``~/.agents/skills``, from its own tree.

    A missing tree (an older install, a test sandbox) falls back to the ids
    this release knows, so the card never goes blank.
    """
    root = omarchy_skills_dir()
    try:
        found = {
            entry.name
            for entry in root.iterdir()
            if entry.is_dir() and (entry / "SKILL.md").is_file()
        }
    except OSError:
        found = set()
    if not found:
        return list(OMARCHY_FALLBACK)
    known = [name for name in OMARCHY_FALLBACK if name in found]
    extra = sorted(found.difference(OMARCHY_FALLBACK))
    return known + extra


def _omarchy_label(name: str) -> tuple[str, str]:
    """The card's label and note for a native skill; new ids stay readable."""
    if name in OMARCHY_COPY:
        return OMARCHY_COPY[name]
    words = name.split("-")
    if words and words[0] == "omarchy":
        words = words[1:]
    label = " ".join(words).strip().capitalize() or "Omarchy skill"
    return label, "Omarchy skill"


# ----------------------------------------------------------------- the plugins


def installed_plugins() -> dict[str, Path]:
    """The git checkouts Omarchy has, by manifest id (broken ones skipped)."""
    found: dict[str, Path] = {}
    root = _plugins_dir()
    try:
        entries = list(root.iterdir())
    except OSError:
        return found
    for entry in entries:
        if not entry.is_dir():
            continue
        try:
            manifest = json.loads((entry / "manifest.json").read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(manifest, dict):
            continue
        plugin_id = str(manifest.get("id") or "")
        if plugin_id:
            found[plugin_id] = entry
    return found


def mocchi_plugin() -> Path | None:
    return installed_plugins().get(MOCCHI_ID)


def _mocchi_skill(plugin: Path) -> Path:
    return plugin / "skills" / MOCCHI / "SKILL.md"


# ---------------------------------------------------------------- the links


def _readlink(path: Path) -> str:
    try:
        return os.readlink(path)
    except OSError:
        return ""


def _managed_target(raw: str) -> bool:
    """A dead link we may repair: it points into a plugin checkout."""
    return raw.startswith(str(PLUGIN)) or "/omarchy/plugins/" in raw


def _same_skill_copy(raw: str, name: str) -> bool:
    """A live link to another copy of this same skill (repo vs install).

    External plugins end in `<name>/skills/<name>`; ours lives under the
    agent umbrella, `<name>/agent/skills/<name>`. Both are copies of the same
    skill, so a link to either is ours to repoint at the running checkout.
    """
    path = Path(raw)
    if path.name != name or path.parent.name != "skills":
        return False
    owner = path.parent.parent
    return name in owner.name or (
        owner.name == "agent" and name in owner.parent.name
    )


def _ensure_link(name: str, target: Path) -> str | None:
    """Link `name` at `target`; never replace a real folder or someone else."""
    if not target.exists():
        return f"{target} is missing"
    link = link_for(name)
    if link.is_symlink():
        if link.resolve() == target.resolve():
            return None
        raw = _readlink(link)
        if (not link.exists() and _managed_target(raw)) or _same_skill_copy(raw, name):
            link.unlink()
            link.symlink_to(target)
            return None
        return f"{link} already points at {raw or 'nowhere'}; leaving it alone"
    if link.exists():
        return f"{link} is a real folder; leaving it alone"
    try:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(target)
    except OSError as error:
        return f"cannot link {link}: {error}"
    return None


def _heal_dead(name: str) -> None:
    """Remove our own dangling link after a plugin checkout was removed."""
    link = link_for(name)
    if not link.is_symlink() or link.exists():
        return
    if _managed_target(_readlink(link)):
        try:
            link.unlink()
        except OSError:
            pass


# -------------------------------------------------------------------- the verbs


def heal(enabled: bool | None = None) -> dict:
    """Create and repair the links, unless the user turned skills off."""
    if enabled is None:
        enabled = str(configmod.config().get("skills") or "off") != "off"
    problems: list[str] = []
    linked: list[str] = []
    _heal_dead(MOCCHI)
    if not enabled:
        return {"ok": True, "linked": linked, "problems": problems}
    problem = _ensure_link(OWN, OURS)
    if problem:
        problems.append(problem)
    else:
        linked.append(OWN)
    plugin = mocchi_plugin()
    if plugin is not None and _mocchi_skill(plugin).exists():
        problem = _ensure_link(MOCCHI, plugin / "skills" / MOCCHI)
        if problem:
            problems.append(problem)
        else:
            linked.append(MOCCHI)
    return {"ok": not problems, "linked": linked, "problems": problems}


def _plugin_enabled(plugin_id: str) -> bool | None:
    try:
        result = subprocess.run(
            ["omarchy", "plugin", "list", "--json"],
            capture_output=True,
            text=True,
            timeout=5,
        )
        rows = json.loads(result.stdout or "[]")
    except (OSError, ValueError, subprocess.SubprocessError):
        return None
    for row in rows if isinstance(rows, list) else []:
        if isinstance(row, dict) and str(row.get("id") or "") == plugin_id:
            return bool(row.get("enabled"))
    return False


def _row(name: str, label: str, target: Path | None, *, managed: bool,
         installed: bool, note: str = "") -> dict:
    link = link_for(name)
    link_target = _readlink(link) if link.is_symlink() else ""
    return {
        "id": name,
        "label": label,
        "managed": managed,
        "installed": installed,
        "linked": bool(link_target) and link.exists(),
        "link": str(link),
        "linkTarget": link_target,
        "path": str(target) if target else "",
        "note": note,
    }


def status() -> dict:
    rows = [
        _row(OWN, "Omikomorebi", OURS, managed=True, installed=OURS.exists(),
             note="what the companion is and how to drive it"),
    ]
    for name in omarchy_skills():
        link = link_for(name)
        label, note = _omarchy_label(name)
        rows.append(
            _row(name, label, link if link.exists() else None, managed=False,
                 installed=link.exists(), note=note)
        )
    plugin = mocchi_plugin()
    mocchi_skill = _mocchi_skill(plugin) if plugin else None
    installed = bool(plugin and mocchi_skill and mocchi_skill.exists())
    enabled = _plugin_enabled(MOCCHI_ID) if plugin else False
    note = "desktop triage; files only, no bar icon"
    if enabled:
        note = "desktop triage; installed and enabled (its bar icon is on)"
    if not plugin:
        note = "desktop triage; not installed"
    rows.append(
        _row(MOCCHI, "Mocchi triage", plugin / "skills" / MOCCHI if installed else None,
             managed=True, installed=installed, note=note)
    )
    row = rows[-1]
    row["enabled"] = bool(enabled)
    row["plugin"] = str(plugin) if plugin else ""
    return {"ok": True, "skills": rows, "home": str(skills_home()),
            "lines": _summary(rows, skills_home())}


def link(name: str) -> dict:
    """Link one managed skill, the same way startup would."""
    if name == OWN:
        target = OURS
    elif name == MOCCHI:
        plugin = mocchi_plugin()
        if plugin is None or not _mocchi_skill(plugin).exists():
            return {"ok": False, "error": "Mocchi is not installed"}
        target = plugin / "skills" / MOCCHI
    else:
        return {"ok": False, "error": f"{name!r} is not a skill this plugin manages"}
    problem = _ensure_link(name, target)
    if problem:
        return {"ok": False, "error": problem}
    return {"ok": True, "linked": str(link_for(name)), "target": str(target),
            "note": f"linked {name} -> {target}"}


def unlink(name: str) -> dict:
    """Remove only a link this plugin made; never a folder or a foreign link."""
    link = link_for(name)
    if not link.is_symlink():
        return {"ok": False, "error": f"{link} is not a link"}
    raw = _readlink(link)
    ours = (name == OWN and raw.startswith(str(PLUGIN))) or (
        name == MOCCHI and "/omarchy/plugins/" in raw
    )
    if not ours:
        return {"ok": False, "error": f"{link} was not linked by this plugin"}
    try:
        link.unlink()
    except OSError as error:
        return {"ok": False, "error": str(error)}
    return {"ok": True, "unlinked": str(link)}


def install_mocchi() -> dict:
    """Link Mocchi's skill; when it is missing, let the user add it in a terminal.

    Mocchi is a third-party repo cloned at whatever its default branch holds,
    and its skill is then read by every agent on the machine. That is the
    user's call, made where Omarchy asks for it: `plugin add` without
    `--yes` shows the trust warning and the URL and waits for a yes, and
    asks whether to enable the widget (no keeps it files-only). Once it is
    added, the same terminal links the skill.
    """
    plugin = mocchi_plugin()
    if plugin is None:
        if shutil.which("omarchy") is None or shutil.which(TERMINAL) is None:
            return {"ok": False, "error": "the omarchy commands are not on PATH"}
        command = (
            f"omarchy plugin add {shlex.quote(MOCCHI_URL)}"
            f" && {shlex.quote(str(CTL))} skills link {MOCCHI}"
        )
        try:
            subprocess.Popen(
                [TERMINAL, command],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                start_new_session=True,
            )
        except OSError as error:
            return {"ok": False, "error": f"cannot open a terminal: {error}"}
        return {"ok": True, "installed": False, "pending": True,
                "note": "confirm in the terminal: Omarchy shows the repo and asks"
                        " first; answer no to enabling to keep it files-only"}
    if not _mocchi_skill(plugin).exists():
        return {"ok": False, "error": f"{plugin} has no skills/mocchi/SKILL.md"}
    problem = _ensure_link(MOCCHI, plugin / "skills" / MOCCHI)
    if problem:
        return {"ok": False, "error": problem}
    return {"ok": True, "installed": True, "linked": str(link_for(MOCCHI)),
            "plugin": str(plugin), "enabled": bool(_plugin_enabled(MOCCHI_ID))}


# ------------------------------------------------------------ the reply contract


def context(enabled: bool | None = None) -> str:
    """The "Desktop help and skills" block, or "" when skills are off.

    `enabled` mirrors the `skills` setting when the caller already knows it;
    left as None it reads the setting itself. Called once per turn, so it only
    reads the filesystem; the slow `omarchy plugin list` belongs in
    `status()`, for the settings card.
    """
    if enabled is None:
        enabled = str(configmod.config().get("skills") or "off") != "off"
    if not enabled:
        return ""
    home = skills_home()
    lines = [
        "## Desktop help and skills",
        "",
        "This is about tool use; the reply format above still applies.",
    ]
    present = [name for name in omarchy_skills() if (home / name).exists()]
    if present:
        lines.append(
            "Omarchy installed the " + ", ".join(f"`{name}`" for name in present)
            + " skill(s) with the system. If your agent lists skills, use them"
            " by name; otherwise read `<skill>/SKILL.md` before answering."
        )
        lines.append(
            "For a new theme, plugin, app or game, read and follow the matching"
            " `omarchy-make-*` skill instead of improvising."
        )
    ours = home / OWN
    if ours.exists():
        lines.append(
            f"The companion's own skill is `{OWN}` ({ours}/SKILL.md): what it can"
            " do, its CLI, and where its settings live."
        )

    plugin = mocchi_plugin()
    link = home / MOCCHI
    if plugin is not None and link.exists():
        lines.append(
            f"Mocchi's triage skill is available at {link}/SKILL.md. Use it for"
            ' "my computer is doing X" when the `omarchy` and `diagnose-crash`'
            " skills do not carry the answer."
        )
    else:
        lines.append(
            "Mocchi's triage skill is not installed. Only when the user asks for"
            " help diagnosing or reporting a desktop problem — never as a"
            " footer, never twice in a conversation — offer it once: \"I can add"
            " Mocchi's triage skill; it is files only, no bar icon, and Settings"
            " has the button.\" If they want it, open the tab with"
            " `omikomorebi-ctl settings agent` and let them press Install."
            " Do not install it yourself, and do not repeat the offer if they"
            " decline."
        )
    lines.append(
        "When the user asks to change a setting, you may open its tab:"
        " `omikomorebi-ctl settings <look|behavior|voice|media|agent|animations"
        "|about>`."
    )
    return "\n".join(lines)


def _summary(rows: list[dict], home: Path) -> list[str]:
    lines = [f"skills in {home}"]
    for row in rows:
        if row["linked"]:
            state = "linked"
        elif row["installed"]:
            state = "not linked"
        elif row["id"] == MOCCHI:
            state = "not installed"
        else:
            state = "missing"
        extra = ""
        if row["id"] == MOCCHI and row["installed"]:
            extra = " (enabled)" if row.get("enabled") else " (files only)"
        lines.append(f"  {row['id']:<14} {state}{extra}")
    return lines


def summary_lines() -> list[str]:
    """The ctl's human output."""
    return _summary(status()["skills"], skills_home())
