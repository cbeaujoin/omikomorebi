"""The ears: capture 16 kHz mono, transcribe with the machine's own voxtype.

`voxtype record` drives voxtype's daemon and puts text in the clipboard — the
wrong pipe for a conversation. Its `voxtype transcribe <file>` verb takes a
16 kHz mono WAV and prints the text; so the companion records its own WAV and
hands it over. No model, no settings surface, no fork of voxtype.

Fallbacks when voxtype is absent: `whisper` / `whisper-cli`, then a
`whisper_api` OpenAI-compatible endpoint from the environment. If none works,
the caller gets a clear error and the visual companion keeps working.
"""

from __future__ import annotations

import json
import math
import os
import re
import shutil
import signal
import struct
import subprocess
import tempfile
import time
import urllib.request
import wave

ANSI = re.compile(r"\x1b\[[0-9;]*m")
LOG_PREFIX = (
    "Loading audio file:", "Audio format:", "Processing", "Zero samples",
    "Error:", "WARNING", "INFO", "DEBUG", "using local whisper",
    # voxtype's VAD is on by default and reports on stdout before the text.
    "VAD backend:", "VAD:", "Using Whisper VAD", "Whisper VAD unavailable",
    "Unknown VAD backend",
)
# voxtype's VAD verdict on a silent clip: nothing was transcribed, so the
# whole capture is empty rather than a sentence for the agent.
NO_SPEECH = "No speech detected"

# Whisper-family silence hallucinations; ignored rather than shown as speech.
NOISE = {"", "you", "thank you", "thanks", "thank you.", "subtitles by", "."}


def available() -> bool:
    return shutil.which("voxtype") is not None


def default_source() -> str:
    """The system's default microphone, or a sensible first source.

    A machine can have sources without any marked default (this one does), and
    `pw-record` then refuses to start; take `pactl`'s answer when it has one,
    else prefer a source named "Microphone" in `wpctl status`.
    """
    if shutil.which("pactl"):
        result = subprocess.run(
            ["pactl", "get-default-source"], capture_output=True, text=True, timeout=5
        )
        value = result.stdout.strip()
        if value and value != "@DEFAULT_SOURCE@":
            return value
    if shutil.which("wpctl"):
        result = subprocess.run(["wpctl", "status"], capture_output=True, text=True, timeout=5)
        sources: list[tuple[str, str]] = []
        inside = False
        for line in result.stdout.splitlines():
            if "Sources:" in line:
                inside = True
                continue
            if inside and ("Filters:" in line or "Streams:" in line):
                break
            if inside:
                match = re.search(r"(\d+)\.\s+(.+?)\s+\[", line)
                if match:
                    sources.append((match.group(1), match.group(2)))
        for node_id, name in sources:
            if "microphone" in name.lower():
                return node_id
        if sources:
            return sources[0][0]
    return ""


def record(seconds: float = 4.0, cancel=None, source: str = "") -> str:
    """Record up to `seconds` of 16 kHz mono audio into a temp WAV.

    `cancel` is polled a few times a second; when it returns true the
    recorder stops early and whatever was captured is kept — the chat's
    microphone button uses that to make a second click end the capture.
    `source` is the microphone picked in Settings (`listen.source`); empty
    means the system default, as for `stream`. Only pipewire's `pw-record`
    can target it: the `arecord` fallback records the ALSA default.
    """
    fd, path = tempfile.mkstemp(prefix="omikomorebi-", suffix=".wav")
    os.close(fd)
    if shutil.which("pw-record"):
        command = [
            "pw-record", "--rate", "16000", "--channels", "1",
            "--format", "s16",
        ]
        source = source or default_source()
        if source:
            command += ["--target", source]
        command.append(path)
    elif shutil.which("arecord"):
        command = [
            "arecord", "-q", "-f", "S16_LE", "-r", "16000", "-c", "1",
            "-d", str(max(1, int(seconds))), path,
        ]
    else:
        os.unlink(path)
        raise RuntimeError("no recorder: install pipewire (pw-record) or alsa-utils (arecord)")
    # Both recorders finalise the WAV on SIGINT; polling (instead of a single
    # blocking wait) lets a click end the capture before its full length.
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    deadline = time.time() + seconds
    try:
        while process.poll() is None:
            if cancel is not None and cancel():
                break
            if time.time() >= deadline:
                break
            time.sleep(0.05)
    finally:
        if process.poll() is None:
            process.send_signal(signal.SIGINT)
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()
    return path


