"""The wake ear: arming, gating, pause reasons, and the worker's events.

The worker is `tests/fixtures/fake_wake_worker.py` — the same protocol with a
`simulate` op, so no test opens a microphone or loads ONNX.
"""

import json
import sys
import time
from pathlib import Path

import pytest

from omikomorebi import config, loops
from omikomorebi.server import Daemon
from omikomorebi.voice import paths
from omikomorebi.voice.wake import Wake

FIXTURE = Path(__file__).resolve().parent / "fixtures" / "fake_wake_worker.py"


def fake_argv(*extra: str) -> list[str]:
    return [sys.executable, str(FIXTURE), *extra]


@pytest.fixture
def daemon(tmp_path):
    instance = Daemon(sock=tmp_path / "wake.sock", state=None)
    instance.pushes = []
    instance.push = instance.pushes.append
    instance.set_state("idle")
    instance.pushes.clear()
    yield instance
    instance.wake.shutdown()


@pytest.fixture(autouse=True)
def no_real_worker(monkeypatch):
    monkeypatch.setattr(Wake, "worker_argv", lambda self: fake_argv())
    yield


def install_fake(*, builtin: bool = False) -> None:
    """Make the ear installable: venv, worker, a model, and a manifest."""
    root = paths.data_dir()
    (root / "venv" / "bin").mkdir(parents=True, exist_ok=True)
    (root / "venv" / "bin" / "python").write_text("")
    (root / "wake_worker.py").write_text("")
    if builtin:
        models = [{"id": "ghostmi", "downloaded": True}, {"id": "alexa", "downloaded": False}]
    else:
        model = root / "wakewords" / "ghostmi"
        model.mkdir(parents=True)
        (model / "model.onnx").write_bytes(b"model")
        (model / "meta.json").write_text(
            json.dumps({"label": "Ghostmi", "recommended_threshold": 0.5})
        )
        models = [{"id": "alexa", "downloaded": True}]
    paths.manifest_path().write_text(
        json.dumps({"version": 1, "wake_models": models})
    )


def enable(model: str = "ghostmi") -> None:
    config.update({"wakeword": {"enabled": True, "model": model}})


def simulate(daemon, event: str, **fields) -> None:
    daemon.wake._worker.send({"op": "simulate", "event": event, **fields})


def wait_for(predicate, timeout: float = 3.0) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if predicate():
            return True
        time.sleep(0.02)
    return False


# --------------------------------------------------------------- install probe


def test_a_fresh_machine_has_no_wake_ear(daemon):
    assert daemon.wake.installed() is False
    info = daemon.wake.status()
    assert info["ok"] is False
    assert "venv" in info["detail"]
    assert info["armed"] is False


def test_models_lists_custom_models_before_builtins(daemon):
    install_fake()
    rows = daemon.wake.models()
    assert rows[0]["id"] == "ghostmi"
    assert rows[0]["builtin"] is False
    assert rows[0]["available"] is True
    assert rows[0]["text"] == "Ghostmi"
    builtin = [row for row in rows if row["id"] == "alexa"][0]
    assert builtin["builtin"] is True
    assert builtin["available"] is True


# ------------------------------------------------------------------ lifecycle


def test_enabling_arms_and_disabling_releases_the_mic(daemon, capsys):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    assert daemon.wake.status()["running"] is True
    assert "wake 1" in daemon.pushes

    config.update({"wakeword": {"enabled": False}})
    assert daemon.wake.tick() is None
    assert daemon.wake.armed() is False
    assert daemon.wake.status()["running"] is False
    assert "wake 0" in daemon.pushes


def test_always_listen_stands_down_while_the_wake_word_is_armed(daemon):
    # Both may be true in the file, but only one capture loop runs.
    install_fake()
    config.update({"listen": {"always": True}})
    enable()
    daemon.wake.tick(wait=2.0)
    assert daemon.wake.armed() is True
    assert loops.always_allowed(daemon) is False

    # Turning the wake word off hands the microphone back on the next poll.
    config.update({"wakeword": {"enabled": False}})
    daemon.wake.tick()
    assert daemon.wake.armed() is False
    assert loops.always_allowed(daemon) is True


