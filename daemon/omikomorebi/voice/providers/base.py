"""The provider hand-off: one clip, its rate, its length.

Shared by the provider modules and the facade in `voice/speak.py`. Nothing
here knows about engines, settings or the daemon.
"""

from __future__ import annotations

import wave
from dataclasses import dataclass


@dataclass(frozen=True)
class Synth:
    """One synthesized clip: a temporary WAV the caller owns and must unlink."""

    wav: str
    sample_rate: int
    duration: float


def wav_info(path: str) -> tuple[int, float]:
    """(sample_rate, seconds) from a WAV header; (0, 0.0) when unreadable."""
    try:
        with wave.open(path) as handle:
            rate = handle.getframerate() or 0
            frames = handle.getnframes()
    except (OSError, wave.Error):
        return 0, 0.0
    return rate, (frames / float(rate) if rate else 0.0)


def clip(path: str) -> Synth:
    """The hand-off record for a WAV the provider just wrote."""
    rate, seconds = wav_info(path)
    return Synth(wav=path, sample_rate=rate, duration=seconds)