def _voxtype_config_path() -> str:
    config_home = os.environ.get("XDG_CONFIG_HOME", "").strip()
    if not config_home:
        config_home = os.path.join(os.path.expanduser("~"), ".config")
    return os.path.join(config_home, "voxtype", "config.toml")


def _voxtype_models_dir() -> str:
    data_home = os.environ.get("XDG_DATA_HOME", "").strip()
    if not data_home:
        data_home = os.path.join(os.path.expanduser("~"), ".local", "share")
    return os.path.join(data_home, "voxtype", "models")


def _voxtype_model_line(lines: list[str]) -> str:
    """The `model = ...` value inside the user's [whisper] section, if any."""
    in_whisper = False
    for line in lines:
        if line.strip().startswith("["):
            in_whisper = line.strip().lower() == "[whisper]"
            continue
        if not in_whisper:
            continue
        match = re.match(r'^\s*model\s*=\s*"(?P<value>[^"]*)"', line)
        if match:
            return match.group("value").strip()
    return ""


def _voxtype_engine(lines: list[str]) -> str:
    """The active engine from the user's top-level config (`whisper` default).

    voxtype's schema reads the same file; parsing it here keeps a transcription
    from spending another process just to learn which section owns `language`.
    """
    for line in lines:
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        if stripped.startswith("["):
            break  # engine is a top-level key, before the first section
        match = re.match(
            r"^engine\s*=\s*(?:\"([^\"]*)\"|'([^']*)'|([A-Za-z0-9_-]+))", line
        )
        if match:
            value = next((group for group in match.groups() if group), "")
            if value:
                return value
    return "whisper"


def voxtype_model() -> dict:
    """What voxtype is configured with, for the settings card.

    `english_only` is the fact the language picker needs: a `.en` whisper model
    cannot transcribe another language at all, whatever `language` says. It is
    only relevant while whisper is the active engine.
    """
    try:
        with open(_voxtype_config_path(), "r", encoding="utf-8") as user:
            lines = user.read().splitlines()
    except OSError:
        return {"model": "", "english_only": False}
    model = _voxtype_model_line(lines)
    name = model.rsplit("/", 1)[-1]
    english = name.endswith(".en") or name.endswith(".en.bin")
    return {
        "model": model,
        "english_only": english and _voxtype_engine(lines) == "whisper",
    }


def voxtype_language() -> dict:
    """The active engine's language key, as voxtype itself describes it.

    voxtype 1.2 exposes `config schema --json` for exactly this: it names the
    active engine, the `<engine>.language` key, its choices and whether the
    value is open-ended. The settings picker consumes that instead of assuming
    every engine has a `[whisper]` section. A missing/broken schema still gives
    the card a whisper-shaped fallback, so Settings never fails to open.
    """
    result = {
        "installed": available(),
        "engine": "whisper",
        "key": "whisper.language",
        "section": "whisper",
        "value": "",
        "choices": [],
        "open": False,
        "available": False,
        "label": "Language",
    }
    if not result["installed"]:
        return result
    try:
        reply = subprocess.run(
            ["voxtype", "config", "schema", "--json"],
            capture_output=True, text=True, timeout=10,
        )
        schema = json.loads(reply.stdout)
        if not isinstance(schema, dict):
            return result
        engine = str(schema.get("engine") or "whisper").strip() or "whisper"
        key = engine + ".language"
        info = {}
        keys = schema.get("keys")
        if isinstance(keys, list):
            for row in keys:
                if isinstance(row, dict) and str(row.get("key") or "") == key:
                    info = row
                    break
        choices = info.get("choices")
        result.update({
            "installed": True,
            "engine": engine,
            "key": key,
            "section": engine,
            "value": str(info.get("value") or info.get("file_value") or ""),
            "choices": (
                [str(item).strip() for item in choices if str(item).strip()]
                if isinstance(choices, list) else []
            ),
            "open": info.get("open") is True,
            "available": bool(info),
            "label": str(info.get("label") or "Language"),
        })
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return result


