"""Voice out without a voice: the piper install probe and the voice catalogue.

The plugin installs nothing itself (piper is the user's, and so is every
`.onnx` voice), so the settings card's picker is a view of what this machine
happens to have. These tests pin that view: where it looks, what leads the
list, and that a configured model which vanished still shows instead of
disappearing behind a stale dropdown.
"""

import json
from pathlib import Path

import pytest

from omikomorebi import config
from omikomorebi.server import Daemon
from omikomorebi.voice import speak
from omikomorebi.voice.providers import piper


def model_file(sandbox, name: str = "en_US-lessac-medium.onnx", folder=None):
    base = folder if folder is not None else speak.voices_dir()
    base.mkdir(parents=True, exist_ok=True)
    path = base / name
    # A voice file is 60 MB of the user's: never create one outside the
    # sandbox (an exported XDG_DATA_HOME once pointed this at the real dir).
    assert str(path).startswith(str(sandbox)), f"refusing to write {path}"
    path.write_bytes(b"")
    return path


def test_voices_dir_follows_xdg_data_home(sandbox, monkeypatch):
    monkeypatch.setenv("XDG_DATA_HOME", str(sandbox / "data"))
    assert speak.voices_dir() == sandbox / "data" / "piper" / "voices"


def test_binary_prefers_the_path(monkeypatch):
    monkeypatch.setattr(piper.shutil, "which", lambda name: "/usr/bin/piper")
    assert speak.binary() == "/usr/bin/piper"
    assert speak.installed() is True


def test_binary_falls_back_to_the_uv_local_bin(sandbox, monkeypatch):
    monkeypatch.setattr(piper.shutil, "which", lambda name: None)
    assert speak.binary() == ""
    assert speak.installed() is False
    # `uv tool install piper-tts` lands here, off a systemd session's PATH.
    fallback = sandbox / "home" / ".local" / "bin" / "piper"
    fallback.parent.mkdir(parents=True)
    fallback.write_text("#!/bin/sh\n")
    assert speak.binary() == str(fallback)


def test_catalogue_lists_the_voices_and_leads_with_the_current(sandbox):
    first = model_file(sandbox, "en_US-lessac-medium.onnx")
    second = model_file(sandbox, "en_GB-alba-medium.onnx")
    config.update({"piper": {"model": str(second)}})
    rows = speak.catalogue()
    assert [row["id"] for row in rows] == [str(second), str(first)]
    assert [row["current"] for row in rows] == [True, False]
    assert rows[0]["text"] == "en_GB-alba-medium"
    assert rows[1]["text"] == "en_US-lessac-medium"


def test_catalogue_scans_the_configured_models_own_folder(sandbox):
    elsewhere = sandbox / "voices-elsewhere"
    other = model_file(sandbox, "fr_FR-siwis-medium.onnx", folder=elsewhere)
    config.update({"piper": {"model": str(other)}})
    assert [row["id"] for row in speak.catalogue()] == [str(other)]


def test_catalogue_keeps_a_missing_model_visible(sandbox):
    gone = sandbox / "voices" / "custom-voice.onnx"
    config.update({"piper": {"model": str(gone)}})
    rows = speak.catalogue()
    assert rows[0]["id"] == str(gone)
    assert rows[0]["text"] == "custom-voice (missing)"
    assert rows[0]["current"] is True


def test_catalogue_is_never_empty(sandbox):
    # The sandbox default model does not exist: the picker still has one row,
    # so the card reads "missing" instead of showing an empty dropdown.
    rows = speak.catalogue()
    assert len(rows) == 1
    assert rows[0]["text"].endswith(" (missing)")


def test_synth_reports_a_missing_install(sandbox, monkeypatch):
    voice = model_file(sandbox, "voice.onnx")
    config.update({"tts": "piper", "piper": {"model": str(voice)}})
    monkeypatch.setattr(piper, "binary", lambda: "")
    with pytest.raises(RuntimeError, match="piper not installed"):
        speak.synth("hello")