def test_always_listen_covers_a_wake_word_that_cannot_arm(daemon):
    # The fallback is the one case where both settings make sense: the ear is
    # wanted but has no model to run, so continuous listening takes over.
    install_fake()
    config.update({"listen": {"always": True}})
    enable("missing")
    daemon.wake.tick()
    assert daemon.wake.armed() is False
    assert loops.always_allowed(daemon) is True


def test_always_listen_pauses_while_a_panel_is_open(daemon):
    # Same policy as the wake ear: reading the card is not talking to Omi.
    install_fake()
    config.update({"listen": {"always": True}})
    assert loops.always_allowed(daemon) is True
    daemon.set_panel("settings", True)
    assert loops.always_allowed(daemon) is False
    daemon.set_panel("settings", False)
    assert loops.always_allowed(daemon) is True


def test_the_chat_keeps_the_hands_free_mic_open(daemon):
    # The chat is the conversation surface, not a settings card: a hands-free
    # mode must keep working while it is open.
    install_fake()
    config.update({"listen": {"always": True}})
    daemon.set_panel("chat", True)
    assert loops.always_allowed(daemon) is True
    daemon.set_panel("settings", True)
    assert loops.always_allowed(daemon) is False


def test_the_chat_keeps_the_wake_ear_armed(daemon):
    install_fake()
    enable()
    daemon.set_panel("chat", True)
    daemon.wake.tick(wait=2.0)
    assert daemon.wake.armed() is True
    daemon.set_panel("settings", True)
    daemon.wake.tick()
    assert daemon.wake.armed() is False


def test_a_muted_ear_is_not_armed(daemon):
    install_fake()
    enable()
    config.update({"muted": {"listen": True}})
    daemon.wake.tick()
    assert daemon.wake.armed() is False
    assert daemon.wake.status()["running"] is False


def test_sleeping_releases_the_mic(daemon):
    install_fake()
    enable()
    daemon.wake.tick()
    daemon.set_state("sleeping")
    daemon.wake.tick()
    assert daemon.wake.armed() is False
    assert daemon.wake.status()["running"] is False


def test_an_open_panel_keeps_the_ear_shut(daemon):
    install_fake()
    enable()
    daemon.set_panel("settings", True)
    daemon.wake.tick()
    assert daemon.wake.armed() is False


def test_a_dead_worker_is_retried_with_backoff(daemon, monkeypatch):
    monkeypatch.setattr(Wake, "worker_argv", lambda self: fake_argv("--die"))
    install_fake()
    enable()
    daemon.wake.tick()
    info = daemon.wake.status()
    assert info["running"] is False
    assert info["last_error"]
    # The second tick inside the backoff window must not spawn again.
    daemon.wake.tick()
    assert daemon.wake._failures == 1


# --------------------------------------------------------------------- events


def test_a_wake_is_counted_and_logged(daemon, capsys):
    install_fake()
    enable()
    daemon.wake.tick()
    simulate(daemon, "wake", model="ghostmi", score=0.91)
    assert wait_for(lambda: daemon.wake.status()["wakes"] == 1)
    info = daemon.wake.status()
    assert info["last_score"] == 0.91
    assert info["last_wake"]
    assert "wake ghostmi 0.91" in capsys.readouterr().out


def test_a_wake_is_dropped_when_muted(daemon, capsys):
    install_fake()
    enable()
    daemon.wake.tick()
    config.update({"muted": {"listen": True}})
    simulate(daemon, "wake", model="ghostmi", score=0.9)
    time.sleep(0.2)
    assert daemon.wake.status()["wakes"] == 0
    assert "dropped" in capsys.readouterr().out


def test_a_wake_is_dropped_mid_turn(daemon, capsys):
    install_fake()
    enable()
    daemon.wake.tick()
    daemon.set_state("thinking")
    simulate(daemon, "wake", model="ghostmi", score=0.9)
    time.sleep(0.2)
    assert daemon.wake.status()["wakes"] == 0
    assert "state thinking" in capsys.readouterr().out


def test_scores_are_only_logged_in_a_test_window(daemon, capsys):
    install_fake()
    enable()
    daemon.wake.tick()
    simulate(daemon, "score", model="ghostmi", score=0.42)
    time.sleep(0.2)
    assert "score" not in capsys.readouterr().out
    daemon.wake.begin_test(30)
    simulate(daemon, "score", model="ghostmi", score=0.42)
    assert wait_for(lambda: "wake score 0.42" in capsys.readouterr().out, 1.0)


