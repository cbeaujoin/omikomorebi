"""Writing the files that hold the user's words and choices.

`chat.json` keeps every user turn verbatim, `state.json` the bubble on screen,
and `config.json` the settings. They were plain `write_text` files (0644 in
0755 folders), so only a 0700 home kept them from other local users; that is
the home's default, not the plugin's promise. Here every such write is a
0600 file, moved into place atomically, inside a 0700 folder of our own.
"""

from __future__ import annotations

import os
import tempfile
from pathlib import Path


def ensure_dir(path: Path) -> None:
    """Create the plugin's own folder as 0700, and tighten one an older build made."""
    path.mkdir(mode=0o700, parents=True, exist_ok=True)
    try:
        if path.stat().st_mode & 0o077:
            path.chmod(0o700)
    except OSError:
        pass


def write_text(path: Path, text: str) -> None:
    """Replace `path` with `text` as a 0600 file, atomically.

    The temp file is unique per write (mkstemp creates it 0600), so two
    writers never share, or hand each other, a half-written file.
    """
    ensure_dir(path.parent)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=path.name + ".", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(text)
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise
