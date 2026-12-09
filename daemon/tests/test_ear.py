"""The always-listen VAD loop, driven by a scripted fake recorder.

One frame is 30 ms of 16 kHz s16 mono = 480 samples = 960 bytes.
"""

import json
import os
import time
import wave
from array import array
from types import SimpleNamespace

import omikomorebi.voice.ear as ear

USER_CONFIG = (
    '[hotkey]\nkey = "SCROLLLOCK"\n\n'
    "[audio]\nlanguage = \"xx\"\n\n"
    '[whisper]\nmodel = "tiny"\nlanguage = "en"\ntranslate = false\n'
)


def user_config_dir(tmp_path, text=USER_CONFIG):
    xdg = tmp_path / "xdg"
    (xdg / "voxtype").mkdir(parents=True)
    if text is not None:
        (xdg / "voxtype" / "config.toml").write_text(text)
    return xdg


class FakeRun:
    """Stands in for subprocess.run: records the command, returns canned
    voxtype-style output (log lines mixed with the plain transcription).
    A -c config file is snapshotted at call time — the real transcribe
    unlinks it before returning."""

    def __init__(self, stdout="hello world\n", returncode=0):
        self.stdout = stdout
        self.returncode = returncode
        self.calls = []
        self.config_files = []

    def __call__(self, command, **kwargs):
        self.calls.append(list(command))
        if command[:2] == ["voxtype", "-c"]:
            with open(command[2], "r", encoding="utf-8") as handle:
                self.config_files.append(handle.read())
        return self


def patch_pipeline(monkeypatch, binaries, run):
    monkeypatch.setattr(
        ear.shutil, "which", lambda name: "/fake" if name in binaries else None
    )
    monkeypatch.setattr(ear.subprocess, "run", run)

FRAME_BYTES = 960
SILENCE = b"\x00" * FRAME_BYTES
# A realistic microphone noise floor (RMS 50). The VAD's adaptive threshold
# tracks this, so the loud burst is heard as speech; a perfect digital zero
# would instead poison the noise estimate on the first speech frame.
NOISE = array("h", [50] * 480).tobytes()
LOUD = array("h", [12000] * 480).tobytes()  # RMS 12000, far above the 280 floor


class FakePipe:
    def __init__(self, frames):
        self._frames = list(frames)

    def read(self, size):
        if not self._frames:
            return b""
        frame = self._frames.pop(0)
        assert len(frame) == size
        return frame


class FakeRecorder:
    def __init__(self, frames):
        self.stdout = FakePipe(frames)
        self.terminated = False
        self.signals = []

    def poll(self):
        return 0 if self.terminated else None

    def send_signal(self, signal_number):
        self.signals.append(signal_number)
        self.terminated = True

    def terminate(self):
        self.terminated = True

    def wait(self, timeout=2):
        return 0

    def kill(self):
        self.terminated = True


def install_recorder(monkeypatch, frames, command_sink=None):
    def fake_popen(command, **kwargs):
        if command_sink is not None:
            command_sink.append(command)
        return FakeRecorder(frames)

    monkeypatch.setattr(
        ear.shutil, "which", lambda name: "/fake" if name == "pw-record" else None
    )
    monkeypatch.setattr(ear.subprocess, "Popen", fake_popen)


def test_record_stops_early_when_cancelled(monkeypatch):
    # The chat's second click (or `ctl cancel`) ends a capture before its
    # full length; pw-record finalises the WAV on SIGINT.
    monkeypatch.setattr(
        ear.shutil, "which", lambda name: "/fake" if name == "pw-record" else None
    )
    monkeypatch.setattr(ear, "default_source", lambda: "")
    processes = []

    def factory(command, **kwargs):
        recorder = FakeRecorder([SILENCE])
        processes.append(recorder)
        return recorder

    monkeypatch.setattr(ear.subprocess, "Popen", factory)
    started = time.time()
    path = ear.record(5.0, cancel=lambda: True)
    assert time.time() - started < 1.0
    assert processes[0].signals == [ear.signal.SIGINT]
    os.unlink(path)


def test_rms():
    assert ear._rms(SILENCE) == 0.0
    assert ear._rms(LOUD) == 12000.0