def test_an_utterance_without_a_wake_is_dropped(daemon, tmp_path):
    install_fake()
    enable()
    daemon.wake.tick()
    clip = tmp_path / "utterance.wav"
    clip.write_bytes(b"RIFF")
    simulate(daemon, "utterance", wav=str(clip), speech_ms=1200, total_ms=2400)
    assert wait_for(lambda: not clip.exists())
    assert daemon.state == "idle"


def test_wake_and_drop_land_in_the_meter(monkeypatch, daemon):
    # The bench lives in tools/voice/bench/; the daemon tests only check that
    # the voice path calls into it. No live config key is involved.
    from omikomorebi.voice import probe

    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = probe.load()
    meter.configure()
    daemon.stats = meter
    try:
        install_fake()
        enable()
        daemon.wake.tick()
        simulate(daemon, "wake", model="ghostmi", score=0.91)
        assert wait_for(lambda: daemon.wake.status()["wakes"] == 1)
        summary = daemon.stats.summary()
        assert summary["counts"]["wake.accept"] == 1
        assert summary["measures"]["wake.decision"]["samples"] == 1

        # A wake while the ear is muted is a drop, counted with its reason.
        config.update({"muted": {"listen": True}})
        simulate(daemon, "wake", model="ghostmi", score=0.9)
        assert wait_for(
            lambda: daemon.stats.summary()["counts"].get("wake.drop.not_allowed") == 1
        )
        assert daemon.stats.summary()["counts"]["wake.drop"] == 1
    finally:
        meter.enabled = False


def test_pause_reasons_compose(daemon):
    install_fake()
    enable()
    daemon.wake.tick()
    daemon.wake.pause("tts")
    daemon.wake.pause("utterance")
    assert daemon.wake.status()["paused"] == ["tts", "utterance"]
    daemon.wake.resume("tts")
    assert daemon.wake.status()["paused"] == ["utterance"]
    daemon.wake.resume("utterance")
    assert daemon.wake.status()["paused"] == []


def test_shutdown_is_idempotent(daemon):
    install_fake()
    enable()
    daemon.wake.tick()
    daemon.wake.shutdown()
    daemon.wake.shutdown()
    assert daemon.wake.status()["running"] is False


def test_a_settings_change_rearms_with_the_new_values(daemon):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    first = daemon.wake._worker
    config.update({"wakeword": {"source": "62", "threshold": 0.7}})
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake._worker is not first)
    assert wait_for(lambda: daemon.wake.armed() is True)
    assert "62" in (daemon.wake._signature or ())


def test_a_capture_error_backs_off_instead_of_respawning(daemon, monkeypatch, capsys):
    monkeypatch.setattr(Wake, "worker_argv", lambda self: fake_argv("--fatal"))
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake._failures >= 1)
    info = daemon.wake.status()
    assert info["armed"] is False
    assert "no target node" in info["last_error"]
    first = daemon.wake._failures
    # Inside the backoff window nothing is spawned again.
    daemon.wake.tick()
    daemon.wake.tick()
    assert daemon.wake._failures == first
    assert "wake worker error" in capsys.readouterr().out


def test_a_failed_start_is_retried_after_the_backoff(daemon, monkeypatch):
    from omikomorebi.voice import wake as wake_module

    install_fake()
    enable()
    monkeypatch.setattr(wake_module, "BACKOFF_CAP", 0.05)
    real_start = Wake._start
    calls = {"n": 0}

    def flaky(instance, cfg):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("boom")
        return real_start(instance, cfg)

    monkeypatch.setattr(Wake, "_start", flaky)
    daemon.wake.tick()
    assert daemon.wake.status()["running"] is False
    assert daemon.wake._failures == 1
    time.sleep(0.1)
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    assert calls["n"] == 2


# --------------------------------------------------------------- the wake turn


def stub_turn(monkeypatch, text: str = "what time is it") -> list[str]:
    from omikomorebi import server

    heard: list[str] = []
    monkeypatch.setattr(server.ear, "transcribe", lambda path, language="": text)

    def fake_ask(prompt, **kwargs):
        heard.append(prompt)
        return {"ok": True, "text": "It is noon.", "sent": True}

    monkeypatch.setattr(server.agentchat, "ask", fake_ask)
    return heard


