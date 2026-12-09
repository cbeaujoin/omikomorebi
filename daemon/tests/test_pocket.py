"""Pocket TTS through a fake worker: no torch, no model, no network.

`tests/fixtures/fake_pocket_worker.py` speaks the same NDJSON protocol as the
shipped worker and writes a small 24 kHz WAV. The data dir is the sandbox, and
`worker_argv` is replaced, so nothing here loads a real engine.
"""

import json
import sys
import time
from pathlib import Path

import pytest

from omikomorebi import config
from omikomorebi.setup import wire
from omikomorebi.voice import paths
from omikomorebi.voice.providers import pocket
from omikomorebi.voice.providers.worker import Worker, WorkerError

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fake_pocket_worker.py"


def fake_argv(*extra: str) -> list[str]:
    return [sys.executable, str(FIXTURE), *extra]


@pytest.fixture(autouse=True)
def no_real_worker(monkeypatch):
    pocket.shutdown()
    monkeypatch.setattr(pocket, "worker_argv", lambda: fake_argv())
    yield
    pocket.shutdown()


def install_fake() -> Path:
    """Files that make `installed()` true; the worker argv stays the fake."""
    root = paths.data_dir()
    (root / "venv" / "bin").mkdir(parents=True, exist_ok=True)
    (root / "venv" / "bin" / "python").write_text("")
    (root / "pocket_worker.py").write_text("")
    assets = pocket.data_dir()
    (assets / "voices").mkdir(parents=True, exist_ok=True)
    (assets / "english.yaml").write_text("weights_path: local\n")
    for name in ("model.safetensors", "tokenizer.json"):
        (assets / name).write_bytes(b"asset")
    for name in ("marius", "javert"):
        (assets / "voices" / f"{name}.safetensors").write_bytes(b"voice")
    return assets


def write_manifest(names: list[str]) -> None:
    path = pocket.manifest_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(
            {
                "version": 1,
                "pocket_installed_at": "2026-11-27T12:00:00",
                "pocket_voices": names,
            }
        )
    )


# ---------------------------------------------------------------- the worker


def test_the_worker_handshake_and_a_matched_reply():
    worker = Worker(fake_argv(), "fake", ready_timeout=5)
    try:
        ready = worker.start()
        assert ready["event"] == "ready"
        assert ready["protocol"] == 1
        assert ready["version"] == "fake-4.0.1"
        reply = worker.request({"op": "health"}, timeout=5)
        assert reply["event"] == "health"
        assert reply["loaded"] is True
    finally:
        worker.close()


def test_an_engine_error_reply_raises():
    worker = Worker(fake_argv(), "fake", ready_timeout=5)
    try:
        worker.start()
        with pytest.raises(WorkerError, match="boom"):
            worker.request({"op": "synth", "text": "boom"}, timeout=5)
    finally:
        worker.close()


def test_a_dead_worker_fails_to_start():
    worker = Worker(fake_argv("--die"), "fake", ready_timeout=0.5)
    with pytest.raises(WorkerError):
        worker.start()
    assert not worker.alive()


# ---------------------------------------------------------------- the provider


def test_missing_assets_are_listed(sandbox):
    gaps = pocket.missing()
    assert pocket.installed() is False
    assert len(gaps) == 6
    assert any("venv" in gap for gap in gaps)
    assert any("tokenizer" in gap for gap in gaps)
    assert any("voice" in gap for gap in gaps)


def test_synthesize_returns_a_playable_clip(sandbox):
    install_fake()
    config.update({"pocket": {"keep_warm_s": 120}})
    chunk = pocket.synthesize("hello", pocket.options())
    try:
        assert Path(chunk.wav).is_file()
        assert chunk.sample_rate == 24000
        assert 0.1 < chunk.duration < 0.5
        assert pocket.worker_pid() is not None
    finally:
        Path(chunk.wav).unlink()


def test_synthesize_reports_an_engine_error(sandbox):
    install_fake()
    with pytest.raises(WorkerError, match="boom"):
        pocket.synthesize("boom", pocket.options())


def test_a_failed_request_reaps_the_worker(sandbox):
    install_fake()
    with pytest.raises(WorkerError):
        pocket.synthesize("boom", pocket.options())
    assert pocket._worker is None


def test_keep_warm_zero_reaps_the_worker(sandbox, monkeypatch):
    install_fake()
    monkeypatch.setattr(pocket, "IDLE_GRACE", 0.05)
    config.update({"pocket": {"keep_warm_s": 0}})
    chunk = pocket.synthesize("hello", pocket.options())
    Path(chunk.wav).unlink()
    time.sleep(0.4)
    assert pocket._worker is None


def test_a_positive_keep_warm_holds_the_worker(sandbox):
    install_fake()
    config.update({"pocket": {"keep_warm_s": 120}})
    chunk = pocket.synthesize("hello", pocket.options())
    Path(chunk.wav).unlink()
    assert pocket._worker is not None
    assert pocket._timer is not None
    assert pocket._timer.interval == 120