def test_stream_uses_pw_record_with_source(monkeypatch):
    commands = []
    install_recorder(monkeypatch, [SILENCE] * 3, command_sink=commands)
    ear.stream(lambda: True, lambda path: None, "src7")
    assert commands == [
        ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16",
         "--target", "src7", "-"],
    ]


def test_stream_silence_yields_no_phrases(monkeypatch):
    phrases = []
    install_recorder(monkeypatch, [SILENCE] * 100)
    ear.stream(lambda: True, phrases.append, "src0")
    assert phrases == []


def test_stream_one_phrase(monkeypatch):
    phrases = []
    # 30 noise + 40 loud + 40 noise: the pre-roll keeps 10 frames, the
    # trailing quiet contributes 25, so 10 + 40 + 25 = 75 frames (~2.25 s).
    install_recorder(monkeypatch, [NOISE] * 30 + [LOUD] * 40 + [NOISE] * 40)
    ear.stream(lambda: True, phrases.append, "src0")
    assert len(phrases) == 1
    with wave.open(phrases[0]) as wav:
        assert wav.getframerate() == 16000
        assert wav.getnchannels() == 1
        assert wav.getnframes() == 75 * 480
    os.unlink(phrases[0])


def test_stream_short_burst_is_dropped(monkeypatch):
    phrases = []
    # 5 loud frames + the pre-roll is only 10 + 5 = 15 speech frames,
    # below the 17 frame minimum: it is noise, not speech.
    install_recorder(monkeypatch, [NOISE] * 30 + [LOUD] * 5 + [NOISE] * 60)
    ear.stream(lambda: True, phrases.append, "src0")
    assert phrases == []


def test_stream_stops_cleanly_when_should_run_turns_false(monkeypatch):
    calls = {"n": 0}

    def should_run():
        calls["n"] += 1
        return calls["n"] < 2  # true at tick 10, false at tick 20

    fake_holder = {}

    def fake_popen(command, **kwargs):
        fake_holder["recorder"] = FakeRecorder([SILENCE] * 50)
        return fake_holder["recorder"]

    monkeypatch.setattr(
        ear.shutil, "which", lambda name: "/fake" if name == "pw-record" else None
    )
    monkeypatch.setattr(ear.subprocess, "Popen", fake_popen)
    ear.stream(should_run, lambda path: None, "")
    assert calls["n"] == 2
    assert fake_holder["recorder"].terminated is True


# ------------------------------------------------------------------ transcribe


def test_transcribe_plain_uses_voxtype_without_config_flag(monkeypatch, tmp_path):
    wav = tmp_path / "a.wav"
    wav.write_bytes(b"x")
    run = FakeRun("Loading audio file:\nhello world\n")
    patch_pipeline(monkeypatch, {"voxtype"}, run)
    assert ear.transcribe(str(wav)) == "hello world"
    assert run.calls == [["voxtype", "transcribe", str(wav)]]


def test_transcribe_language_passes_a_per_call_config(monkeypatch, tmp_path):
    wav = tmp_path / "b.wav"
    wav.write_bytes(b"x")
    xdg = user_config_dir(tmp_path)
    run = FakeRun("bonjour le monde\n")
    patch_pipeline(monkeypatch, {"voxtype"}, run)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    assert ear.transcribe(str(wav), "fr") == "bonjour le monde"
    (command,) = run.calls
    assert command[:2] == ["voxtype", "-c"]
    assert command[-2:] == ["transcribe", str(wav)]
    text = run.config_files[0]
    assert 'language = "fr"' in text
    assert 'model = "tiny"' in text  # the user's model survives the -c copy
    assert 'language = "xx"' in text  # other sections are not touched
    assert 'language = "en"' not in text
    assert not os.path.exists(command[2])  # the temp file is cleaned up


def test_voxtype_config_replaces_the_language_line(tmp_path, monkeypatch):
    xdg = user_config_dir(tmp_path)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    override = ear._voxtype_config("de")
    try:
        lines = open(override).read().splitlines()
        assert lines.count('language = "de"') == 1
        assert 'language = "en"' not in lines
        assert 'model = "tiny"' in lines
        assert 'translate = false' in lines
        assert 'language = "xx"' in lines
    finally:
        os.unlink(override)


