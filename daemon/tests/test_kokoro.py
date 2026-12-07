"""The Kokoro worker contract, and the daemon's client for it.

The worker here is `tests/fixtures/fake_kokoro_worker.py` — the same protocol,
a 20 ms WAV instead of ONNX. Nothing in this file loads a model, and nothing
starts a real worker from the data dir: `worker_argv` is replaced.
"""

import json
import sys
import time
from pathlib import Path

import pytest

from omikomorebi import config
from omikomorebi.voice.providers import kokoro
from omikomorebi.voice.providers.worker import Worker, WorkerError

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fake_kokoro_worker.py"


def fake_argv(*extra: str) -> list[str]:
    return [sys.executable, str(FIXTURE), *extra]


@pytest.fixture(autouse=True)
def no_real_worker(monkeypatch):
    """Every test drives the fake; the data dir here is the sandbox."""
    kokoro.shutdown()
    monkeypatch.setattr(kokoro, "worker_argv", lambda: fake_argv())
    yield
    kokoro.shutdown()


def install_fake() -> Path:
    """Make `installed()` true: files only, the worker argv is the fake."""
    root = kokoro.data_dir()
    (root / "venv" / "bin").mkdir(parents=True, exist_ok=True)
    (root / "venv" / "bin" / "python").write_text("")
    (root / "kokoro_worker.py").write_text("")
    models = root / "models"
    models.mkdir(parents=True, exist_ok=True)
    (models / "kokoro-v1.0.onnx").write_bytes(b"model")
    (models / "voices-v1.0.bin").write_bytes(b"voices")
    return root


def write_manifest(names: list[str]) -> None:
    kokoro.manifest_path().parent.mkdir(parents=True, exist_ok=True)
    kokoro.manifest_path().write_text(
        json.dumps(
            {
                "version": 1,
                "installed_at": "2026-11-22T10:00:00",
                "quantization": "fp32",
                "voice_names": names,
            }
        )
    )


# --------------------------------------------------------------- the Worker


def test_the_worker_handshake_and_a_matched_reply():
    worker = Worker(fake_argv(), "fake", ready_timeout=5)
    try:
        ready = worker.start()
        assert ready["event"] == "ready"
        assert ready["protocol"] == 1
        reply = worker.request({"op": "voices"}, timeout=5)
        assert reply["event"] == "voices"
        assert reply["voices"] == ["af_heart", "ff_siwis"]
    finally:
        worker.close()


def test_a_worker_error_reply_raises():
    worker = Worker(fake_argv(), "fake", ready_timeout=5)
    try:
        worker.start()
        with pytest.raises(WorkerError, match="boom"):
            worker.request({"op": "synth", "text": "boom"}, timeout=5)
    finally:
        worker.close()


def test_a_slow_request_times_out():
    worker = Worker(fake_argv(), "fake", ready_timeout=5)
    try:
        worker.start()
        with pytest.raises(WorkerError, match="no answer"):
            worker.request({"op": "synth", "text": "slow"}, timeout=0.2)
    finally:
        worker.close()


def test_a_dead_worker_fails_to_start():
    worker = Worker(fake_argv("--die"), "fake", ready_timeout=0.5)
    with pytest.raises(WorkerError):
        worker.start()
    assert not worker.alive()


def test_a_bad_argv_is_a_worker_error():
    worker = Worker(["/nonexistent/worker"], "fake", ready_timeout=0.2)
    with pytest.raises(WorkerError, match="cannot start"):
        worker.start()


# -------------------------------------------------------------- the provider


def test_missing_assets_are_listed(sandbox):
    gaps = kokoro.missing()
    assert kokoro.installed() is False
    assert len(gaps) == 4
    assert any("venv" in gap for gap in gaps)


def test_synthesize_returns_a_playable_clip(sandbox):
    install_fake()
    config.update({"kokoro": {"keep_warm_s": 120}})
    chunk = kokoro.synthesize("hello", kokoro.options())
    try:
        assert Path(chunk.wav).is_file()
        assert chunk.sample_rate == 24000
        assert 0.1 < chunk.duration < 0.5
    finally:
        Path(chunk.wav).unlink()


def test_synthesize_reports_an_engine_error(sandbox):
    install_fake()
    with pytest.raises(WorkerError):
        kokoro.synthesize("boom", kokoro.options())


def test_keep_warm_zero_reaps_the_worker(sandbox, monkeypatch):
    install_fake()
    # The grace keeps a multi-clip line on one worker; shorten it for the test.
    monkeypatch.setattr(kokoro, "IDLE_GRACE", 0.05)
    config.update({"kokoro": {"keep_warm_s": 0}})
    chunk = kokoro.synthesize("hello", kokoro.options())
    Path(chunk.wav).unlink()
    time.sleep(0.4)
    assert kokoro._worker is None


def test_shutdown_is_idempotent(sandbox):
    kokoro.shutdown()
    kokoro.shutdown()
    assert kokoro._worker is None


def test_voices_come_from_the_manifest(sandbox):
    write_manifest(["af_heart", "ff_siwis"])
    config.update({"kokoro": {"voice": "ff_siwis", "blend": ""}})
    rows = kokoro.voices()
    assert [row["id"] for row in rows] == ["af_heart", "ff_siwis"]
    assert [row["current"] for row in rows] == [False, True]


def test_lang_falls_back_to_the_voice_prefix():
    assert kokoro.lang_for("ff_siwis") == "fr-fr"
    assert kokoro.lang_for("bf_alice") == "en-gb"
    assert kokoro.lang_for("ff_siwis", "en-us") == "en-us"
    assert kokoro.lang_for("zz_unknown") == ""


def test_health_reports_what_is_missing(sandbox):
    info = kokoro.health()
    assert info["ok"] is False
    assert "venv" in info["detail"]
    install_fake()
    write_manifest(["af_heart"])
    info = kokoro.health()
    assert info["ok"] is True
    assert info["voice_count"] == 1
    assert info["running"] is False


def test_a_blank_line_never_reaches_the_worker(sandbox, monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        calls.append(args)
        raise AssertionError("no worker for an empty line")

    monkeypatch.setattr(kokoro, "_start", fail)
    with pytest.raises(ValueError, match="nothing to say"):
        kokoro.synthesize("   ", kokoro.options())
    assert calls == []


def test_worker_rss_is_sampled_when_the_counters_are_on(sandbox, monkeypatch):
    from omikomorebi.voice import probe

    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = probe.load()
    meter.configure()
    install_fake()
    try:
        chunk = kokoro.synthesize("hello", kokoro.options())
        Path(chunk.wav).unlink()
        kokoro.shutdown()
        summary = meter.summary()
        rss = summary["measures"]["kokoro.rss"]
        # Loaded, then the two unload edges: before the stop and after it.
        assert summary["lifetime"]["kokoro.rss"] == 3
        assert rss["fields"]["phase"] == "stopped"
        assert rss["fields"]["gone"] is True
        assert rss["last"] == 0.0
    finally:
        # Leave the next test with a disabled meter, not this enabled one.
        meter.enabled = False
