"""Is something playing, and is the screen occupied?

Two independent questions, both answered from what the machine already
exposes — no extra daemon, no D-Bus bindings:

  * media   — any MPRIS player reporting `Playing`, read through `busctl`.
              A player that is a video player (mpv, vlc, …) is video; the
              rest is music. Browsers playing a video in fullscreen are
              covered by the fullscreen rule below either way.
  * screen  — Hyprland's active window is fullscreen. Omi steps aside for
              fullscreen things (games, video) the same way he does for a
              windowed video player.

Nothing is playing? kind is "none" and Omi is left alone.
"""

from __future__ import annotations

import json
import subprocess

VIDEO_PLAYERS = ("mpv", "vlc", "celluloid", "totem", "mplayer", "haruna", "kodi", "mpc")


def _run(args: list[str]) -> str:
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=4)
        return result.stdout
    except (OSError, subprocess.SubprocessError):
        return ""


def _json(args: list[str]) -> dict:
    try:
        return json.loads(_run(args) or "null") or {}
    except ValueError:
        return {}


def _players() -> list[str]:
    names = []
    for line in _run(["busctl", "--user", "list", "--no-pager"]).splitlines():
        head = line.split(None, 1)[0] if line.strip() else ""
        if head.startswith("org.mpris.MediaPlayer2."):
            names.append(head)
    return names


def _playing(name: str) -> bool:
    out = _run([
        "busctl", "--user", "get-property", name,
        "/org/mpris/MediaPlayer2",
        "org.mpris.MediaPlayer2.Player", "PlaybackStatus",
    ])
    return '"Playing"' in out or out.strip().endswith("Playing")


def _is_video(name: str) -> bool:
    lowered = name.lower()
    return any(player in lowered for player in VIDEO_PLAYERS)


def status() -> dict:
    active = _json(["hyprctl", "activewindow", "-j"])
    fullscreen = int(active.get("fullscreen") or 0) > 0
    playing = [name for name in _players() if _playing(name)]
    video = any(_is_video(name) for name in playing)
    kind = "video" if video else ("music" if playing else "none")
    return {"kind": kind, "fullscreen": fullscreen, "players": playing}
