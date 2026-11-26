"""Synthesize the training audio with piper: positives and hard negatives.

    python generate.py            # resume-safe: existing clips are kept

One clip per (phrase, voice, rate, pitch) under
`<work>/audio/{pos,neg}/`, always 16 kHz mono, trimmed, normalized, and padded
to 2.6 s with the speech at the end, so a 16-frame feature window ending on
the phrase has the same ~2 s of context the runtime gives it.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import numpy as np

import tools
from phrases import (
    DISTRACTORS,
    NEGATIVES,
    POSITIVES,
    RATES,
    RESAMPLES,
    VOICES,
    VOICE_BASE,
)


def piper_binary() -> str:
    found = shutil.which("piper")
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "piper"
    if fallback.is_file():
        return str(fallback)
    raise SystemExit("piper not installed (uv tool install piper-tts)")


def voice_model(voice_id: str, remote: str, size: int) -> Path:
    base = tools.work_dir() / "voices" / voice_id
    model = tools.download(
        f"{VOICE_BASE}/{remote}/{voice_id}.onnx", base.with_suffix(".onnx"), size
    )
    tools.download(
        f"{VOICE_BASE}/{remote}/{voice_id}.onnx.json",
        Path(str(base) + ".onnx.json"),
    )
    return model


def render(binary: str, model: Path, text: str, rate: float) -> tuple[np.ndarray, int]:
    fd, path = tempfile.mkstemp(prefix="wakeword-", suffix=".wav")
    os.close(fd)
    try:
        result = subprocess.run(
            [binary, "-m", str(model), "-f", path, "--length-scale", str(rate)],
            input=text.encode(),
            capture_output=True,
            timeout=120,
        )
        if result.returncode != 0 or os.path.getsize(path) == 0:
            raise RuntimeError(
                "piper failed: " + result.stderr.decode(errors="replace")[-200:]
            )
        return tools.read_wav(Path(path))
    finally:
        try:
            os.unlink(path)
        except OSError:
            pass


def slug(text: str) -> str:
    return "".join(char if char.isalnum() else "-" for char in text).strip("-")


def prepare(samples: np.ndarray, sr: int, pitch: float) -> np.ndarray:
    audio = tools.resample(samples, sr, tools.SR)
    audio = tools.normalize(tools.trim(audio))
    if pitch != 1.0:
        audio = tools.resample(audio, int(round(tools.SR * pitch)), tools.SR)
    # The phrase ends near the end of the clip: a 16-frame embedding window
    # needs ~2.0 s of context (76 mel frames of look-back plus 15 steps), so
    # the clip is 2.6 s with the speech at the end. That is what the runtime
    # sees when the wake word completes.
    head = np.zeros(int(0.15 * tools.SR), dtype=np.int16)
    tail = np.zeros(int(0.15 * tools.SR), dtype=np.int16)
    audio = np.concatenate([head, audio, tail])
    if len(audio) < int(2.6 * tools.SR):
        audio = np.concatenate(
            [np.zeros(int(2.6 * tools.SR) - len(audio), dtype=np.int16), audio]
        )
    return audio


def main() -> int:
    binary = piper_binary()
    work = tools.work_dir()
    audio_dir = work / "audio"
    manifest = {
        "piper": binary,
        "voices": {},
        "positives": [],
        "negatives": [],
    }
    for voice_id, remote, size in VOICES:
        manifest["voices"][voice_id] = str(voice_model(voice_id, remote, size))

    jobs = [(phrase, True) for phrase in POSITIVES] + [
        (phrase, False) for phrase in NEGATIVES + DISTRACTORS
    ]
    made = 0
    for phrase, positive in jobs:
        for voice_id, _, _ in VOICES:
            model = Path(manifest["voices"][voice_id])
            rates = RATES if positive else (1.0,)
            pitches = RESAMPLES if positive else (1.0,)
            for rate in rates:
                for pitch in pitches:
                    folder = audio_dir / ("pos" if positive else "neg")
                    name = f"{slug(phrase)}__{voice_id}__r{rate:.2f}__p{pitch:.2f}.wav"
                    out = folder / name
                    if out.is_file() and out.stat().st_size > 0:
                        samples = None
                    else:
                        try:
                            samples, sr = render(binary, model, phrase, rate)
                        except Exception as error:  # noqa: BLE001 - reported below
                            tools.log(f"{name}: {error}")
                            continue
                        tools.write_wav(out, prepare(samples, sr, pitch))
                        made += 1
                    row = {
                        "path": str(out),
                        "text": phrase,
                        "voice": voice_id,
                        "rate": rate,
                        "pitch": pitch,
                    }
                    manifest["positives" if positive else "negatives"].append(row)
        tools.log(f"{phrase!r}: {len(manifest['positives' if positive else 'negatives'])} clips so far")

    manifest["counts"] = {
        "positives": len(manifest["positives"]),
        "negatives": len(manifest["negatives"]),
        "new": made,
    }
    tools.save_manifest(manifest)
    print(json.dumps(manifest["counts"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
