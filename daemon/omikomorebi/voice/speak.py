"""Voice output: piper, the local CPU-only engine.

Off by default (the bubble is the product); when the user turns it on, the
words they see are the words they hear. Everything is fire-and-forget: a
failed synth never takes the conversation down, and the avatar's mouth is
driven from the RMS envelope of the audio actually playing.

The settings file itself lives in `omikomorebi.config`; this module only
reads it to know whether voice is on and where the piper model lives.
"""

from __future__ import annotations

import array
import math
import os
import shutil
import subprocess
import tempfile
import wave
from pathlib import Path

from .. import config
from ..config import DEFAULT_MODEL


# ------------------------------------------------------------ install & voices


def voices_dir() -> Path:
    """Where a piper voice lives: a `.onnx` plus its `.onnx.json` sidecar."""
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(Path.home(), ".local", "share")
    return Path(base) / "piper" / "voices"


def binary() -> str:
    """The piper executable, or "" when it is not installed.

    The PyPI package installs `piper` into ~/.local/bin, which a systemd
    session may not have on PATH, so that folder is the second look.
    """
    found = shutil.which("piper")
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "piper"
    return str(fallback) if fallback.is_file() else ""


def installed() -> bool:
    return bool(binary())


def catalogue() -> list[dict]:
    """The voices the settings card can offer, the configured one first.

    Nothing installs or downloads a voice: this only reports what is on disk
    (the voices folder, plus the folder of the configured model when it lives
    elsewhere). The configured model is always a row, marked `(missing)` when
    the file has gone, so the picker never silently drops the model the
    daemon would try to use.
    """
    opts = config.config().get("piper") or {}
    current = Path(os.path.expanduser(str(opts.get("model") or DEFAULT_MODEL)))
    folders = [voices_dir()]
    if current.parent not in folders:
        folders.append(current.parent)
    found: dict[str, str] = {}
    for folder in folders:
        try:
            paths = sorted(folder.glob("*.onnx"))
        except OSError:
            continue
        for path in paths:
            found.setdefault(str(path), path.stem)
    current_id = str(current)
    rows = [
        {"id": path, "text": text, "current": path == current_id}
        for path, text in found.items()
    ]
    if not any(row["current"] for row in rows):
        rows.insert(
            0,
            {"id": current_id, "text": current.stem + " (missing)", "current": True},
        )
    # The current row leads; the rest read like a voice list.
    rows.sort(key=lambda row: (not row["current"], row["text"].lower()))
    return rows


# ------------------------------------------------------------------ synthesis


def synth(text: str) -> str:
    """Text → a temporary WAV path (caller unlinks). Raises on failure."""
    text = text.strip()
    if not text:
        raise ValueError("nothing to say")
    settings = config.config()
    provider = settings.get("tts", "off")
    fd, path = tempfile.mkstemp(prefix="omikomorebi-tts-", suffix=".wav")
    os.close(fd)
    try:
        if provider == "piper":
            _piper(text, path, settings.get("piper") or {})
        else:
            raise RuntimeError("voice output is off")
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return path


def _piper(text: str, path: str, opts: dict) -> None:
    executable = binary()
    model = os.path.expanduser(str(opts.get("model") or DEFAULT_MODEL))
    if not os.path.isfile(model):
        raise RuntimeError(f"piper voice not found: {model}")
    if not executable:
        raise RuntimeError("piper not installed (uv tool install piper-tts)")
    command = [executable, "-m", model, "-f", path]
    length_scale = float(opts.get("length_scale") or 1.0)
    if length_scale != 1.0:
        command += ["--length-scale", str(length_scale)]
    result = subprocess.run(
        command, input=text.encode(), capture_output=True, timeout=180
    )
    if result.returncode != 0 or not os.path.getsize(path):
        raise RuntimeError("piper failed: " + result.stderr.decode(errors="replace")[-160:])


# -------------------------------------------------------------------- envelope

HOP_SECONDS = 0.02
ATTACK = 0.35
RELEASE = 0.18
GAIN = 3.2
FLOOR = 0.02
SAMPLES = 64


def envelope(wav_path: str) -> list[float]:
    """RMS envelope of the WAV: 20 ms hops, attack/release smoothed, 0..1.

    The values are pooled to ~64 points so the socket line stays small; the
    avatar interpolates between them.
    """
    with wave.open(wav_path) as wav:
        rate = wav.getframerate()
        channels = wav.getnchannels()
        width = wav.getsampwidth()
        frames = wav.readframes(wav.getnframes())
    if width != 2:
        return []
    values = array.array("h")
    values.frombytes(frames)
    if channels > 1:
        values = array.array("h", values[0::channels])
    hop = max(1, int(rate * HOP_SECONDS))
    smooth = 0.0
    curve: list[float] = []
    for start in range(0, len(values), hop):
        block = values[start : start + hop]
        if not block:
            break
        rms = math.sqrt(sum(sample * sample for sample in block) / len(block)) / 32768.0
        smooth += (rms - smooth) * (ATTACK if rms > smooth else RELEASE)
        curve.append(min(1.0, max(FLOOR, smooth * GAIN)))
    if not curve:
        return []
    buckets = min(SAMPLES, len(curve))
    step = len(curve) / buckets
    return [
        round(max(curve[int(i * step) : max(int((i + 1) * step), int(i * step) + 1)]), 3)
        for i in range(buckets)
    ]


def duration(wav_path: str) -> float:
    try:
        with wave.open(wav_path) as wav:
            return wav.getnframes() / float(wav.getframerate() or 1)
    except (OSError, wave.Error):
        return 0.0


# ------------------------------------------------------------------ playback


def play(wav_path: str) -> subprocess.Popen | None:
    for binary in ("pw-play", "paplay", "aplay"):
        if shutil.which(binary):
            return subprocess.Popen(
                [binary, wav_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    return None
