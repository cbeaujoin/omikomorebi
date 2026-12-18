"""Test sandbox: no test may touch the real config, state, or sockets.

`config.config_path()` is evaluated at call time and honours XDG_CONFIG_HOME,
so pointing the XDG variables at a throwaway directory isolates the whole
daemon from the user's live omikomorebi.
"""

import shutil
import sys
import tempfile
from pathlib import Path

import pytest

# The package lives in daemon/, next to tests/.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    root = Path(tempfile.mkdtemp(prefix="omikomorebi-test-"))
    for name in ("config", "state", "run"):
        (root / name).mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(root / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(root / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(root / "run"))
    # The piper voice catalogue scans the data dir; a real XDG_DATA_HOME in the
    # test environment would read the user's installed voices.
    monkeypatch.setenv("XDG_DATA_HOME", str(root / "data"))
    # `~/.agents/skills` is HOME-based, and the daemon links skills on start;
    # a throwaway HOME keeps every test out of the user's real agent setup.
    (root / "home").mkdir()
    monkeypatch.setenv("HOME", str(root / "home"))
    # The settings card's skill status asks `omarchy plugin list`; no test
    # should read the machine's plugin registry.
    from omikomorebi.agent import skills

    monkeypatch.setattr(skills, "_plugin_enabled", lambda plugin_id: False)
    # `omarchy version` runs a script on the user's machine; the release the
    # About card and the agent's context see is fixed for every test.
    from omikomorebi import omarchy

    monkeypatch.setattr(omarchy, "version", lambda: "4.6.0-1")
    # The companion workspace is a real path under HOME by default, and the
    # agent's instruction file is written into it on startup: tests must never
    # write it, so point the default at the sandbox. A test that needs a
    # workspace sets `agent_dir` itself.
    from omikomorebi import config

    monkeypatch.setitem(
        config.DEFAULTS, "agent_dir", str(root / "share" / "omikomorebi" / "agent")
    )
    # The piper default model is a real path under HOME. The voice catalogue
    # scans its folder, so the default points at the sandbox too; a test that
    # cares writes its own model path.
    monkeypatch.setitem(
        config.DEFAULTS["piper"], "model", str(root / "voices" / "sandbox.onnx")
    )
    yield root
    shutil.rmtree(root, ignore_errors=True)


# The system menu, the way the shell serves it: JSONC with a full-line
# comment and a trailing comma the parser has to forgive.
SYSTEM_MENU = """\
{
  // Defaults
  "root": {"label": "Root"},
  "setup": {"label": "Setup"},
  "setup.default": {"label": "Defaults"},
  "setup.default.agent": {"label": "Agent"},
  "setup.default.agent.pi": {"icon": "", "label": "Pi",
                             "action": "omarchy-default-agent pi"},
  "setup.default.agent.opencode": {"icon": "", "label": "OpenCode",
                                   "action": "omarchy-default-agent opencode"},
  "setup.default.agent.hermes": {"icon": "", "label": "Hermes",
                                 "action": "omarchy-default-agent hermes"},
  "setup.default.agent.claude": {"icon": "", "label": "Claude",
                                 "action": "omarchy-default-agent claude"},
  "setup.other": {"label": "Other"},
}
"""


@pytest.fixture
def menu(monkeypatch, sandbox):
    """The system menu under a fake OMARCHY_PATH and an empty user
    extension under the sandbox's config home; both ready to be written."""
    base = sandbox / "omarchy-share"
    system_dir = base / "default" / "omarchy"
    system_dir.mkdir(parents=True)
    system = system_dir / "omarchy-menu.jsonc"
    system.write_text(SYSTEM_MENU)
    monkeypatch.setenv("OMARCHY_PATH", str(base))
    user_dir = sandbox / "config" / "omarchy" / "extensions"
    user_dir.mkdir(parents=True)
    user = user_dir / "omarchy-menu.jsonc"
    user.write_text("{}")
    return system, user