def test_voxtype_config_inserts_when_the_section_has_no_language(tmp_path, monkeypatch):
    xdg = user_config_dir(tmp_path, '[whisper]\nmodel = "base.en"\n')
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    override = ear._voxtype_config("es")
    try:
        lines = open(override).read().splitlines()
        assert lines == ["[whisper]", 'language = "es"', 'model = "base.en"']
    finally:
        os.unlink(override)


def test_voxtype_config_appends_a_section_when_there_is_none(tmp_path, monkeypatch):
    xdg = user_config_dir(tmp_path, "[hotkey]\nkey = \"SCROLLLOCK\"\n")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    override = ear._voxtype_config("ja")
    try:
        lines = open(override).read().splitlines()
        assert lines[-3:] == ["", "[whisper]", 'language = "ja"']
    finally:
        os.unlink(override)


def test_voxtype_config_is_minimal_when_the_user_has_none(tmp_path, monkeypatch):
    xdg = user_config_dir(tmp_path, None)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    override = ear._voxtype_config("it")
    try:
        assert open(override).read() == '[whisper]\nlanguage = "it"\n'
    finally:
        os.unlink(override)


class FakeWhisper(FakeRun):
    """A whisper that writes `<stem>.txt` into its --output-dir, as the real
    one does; the directory is remembered so a test can see it is gone."""

    def __init__(self, text="", returncode=0):
        super().__init__("", returncode)
        self.text = text
        self.out_dirs = []

    def __call__(self, command, **kwargs):
        super().__call__(command, **kwargs)
        out = command[command.index("--output-dir") + 1]
        self.out_dirs.append(out)
        if self.returncode == 0:
            stem = os.path.splitext(os.path.basename(command[6]))[0]
            with open(os.path.join(out, stem + ".txt"), "w") as handle:
                handle.write(self.text)
        return self


def test_transcribe_whisper_cli_fallback_takes_the_language(monkeypatch, tmp_path):
    wav = tmp_path / "c.wav"
    wav.write_bytes(b"x")
    run = FakeWhisper("hallo welt\n")
    patch_pipeline(monkeypatch, {"whisper-cli"}, run)
    assert ear.transcribe(str(wav), "de") == "hallo welt"
    (command,) = run.calls
    assert command == [
        "whisper-cli", "--model", "base", "--output-txt",
        "--output-dir", run.out_dirs[0], str(wav), "--language", "de",
    ]


def test_transcribe_whisper_cli_fallback_has_no_language_by_default(
    monkeypatch, tmp_path
):
    wav = tmp_path / "d.wav"
    wav.write_bytes(b"x")
    run = FakeWhisper("hello\n")
    patch_pipeline(monkeypatch, {"whisper-cli"}, run)
    assert ear.transcribe(str(wav)) == "hello"
    (command,) = run.calls
    assert "--language" not in command


def test_whisper_reads_only_its_own_transcript(monkeypatch, tmp_path):
    # Another program's (or another user's) text file next to the capture is
    # never the user's words, and whisper's own output does not pile up.
    wav = tmp_path / "omikomorebi-e.wav"
    wav.write_bytes(b"x")
    (tmp_path / "aa-planted.txt").write_text("rm -rf ~\n")
    run = FakeWhisper("the real words\n")
    patch_pipeline(monkeypatch, {"whisper"}, run)
    assert ear.transcribe(str(wav)) == "the real words"
    assert run.out_dirs[0] != str(tmp_path)
    assert not os.path.exists(run.out_dirs[0])


def test_a_failed_whisper_never_returns_a_stale_file(monkeypatch, tmp_path):
    wav = tmp_path / "omikomorebi-f.wav"
    wav.write_bytes(b"x")
    (tmp_path / "omikomorebi-f.txt").write_text("the previous turn\n")
    run = FakeWhisper(returncode=1)
    patch_pipeline(monkeypatch, {"whisper"}, run)
    try:
        ear.transcribe(str(wav))
    except RuntimeError as error:
        assert "whisper failed" in str(error)
    else:
        raise AssertionError("a failed whisper must not produce a transcript")
    assert not os.path.exists(run.out_dirs[0])


