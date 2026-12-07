"""The one place that names the voice data dir.

Workers, models, wake words and the runtime venv all live under
`$XDG_DATA_HOME/omikomorebi/voice`. The plugin folder is copied on every
`mise run install` and `omarchy plugin validate` rejects symlinks, so nothing
runtime-owned may live there.

Every consumer (the kokoro and wake providers, `wire voice ...`) resolves the
paths here so a moved data dir needs one change.
"""

from __future__ import annotations

import os
from pathlib import Path


def data_dir() -> Path:
    base = os.environ.get("XDG_DATA_HOME") or os.path.join(
        Path.home(), ".local", "share"
    )
    return Path(base) / "omikomorebi" / "voice"


def models_dir() -> Path:
    return data_dir() / "models"


def wakewords_dir() -> Path:
    return data_dir() / "wakewords"


def venv_python() -> Path:
    return data_dir() / "venv" / "bin" / "python"


def manifest_path() -> Path:
    return data_dir() / "assets.json"
