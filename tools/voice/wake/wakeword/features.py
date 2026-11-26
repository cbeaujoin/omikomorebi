"""Turn the generated clips into openWakeWord features, with augmentation.

The head is trained on (16, 96) feature windows, exactly what the runtime
feeds the model: 16 embedding frames of 80 ms (1.28 s). Positives and the
adversarial negatives are augmented with the MIT impulse responses, gain,
noise and time shifts before the features are computed; the background
negatives are the project's precomputed validation features (downloaded once).
"""

from __future__ import annotations

import json
import random
from pathlib import Path

import numpy as np

import tools

RIR_BASE = (
    "https://huggingface.co/datasets/davidscripka/"
    "MIT_environmental_impulse_responses/resolve/main/16khz"
)
RIR_COUNT = 30

# The openWakeWord false-positive validation/background features (~11 h).
BACKGROUND_NAME = "validation_set_features.npy"
BACKGROUND_SIZE = 184836608
BACKGROUND_URL = (
    "https://huggingface.co/datasets/davidscripka/openwakeword_features/"
    "resolve/main/" + BACKGROUND_NAME
)

WINDOW = 16
POSITIVE_AUGMENTATIONS = 8
NEGATIVE_AUGMENTATIONS = 6
# The live stream keeps feeding silence after the clip and the model scans
# every alignment of it. A near-miss that scored 0.68 at the clip's end scored
# 1.0 one frame of silence later, so negatives get a short appended pause and
# every frame around it. Positives stay at the phrase end; a long pause is not
# part of the wake, and teaching it as one only moves the boundary.
TRAILING_SILENCE_SECONDS = 0.2
NEGATIVE_TAIL_FRAMES = 5
NEGATIVE_RANDOM_WINDOWS = 3


def _remote_rir_names() -> list[str]:
    """The dataset's 16 kHz files, whose names carry the room description."""
    url = (
        "https://huggingface.co/api/datasets/"
        "davidscripka/MIT_environmental_impulse_responses"
    )
    import urllib.request

    with urllib.request.urlopen(url, timeout=30) as response:
        data = json.load(response)
    names = [
        item["rfilename"]
        for item in data.get("siblings") or []
        if item["rfilename"].startswith("16khz/")
    ]
    return sorted(names)[:RIR_COUNT]


def rir_files() -> list[Path]:
    folder = tools.work_dir() / "rirs"
    folder.mkdir(parents=True, exist_ok=True)
    try:
        names = _remote_rir_names()
    except Exception as error:  # noqa: BLE001 - augmentation is optional
        tools.log(f"cannot list impulse responses: {error}")
        return []
    paths = []
    for name in names:
        candidate = folder / Path(name).name
        if not candidate.is_file():
            try:
                tools.download(f"{RIR_BASE}/{Path(name).name}", candidate)
            except Exception as error:  # noqa: BLE001 - skip one RIR
                tools.log(f"{name}: {error}")
                continue
        paths.append(candidate)
    if not paths:
        tools.log("no impulse responses: augmentation is reverb-free")
    return paths


def load_rirs() -> list[np.ndarray]:
    rirs = []
    for path in rir_files():
        try:
            samples, rate = tools.read_wav(path)
        except Exception:  # noqa: BLE001 - skip a bad RIR
            continue
        if rate != tools.SR:
            continue
        rirs.append(samples.astype(np.float32) / 32768.0)
    return rirs


def augment(audio: np.ndarray, rirs: list[np.ndarray], rng: random.Random) -> np.ndarray:
    """One random room/level/shift of a clip, as int16 at 16 kHz."""
    x = audio.astype(np.float32) / 32768.0
    if rirs and rng.random() < 0.7:
        rir = rng.choice(rirs)[: int(0.5 * tools.SR)]
        wet = np.convolve(x, rir, mode="full")[: len(x)]
        level = float(np.max(np.abs(wet))) or 1.0
        x = wet / level * (rng.uniform(0.5, 0.95))
    shift = rng.randint(0, int(0.2 * tools.SR))
    if shift:
        x = np.concatenate([np.zeros(shift, dtype=np.float32), x])
    snr = rng.uniform(5.0, 25.0)
    noise = np.random.normal(0.0, 1.0, len(x)).astype(np.float32)
    signal_power = float(np.mean(x * x)) or 1e-6
    noise_power = signal_power / (10 ** (snr / 10.0))
    x = x + noise * float(np.sqrt(noise_power))
    gain = rng.uniform(0.25, 1.0)
    x = np.clip(x * gain * 32767.0, -32768, 32767)
    return x.astype(np.int16)


# The first 0.8 s of a clip's features see the reset context rather than the
# clip; never train on them.
WARMUP_FRAMES = 10


def windows_for(
    preprocessor, audio: np.ndarray, rng: random.Random, positive: bool
) -> list[np.ndarray]:
    """Windows from the *streaming* feature buffer, the runtime's own path.

    The batch helper (`_get_embeddings`) aligns its first window 0.76 s after
    the audio starts; the live model accumulates one embedding per 80 ms
    frame. Training on the batch alignment taught a window offset the runtime
    never sees, so the clip's end is read from the streaming buffer instead.

    The preprocessor is reset per clip and only the frames it produced for
    this clip are used, so a window cannot belong to the previous clip while
    being labelled with this one.
    """
    if not positive:
        audio = np.concatenate(
            [
                audio,
                np.zeros(int(TRAILING_SILENCE_SECONDS * tools.SR), dtype=np.int16),
            ]
        )
    preprocessor.reset()
    base = len(preprocessor.feature_buffer)
    # Feed 1280-sample frames, exactly like the runtime's `Model.predict`:
    # one big call aligns the mel windows differently and yields a model that
    # never fires live.
    for start in range(0, len(audio) - 1280 + 1, 1280):
        preprocessor(audio[start : start + 1280])
    frames = preprocessor.feature_buffer[base:]
    if len(frames) < WINDOW + WARMUP_FRAMES:
        return []
    buffer = frames[WARMUP_FRAMES:]
    if positive:
        # The phrase has just finished: the last two windows, nothing earlier
        # (a window that cuts the phrase teaches noise).
        ends = {len(buffer) - 1, len(buffer)}
    else:
        # Every frame of the appended pause and a few elsewhere in the clip:
        # enough for the near-miss family without drowning the positives in
        # partial-phrase windows.
        tail = min(NEGATIVE_TAIL_FRAMES, len(buffer) - WINDOW + 1)
        ends = {len(buffer) - offset for offset in range(tail)}
        for _ in range(NEGATIVE_RANDOM_WINDOWS):
            ends.add(rng.randint(WINDOW, len(buffer)))
    return [
        buffer[end - WINDOW : end].astype(np.float16)
        for end in sorted(end for end in ends if end >= WINDOW)
    ]


def main() -> int:
    import openwakeword.utils as oww

    # The feature models live in the package's resources; fetch them once if
    # this venv was created without `wire voice setup`.
    oww.download_models()

    manifest = tools.load_manifest()
    if not manifest.get("positives"):
        raise SystemExit("run generate.py first (no clips in the manifest)")

    background = tools.work_dir() / BACKGROUND_NAME
    tools.download(BACKGROUND_URL, background, BACKGROUND_SIZE)
    tools.log(f"background features: {background}")

    features = oww.AudioFeatures(inference_framework="onnx", device="cpu")
    rirs = load_rirs()
    rng = random.Random(1337)
    out = tools.work_dir() / "features"
    out.mkdir(parents=True, exist_ok=True)

    for kind, augmentations in (
        ("positives", POSITIVE_AUGMENTATIONS),
        ("negatives", NEGATIVE_AUGMENTATIONS),
    ):
        positive = kind == "positives"
        rows = []
        groups = []
        for index, entry in enumerate(manifest.get(kind) or []):
            path = Path(entry["path"])
            if not path.is_file():
                continue
            samples, rate = tools.read_wav(path)
            if rate != tools.SR:
                samples = tools.resample(samples, rate)
            for variant in range(augmentations):
                # One clean copy per clip: the runtime hears the phrase without
                # the training room/noise, and a model trained only on
                # augmented audio under-scores exactly that.
                audio = samples if variant == 0 else augment(samples, rirs, rng)
                try:
                    windows = windows_for(features, audio, rng, positive)
                except Exception as error:  # noqa: BLE001 - skip one clip
                    tools.log(f"{path.name}: {error}")
                    continue
                rows.extend(windows)
                groups.extend([index] * len(windows))
        array = np.stack(rows) if rows else np.zeros((0, WINDOW, 96), dtype=np.float16)
        np.save(out / f"{kind}.npy", array)
        # The group is the clip: the split must hold clips out, not windows,
        # or recall is measured on near-duplicates of training audio.
        np.save(out / f"{kind}_groups.npy", np.array(groups, dtype=np.int32))
        tools.log(f"{kind}: {array.shape[0]} windows from {len(set(groups))} clips")

    meta = {
        "positives": int(np.load(out / "positives.npy").shape[0]),
        "negatives": int(np.load(out / "negatives.npy").shape[0]),
        "rirs": len(rirs),
        "background": str(background),
        "background_size": background.stat().st_size,
    }
    (out / "meta.json").write_text(json.dumps(meta, indent=2) + "\n")
    print(json.dumps(meta))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