_MULTILINGUAL_WARNED = False


def _multilingual_model(model: str, language: str) -> str:
    """The whisper model to use for `language`.

    voxtype ships `base.en` by default: an English-only model, which no
    `language` value can make transcribe French. When the setting asks for
    another language, switch to the multilingual sibling (`base` for `base.en`)
    if it is installed, and say so once when it is not.
    """
    global _MULTILINGUAL_WARNED
    english = ("", "auto", "en", "en-us", "en-gb", "english")
    value = str(model or "").strip()
    if not value or language.strip().lower() in english:
        return value
    if os.path.isabs(value):
        if not value.endswith(".en.bin"):
            return value
        candidate = value[: -len(".en.bin")] + ".bin"
    else:
        if not value.endswith(".en"):
            return value
        candidate = value[: -len(".en")]
        candidate_path = os.path.join(_voxtype_models_dir(), "ggml-" + candidate + ".bin")
        if not os.path.exists(candidate_path):
            if not _MULTILINGUAL_WARNED:
                _MULTILINGUAL_WARNED = True
                print(
                    "omikomorebi: voxtype's "
                    + value
                    + " model is English-only, so "
                    + language
                    + " will not transcribe correctly — install a multilingual "
                    "model (`voxtype info models`; `base` is the same size)",
                    flush=True,
                )
            return value
        return candidate
    if not os.path.exists(candidate):
        if not _MULTILINGUAL_WARNED:
            _MULTILINGUAL_WARNED = True
            print(
                "omikomorebi: "
                + value
                + " is an English-only whisper model; install its multilingual "
                "sibling for " + language,
                flush=True,
            )
        return value
    return candidate


def _voxtype_config(language: str) -> str:
    """The per-call voxtype config: the user's config with the active engine's
    `language` forced to the one the user picked. `voxtype -c` replaces the
    user's config instead of layering on it, so it is copied first to keep
    their model and threads. Returns a temp path the caller must unlink.
    """
    try:
        with open(_voxtype_config_path(), "r", encoding="utf-8") as user:
            lines = user.read().splitlines()
    except OSError:
        lines = []
    engine = _voxtype_engine(lines)
    section = "[%s]" % engine

    def is_engine(line: str) -> bool:
        return line.strip().lower() == section.lower()

    def is_language(line: str) -> bool:
        return re.match(r"^\s*language\s*=", line) is not None

    def is_model(line: str) -> bool:
        return re.match(r"^\s*model\s*=", line) is not None

    # Only whisper has an English-only `.en` model whose multilingual sibling
    # can be swapped for this one call (see _multilingual_model).
    model = (
        _multilingual_model(_voxtype_model_line(lines), language)
        if engine == "whisper" else ""
    )
    rewrite_model = bool(model) and model != _voxtype_model_line(lines)

    out = []
    in_engine = False
    replaced = False
    model_replaced = False
    for line in lines:
        if line.strip().startswith("["):
            in_engine = is_engine(line)
        elif in_engine and is_language(line) and not replaced:
            out.append('language = "%s"' % language)
            replaced = True
            continue
        elif in_engine and rewrite_model and is_model(line) and not model_replaced:
            out.append('model = "%s"' % model)
            model_replaced = True
            continue
        out.append(line)
    if not replaced:
        # No language line in the active section: insert one right after its
        # header, or append a minimal section when the user has no config.
        inserted = False
        for index, line in enumerate(out):
            if is_engine(line):
                out.insert(index + 1, 'language = "%s"' % language)
                inserted = True
                break
        if not inserted:
            if out:
                out.append("")
            out += [section, 'language = "%s"' % language]

    fd, override = tempfile.mkstemp(prefix="voxtype-omikomorebi-", suffix=".toml")
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write("\n".join(out) + "\n")
    return override


