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


# Hyprland matches a bind on its key *and* its modifier mask (reported
# separately as ``key``/``modmask``), so "F8" and a foreign "SUPER + F8" are
# different binds — as are the desktop's SUPER+drag on mouse:272 and our bare
# mouse:272. These are Hyprland's mask bits.
_MODIFIERS = {
    "SHIFT": 1,
    "CAPS": 2,
    "CTRL": 4,
    "CONTROL": 4,
    "ALT": 8,
    "MOD1": 8,
    "MOD2": 16,
    "MOD3": 32,
    "SUPER": 64,
    "MOD4": 64,
    "MOD5": 128,
}


def split_key(key) -> tuple[str, int]:
    """Split "ALT + F8" into ("F8", 8); "mouse:272" into ("mouse:272", 0)."""
    pieces = [piece.strip() for piece in clean(key).split("+") if piece.strip()]
    if not pieces:
        return "", 0
    mask = 0
    for piece in pieces[:-1]:
        mask |= _MODIFIERS.get(piece.upper(), 0)
    return pieces[-1], mask


def is_mouse(key) -> bool:
    return split_key(key)[0].lower().startswith("mouse:")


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


def _lua_str(value: str) -> str:
    r"""A Lua string literal for any text, non-ASCII included.

    `json.dumps` writes `é` as `\u00e9`, which Lua 5.4/5.5 rejects (it
    wants `\u{e9}`), and `hyprctl eval` then drops the whole chunk: a
    plugin under `/home/clément` never got its key. Lua source is 8-bit
    clean, so keep the UTF-8 as it is and escape only the quote, the
    backslash and control bytes (as decimal `\ddd`).
    """
    out = []
    for char in value:
        if char in '"\\':
            out.append("\\" + char)
        elif ord(char) < 0x20 or ord(char) == 0x7F:
            out.append("\\%03d" % ord(char))
        else:
            out.append(char)
    return '"' + "".join(out) + '"'


def script(ctl: str, key: str) -> str:
    """The Lua installed in Hyprland; both halves run one ctl command.

    A mouse button owns other work: a consuming ``mouse:272`` press would keep
    every left click from reaching the window under the pointer, so the press
    half of a button bind is non-consuming too (a keyboard key is not: F8 has
    nothing else to do).
    """
    start = _lua_str(f"{shlex.quote(ctl)} ptt start")
    stop = _lua_str(f"{shlex.quote(ctl)} ptt stop")
    press = _lua_str(PRESS_DESC)
    release = _lua_str(RELEASE_DESC)
    bound = _lua_str(clean(key))
    press_opts = "{desc=" + press + "}"
    if is_mouse(key):
        press_opts = "{desc=" + press + ", non_consuming=true}"
    return (
        "omikomorebi_ptt_held = false; "
        f"hl.unbind({bound}); "
        f"hl.bind({bound}, function() omikomorebi_ptt_held = true; "
        f"hl.exec_cmd({start}) end, {press_opts}); "
        f"hl.bind({bound}, function() if omikomorebi_ptt_held then "
        f"omikomorebi_ptt_held = false; hl.exec_cmd({stop}) end end, "
        "{desc=" + release + ", release=true, transparent=true, "
        "ignore_mods=true, non_consuming=true})"
    )


def _ours(block: dict[str, str]) -> bool:
    return block.get("description") in _DESCRIPTIONS


def _on_key(block: dict[str, str], key: str) -> bool:
    """The same key *and* the same modifiers.

    Hyprland may canonicalise the spelling ("f8" → "F8"), so compare loosely.
    The modifier mask matters: Omarchy binds SUPER+mouse:272 to window
    dragging, which must not stop a bare mouse:272 from being ours.
    """
    name, mask = split_key(key)
    if block.get("key", "").lower() != name.lower():
        return False
    try:
        return int(block.get("modmask", "0")) == mask
    except ValueError:
        return False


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
    _eval(f"hl.unbind({_lua_str(clean(key))})")
