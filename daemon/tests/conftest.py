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
    # The companion workspace is a real path under HOME by default. Tests that
    # apply the permission policy must never write it; point the default at
    # the sandbox. A test that needs a workspace sets `agent_dir` itself.
    from omikomorebi import config

    monkeypatch.setitem(
        config.DEFAULTS, "agent_dir", str(root / "share" / "omikomorebi" / "agent")
    )
    yield root
    shutil.rmtree(root, ignore_errors=True)
