"""The daemon's only link to the voice bench (dev tooling).

The measurement code lives in `tools/voice/bench/`. This module just loads it
from the plugin root and exposes it to the voice path as `daemon.stats`. With
no bench environment set the meter's own gate is off: every call is a no-op,
and nothing in Omi's config, settings card or ctl help knows about it.

The stats reply is a tool-owned verb too: `commands.handle()` falls back to
`verb()` after its normal table, so all reporting stays outside the daemon.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_TOOL_NAME = "_omikomorebi_voice_bench_meter"
_TOOL_PATH = (
    Path(__file__).resolve().parents[3]
    / "tools" / "voice" / "bench" / "meter.py"
)


class _Fallback:
    """Used only if the dev tool is missing from a partial checkout."""

    enabled = False
    ring = 0

    def configure(self, settings: dict | None = None) -> None:
        pass

    def measure(self, name: str, value, **fields) -> None:
        pass

    def sample(self, name: str, value, **fields) -> None:
        pass

    def count(self, name: str, amount: int = 1) -> None:
        pass

    def rss(self, pid: int | None = None) -> None:
        return None

    def summary(self) -> dict:
        return {
            "enabled": False,
            "ring": 0,
            "measures": {},
            "counts": {},
            "lifetime": {},
        }


_CURRENT = _Fallback()
_VERBS: dict = {}


def load():
    """Load the tool meter once; return it as the daemon's `stats` object."""
    global _CURRENT, _VERBS
    try:
        if _TOOL_NAME not in sys.modules:
            spec = importlib.util.spec_from_file_location(_TOOL_NAME, _TOOL_PATH)
            if spec is None or spec.loader is None:
                return _CURRENT
            module = importlib.util.module_from_spec(spec)
            sys.modules[_TOOL_NAME] = module
            spec.loader.exec_module(module)
        else:
            module = sys.modules[_TOOL_NAME]
        _CURRENT = module.Meter()
        _VERBS = dict(module.VERBS)
    except (OSError, ImportError, AttributeError):
        # A runner without tools/ still gets a daemon with no-op calls.
        _CURRENT = _Fallback()
        _VERBS = {}
    return _CURRENT


def meter():
    """The meter the voice path reports to."""
    return _CURRENT


def verb(name: str):
    """A tool-owned verb, or None for anything Omi does not know."""
    return _VERBS.get(name)
