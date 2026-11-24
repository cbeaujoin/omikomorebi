"""The push-to-talk key, held for as long as Omarchy owns the desktop.

This plugin never writes ``~/.config/hypr``: the key is installed at runtime
with ``hyprctl eval`` and removed when push-to-talk is switched off. The
release half follows Omarchy's ``o.bind_hold`` recipe (transparent, ignores
modifiers, non-consuming), so letting go still fires after another key moved
and the key does not leak into applications when used with other modifiers.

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

# F9 and Right Alt belong to voxtype's dictation on this machine; F8 is free
# and can be held without a modifier chord. Kept here, not in config: the key
# is part of the plugin's contract, not another display layer or setting.
KEY = "F8"
PRESS_DESC = "Omi: talk (hold)"
RELEASE_DESC = "Omi: stop talking (release)"
_DESCRIPTIONS = (PRESS_DESC, RELEASE_DESC)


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


def script(ctl: str) -> str:
    """The Lua installed in Hyprland; both halves run one ctl command."""
    start = json.dumps(f"{shlex.quote(ctl)} ptt start")
    stop = json.dumps(f"{shlex.quote(ctl)} ptt stop")
    press = json.dumps(PRESS_DESC)
    release = json.dumps(RELEASE_DESC)
    key = json.dumps(KEY)
    return (
        "omikomorebi_ptt_held = false; "
        f"hl.unbind({key}); "
        f"hl.bind({key}, function() omikomorebi_ptt_held = true; "
        f"hl.exec_cmd({start}) end, {{desc={press}}}); "
        f"hl.bind({key}, function() if omikomorebi_ptt_held then "
        f"omikomorebi_ptt_held = false; hl.exec_cmd({stop}) end end, "
        "{desc=" + release + ", release=true, transparent=true, "
        "ignore_mods=true, non_consuming=true})"
    )


def _ours(block: dict[str, str]) -> bool:
    return block.get("description") in _DESCRIPTIONS


def installed() -> bool:
    """Both halves are present: a press without a release would never ask."""
    keys = {
        block.get("description") for block in _binds() if block.get("key") == KEY
    }
    return all(description in keys for description in _DESCRIPTIONS)


def occupied() -> bool:
    """Someone else owns the key: leave their binding alone."""
    return any(
        block.get("key") == KEY and not _ours(block) for block in _binds()
    )


def install() -> bool:
    if occupied():
        return False
    if installed():
        return True
    return _eval(script(ctl_path()))


def remove() -> None:
    # Unbind when either half is ours: a press whose release went missing
    # must not stay behind and record until the cap.
    if not any(_ours(block) for block in _binds() if block.get("key") == KEY):
        return
    _eval(f"hl.unbind({json.dumps(KEY)})")