def transcribe(path: str, language: str = "") -> str:
    override = ""
    try:
        if shutil.which("voxtype"):
            command = ["voxtype", "transcribe", path]
            if language:
                # voxtype 1.2 has a top-level --language flag, but -c with a
                # per-call copy keeps the user's model/threads and lets us
                # switch an .en model for its multilingual sibling — the flag
                # alone cannot do that.
                override = _voxtype_config(language)
                command = ["voxtype", "-c", override, "transcribe", path]
            result = subprocess.run(command, capture_output=True, text=True, timeout=180)
            # voxtype mixes its log lines into stdout; keep the text that is
            # not a status line (the transcription is the last plain line).
            lines = []
            for raw in (result.stdout or "").splitlines():
                line = ANSI.sub("", raw).strip()
                if NO_SPEECH in line:
                    return ""
                if not line or line.startswith(LOG_PREFIX) or re.match(r"^\d{4}-", line):
                    continue
                lines.append(line)
            text = " ".join(lines).strip()
            return "" if text.lower() in NOISE else text
        for binary in ("whisper", "whisper-cli"):
            if shutil.which(binary):
                # A private output directory, and only the file named after
                # this capture: the capture lives in the shared temp dir, and
                # "the first .txt in it" was any other program's (or user's)
                # file, or the last turn's transcript, never cleaned up.
                with tempfile.TemporaryDirectory(prefix="omikomorebi-whisper-") as out:
                    command = [
                        binary, "--model", "base", "--output-txt", "--output-dir",
                        out, path,
                    ]
                    if language:
                        command += ["--language", language]
                    result = subprocess.run(
                        command, capture_output=True, text=True, timeout=300,
                    )
                    if result.returncode != 0:
                        raise RuntimeError("whisper failed")
                    stem = os.path.splitext(os.path.basename(path))[0]
                    try:
                        with open(
                            os.path.join(out, stem + ".txt"), encoding="utf-8"
                        ) as handle:
                            text = handle.read().strip()
                    except OSError:
                        continue
                return "" if text.lower() in NOISE else text
        endpoint = os.environ.get("WHISPER_API_BASE", "").rstrip("/")
        key = os.environ.get("WHISPER_API_KEY", "")
        if endpoint and key:
            with open(path, "rb") as audio:
                boundary = "----omikomorebi"
                body = (
                    f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; "
                    f"filename=\"audio.wav\"\r\nContent-Type: audio/wav\r\n\r\n"
                ).encode() + audio.read()
                if language:
                    body += (
                        f"\r\n--{boundary}\r\nContent-Disposition: form-data; "
                        f"name=\"language\"\r\n\r\n{language}"
                    ).encode()
                body += f"\r\n--{boundary}--\r\n".encode()
            request = urllib.request.Request(
                endpoint + "/audio/transcriptions",
                data=body,
                headers={
                    "Authorization": "Bearer " + key,
                    "Content-Type": f"multipart/form-data; boundary={boundary}",
                },
                method="POST",
            )
            with urllib.request.urlopen(request, timeout=120) as response:
                return str(json.loads(response.read()).get("text") or "").strip()
        raise RuntimeError(
            "nothing can hear you: install voxtype (or whisper), or set "
            "WHISPER_API_BASE/WHISPER_API_KEY"
        )
    finally:
        if override:
            try:
                os.unlink(override)
            except OSError:
                pass


def hear(
    seconds: float = 4.0, language: str = "", cancel=None, source: str = ""
) -> str:
    path = record(seconds, cancel, source=source)
    try:
        # A cancelled capture is not a transcription job: the caller wants the
        # turn dropped, not half a sentence sent to the agent.
        if cancel is not None and cancel():
            return ""
        return transcribe(path, language)
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def _rms(data: bytes) -> float:
    count = len(data) // 2
    if count <= 0:
        return 0.0
    samples = struct.unpack("<%dh" % count, data[: count * 2])
    return math.sqrt(sum(sample * sample for sample in samples) / count)


