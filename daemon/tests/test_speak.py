"""Voice out without a voice: the piper install probe and the voice catalogue.

The plugin installs nothing itself (piper is the user's, and so is every
`.onnx` voice), so the settings card's picker is a view of what this machine
happens to have. These tests pin that view: where it looks, what leads the
list, and that a configured model which vanished still shows instead of
disappearing behind a stale dropdown.
"""

import pytest

from omikomorebi import config
from omikomorebi.voice import speak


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
    monkeypatch.setattr(speak.shutil, "which", lambda name: "/usr/bin/piper")
    assert speak.binary() == "/usr/bin/piper"
    assert speak.installed() is True


def test_binary_falls_back_to_the_uv_local_bin(sandbox, monkeypatch):
    monkeypatch.setattr(speak.shutil, "which", lambda name: None)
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
    monkeypatch.setattr(speak, "binary", lambda: "")
    with pytest.raises(RuntimeError, match="piper not installed"):
        speak.synth("hello")