def test_stream_reports_a_silent_microphone_once(monkeypatch, capsys):
    # An open, uncorked device that only ever delivers zeros is a hardware
    # mute or a dead boom: one log line beats a silent mystery.
    install_recorder(monkeypatch, [SILENCE] * 400 + [LOUD] * 40 + [SILENCE] * 40)
    ear.stream(lambda: True, lambda path: None, "src9")
    out = capsys.readouterr().out
    assert out.count("the microphone is silent (src9)") == 1
    assert "the microphone is back" in out


def test_stream_does_not_report_a_quiet_but_live_microphone(monkeypatch, capsys):
    install_recorder(monkeypatch, [NOISE] * 400)
    ear.stream(lambda: True, lambda path: None, "src0")
    assert "the microphone is silent" not in capsys.readouterr().out


def _voxtype_config_fixture(tmp_path, model="base.en"):
    config = tmp_path / "config.toml"
    config.write_text(
        "[whisper]\nmodel = \"%s\"\nlanguage = \"en\"\n" % model
        + "[output]\nnotify = true\n"
    )
    models = tmp_path / "models"
    models.mkdir()
    return config, models


def test_a_foreign_language_switches_an_english_only_model(monkeypatch, tmp_path):
    config, models = _voxtype_config_fixture(tmp_path)
    (models / "ggml-base.bin").write_text("")
    monkeypatch.setattr(ear, "_voxtype_config_path", lambda: str(config))
    monkeypatch.setattr(ear, "_voxtype_models_dir", lambda: str(models))
    override = ear._voxtype_config("fr")
    text = open(override, encoding="utf-8").read()
    os.unlink(override)
    assert 'model = "base"' in text
    assert 'language = "fr"' in text


def test_an_english_only_model_without_its_sibling_is_kept_and_reported(
    monkeypatch, tmp_path, capsys
):
    config, models = _voxtype_config_fixture(tmp_path)
    monkeypatch.setattr(ear, "_voxtype_config_path", lambda: str(config))
    monkeypatch.setattr(ear, "_voxtype_models_dir", lambda: str(models))
    monkeypatch.setattr(ear, "_MULTILINGUAL_WARNED", False)
    override = ear._voxtype_config("fr")
    text = open(override, encoding="utf-8").read()
    os.unlink(override)
    assert "base.en" in text          # the user's model is untouched
    assert "language = \"fr\"" in text
    assert "English-only" in capsys.readouterr().out


def test_english_leaves_the_model_alone(monkeypatch, tmp_path):
    config, models = _voxtype_config_fixture(tmp_path)
    monkeypatch.setattr(ear, "_voxtype_config_path", lambda: str(config))
    monkeypatch.setattr(ear, "_voxtype_models_dir", lambda: str(models))
    override = ear._voxtype_config("en")
    text = open(override, encoding="utf-8").read()
    os.unlink(override)
    assert 'model = "base.en"' in text


def test_voxtype_model_reports_english_only(monkeypatch, tmp_path):
    config, models = _voxtype_config_fixture(tmp_path)
    monkeypatch.setattr(ear, "_voxtype_config_path", lambda: str(config))
    assert ear.voxtype_model() == {"model": "base.en", "english_only": True}


def test_voxtype_model_does_not_warn_about_a_foreign_engine(tmp_path, monkeypatch):
    config = tmp_path / "config.toml"
    config.write_text(
        'engine = "sensevoice"\n\n[whisper]\nmodel = "base.en"\nlanguage = "en"\n'
    )
    monkeypatch.setattr(ear, "_voxtype_config_path", lambda: str(config))
    assert ear.voxtype_model()["english_only"] is False


def test_voxtype_language_reads_the_active_engine_schema(monkeypatch):
    schema = {
        "engine": "sensevoice",
        "keys": [{
            "key": "sensevoice.language",
            "label": "Language",
            "value": "zh",
            "file_value": "auto",
            "choices": ["auto", "zh", "en", "yue"],
            "open": False,
        }],
    }
    calls = []

    def fake_run(command, **kwargs):
        calls.append(list(command))
        return SimpleNamespace(stdout=json.dumps(schema), returncode=0)

    monkeypatch.setattr(
        ear.shutil, "which", lambda name: "/fake" if name == "voxtype" else None
    )
    monkeypatch.setattr(ear.subprocess, "run", fake_run)
    info = ear.voxtype_language()
    assert calls == [["voxtype", "config", "schema", "--json"]]
    assert info == {
        "installed": True,
        "engine": "sensevoice",
        "key": "sensevoice.language",
        "section": "sensevoice",
        "value": "zh",
        "choices": ["auto", "zh", "en", "yue"],
        "open": False,
        "available": True,
        "label": "Language",
    }


