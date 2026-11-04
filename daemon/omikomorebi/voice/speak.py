"""Voice output: piper (default when enabled) or a self-hosted GPT-SoVITS.

Off by default (the bubble is the product); when the user turns it on, the
words they see are the words they hear. Everything is fire-and-forget: a
failed synth never takes the conversation down, and the avatar's mouth is
driven from the RMS envelope of the audio actually playing.

The settings file itself lives in `omikomorebi.config`; this module only
reads it to know which engine to run and how to talk to it.
"""

from __future__ import annotations

import array
import math
import os
import shutil
import subprocess
import tempfile
import urllib.parse
import urllib.request
import wave
from pathlib import Path

from .. import config
from ..config import DEFAULT_MODEL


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
        elif provider == "sovits":
            _sovits(text, path, settings.get("sovits") or {})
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
    binary = shutil.which("piper")
    model = os.path.expanduser(str(opts.get("model") or DEFAULT_MODEL))
    if not os.path.isfile(model):
        raise RuntimeError(f"piper voice not found: {model}")
    if binary is None:
        # The PyPI package installs `piper` into ~/.local/bin, which a systemd
        # session may not have on PATH.
        binary = os.path.expanduser("~/.local/bin/piper")
    if not os.path.isfile(binary):
        raise RuntimeError("piper not installed (uv tool install piper-tts)")
    command = [binary, "-m", model, "-f", path]
    length_scale = float(opts.get("length_scale") or 1.0)
    if length_scale != 1.0:
        command += ["--length-scale", str(length_scale)]
    result = subprocess.run(
        command, input=text.encode(), capture_output=True, timeout=180
    )
    if result.returncode != 0 or not os.path.getsize(path):
        raise RuntimeError("piper failed: " + result.stderr.decode(errors="replace")[-160:])


def _sovits(text: str, path: str, opts: dict) -> None:
    base = str(opts.get("url") or "").rstrip("/")
    if not base:
        raise RuntimeError("soVITS url not configured")
    query = {
        "text": text,
        "text_language": str(opts.get("prompt_lang") or "ja"),
        "refer_wav_path": str(opts.get("ref_audio") or ""),
        "prompt_text": str(opts.get("prompt_text") or ""),
        "prompt_language": str(opts.get("prompt_lang") or "ja"),
    }
    url = base + "/tts?" + urllib.parse.urlencode(query)
    with urllib.request.urlopen(url, timeout=180) as response:
        data = response.read()
    if len(data) < 128:
        raise RuntimeError("soVITS returned no audio")
    Path(path).write_bytes(data)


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
