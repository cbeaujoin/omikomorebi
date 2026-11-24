"""The push-to-talk key, held for as long as Omarchy owns the desktop.

This plugin never writes ``~/.config/hypr``: the key is installed at runtime
with ``hyprctl eval`` and removed when push-to-talk is switched off or the key
changes. The release half follows Omarchy's ``o.bind_hold`` recipe
(transparent, ignores modifiers, non-consuming), so letting go still fires
after another key moved and the key does not leak into applications when used
with other modifiers.

The binding lives in Hyprland's process, so a shell restart wipes it. The
daemon reapplies it on start and on every settings change, and the PTT clock
checks it again from time to time in case the compositor reloaded its config.
"""

from __future__ import annotations

import json
import shlex
import shutil
import subprocess
from pathlib import Path

# F9 and Right Alt belong to Omarchy/voxtype dictation on a stock setup; F8 is
# free and can be held without a modifier chord. It is only the default: the
# user picks the key in Settings (``listen.ptt_key``), in Hyprland's syntax.
DEFAULT_KEY = "F8"
PRESS_DESC = "Omi: talk (hold)"
RELEASE_DESC = "Omi: stop talking (release)"
_DESCRIPTIONS = (PRESS_DESC, RELEASE_DESC)


def clean(key) -> str:
    """One canonical key string: trimmed, runs of whitespace collapsed."""
    return " ".join(str(key or "").split())[:64]


def _eval(code: str) -> bool:
    try:
        result = subprocess.run(
            ["hyprctl", "eval", code], capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return result.returncode == 0


def _binds() -> list[dict[str, str]]:
    try:
        result = subprocess.run(
            ["hyprctl", "binds"], capture_output=True, text=True, timeout=5
        )
    except (OSError, subprocess.SubprocessError):
        return []
    blocks: list[dict[str, str]] = []
    for block in result.stdout.split("\n\n"):
        fields = {}
        for line in block.splitlines():
            line = line.strip()
            if ": " in line:
                name, value = line.split(": ", 1)
                fields[name] = value
        if "key" in fields:
            blocks.append(fields)
    return blocks


def ctl_path() -> str:
    """The executable the bindings run.

    The daemon's service PATH is systemd's, which need not carry
    `~/.local/bin`; the checkout's own `bin/` is the one path the plugin can
    always name.
    """
    local = Path(__file__).resolve().parents[3] / "bin" / "omikomorebi-ctl"
    if local.is_file():
        return str(local)
    return shutil.which("omikomorebi-ctl") or "omikomorebi-ctl"


def script(ctl: str, key: str) -> str:
    """The Lua installed in Hyprland; both halves run one ctl command."""
    start = json.dumps(f"{shlex.quote(ctl)} ptt start")
    stop = json.dumps(f"{shlex.quote(ctl)} ptt stop")
    press = json.dumps(PRESS_DESC)
    release = json.dumps(RELEASE_DESC)
    bound = json.dumps(clean(key))
    return (
        "omikomorebi_ptt_held = false; "
        f"hl.unbind({bound}); "
        f"hl.bind({bound}, function() omikomorebi_ptt_held = true; "
        f"hl.exec_cmd({start}) end, {{desc={press}}}); "
        f"hl.bind({bound}, function() if omikomorebi_ptt_held then "
        f"omikomorebi_ptt_held = false; hl.exec_cmd({stop}) end end, "
        "{desc=" + release + ", release=true, transparent=true, "
        "ignore_mods=true, non_consuming=true})"
    )


def _ours(block: dict[str, str]) -> bool:
    return block.get("description") in _DESCRIPTIONS


def _on_key(block: dict[str, str], key: str) -> bool:
    # Hyprland may canonicalise the spelling ("f8" → "F8"), so compare loosely.
    return block.get("key", "").lower() == clean(key).lower()


def installed(key: str) -> bool:
    """Both halves are present: a press without a release would never ask."""
    descriptions = {
        block.get("description") for block in _binds() if _on_key(block, key)
    }
    return all(description in descriptions for description in _DESCRIPTIONS)


def occupied(key: str) -> bool:
    """Someone else owns the key: leave their binding alone."""
    return any(_on_key(block, key) and not _ours(block) for block in _binds())


def install(key: str) -> bool:
    if occupied(key):
        return False
    if installed(key):
        return True
    return _eval(script(ctl_path(), key))


def remove(key: str) -> None:
    # Unbind when either half is ours: a press whose release went missing
    # must not stay behind and record until the cap.
    if not any(_ours(block) and _on_key(block, key) for block in _binds()):
        return
    _eval(f"hl.unbind({json.dumps(clean(key))})")
