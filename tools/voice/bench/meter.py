"""Voice-path bench probe: bounded timings, RSS samples and counters.

This is development tooling, not an Omi feature. The daemon only knows about
the tiny loader in `daemon/omikomorebi/voice/probe.py`; everything here is optional
and is never started unless `OMIKOMOREBI_VOICE_BENCH` is set in the daemon's
environment.

The voice path is latency-sensitive: a disabled meter is a single `if not
self.enabled` per call, with no config read, no file read and no lock held
across I/O. `/proc` is read only when the operator asks for the stats, and at
the two worker lifecycle edges that prove an unload happened; never per span.

Enable for a development daemon:

    systemctl --user set-environment OMIKOMOREBI_VOICE_BENCH=1
    systemctl --user restart omikomorebi
    tools/voice/bench/stats.py            # or: mise run voice:bench:read
"""

from __future__ import annotations

import os
import threading
import time
from collections import deque

RING_MIN = 16
RING_MAX = 1024
RING_DEFAULT = 256
ENABLE_ENV = "OMIKOMOREBI_VOICE_BENCH"
RING_ENV = "OMIKOMOREBI_VOICE_BENCH_RING"


def enabled() -> bool:
    """The dev gate: an environment variable, never a user setting."""
    return os.environ.get(ENABLE_ENV, "").strip().lower() not in (
        "",
        "0",
        "false",
        "off",
        "no",
    )


def rss_mib(pid: int | None = None) -> float | None:
    """The resident set of `pid` (this process when None) in MiB, or None."""
    path = f"/proc/{pid}/status" if pid else "/proc/self/status"
    try:
        with open(path, "r", encoding="utf-8") as handle:
            for line in handle:
                if line.startswith("VmRSS:"):
                    return round(int(line.split()[1]) / 1024.0, 1)
    except (OSError, ValueError, IndexError):
        return None
    return None


class Meter:
    """A bounded record of the last `ring` samples, plus lifetime counters."""

    def __init__(self) -> None:
        self.enabled = False
        self.ring = RING_DEFAULT
        self._records: deque[dict] = deque(maxlen=RING_DEFAULT)
        self._counts: dict[str, int] = {}
        self._lifetime: dict[str, int] = {}
        # Held only for O(1) deque/dict work; a reader copies the ring under it
        # and sorts outside, so no caller ever waits on a long operation.
        self._lock = threading.Lock()

    # ------------------------------------------------------------------ gate

    def configure(self, settings: dict | None = None) -> None:
        """Refresh the gate. `settings` is accepted but never read.

        The daemon calls this in `start()` and on every `_apply_config`, so
        the flag is cached here and no span ever asks config whether it may
        record. Keeping it in the tool means Omi's settings schema and the
        settings card stay untouched.
        """
        self.enabled = enabled()
        try:
            ring = int(os.environ.get(RING_ENV, RING_DEFAULT))
        except (TypeError, ValueError, OverflowError):
            ring = RING_DEFAULT
        ring = max(RING_MIN, min(RING_MAX, ring))
        if ring != self.ring:
            with self._lock:
                self._records = deque(self._records, maxlen=ring)
                self.ring = ring

    def clear(self) -> None:
        """Forget every sample and counter (a fresh daemon, or a test)."""
        with self._lock:
            self._records.clear()
            self._counts.clear()
            self._lifetime.clear()

    # --------------------------------------------------------------- writing

    def measure(self, name: str, value, **fields) -> None:
        """Append one numeric sample; a no-op while disabled."""
        if not self.enabled or value is None:
            return
        try:
            value = float(value)
        except (TypeError, ValueError):
            return
        record = {"name": str(name), "at": time.time(), "value": value}
        if fields:
            record["fields"] = fields
        with self._lock:
            self._records.append(record)
            self._lifetime[name] = self._lifetime.get(name, 0) + 1

    def sample(self, name: str, value, **fields) -> None:
        """A named gauge (RSS, a count); stored like a measure."""
        self.measure(name, value, **fields)

    def rss(self, pid: int | None = None) -> float | None:
        """A /proc read, but only while the gate is on."""
        return rss_mib(pid) if self.enabled else None

    def count(self, name: str, amount: int = 1) -> None:
        """A lifetime counter (accepts, drops, failures); a no-op while off."""
        if not self.enabled:
            return
        try:
            amount = int(amount)
        except (TypeError, ValueError):
            return
        with self._lock:
            self._counts[name] = self._counts.get(name, 0) + amount

    # ---------------------------------------------------------------- reading

    def summary(self) -> dict:
        """The last `ring` samples grouped by name, plus lifetime counters."""
        with self._lock:
            records = list(self._records)
            counts = dict(self._counts)
            lifetime = dict(self._lifetime)
        grouped: dict[str, list[float]] = {}
        last: dict[str, float] = {}
        last_fields: dict[str, dict] = {}
        for record in records:
            name = record["name"]
            grouped.setdefault(name, []).append(record["value"])
            last[name] = record["value"]
            last_fields[name] = record.get("fields") or {}
        measures = {}
        for name, values in grouped.items():
            ordered = sorted(values)
            middle = len(ordered) // 2
            median = (
                ordered[middle]
                if len(ordered) % 2
                else (ordered[middle - 1] + ordered[middle]) / 2.0
            )
            measures[name] = {
                "samples": len(ordered),
                "last": round(last[name], 3),
                "min": round(ordered[0], 3),
                "max": round(ordered[-1], 3),
                "median": round(median, 3),
                "total": round(sum(ordered), 3),
                # The context of the newest sample (a chunk's seq, an unload's
                # phase): cheap to keep and what makes one row readable.
                "fields": last_fields.get(name) or {},
            }
        return {
            "enabled": self.enabled,
            "ring": self.ring,
            "measures": measures,
            "counts": counts,
            "lifetime": lifetime,
        }


def voice_stats(daemon, message: dict) -> dict:
    """A read-only report: never ticks the ear, never spawns a worker.

    The daemon dispatches `voice-stats` to this tool-owned verb when the bench
    probe is loaded. Provider health and RSS are read once, now, so the reply
    says what is resident at the moment the operator asks.
    """
    from omikomorebi import config as configmod
    from omikomorebi.voice.providers import PROVIDERS, kokoro, pocket

    settings = configmod.config()
    workers = {}
    for name, pid in (
        ("kokoro", kokoro.worker_pid()),
        ("pocket", pocket.worker_pid()),
        ("wake", daemon.wake.worker_pid()),
    ):
        if pid:
            workers[name] = {"pid": pid, "mib": rss_mib(pid)}
    return {
        "ok": True,
        "tts": settings.get("tts"),
        "providers": {
            name: module.health() for name, module in PROVIDERS.items()
        },
        "rss": {"daemon": rss_mib(), "workers": workers},
        "stats": daemon.stats.summary(),
    }


# The daemon's tiny dispatch hook only ever sees this table.
VERBS = {"voice-stats": voice_stats}