def start_turn(daemon, tmp_path) -> Path:
    clip = tmp_path / "command.wav"
    clip.write_bytes(b"RIFF")
    simulate(daemon, "wake", model="ghostmi", score=0.9)
    assert wait_for(lambda: daemon.state == "listening")
    simulate(daemon, "utterance", wav=str(clip), speech_ms=900, total_ms=1800)
    return clip


def test_a_wake_turn_transcribes_and_asks(daemon, tmp_path, monkeypatch, capsys):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    heard = stub_turn(monkeypatch)

    clip = start_turn(daemon, tmp_path)

    assert wait_for(lambda: not clip.exists())
    assert wait_for(lambda: heard == ["what time is it"])
    assert "state transcribing" in daemon.pushes
    assert daemon.state == "idle"
    # The journal gets the shape of the command, never its words.
    out = capsys.readouterr().out
    assert "wake heard 15 chars" in out
    assert "what time is it" not in out


def test_the_wake_word_is_stripped_from_the_transcript(daemon, tmp_path, monkeypatch):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    heard = stub_turn(monkeypatch, "Ghostmi, what time is it?")

    start_turn(daemon, tmp_path)

    assert wait_for(lambda: heard == ["what time is it?"])


def test_a_noise_transcript_ends_the_turn_quietly(daemon, tmp_path, monkeypatch):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    heard = stub_turn(monkeypatch, "thank you")

    start_turn(daemon, tmp_path)

    assert wait_for(lambda: daemon.state == "idle")
    time.sleep(0.2)
    assert heard == []


def test_a_muted_ear_cannot_begin_a_turn(daemon):
    install_fake()
    enable()
    config.update({"muted": {"listen": True}})
    assert daemon.begin_wake_turn() is False
    assert daemon.state == "idle"


def test_a_turn_holds_the_busy_slot_until_the_utterance(daemon, tmp_path, monkeypatch):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    stub_turn(monkeypatch)
    simulate(daemon, "wake", model="ghostmi", score=0.9)
    assert wait_for(lambda: daemon.state == "listening")
    assert daemon._always_busy is True
    # A second wake cannot start while the command is being captured.
    assert daemon.begin_wake_turn() is False
    simulate(daemon, "empty")
    assert wait_for(lambda: daemon._always_busy is False)
    assert daemon.state == "idle"


# ---------------------------------------------------------------- echo guard


def test_the_echo_guard_pauses_the_ear_during_playback(daemon, monkeypatch, tmp_path):
    from omikomorebi import server
    from omikomorebi.voice import speak

    calls = []
    monkeypatch.setattr(
        daemon.wake, "pause", lambda reason: calls.append(("pause", reason))
    )
    monkeypatch.setattr(
        daemon.wake, "resume", lambda reason: calls.append(("resume", reason))
    )
    monkeypatch.setattr(server, "ECHO_TAIL", 0)

    def fake_synth(piece, settings=None):
        path = tmp_path / "clip.wav"
        path.write_bytes(b"")
        return speak.Synth(wav=str(path), sample_rate=24000, duration=0.3)

    class Engine:
        id = "stub"

    monkeypatch.setattr(speak, "provider", lambda settings=None: Engine())
    monkeypatch.setattr(speak, "chunk_texts", lambda text, provider_id="pipe": ["hi"])
    monkeypatch.setattr(speak, "synthesize", fake_synth)
    monkeypatch.setattr(speak, "envelope", lambda path: [0.5])
    monkeypatch.setattr(speak, "play", lambda path: None)

    daemon._speak("hi")

    assert calls == [("pause", "tts"), ("resume", "tts")]


def test_the_echo_guard_can_be_turned_off(daemon, monkeypatch, tmp_path):
    from omikomorebi import server
    from omikomorebi.voice import speak

    config.update({"wakeword": {"echo_guard": "off"}})
    calls = []
    monkeypatch.setattr(daemon.wake, "pause", lambda reason: calls.append("pause"))
    monkeypatch.setattr(daemon.wake, "resume", lambda reason: calls.append("resume"))
    monkeypatch.setattr(server, "ECHO_TAIL", 0)

    def fake_synth(piece, settings=None):
        path = tmp_path / "clip.wav"
        path.write_bytes(b"")
        return speak.Synth(wav=str(path), sample_rate=24000, duration=0.3)

    class Engine:
        id = "stub"

    monkeypatch.setattr(speak, "provider", lambda settings=None: Engine())
    monkeypatch.setattr(speak, "chunk_texts", lambda text, provider_id="pipe": ["hi"])
    monkeypatch.setattr(speak, "synthesize", fake_synth)
    monkeypatch.setattr(speak, "envelope", lambda path: [0.5])
    monkeypatch.setattr(speak, "play", lambda path: None)

    daemon._speak("hi")

    assert calls == []


