"""Voice output: the provider seam, the chunker, and the shared playback.

The daemon decides *when* to speak (`Daemon._speak`); a provider decides
*how* the audio is made. `piper`, `kokoro` and `pocket` register in
`voice/providers/` without the daemon learning their names (see
`docs/voice/tts/tts-kokoro-onnx.md` and `docs/voice/tts/tts-pocket.md`).

Everything in this module is stdlib-only. piper is driven as a binary; engines
that need heavy libraries run in a worker process instead (see
`docs/voice/pipeline/voice-pipeline-architecture.md`).

The envelope, duration and playback helpers stay here because they are
engine-agnostic: one lip-sync and one playback sink are what make two engines
look like one character.
"""

from __future__ import annotations

import array
import math
import re
import shutil
import subprocess
import wave

from .. import config
from . import providers
from .providers import piper
from .providers.base import Synth

# ------------------------------------------------------------------- providers

# A spoken line is split into sentences so a slow engine can start playing
# while it synthesizes the rest. piper is fast enough for one clip and the
# spoken line is capped at the bubble limit (`contract.MAX_BUBBLE`, 240), so
# with this threshold it always goes out whole — the chunker is for engines
# that stream, and for the day the cap moves.
PIPER_CHUNK_OVER = 240
# A chunk shorter than this is a fragment ("Yes."), not a sentence: it rides
# with its neighbour instead of becoming a clip of its own.
MIN_CHUNK = 40
# A single piece longer than this is cut at a comma/space before the limit.
SOFT_LIMIT = 240
# At most this many clips per line; the remainder joins the last one.
MAX_CHUNKS = 6

_SENTENCE_END = re.compile(r"(?<=[.!?…])\s+|\n+")


def ids() -> tuple[str, ...]:
    """The registered provider ids, in a stable order."""
    return providers.ids()


def provider(settings: dict | None = None):
    """The engine the settings select, or None when voice is off."""
    settings = config.config() if settings is None else settings
    return providers.get(str(settings.get("tts") or ""))


def synth(text: str, settings: dict | None = None) -> str:
    """One clip of the whole text; raises when voice is off or the engine fails.

    Kept as a path for callers that just want a WAV (the ctl test, the tests);
    the daemon iterates `chunk_texts` + `synthesize` so it can stream.
    """
    return synthesize(text, settings).wav


def synthesize(text: str, settings: dict | None = None) -> Synth:
    """One clip through the active provider, with that provider's knobs."""
    settings = config.config() if settings is None else settings
    engine = provider(settings)
    if engine is None:
        raise RuntimeError("voice output is off")
    return engine.synthesize(str(text), dict(settings.get(engine.id) or {}))


def sentence_chunks(text: str) -> list[str]:
    """Split a spoken line into playable chunks.

    Sentences end at `.`/`!`/`?`/`…` plus whitespace, or at a newline. A piece
    shorter than `MIN_CHUNK` merges into the next; a piece over `SOFT_LIMIT`
    is cut at its last comma, else its last space, else hard; at most
    `MAX_CHUNKS` pieces, the remainder joins the last one.
    """
    pieces = [
        piece.strip()
        for piece in _SENTENCE_END.split(str(text or "").strip())
    ]
    merged: list[str] = []
    carry = ""
    for piece in pieces:
        if not piece:
            continue
        candidate = (carry + " " + piece).strip() if carry else piece
        if len(candidate) < MIN_CHUNK:
            carry = candidate
            continue
        merged.append(candidate)
        carry = ""
    if carry:
        if merged:
            merged[-1] = (merged[-1] + " " + carry).strip()
        else:
            merged.append(carry)
    sized: list[str] = []
    for piece in merged:
        sized.extend(_split_long(piece))
    if len(sized) > MAX_CHUNKS:
        sized = sized[: MAX_CHUNKS - 1] + [" ".join(sized[MAX_CHUNKS - 1 :])]
    return sized


def _split_long(piece: str) -> list[str]:
    out: list[str] = []
    while len(piece) > SOFT_LIMIT:
        cut = piece.rfind(",", 0, SOFT_LIMIT)
        if cut < MIN_CHUNK:
            cut = piece.rfind(" ", 0, SOFT_LIMIT)
        if cut < MIN_CHUNK:
            cut = SOFT_LIMIT
        out.append(piece[:cut].strip())
        piece = piece[cut:].strip(" ,")
    if piece:
        out.append(piece)
    return out


def chunk_texts(text: str, provider_id: str = "piper") -> list[str]:
    """The pieces one spoken line is synthesized in, for a provider.

    piper gets the whole line (its clips are short and fast); an engine that
    streams takes sentence chunks. Either way the caller plays the list in
    order with `seq`/`parts`, so the overlay never needs to know.
    """
    text = str(text or "").strip()
    if not text:
        return []
    if provider_id == "piper" and len(text) <= PIPER_CHUNK_OVER:
        return [text]
    return sentence_chunks(text) or [text]


# piper's own report, kept on this facade because the settings card and the
# config reply have always asked `speak`. Once a second engine is installed
# the reply grows per-provider health; these names stay as the piper answer.
def voices_dir():
    return piper.voices_dir()


def binary() -> str:
    return piper.binary()


def installed() -> bool:
    return piper.installed()


def catalogue() -> list[dict]:
    return piper.catalogue()


# -------------------------------------------------------------------- envelope

HOP_SECONDS = 0.02
ATTACK = 0.35
RELEASE = 0.18
GAIN = 3.2
FLOOR = 0.02
SAMPLES = 64


def envelope(wav_path: str) -> list[float]:
    """The mouth curve: RMS per hop, smoothed, pooled to 64 points."""
    try:
        with wave.open(wav_path) as wav:
            channels = wav.getnchannels()
            width = wav.getsampwidth()
            rate = wav.getframerate() or 16000
            frames = wav.readframes(wav.getnframes())
    except (OSError, wave.Error):
        return []
    if width != 2:
        return []
    values = array.array("h")
    values.frombytes(frames[: len(frames) - (len(frames) % (2 * channels))])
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
    for binary_name in ("pw-play", "paplay", "aplay"):
        if shutil.which(binary_name):
            return subprocess.Popen(
                [binary_name, wav_path],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
    return None