def test_shutdown_is_idempotent(sandbox):
    install_fake()
    pocket.synthesize("hello", pocket.options())
    pocket.shutdown()
    pocket.shutdown()
    assert pocket._worker is None
    assert pocket._timer is None


def test_voices_come_from_the_pinned_catalog(sandbox):
    install_fake()
    # A stale setup manifest must not hide catalog entries added afterwards.
    write_manifest(["marius"])
    config.update({"pocket": {"voice": "javert"}})
    rows = pocket.voices()
    assert [row["id"] for row in rows] == ["javert"] + [
        name for name in wire.POCKET_VOICES if name != "javert"
    ]
    assert [row["current"] for row in rows] == [True] + [False] * (len(rows) - 1)
    assert rows[0]["text"] == "javert (English)"
    assert [row["text"] for row in rows if row["id"] == "estelle"] == ["estelle (French)"]
    # Only the two embeddings install_fake() wrote are marked available.
    assert {row["id"] for row in rows if row["available"]} == {"marius", "javert"}


def test_full_catalog_is_selectable_regardless_of_language(sandbox):
    install_fake()
    write_manifest(["marius"])
    config.update({"pocket": {"voice": "marius"}, "language": "Français"})
    ids = [row["id"] for row in pocket.voices()]
    assert set(ids) == set(wire.POCKET_VOICES)
    assert {"cosette", "jean", "rafael", "estelle", "giovanni"} <= set(ids)


def test_health_reports_what_is_missing(sandbox):
    info = pocket.health()
    assert info["ok"] is False
    assert "venv" in info["detail"]
    install_fake()
    write_manifest(["marius"])
    info = pocket.health()
    assert info["ok"] is True
    assert info["engine"] == "pocket"
    assert info["voice_count"] == 1
    assert info["language"] == "english"
    assert info["installed_at"] == "2026-11-27T12:00:00"
    assert info["running"] is False


def test_a_blank_line_never_reaches_the_worker(sandbox, monkeypatch):
    calls = []

    def fail(*args, **kwargs):
        calls.append(args)
        raise AssertionError("no worker for an empty line")

    monkeypatch.setattr(pocket, "_start", fail)
    with pytest.raises(ValueError, match="nothing to say"):
        pocket.synthesize("   ", pocket.options())
    assert calls == []


def test_uninstalled_engine_names_the_setup_command(sandbox, capsys):
    with pytest.raises(RuntimeError, match="voice pocket setup"):
        pocket.synthesize("hello", pocket.options())
    assert capsys.readouterr().err == ""


def test_worker_rss_is_sampled_when_the_counters_are_on(sandbox, monkeypatch):
    from omikomorebi.voice import probe

    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = probe.load()
    meter.configure()
    install_fake()
    try:
        chunk = pocket.synthesize("hello", pocket.options())
        Path(chunk.wav).unlink()
        pocket.shutdown()
        summary = meter.summary()
        assert summary["lifetime"]["pocket.rss"] == 3
        assert summary["measures"]["pocket.rss"]["fields"]["phase"] == "stopped"
        assert summary["measures"]["pocket.rss"]["last"] == 0.0
    finally:
        meter.enabled = False


def test_the_worker_turns_nnpack_off_before_the_model_loads(monkeypatch, tmp_path):
    # On a CPU NNPACK does not support, torch logs a warning per convolution
    # and the daemon relays every one into the journal. The real worker runs
    # here against stub torch/numpy/pocket_tts modules: no engine is loaded.
    import importlib.util
    import types

    calls = []
    nnpack = types.SimpleNamespace(set_flags=lambda on: calls.append(("nnpack", on)))
    torch = types.ModuleType("torch")
    torch.backends = types.SimpleNamespace(nnpack=nnpack)

    class TTSModel:
        @staticmethod
        def load_model(config, quantize):
            calls.append(("load", config))
            return types.SimpleNamespace(sample_rate=24000)

    pocket_tts = types.ModuleType("pocket_tts")
    pocket_tts.TTSModel = TTSModel
    monkeypatch.setitem(sys.modules, "torch", torch)
    monkeypatch.setitem(sys.modules, "pocket_tts", pocket_tts)
    monkeypatch.setitem(sys.modules, "numpy", types.ModuleType("numpy"))
    source = (
        Path(__file__).resolve().parents[2]
        / "tools" / "voice" / "tts" / "pocket" / "pocket_worker.py"
    )
    spec = importlib.util.spec_from_file_location("pocket_worker_under_test", source)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    yaml = tmp_path / "english.yaml"
    yaml.write_text("")
    module.Engine().load(str(yaml))
    assert calls == [("nnpack", False), ("load", str(yaml))]