def test_media_can_stand_the_ear_down(daemon, monkeypatch):
    from omikomorebi import loops

    config.update(
        {"wakeword": {"pause_on_media": True}, "media": {"mute_voice": False}}
    )
    calls = []
    monkeypatch.setattr(
        daemon.wake, "pause", lambda reason: calls.append(("pause", reason))
    )
    monkeypatch.setattr(
        daemon.wake, "resume", lambda reason: calls.append(("resume", reason))
    )
    music = {"kind": "music", "fullscreen": False, "players": ["fake"]}
    stopped = {"kind": "none", "fullscreen": False, "players": []}

    loops.apply_media(daemon, music)
    assert ("pause", "media") in calls
    loops.apply_media(daemon, stopped)
    assert ("resume", "media") in calls


def test_the_verdict_reaches_the_worker(daemon, monkeypatch):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    sent = []
    monkeypatch.setattr(daemon.wake, "_send", lambda payload: sent.append(payload))

    daemon.set_state("thinking")
    simulate(daemon, "wake", model="ghostmi", score=0.9)
    assert wait_for(lambda: {"op": "drop"} in sent)

    daemon.set_state("idle")
    simulate(daemon, "wake", model="ghostmi", score=0.9)
    assert wait_for(lambda: {"op": "accept"} in sent)


def test_a_test_window_summarises_the_scores(daemon):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    daemon.set_state("idle")
    daemon.wake.begin_test(30)
    for score in (0.2, 0.4, 0.7):
        simulate(daemon, "score", model="ghostmi", score=score)
    simulate(daemon, "wake", model="ghostmi", score=0.9)

    # Three score samples plus the detection itself (a peak must not be lost
    # to the score sampling).
    assert wait_for(lambda: daemon.wake.test_summary()["samples"] == 4)
    summary = daemon.wake.test_summary()
    assert summary["active"] is True
    assert summary["median"] == 0.7
    assert summary["max"] == 0.9
    assert summary["wakes"] == 1

    daemon.wake._last_test_push = 0
    daemon.wake.tick()
    pushed = [line for line in daemon.pushes if line.startswith("waketest ")]
    assert pushed and '"samples": 4' in pushed[-1]


def test_the_wake_tick_leaves_a_manual_listen_alone(daemon):
    # The settings' hearing check, the chat's microphone and a ctl `listen` all
    # put the daemon in `listening`. The wake supervisor ticks twice a second
    # even while the ear is off; it used to end that state ~300 ms in, which
    # made the record control flash instead of showing the whole capture.
    daemon.set_state("listening")
    daemon.wake.tick()
    assert daemon.state == "listening"


def test_a_test_window_stops_early(daemon):
    install_fake()
    enable()
    daemon.wake.tick()
    assert wait_for(lambda: daemon.wake.armed() is True)
    daemon.set_state("idle")
    daemon.wake.begin_test(30)
    simulate(daemon, "score", model="ghostmi", score=0.42)
    assert wait_for(lambda: daemon.wake.test_summary()["samples"] == 1)

    summary = daemon.wake.stop_test()
    assert summary["active"] is False
    assert summary["seconds_left"] == 0
    assert summary["samples"] == 1

    # The next tick pushes the final line once and closes the window.
    daemon.wake._last_test_push = 0
    daemon.wake.tick()
    pushed = [line for line in daemon.pushes if line.startswith("waketest ")]
    assert pushed and '"active": false' in pushed[-1]
    assert daemon.wake.test_summary()["active"] is False


def test_concurrent_ticks_start_one_worker(daemon, monkeypatch):
    import threading

    install_fake()
    enable()
    starts = []
    real_start = Wake._start

    def counting(instance, cfg):
        starts.append(1)
        time.sleep(0.2)
        return real_start(instance, cfg)

    monkeypatch.setattr(Wake, "_start", counting)
    threads = [threading.Thread(target=daemon.wake.tick) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert len(starts) == 1
