"""Is something playing, and is the screen occupied?

Two independent questions, both answered from what the machine already
exposes — no extra daemon, no D-Bus bindings:

  * media   — any MPRIS player reporting `Playing`, read through `busctl`.
              A video player (mpv, vlc, …) is video only when it is showing
              a picture: the track's file is a video, or the player has a
              window on the desktop. The same mpv playing a song (no window,
              or an audio file under its cover art) is music. The rest is
              music. Browsers playing a video in fullscreen are covered by
              the fullscreen rule below either way.
  * screen  — Hyprland's active window is *really* fullscreen. Omi steps aside
              for fullscreen things (games, video) the same way he does for a
              windowed video player — but not for a maximized window or a
              tiled window that merely covers the monitor: those keep their
              bar and their desktop, and the companion belongs on top of them
              (smart follow parks him in the top middle there).

Nothing is playing? kind is "none" and Omi is left alone.
"""

from __future__ import annotations

import json
import os
import subprocess
from collections.abc import Callable
from urllib.parse import urlparse

VIDEO_PLAYERS = ("mpv", "vlc", "celluloid", "totem", "mplayer", "haruna", "kodi", "mpc")
# A video player's track is decided by its file when the extension says so;
# a stream or an unknown file falls back to "does it have a window".
AUDIO_EXTENSIONS = frozenset((
    ".aac", ".aif", ".aiff", ".alac", ".ape", ".flac", ".m4a", ".mka", ".mp3",
    ".oga", ".ogg", ".opus", ".wav", ".wma", ".wv",
))
VIDEO_EXTENSIONS = frozenset((
    ".avi", ".flv", ".m2ts", ".m4v", ".mkv", ".mov", ".mp4", ".mpeg", ".mpg",
    ".ogv", ".ts", ".webm", ".wmv",
))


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


def _players() -> list[tuple[str, int]]:
    """The MPRIS players on the bus, with their pid (0 when not listed)."""
    players = []
    for line in _run(["busctl", "--user", "list", "--no-pager"]).splitlines():
        fields = line.split()
        if not fields or not fields[0].startswith("org.mpris.MediaPlayer2."):
            continue
        try:
            pid = int(fields[1])
        except (IndexError, ValueError):
            pid = 0
        players.append((fields[0], pid))
    return players


def _playing(name: str) -> bool:
    out = _run([
        "busctl", "--user", "get-property", name,
        "/org/mpris/MediaPlayer2",
        "org.mpris.MediaPlayer2.Player", "PlaybackStatus",
    ])
    return '"Playing"' in out or out.strip().endswith("Playing")


def _url(name: str) -> str:
    """The playing track's `xesam:url`, or "" when the player gives none."""
    meta = _json([
        "busctl", "--user", "--json=short", "get-property", name,
        "/org/mpris/MediaPlayer2",
        "org.mpris.MediaPlayer2.Player", "Metadata",
    ])
    try:
        return str(meta["data"]["xesam:url"]["data"] or "")
    except (KeyError, TypeError):
        return ""


def _window_pids() -> set[int]:
    clients = _run(["hyprctl", "clients", "-j"])
    try:
        return {
            int(client.get("pid") or 0)
            for client in json.loads(clients or "[]")
            if client.get("mapped") and not client.get("hidden")
        }
    except (AttributeError, TypeError, ValueError):
        return set()


def is_video(
    name: str, url: Callable[[], str], windowed: Callable[[], bool]
) -> bool:
    """Whether a playing player is showing a video, not just playing sound.

    The player's name only says it *can* play video: mpv and vlc are just as
    often a music player. So a video player is video when its track's file
    is a video, music when it is an audio file (even with a cover-art
    window), and otherwise (a stream, no extension) when it has a window.
    The two probes are callables so a browser or a music app costs nothing.
    """
    lowered = name.lower()
    if not any(player in lowered for player in VIDEO_PLAYERS):
        return False
    address = url()
    extension = os.path.splitext(urlparse(address).path)[1].lower() if address else ""
    if extension in AUDIO_EXTENSIONS:
        return False
    if extension in VIDEO_EXTENSIONS:
        return True
    return windowed()


def is_fullscreen(active: dict) -> bool:
    """Hyprland's real fullscreen modes, not maximize.

    `fullscreen` is Hyprland's 0 none / 1 maximize / 2 fullscreen / 3
    fullscreen-without-bar enum. Mode 1 (and a tiled window that fills the
    monitor, which reports 0) still has the bar and the desktop around it, so
    the companion stays visible; only a real fullscreen surface makes it step
    aside.
    """
    try:
        mode = int(active.get("fullscreen") or 0)
    except (TypeError, ValueError):
        return False
    return mode in (2, 3)


def status() -> dict:
    active = _json(["hyprctl", "activewindow", "-j"])
    fullscreen = is_fullscreen(active)
    playing = [(name, pid) for name, pid in _players() if _playing(name)]
    windows: list[set[int]] = []

    def windowed(pid: int) -> bool:
        # No pid in the bus listing: keep the old answer (a video player
        # counts as video) rather than guess. One clients read per tick.
        if not pid:
            return True
        if not windows:
            windows.append(_window_pids())
        return pid in windows[0]

    video = any(
        is_video(name, lambda name=name: _url(name), lambda pid=pid: windowed(pid))
        for name, pid in playing
    )
    kind = "video" if video else ("music" if playing else "none")
    return {
        "kind": kind,
        "fullscreen": fullscreen,
        "players": [name for name, _ in playing],
    }