# ------------------------------------------------------------------ the chunker


def test_sentence_chunks_merges_a_fragment_into_its_neighbour():
    # A 300 ms clip of "Yes." is worse than one clip that carries both.
    assert speak.sentence_chunks("Yes. I can do that.") == ["Yes. I can do that."]


def test_sentence_chunks_splits_real_sentences():
    first = "The kettle is already boiling and the tea is on the table."
    second = "The window is open, so the room will be cold by the evening."
    assert speak.sentence_chunks(first + " " + second) == [first, second]


def test_sentence_chunks_cuts_an_overlong_sentence_at_a_comma():
    clause = "the room is cold, the window is open, and the heating is off, "
    chunks = speak.sentence_chunks("When I came in " + clause * 6)
    assert len(chunks) >= 2
    assert all(len(chunk) <= speak.SOFT_LIMIT for chunk in chunks)


def test_sentence_chunks_caps_the_number_of_clips():
    text = " ".join(
        "This is sentence number %d and it is long enough to stand alone." % index
        for index in range(12)
    )
    assert len(speak.sentence_chunks(text)) == speak.MAX_CHUNKS


def test_chunk_texts_keeps_a_piper_line_whole():
    line = (
        "The kettle is already boiling and the tea is on the table. "
        "The window is open, so the room will be cold by the evening."
    )
    assert len(line) <= 240  # the bubble cap: piper is always one clip
    assert speak.chunk_texts(line, "piper") == [line]


def test_chunk_texts_streams_for_other_engines():
    line = "One sentence here that is long enough. And a second sentence after it."
    assert speak.chunk_texts(line, "kokoro") == speak.sentence_chunks(line)
    assert speak.chunk_texts(line, "pocket") == speak.sentence_chunks(line)


# ----------------------------------------------------------------- the seam


def test_the_providers_are_registered_and_selected():
    from omikomorebi.voice.providers import kokoro, pocket

    assert speak.ids() == ("piper", "kokoro", "pocket")
    assert speak.provider({"tts": "piper"}) is piper
    assert speak.provider({"tts": "kokoro"}) is kokoro
    assert speak.provider({"tts": "pocket"}) is pocket
    assert speak.provider({"tts": "off"}) is None
    assert speak.provider({"tts": "nonsense"}) is None


def test_synth_raises_when_voice_is_off():
    with pytest.raises(RuntimeError, match="voice output is off"):
        speak.synth("hello", {"tts": "off"})


def test_piper_health_reports_the_binary_and_the_voices(sandbox, monkeypatch):
    voice = model_file(sandbox, "en_US-lessac-medium.onnx")
    config.update({"piper": {"model": str(voice)}})
    monkeypatch.setattr(piper.shutil, "which", lambda name: "/usr/bin/piper")
    info = piper.health()
    assert info["ok"] is True
    assert info["engine"] == "piper"
    assert info["voices"] == 1


# ------------------------------------------------------- one line, many clips


class StubEngine:
    id = "stub"
    label = "stub"


class StubPlayer:
    def wait(self):
        pass

    def terminate(self):
        pass


@pytest.fixture
def speak_daemon(tmp_path):
    daemon = Daemon(sock=tmp_path / "speak.sock", state=None)
    daemon.pushes = []
    daemon.push = daemon.pushes.append
    return daemon


def _plays(daemon) -> list[dict]:
    return [
        json.loads(line.split(" ", 1)[1])
        for line in daemon.pushes
        if line.startswith("tts:play ")
    ]


