"""The state file the bar widget reads when the socket is down.

One small JSON object, written atomically, mirroring what the avatar sees:
`{"state": "...", "bubble": "...", "avatar": "...", "ink": "...",
"updated": <epoch>}`. The ink rides along because the bar draws the same face:
without it the bar keeps the theme accent after the setting changes.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import private


def state_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "omikomorebi" / "state.json"


def write(
    path: Path,
    state: str,
    bubble: str = "",
    avatar: str = "ghostmi",
    ink: str = "theme",
) -> None:
    # The bubble is the agent's last reply: 0600, like the transcript.
    private.write_text(
        path,
        json.dumps(
            {
                "state": state,
                "bubble": bubble,
                "avatar": avatar,
                "ink": ink,
                "updated": int(time.time()),
            }
        ),
    )


def read(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}
