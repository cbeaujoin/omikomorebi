"""Sandboxes for the bench tool: no live config, sockets, mic or workers.

The tool modules are loaded from their paths (not as installed packages) so
the tests exercise exactly the files the daemon's loader imports.
"""

import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[4]
sys.path.insert(0, str(ROOT / "daemon"))


def load(name: str, filename: str):
    path = ROOT / "tools" / "voice" / "bench" / filename
    spec = importlib.util.spec_from_file_location(name, path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


@pytest.fixture(scope="session")
def bench():
    return load("omi_voice_bench_meter_test", "meter.py")


@pytest.fixture(scope="session")
def stats_cli():
    return load("omi_voice_bench_stats_test", "stats.py")


@pytest.fixture(autouse=True)
def sandbox(monkeypatch):
    root = Path(tempfile.mkdtemp(prefix="omikomorebi-bench-test-"))
    for name in ("config", "state", "run", "data", "home"):
        (root / name).mkdir()
    monkeypatch.setenv("XDG_CONFIG_HOME", str(root / "config"))
    monkeypatch.setenv("XDG_STATE_HOME", str(root / "state"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", str(root / "run"))
    monkeypatch.setenv("XDG_DATA_HOME", str(root / "data"))
    monkeypatch.setenv("HOME", str(root / "home"))
    # Off by default: a test that needs counters sets the env explicitly.
    monkeypatch.delenv("OMIKOMOREBI_VOICE_BENCH", raising=False)
    monkeypatch.delenv("OMIKOMOREBI_VOICE_BENCH_RING", raising=False)
    yield root
    shutil.rmtree(root, ignore_errors=True)
