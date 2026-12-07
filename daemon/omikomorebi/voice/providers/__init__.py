"""The TTS providers: one contract, one place to name them.

A provider owns **how** audio is made; the daemon owns **when**. Each provider
is a module with:

    id: str                                  # the config value, e.g. "piper"
    label: str                               # what the settings card shows
    installed() -> bool                      # binary/worker/assets present
    health() -> dict                         # what `voice doctor` reports
    voices() -> list[dict]                   # [{id, text, current, …}]
    synthesize(text, opts) -> base.Synth     # raises; caller owns the WAV

`base.Synth` is the hand-off: a temp WAV, its sample rate, its duration. The
envelope, playback and state handling stay in the daemon, so every engine
looks like the same character.

Adding an engine is one module here plus one line in `PROVIDERS`; nothing in
`server.py` learns its name. An engine that needs numpy/onnxruntime runs in a
worker process (docs/voice/pipeline/voice-pipeline-architecture.md) — the daemon stays
stdlib-only either way.
"""

from __future__ import annotations

from types import ModuleType

from . import kokoro, pocket, piper
from .base import Synth, clip, wav_info

PROVIDERS: dict[str, ModuleType] = {
    piper.id: piper,
    kokoro.id: kokoro,
    pocket.id: pocket,
}


def ids() -> tuple[str, ...]:
    return tuple(PROVIDERS)


def get(provider_id: str) -> ModuleType | None:
    """The provider for a config value, or None when nothing matches."""
    return PROVIDERS.get(str(provider_id or ""))


__all__ = [
    "PROVIDERS",
    "Synth",
    "clip",
    "get",
    "ids",
    "kokoro",
    "pocket",
    "piper",
    "wav_info",
]
