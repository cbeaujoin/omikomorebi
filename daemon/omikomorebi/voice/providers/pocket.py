"""Pocket TTS, through a worker in the shared voice venv.

Pocket TTS needs torch plus its tokenizer; the daemon is stdlib-only on the
system Python. Like Kokoro it therefore runs as
`tools/voice/tts/pocket/pocket_worker.py` from the provisioned 3.13 venv, and
this module is its client: paths, install probe, the NDJSON request and the
keep-warm lifecycle. No second venv and no Rust binary (see
docs/voice/tts/tts-pocket.md).

The protocol is one request, one reply; sentence chunking and pipelined
playback stay in the daemon, so a slow sentence never delays the first sound.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from ... import config
from ...setup import wire
from .. import paths, probe
from . import worker as workers
from .base import Synth, clip

id = "pocket"
label = "pocket"

PROTOCOL = 1
# A keep-warm of 0 still holds the worker briefly: reloading a 200 MB model
# between sentences costs far more than a short tail of RAM.
IDLE_GRACE = 1.0


# ------------------------------------------------------------------- the paths


def data_dir() -> Path:
    return paths.data_dir() / "pocket"


def venv_python() -> Path:
    return paths.venv_python()


def worker_script() -> Path:
    return paths.data_dir() / "pocket_worker.py"


def manifest_path() -> Path:
    return paths.manifest_path()


def manifest() -> dict:
    try:
        raw = json.loads(manifest_path().read_text())
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def options(settings: dict | None = None) -> dict:
    settings = config.config() if settings is None else settings
    return dict(settings.get("pocket") or {})


def asset_paths(opts: dict | None = None) -> dict[str, Path]:
    """Config, weights, tokenizer and the chosen voice embedding."""
    opts = options() if opts is None else opts
    root = data_dir()
    return {
        "config": root / "english.yaml",
        "model": root / "model.safetensors",
        "tokenizer": root / "tokenizer.json",
        "voice": root / "voices" / (str(opts.get("voice") or "") + ".safetensors"),
    }


# -------------------------------------------------------------- install probe


def missing(opts: dict | None = None) -> list[str]:
    """What is absent, in the order setup fills it (empty = ready)."""
    opts = options() if opts is None else opts
    assets = asset_paths(opts)
    gaps = []
    if not venv_python().is_file():
        gaps.append(f"venv ({venv_python()})")
    if not worker_script().is_file():
        gaps.append(f"worker ({worker_script()})")
    for name in ("config", "model", "tokenizer", "voice"):
        if name == "voice" and not str(opts.get("voice") or ""):
            gaps.append("voice (pocket.voice is empty)")
        elif not assets[name].is_file():
            gaps.append(f"{name} ({assets[name]})")
    return gaps


def installed(opts: dict | None = None) -> bool:
    return not missing(opts)


def health(opts: dict | None = None) -> dict:
    """The report the settings card and `voice doctor` render (no spawn)."""
    opts = options() if opts is None else opts
    assets = asset_paths(opts)
    gaps = missing(opts)
    info = manifest()
    return {
        "ok": not gaps,
        "engine": id,
        "detail": "missing " + ", ".join(gaps) if gaps else "",
        "python": str(venv_python()),
        "worker": str(worker_script()),
        "model": str(assets["model"]),
        "voice": str(assets["voice"]),
        "language": str(opts.get("language") or "english"),
        "quantization": str(opts.get("quantize") or ""),
        "voice_count": len(info.get("pocket_voices") or []),
        "running": _worker is not None and _worker.alive(),
        "installed_at": info.get("pocket_installed_at", ""),
    }


def voices(opts: dict | None = None) -> list[dict]:
    """Every pinned voice, whatever the last setup recorded or the language.

    The picker is a voice choice, not a language switch: all embeddings were
    extracted with the pinned English checkpoint, and the language tag is
    upstream's source metadata. Reply/hearing language never filters the list.
    `available` says whether this machine has that embedding yet, so a setup
    that predates a catalog expansion still shows the new voices honestly.
    """
    opts = options() if opts is None else opts
    configured = str(opts.get("voice") or "")
    voice_root = data_dir() / "voices"
    names = ([configured] if configured else []) + [
        name for name in wire.POCKET_VOICES if name != configured
    ]
    return [
        {
            "id": name,
            "text": wire.pocket_voice_label(name),
            "current": name == configured,
            "available": (voice_root / f"{name}.safetensors").is_file(),
        }
        for name in names
    ]


# ----------------------------------------------------------------- the worker


_worker: workers.Worker | None = None
_timer: threading.Timer | None = None
_lock = threading.RLock()


def worker_pid() -> int | None:
    """The live worker's pid, or None; a read-only probe for `voice-stats`."""
    process = _worker
    return process.pid if process is not None else None


def worker_argv() -> list[str]:
    """The command `wire voice setup` installs; tests replace this."""
    return [str(venv_python()), str(worker_script())]


def _start() -> workers.Worker:
    global _worker
    if _worker is not None and _worker.alive():
        return _worker
    process = workers.Worker(
        worker_argv(),
        "pocket",
        hello={"op": "hello", "protocol": PROTOCOL},
        ready_timeout=120.0,
    )
    process.start()
    _worker = process
    meter = probe.meter()
    pid = process.pid
    if meter.enabled and pid:
        meter.sample("pocket.rss", meter.rss(pid), phase="loaded", pid=pid)
    return process


def _touch(keep_warm_s: float) -> None:
    """(Re)arm the idle unload; 0 unloads just after the line, not the clip."""
    global _timer
    if _timer is not None:
        _timer.cancel()
        _timer = None
    delay = keep_warm_s if keep_warm_s > 0 else IDLE_GRACE
    _timer = threading.Timer(delay, shutdown)
    _timer.daemon = True
    _timer.start()


def shutdown() -> None:
    """Stop the worker now (provider switch, daemon stop, keep-warm expiry)."""
    global _worker, _timer
    with _lock:
        timer = _timer
        _timer = None
        process = _worker
        _worker = None
    if timer is not None:
        timer.cancel()
    if process is not None:
        meter = probe.meter()
        pid = process.pid if meter.enabled else None
        before = meter.rss(pid) if pid else None
        process.close()
        if meter.enabled and pid:
            after = meter.rss(pid)
            meter.sample("pocket.rss", before, phase="shutdown", pid=pid)
            meter.sample(
                "pocket.rss",
                after if after is not None else 0.0,
                phase="stopped",
                pid=pid,
                gone=after is None,
            )


def synthesize(text: str, opts: dict) -> Synth:
    """One clip through the worker. Raises on any failure; caller owns the WAV."""
    text = str(text or "").strip()
    if not text:
        raise ValueError("nothing to say")
    gaps = missing(opts)
    if gaps:
        raise RuntimeError(
            "pocket is not installed (omikomorebi-wire voice pocket setup): missing "
            + ", ".join(gaps)
        )
    assets = asset_paths(opts)
    payload = {
        "op": "synth",
        "text": text,
        "config": str(assets["config"]),
        "voice": str(assets["voice"]),
        "quantize": bool(opts.get("quantize")),
        "language": str(opts.get("language") or "english"),
    }
    with _lock:
        process = _start()
        try:
            reply = process.request(payload, timeout=180.0)
        except workers.WorkerError:
            # A dead or confused worker is replaced on the next line.
            shutdown()
            raise
        _touch(float(opts.get("keep_warm_s") or 0))
    path = str(reply.get("wav") or "")
    if not path or not os.path.isfile(path):
        raise RuntimeError("pocket returned no audio")
    return clip(path)
