"""The bench meter itself: bounded, off by default, and read-only when asked."""

import json

from omikomorebi import commands
from omikomorebi.voice import probe


def test_a_meter_is_a_no_op_until_enabled(bench):
    meter = bench.Meter()
    meter.measure("wake.decision", 0.2)
    meter.count("wake.accept")
    summary = meter.summary()
    assert summary["enabled"] is False
    assert summary["measures"] == {}
    assert summary["counts"] == {}


def test_the_environment_gate_and_ring(bench, monkeypatch):
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH_RING", "16")
    meter = bench.Meter()
    meter.configure()  # no config read: the gate is tool-owned
    for value in range(100):
        meter.measure("speak.synth", value / 100.0)
    summary = meter.summary()
    assert summary["enabled"] is True
    assert summary["ring"] == 16
    synth = summary["measures"]["speak.synth"]
    assert synth["samples"] == 16
    assert synth["last"] == 0.99
    assert synth["max"] == 0.99
    # The ring is bounded; the lifetime count is not.
    assert summary["lifetime"]["speak.synth"] == 100


def test_a_ring_change_keeps_the_newest_samples(bench, monkeypatch):
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH_RING", "32")
    meter = bench.Meter()
    meter.configure()
    for value in range(32):
        meter.measure("x", float(value))
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH_RING", "16")
    meter.configure()
    summary = meter.summary()["measures"]["x"]
    assert summary["samples"] == 16
    assert summary["min"] == 16.0
    assert summary["max"] == 31.0


def test_an_out_of_range_or_non_finite_ring_is_clamped(bench, monkeypatch):
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH_RING", "inf")
    meter = bench.Meter()
    meter.configure()
    assert meter.summary()["ring"] == bench.RING_DEFAULT
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH_RING", "5000")
    meter.configure()
    assert meter.summary()["ring"] == bench.RING_MAX


def test_median_and_last_fields(bench, monkeypatch):
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = bench.Meter()
    meter.configure()
    for value in (1.0, 2.0, 3.0, 4.0):
        meter.measure("x", value)
    meter.measure("x", 5.0, seq=7, ok=True)
    summary = meter.summary()["measures"]["x"]
    assert summary["median"] == 3.0
    assert summary["fields"] == {"seq": 7, "ok": True}


def test_rss_is_read_only_when_enabled(bench, monkeypatch):
    meter = bench.Meter()
    assert meter.rss() is None
    assert bench.rss_mib(999999999) is None
    value = bench.rss_mib()
    assert value is not None and value > 0
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter.configure()
    assert meter.rss() == value


def test_voice_stats_is_a_tool_owned_read_only_verb(bench, monkeypatch):
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = bench.Meter()
    meter.configure()
    meter.measure("speak.ttfa", 0.5)
    meter.count("wake.accept")

    class Wake:
        def worker_pid(self):
            return None

        def tick(self):
            raise AssertionError("voice-stats must not tick the ear")

    class Daemon:
        stats = meter
        wake = Wake()

    reply = bench.voice_stats(Daemon(), {})
    assert reply["ok"] is True
    assert reply["tts"] == "off"
    assert set(reply["providers"]) == {"piper", "kokoro", "pocket"}
    assert reply["stats"]["measures"]["speak.ttfa"]["samples"] == 1
    assert reply["stats"]["counts"]["wake.accept"] == 1
    assert reply["rss"]["daemon"] and reply["rss"]["daemon"] > 0
    assert reply["rss"]["workers"] == {}
    assert bench.VERBS["voice-stats"] is bench.voice_stats


def test_live_rss_includes_every_resident_worker(bench, monkeypatch):
    from omikomorebi.voice.providers import kokoro, pocket

    pids = {1111: 310.5, 2222: 178.25, 3333: 42.75}
    monkeypatch.setattr(kokoro, "worker_pid", lambda: 1111)
    monkeypatch.setattr(pocket, "worker_pid", lambda: 2222)
    monkeypatch.setattr(bench, "rss_mib", lambda pid=None: pids.get(pid, 25.5))

    class Wake:
        def worker_pid(self):
            return 3333

    class Daemon:
        stats = bench.Meter()
        wake = Wake()

    reply = bench.voice_stats(Daemon(), {})
    assert reply["rss"]["workers"] == {
        "kokoro": {"pid": 1111, "mib": 310.5},
        "pocket": {"pid": 2222, "mib": 178.25},
        "wake": {"pid": 3333, "mib": 42.75},
    }


def test_the_daemon_dispatches_to_the_tool_verb(monkeypatch):
    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = probe.load()
    meter.configure()
    meter.measure("wake.decision", 0.1)

    class Wake:
        def worker_pid(self):
            return None

    class Daemon:
        stats = meter
        wake = Wake()

    reply = commands.handle(Daemon(), json.dumps({"cmd": "voice-stats"}))
    assert reply["ok"] is True
    assert reply["stats"]["measures"]["wake.decision"]["samples"] == 1
    assert commands.handle(Daemon(), '{"cmd": "nope"}')["ok"] is False
    meter.enabled = False
