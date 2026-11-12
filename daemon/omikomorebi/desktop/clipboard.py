"""The primary selection, for the explicit "ask about selection" actions.

Wayland keeps the selection in the app that owns it, so the daemon asks
`wl-paste` only when the user picks a menu row. Nothing is captured in the
background: no clipboard history, no polling. The text is bounded before it
reaches a prompt, and control characters are dropped.
"""

from __future__ import annotations

import subprocess

# What the prompt carries. The same order of magnitude as the clipboard
# actions in Pawmpt; enough for a paragraph or a stack trace.
LIMIT = 4000


def selection(limit: int = LIMIT) -> str:
    """The highlighted text, tidied and bounded. Empty when there is none."""
    try:
        result = subprocess.run(
            ["wl-paste", "--primary", "--no-newline"],
            capture_output=True,
            text=True,
            timeout=2,
            check=False,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    text = result.stdout or ""
    # Terminal escapes and other controls would ride into the transcript.
    text = "".join(ch for ch in text if ch in "\n\t" or ord(ch) >= 32)
    return text.strip()[: max(1, int(limit))]
