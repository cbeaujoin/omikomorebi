"""The state file the bar widget reads when the socket is down.

One small JSON object, written atomically, mirroring what the avatar sees:
`{"state": "...", "bubble": "...", "avatar": "...", "updated": <epoch>}`.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path


def state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "omikomorebi" / "state.json"


def write(path: Path, state: str, bubble: str = "", avatar: str = "ghostmi") -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(
        json.dumps(
            {
                "state": state,
                "bubble": bubble,
                "avatar": avatar,
                "updated": int(time.time()),
            }
        )
    )
    os.replace(tmp, path)


def read(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
