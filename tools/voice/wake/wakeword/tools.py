"""Shared plumbing for the wake-word training tools.

No torch here: `generate.py` and `features.py` run in the training venv but
only need numpy, scipy and openWakeWord. The work dir (audio, features, the
run) lives under the data dir, never in the repository.
"""

from __future__ import annotations

import hashlib
import json
import os
import sys
import urllib.request
import wave
from pathlib import Path

import numpy as np

REPO = Path(__file__).resolve().parents[2]
SR = 16000


def work_dir() -> Path:
    raw = os.environ.get("WAKEWORD_DIR")
    base = Path(raw).expanduser() if raw else (
        Path.home() / ".local" / "share" / "omikomorebi" / "wakewords" / "_work"
    )
    base.mkdir(parents=True, exist_ok=True)
    return base


def log(message: str) -> None:
    print(f"wakeword: {message}", file=sys.stderr, flush=True)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def download(url: str, dest: Path, expected_size: int = 0) -> Path:
    """Fetch `url` once, resumably enough for a retry; verify the size."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size > 0:
        if not expected_size or dest.stat().st_size == expected_size:
            return dest
        log(f"re-fetching {dest.name} (size changed)")
    part = dest.with_name(dest.name + ".part")
    log(f"downloading {dest.name}")
    with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as out:
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            out.write(block)
    size = part.stat().st_size
    if expected_size and size != expected_size:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{dest.name}: size {size} != {expected_size}")
    os.replace(part, dest)
    return dest


def read_wav(path: Path) -> tuple[np.ndarray, int]:
    """Any PCM WAV as int16 samples: the impulse responses are 24-bit."""
    with wave.open(str(path), "rb") as handle:
        rate = handle.getframerate()
        frames = handle.getnframes()
        data = handle.readframes(frames)
        channels = handle.getnchannels()
        width = handle.getsampwidth()
    if width == 2:
        samples = np.frombuffer(data, dtype="<i2").copy()
    elif width == 1:
        samples = ((np.frombuffer(data, dtype=np.uint8).astype(np.int16) - 128) << 8)
    elif width == 3:
        raw = np.frombuffer(data, dtype=np.uint8).reshape(-1, 3).astype(np.int32)
        values = raw[:, 0] | (raw[:, 1] << 8) | (raw[:, 2] << 16)
        values = np.where(values >= 1 << 23, values - (1 << 24), values)
        samples = (values >> 8).astype(np.int16)
    elif width == 4:
        samples = (np.frombuffer(data, dtype="<i4") >> 16).astype(np.int16)
    else:
        raise ValueError(f"{path}: unsupported sample width {width}")
    if channels > 1:
        samples = samples.reshape(-1, channels).mean(axis=1).astype(np.int16)
    return samples, rate


def write_wav(path: Path, samples: np.ndarray, rate: int = SR) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(samples.astype(np.int16).tobytes())


def resample(samples: np.ndarray, rate_in: int, rate_out: int = SR) -> np.ndarray:
    """Linear resampling; good enough for TTS audio going into features."""
    if rate_in == rate_out:
        return samples
    count = int(round(len(samples) * rate_out / rate_in))
    if count <= 0:
        return np.zeros(0, dtype=np.int16)
    grid = np.linspace(0, len(samples) - 1, count)
    return np.interp(grid, np.arange(len(samples)), samples.astype(np.float32)).astype(
        np.int16
    )


def trim(samples: np.ndarray, floor: float = 0.01) -> np.ndarray:
    """Drop the leading/trailing silence piper leaves around a phrase."""
    if len(samples) == 0:
        return samples
    peak = float(np.max(np.abs(samples))) or 1.0
    loud = np.flatnonzero(np.abs(samples.astype(np.float32)) > peak * floor)
    if len(loud) == 0:
        return samples
    return samples[max(0, loud[0] - 160) : loud[-1] + 160]


def normalize(samples: np.ndarray, peak: float = 0.9) -> np.ndarray:
    level = float(np.max(np.abs(samples))) or 1.0
    return (samples.astype(np.float32) / level * peak * 32767.0).astype(np.int16)


def manifest_path() -> Path:
    return work_dir() / "manifest.json"


def load_manifest() -> dict:
    try:
        return json.loads(manifest_path().read_text())
    except (OSError, ValueError):
        return {}


def save_manifest(data: dict) -> None:
    tmp = manifest_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n")
    os.replace(tmp, manifest_path())


# ------------------------------------------------------------------- splits


def load_splits() -> dict:
    """The deterministic split every stage agrees on.

    Positives split by **clip** (a held-out fifth of the generated clips, so
    recall is not measured on near-duplicates); background features split by
    **time** (the first 80 % train, the last 20 % estimate false accepts).
    """
    work = work_dir()
    positives = np.load(work / "features" / "positives.npy").astype(np.float32)
    groups = np.load(work / "features" / "positives_groups.npy")
    negatives = np.load(work / "features" / "negatives.npy").astype(np.float32)
    background = np.load(work / "validation_set_features.npy", mmap_mode="r")
    rng = np.random.default_rng(0)
    clips = sorted(set(int(group) for group in groups.tolist()))
    held = set(clips[::5])  # every fifth clip is validation
    mask = np.array([int(group) in held for group in groups.tolist()], dtype=bool)
    train_positives = positives[~mask]
    val_positives = positives[mask]
    cut = int(background.shape[0] * 0.8)
    # Every frame of the held-out tail: ~2.1 h of background, enough to put a
    # number on the false-accept rate instead of counting hits in a handful
    # of minutes.
    starts = np.arange(cut, background.shape[0] - 16)
    return {
        "train_positives": train_positives,
        "val_positives": val_positives,
        "train_negatives": negatives,
        "background": background,
        "background_cut": cut,
        "val_background_starts": starts,
        "rng": rng,
    }

def hit_events(hits: np.ndarray, gap: int = 16) -> int:
    """Runs of true frames at least `gap` frames apart are separate events.

    The runtime wakes once per run, not once per 80 ms frame, so an event
    count is the honest false-accept rate. `gap` = 1.28 s.
    """
    count = 0
    last = -(10 ** 9)
    for index in np.flatnonzero(hits):
        if index - last >= gap:
            count += 1
        last = index
    return count


def background_windows(background, starts) -> np.ndarray:
    """(len(starts), 16, 96) float32 windows from the time-ordered frames."""
    return np.stack(
        [np.asarray(background[int(i) : int(i) + 16]) for i in starts]
    ).astype(np.float32)


def score_background(scorer, background, starts, chunk: int = 512) -> np.ndarray:
    """Score arbitrary background windows in chunks (no giant allocation)."""
    out = []
    for position in range(0, len(starts), chunk):
        windows = background_windows(background, starts[position : position + chunk])
        out.append(np.asarray(scorer(windows)).reshape(-1))
    return np.concatenate(out) if out else np.zeros(0, dtype=np.float32)
