"""piper: the local VITS-class voice, driven through its binary.

The engine is the user's own install (`uv tool install piper-tts`, or the AUR
package) and each voice is a plain `.onnx` file; nothing here installs or
downloads. Driving a binary is also why the stdlib-only daemon can host it.

The module is the provider contract's first implementation (see
`voice/providers/__init__.py`): `installed`, `health`, `voices`, `synthesize`.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import tempfile
from pathlib import Path

from ... import config
from .base import Synth, clip

id = "piper"
label = "piper"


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
    current = Path(os.path.expanduser(str(opts.get("model") or config.DEFAULT_MODEL)))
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


def voices() -> list[dict]:
    return catalogue()


def health() -> dict:
    """What the settings card and `voice doctor` report for this engine."""
    return {
        "ok": installed(),
        "engine": id,
        "binary": binary(),
        "voices_dir": str(voices_dir()),
        "voices": len(catalogue()),
    }


def synthesize(text: str, opts: dict) -> Synth:
    """Text → one WAV clip. Raises on any failure; the caller owns the file."""
    text = text.strip()
    if not text:
        raise ValueError("nothing to say")
    executable = binary()
    model = os.path.expanduser(str(opts.get("model") or config.DEFAULT_MODEL))
    if not os.path.isfile(model):
        raise RuntimeError(f"piper voice not found: {model}")
    if not executable:
        raise RuntimeError("piper not installed (uv tool install piper-tts)")
    fd, path = tempfile.mkstemp(prefix="omikomorebi-tts-", suffix=".wav")
    os.close(fd)
    command = [executable, "-m", model, "-f", path]
    length_scale = float(opts.get("length_scale") or 1.0)
    if length_scale != 1.0:
        command += ["--length-scale", str(length_scale)]
    try:
        result = subprocess.run(
            command, input=text.encode(), capture_output=True, timeout=180
        )
        if result.returncode != 0 or not os.path.getsize(path):
            raise RuntimeError(
                "piper failed: " + result.stderr.decode(errors="replace")[-160:]
            )
    except Exception:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return clip(path)
