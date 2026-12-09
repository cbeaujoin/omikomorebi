"""The one desktop notification Omi sends.

A pending permission is the only thing the companion shouts about: the agent
has stopped and will not move again until somebody answers, and the chat panel
may be closed, behind a fullscreen video, or on another workspace. A sticky
notification with an **Answer** action is the cue that survives all three; the
bubble and the bar carry the quiet version.

Stdlib only, and one boundary (`_run`) so tests never reach the machine.
"""

from __future__ import annotations

import subprocess
from pathlib import Path

APP_NAME = "omikomorebi"
HEADLINE = "Omi needs permission"
BODY = "Open the chat to allow or deny it."
ACTION = "Answer"

# daemon/omikomorebi/notify.py -> the plugin folder's bin/omikomorebi-ctl.
CTL = Path(__file__).resolve().parents[2] / "bin" / "omikomorebi-ctl"


def _run(args: list[str]) -> None:
    try:
        subprocess.run(args, capture_output=True, timeout=8, check=False)
    except (OSError, subprocess.SubprocessError):
        # No notification daemon, no omarchy-notification-send: the bubble and
        # the bar still cue, so this is never worth an error.
        return


def ask(ctl: Path | None = None) -> None:
    """Raise the sticky "Answer" notification that opens Omi's chat."""
    _run(
        [
            "omarchy-notification-send",
            "--app-name",
            APP_NAME,
            "--sticky",
            "-u",
            "normal",
            HEADLINE,
            BODY,
            "--action",
            ACTION,
            str(ctl or CTL),
            "chat",
        ]
    )