def test_speak_plays_each_chunk_in_order(speak_daemon, monkeypatch, tmp_path):
    played = []

    def fake_synth(piece, settings=None):
        path = tmp_path / ("chunk-%d.wav" % len(played))
        path.write_bytes(b"")
        played.append(str(path))
        return speak.Synth(wav=str(path), sample_rate=24000, duration=0.5)

    monkeypatch.setattr(speak, "provider", lambda settings=None: StubEngine())
    monkeypatch.setattr(
        speak, "chunk_texts", lambda text, provider_id="piper": ["one", "two"]
    )
    monkeypatch.setattr(speak, "synthesize", fake_synth)
    monkeypatch.setattr(speak, "envelope", lambda path: [0.5])
    monkeypatch.setattr(speak, "play", lambda path: StubPlayer())

    speak_daemon._speak("one two")

    plays = _plays(speak_daemon)
    assert [play["seq"] for play in plays] == [1, 2]
    assert {play["parts"] for play in plays} == {2}
    assert [play["file"] for play in plays] == played
    # The daemon owns the clips: nothing is left behind.
    assert not any(Path(path).exists() for path in played)
    assert speak_daemon.state == "idle"


def test_speak_is_silent_when_the_first_chunk_fails(speak_daemon, monkeypatch):
    def boom(piece, settings=None):
        raise RuntimeError("no voice")

    monkeypatch.setattr(speak, "provider", lambda settings=None: StubEngine())
    monkeypatch.setattr(speak, "chunk_texts", lambda text, provider_id="piper": ["one"])
    monkeypatch.setattr(speak, "synthesize", boom)

    speak_daemon._speak("one")

    # Today's contract: a failed synth is a silent skip, and the state never
    # claims to be speaking (it does not move at all).
    assert speak_daemon.pushes == []
    assert speak_daemon.state == "offline"


def test_speak_keeps_the_first_chunk_when_a_later_one_fails(
    speak_daemon, monkeypatch, tmp_path
):
    calls = []

    def fake_synth(piece, settings=None):
        calls.append(piece)
        if len(calls) > 1:
            raise RuntimeError("boom")
        path = tmp_path / "first.wav"
        path.write_bytes(b"")
        return speak.Synth(wav=str(path), sample_rate=24000, duration=0.4)

    monkeypatch.setattr(speak, "provider", lambda settings=None: StubEngine())
    monkeypatch.setattr(
        speak, "chunk_texts", lambda text, provider_id="piper": ["one", "two"]
    )
    monkeypatch.setattr(speak, "synthesize", fake_synth)
    monkeypatch.setattr(speak, "envelope", lambda path: [0.5])
    monkeypatch.setattr(speak, "play", lambda path: StubPlayer())

    speak_daemon._speak("one two")

    plays = _plays(speak_daemon)
    assert len(plays) == 1
    assert not (tmp_path / "first.wav").exists()
    assert speak_daemon.state == "idle"


def test_speak_records_first_chunk_and_playback(speak_daemon, monkeypatch, tmp_path):
    from omikomorebi.voice import probe

    monkeypatch.setenv("OMIKOMOREBI_VOICE_BENCH", "1")
    meter = probe.load()
    meter.configure()
    speak_daemon.stats = meter
    played = []

    def fake_synth(piece, settings=None):
        path = tmp_path / ("chunk-%d.wav" % len(played))
        path.write_bytes(b"")
        played.append(str(path))
        return speak.Synth(wav=str(path), sample_rate=24000, duration=0.5)

    monkeypatch.setattr(speak, "provider", lambda settings=None: StubEngine())
    monkeypatch.setattr(
        speak, "chunk_texts", lambda text, provider_id="piper": ["one", "two"]
    )
    monkeypatch.setattr(speak, "synthesize", fake_synth)
    monkeypatch.setattr(speak, "envelope", lambda path: [0.5])
    monkeypatch.setattr(speak, "play", lambda path: StubPlayer())
    try:
        speak_daemon._speak("one two")

        summary = speak_daemon.stats.summary()
        measures = summary["measures"]
        assert measures["speak.first_chunk"]["samples"] == 1
        assert measures["speak.ttfa"]["samples"] == 1
        assert measures["speak.synth"]["samples"] == 2
        assert measures["speak.playback"]["samples"] == 2
        assert measures["speak.total"]["samples"] == 1
        assert summary["counts"]["speak.chunk"] == 2
        assert summary["counts"]["speak.line"] == 1
    finally:
        meter.enabled = False
