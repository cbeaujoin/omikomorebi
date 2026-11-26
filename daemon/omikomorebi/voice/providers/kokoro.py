"""Kokoro-ONNX, through its own worker process.

`kokoro-onnx` needs numpy and onnxruntime and refuses Python 3.14+, so it
cannot live in the daemon (stdlib-only, system Python). The engine therefore
runs as `tools/voice/tts/kokoro/kokoro_worker.py` from the shared runtime venv, and this
module is its client: paths, install probe, the NDJSON request, and the
keep-warm lifecycle.

The protocol is one request, one reply (docs/voice/tts/tts-kokoro-onnx.md §3); the
sentence chunking and the pipelined playback live in the daemon, so a slow
sentence never delays the first sound.
"""

from __future__ import annotations

import json
import os
import threading
from pathlib import Path

from ... import config, probe
from .. import paths
from . import worker as workers
from .base import Synth, clip

id = "kokoro"
label = "kokoro"

PROTOCOL = 1
# A keep-warm of 0 still holds the worker for this long: a reply is several
# clips, and reloading the model between sentences would be worse than the
# ~0.5 s of RAM it saves.
IDLE_GRACE = 1.0

# Voice-id prefix → Kokoro language, used only to fill an empty `kokoro.lang`.
# An unknown prefix requires an explicit language (the settings card refuses
# to save otherwise); this table is configuration, not inference.
VOICE_LANGS = {
    "af": "en-us",
    "am": "en-us",
    "bf": "en-gb",
    "bm": "en-gb",
    "ef": "es",
    "em": "es",
    "ff": "fr-fr",
    "if": "it",
    "im": "it",
    "jf": "ja",
    "jm": "ja",
    "pf": "pt-br",
    "pm": "pt-br",
    "zf": "zh",
    "zm": "zh",
}


# ------------------------------------------------------------------- the paths


def data_dir() -> Path:
    return paths.data_dir()


def venv_python() -> Path:
    return paths.venv_python()


def worker_script() -> Path:
    return paths.data_dir() / "kokoro_worker.py"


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
    return dict(settings.get("kokoro") or {})


def asset_paths(opts: dict | None = None) -> tuple[Path, Path]:
    """The model and voices files: a configured path, else the data dir's."""
    opts = options() if opts is None else opts
    models = paths.models_dir()
    raw_model = str(opts.get("model") or "").strip()
    raw_voices = str(opts.get("voices") or "").strip()
    model = Path(os.path.expanduser(raw_model)) if raw_model else models / "kokoro-v1.0.onnx"
    voices = (
        Path(os.path.expanduser(raw_voices)) if raw_voices else models / "voices-v1.0.bin"
    )
    return model, voices


def lang_for(voice: str, lang: str = "") -> str:
    """The configured language, else the one the voice prefix implies."""
    if str(lang or "").strip():
        return str(lang).strip()
    prefix = str(voice or "").split("_")[0][:2].lower()
    return VOICE_LANGS.get(prefix, "")


# -------------------------------------------------------------- install probe


def missing(opts: dict | None = None) -> list[str]:
    """What is absent, in the order an install fills it (empty = ready)."""
    opts = options() if opts is None else opts
    model, voices = asset_paths(opts)
    gaps = []
    if not venv_python().is_file():
        gaps.append(f"venv ({venv_python()})")
    if not worker_script().is_file():
        gaps.append(f"worker ({worker_script()})")
    if not model.is_file():
        gaps.append(f"model ({model})")
    if not voices.is_file():
        gaps.append(f"voices ({voices})")
    return gaps


def installed(opts: dict | None = None) -> bool:
    return not missing(opts)


def health(opts: dict | None = None) -> dict:
    """The report the settings card and `voice doctor` render (no spawn)."""
    opts = options() if opts is None else opts
    model, voices = asset_paths(opts)
    gaps = missing(opts)
    info = manifest()
    return {
        "ok": not gaps,
        "engine": id,
        "detail": "missing " + ", ".join(gaps) if gaps else "",
        "python": str(venv_python()),
        "worker": str(worker_script()),
        "model": str(model),
        "voices": str(voices),
        "quantization": str(opts.get("quantization") or ""),
        "voice_count": len(info.get("voice_names") or []),
        "running": _worker is not None and _worker.alive(),
        "installed_at": info.get("installed_at", ""),
    }


def voices(opts: dict | None = None) -> list[dict]:
    """The style names the provisioner recorded in `assets.json`."""
    opts = options() if opts is None else opts
    names = [str(name) for name in (manifest().get("voice_names") or [])]
    blend = str(opts.get("blend") or "").strip()
    configured = str(opts.get("voice") or "")
    primary = (
        blend.split(",")[0].split(":")[0].strip() if blend else configured
    )
    return [
        {"id": name, "text": name, "current": name == primary}
        for name in names
    ]


# ------------------------------------------------------------- the worker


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
        "kokoro",
        hello={"op": "hello", "protocol": PROTOCOL},
        ready_timeout=120.0,
    )
    process.start()
    _worker = process
    meter = probe.meter()
    pid = process.pid
    if meter.enabled and pid:
        meter.sample("kokoro.rss", meter.rss(pid), phase="loaded", pid=pid)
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
        # The unload is the moment the memory is meant to come back: sample
        # the worker's RSS before the stop, and the (gone) pid after it, only
        # when the operator counters are on.
        meter = probe.meter()
        pid = process.pid if meter.enabled else None
        before = meter.rss(pid) if pid else None
        process.close()
        if meter.enabled and pid:
            after = meter.rss(pid)
            meter.sample("kokoro.rss", before, phase="shutdown", pid=pid)
            meter.sample(
                "kokoro.rss",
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
            "kokoro is not installed (omikomorebi-wire voice setup): missing "
            + ", ".join(gaps)
        )
    model, voices_path = asset_paths(opts)
    voice = str(opts.get("voice") or "af_heart")
    blend = str(opts.get("blend") or "")
    payload = {
        "op": "synth",
        "text": text,
        "model": str(model),
        "voices": str(voices_path),
        "voice": voice,
        "blend": blend,
        "speed": float(opts.get("speed") or 1.0),
        "lang": lang_for(voice, str(opts.get("lang") or "")) or "en-us",
        "threads": int(opts.get("threads") or 0),
        "provider": str((opts.get("providers") or [""])[0]),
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
        raise RuntimeError("kokoro returned no audio")
    return clip(path)
