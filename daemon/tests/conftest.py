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
    # The companion workspace is a real path under HOME by default. Tests that
    # apply the permission policy must never write it; point the default at
    # the sandbox. A test that needs a workspace sets `agent_dir` itself.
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