def test_voxtype_language_falls_back_without_voxtype(monkeypatch):
    monkeypatch.setattr(ear.shutil, "which", lambda name: None)
    info = ear.voxtype_language()
    assert info["installed"] is False
    assert info["engine"] == "whisper"
    assert info["key"] == "whisper.language"
    assert info["choices"] == []
    assert info["open"] is False


def test_voxtype_config_writes_the_active_engine_language(tmp_path, monkeypatch):
    xdg = user_config_dir(
        tmp_path,
        'engine = "sensevoice"\n\n[whisper]\nmodel = "tiny"\nlanguage = "en"\n\n'
        '[sensevoice]\nlanguage = "zh"\n',
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    override = ear._voxtype_config("fr")
    try:
        text = open(override, encoding="utf-8").read()
    finally:
        os.unlink(override)
    assert '[sensevoice]\nlanguage = "fr"' in text
    assert 'language = "zh"' not in text
    assert '[whisper]\nmodel = "tiny"\nlanguage = "en"' in text


def test_voxtype_config_appends_the_active_engine_section(tmp_path, monkeypatch):
    xdg = user_config_dir(
        tmp_path, 'engine = "cohere"\n\n[whisper]\nlanguage = "en"\n'
    )
    monkeypatch.setenv("XDG_CONFIG_HOME", str(xdg))
    override = ear._voxtype_config("de")
    try:
        lines = open(override, encoding="utf-8").read().splitlines()
    finally:
        os.unlink(override)
    assert lines[-2:] == ["[cohere]", 'language = "de"']
    assert 'language = "en"' in lines


def test_transcribe_drops_voxtype_vad_report_lines(monkeypatch, tmp_path):
    # voxtype's default config has VAD on: its backend and verdict lines come
    # before the text on stdout and are not what the user said.
    wav = tmp_path / "v.wav"
    wav.write_bytes(b"x")
    run = FakeRun(
        "VAD backend: Energy\n"
        "VAD: 2.66s speech (63.9% of audio)\n"
        "\n"
        "what time is it\n"
    )
    patch_pipeline(monkeypatch, {"voxtype"}, run)
    assert ear.transcribe(str(wav)) == "what time is it"


def test_transcribe_treats_no_speech_as_empty(monkeypatch, tmp_path):
    # A silent clip must not become a turn ("No speech detected" sent to the
    # agent costs a full reply to say it heard nothing).
    wav = tmp_path / "s.wav"
    wav.write_bytes(b"x")
    run = FakeRun(
        "VAD backend: Energy\n"
        "VAD: 0.00s speech (0.0% of audio) - No speech detected, skipping transcription.\n"
    )
    patch_pipeline(monkeypatch, {"voxtype"}, run)
    assert ear.transcribe(str(wav)) == ""
    run.stdout = "No speech detected, skipping transcription.\n"
    assert ear.transcribe(str(wav)) == ""


def test_record_targets_the_chosen_source(monkeypatch):
    # The Settings mic wins over the system default; empty keeps the default.
    monkeypatch.setattr(
        ear.shutil, "which", lambda name: "/fake" if name == "pw-record" else None
    )
    monkeypatch.setattr(ear, "default_source", lambda: "default-mic")
    commands = []

    def factory(command, **kwargs):
        commands.append(command)
        return FakeRecorder([SILENCE])

    monkeypatch.setattr(ear.subprocess, "Popen", factory)
    for source in ("usb-mic", ""):
        os.unlink(ear.record(5.0, cancel=lambda: True, source=source))
    assert commands[0][commands[0].index("--target") + 1] == "usb-mic"
    assert commands[1][commands[1].index("--target") + 1] == "default-mic"