def _write_wav(path: str, frames: list[bytes]) -> None:
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(16000)
        handle.writeframes(b"".join(frames))


def stream(
    should_run,
    on_phrase,
    source: str = "",
    frame_ms: int = 30,
    threshold_floor: float = 280.0,
) -> None:
    """Always-listening capture with an energy VAD.

    Opens the microphone once, reads 16 kHz mono s16 frames, and calls
    `on_phrase(wav_path)` for each speech segment. `should_run()` is polled a
    few times a second; when it returns false the recorder is released and
    the function returns. The heavy work (whisper) belongs in `on_phrase` on
    another thread; this loop only does RMS arithmetic (measured ~0.4% of one
    core on this machine).
    """
    if shutil.which("pw-record"):
        command = ["pw-record", "--rate", "16000", "--channels", "1", "--format", "s16"]
        if source:
            command += ["--target", source]
        command.append("-")
    elif shutil.which("arecord"):
        command = [
            "arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", "16000", "-c", "1", "-",
        ]
    else:
        raise RuntimeError("no recorder: install pipewire (pw-record) or alsa-utils (arecord)")

    process = subprocess.Popen(
        command, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL
    )
    frame_bytes = max(2, int(16000 * frame_ms / 1000) * 2)
    pre_roll = 10          # 300 ms kept before speech starts
    silence_frames = 25    # 750 ms of quiet ends a phrase
    min_speech = 17        # 510 ms shortest phrase
    max_frames = 500       # 15 s longest phrase
    check_every = 10       # poll should_run() every 300 ms
    # A capture device can be open, uncorked and delivering pure silence — a
    # hardware mute switch, a dead boom, the wrong source. Nothing in the
    # plugin can tell a user why the ear is deaf, so say it once in the log.
    silent_floor = 4.0
    silent_frames = max(1, int(10000 / frame_ms))
    silent = 0
    silent_reported = False
    noise = 0.0
    voiced = False
    quiet = 0
    pre: list[bytes] = []
    frames: list[bytes] = []
    tick = 0
    try:
        while True:
            tick += 1
            if tick % check_every == 0 and not should_run():
                break
            data = process.stdout.read(frame_bytes)
            if not data:
                break
            if len(data) < frame_bytes:
                data += b"\x00" * (frame_bytes - len(data))
            level = _rms(data)
            if level < silent_floor:
                silent += 1
                if silent == silent_frames and not silent_reported:
                    silent_reported = True
                    print(
                        "omikomorebi: the microphone is silent ("
                        + (source or "default source")
                        + ") — check its mute switch or the input device",
                        flush=True,
                    )
            elif silent_reported:
                silent_reported = False
                print("omikomorebi: the microphone is back", flush=True)
            if not voiced:
                noise = level if noise == 0.0 else noise * 0.98 + level * 0.02
                threshold = max(threshold_floor, noise * 3.0)
                pre.append(data)
                if len(pre) > pre_roll:
                    pre.pop(0)
                if level > threshold:
                    voiced = True
                    quiet = 0
                    frames = list(pre) + [data]
                    pre = []
                continue

            frames.append(data)
            quiet = 0 if level > threshold else quiet + 1
            if quiet < silence_frames and len(frames) < max_frames:
                continue
            if len(frames) - silence_frames >= min_speech:
                handle, path = tempfile.mkstemp(prefix="omikomorebi-", suffix=".wav")
                os.close(handle)
                try:
                    _write_wav(path, frames)
                    on_phrase(path)
                except Exception:  # noqa: BLE001 - a phrase must not kill the ear
                    try:
                        os.unlink(path)
                    except OSError:
                        pass
            voiced = False
            quiet = 0
            pre = []
            frames = []
    finally:
        try:
            process.terminate()
        except OSError:
            pass
        try:
            process.wait(timeout=2)
        except subprocess.TimeoutExpired:
            process.kill()
