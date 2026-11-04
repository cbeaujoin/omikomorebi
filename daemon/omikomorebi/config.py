"""The companion's settings file: the single source of truth.

`~/.config/omikomorebi/config.json` (or `$XDG_CONFIG_HOME/omikomorebi/config.json`),
owned by the daemon. The settings card is a pure view that emits patches over
the socket, and ctl speaks the same dialect — everything lands in `update()`.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

DEFAULT_MODEL = str(Path.home() / ".local/share/piper/voices/en_US-lessac-medium.onnx")


def config_path() -> Path:
    root = os.environ.get("XDG_CONFIG_HOME")
    base = Path(root) if root else Path.home() / ".config"
    return base / "omikomorebi" / "config.json"


DEFAULTS = {
    "tts": "off",  # off | piper | sovits
    "world": True,  # perch on windows / the floor, react to windows
    "world_dwell": 20.0,  # seconds between autonomous moves
    "size": 240,  # Omi's box, px (Overlay's omiSize)
    # The chat panel's agent: "" follows Omarchy's default agent. The folder is
    # Omi's own session home (OpenCode gets a dedicated session there).
    "agent": "",
    "agent_dir": str(Path.home() / ".local/share/omikomorebi/agent"),
    # Omi's reply language (a display name, e.g. "Français"); empty means
    # "match the user". The first-run wizard sets it with the STT language.
    "language": "",
    # False until the first-run wizard is finished or skipped. A settings
    # file written before the wizard existed counts as onboarded.
    "onboarded": False,
    "start_hidden": False,  # show Omi when the shell starts; true = hide
    "listen": {"seconds": 4.0, "language": "", "source": "", "always": False},
    "muted": {"listen": False, "voice": False},
    # Whether the agent's reply is voiced when a TTS provider is on and the
    # voice is not muted. The bubble always shows the reply.
    "reply": {"speak": True},
    "motion": {"on": True, "speed": 1.0, "style": "calm"},
    "position": "auto",  # auto | corners | gaps | still
    "media": {
        "mute_voice": False,
        "mute_listen": False,
        "hide_video": True,  # hide for video and fullscreen windows
        "animation": "party",  # the kit mode while music plays
    },
    "ink": "theme",  # "theme" or a color
    "piper": {"model": DEFAULT_MODEL, "length_scale": 1.0, "volume": 1.0},
    "sovits": {"url": "", "ref_audio": "", "prompt_lang": "ja", "prompt_text": ""},
}


def config() -> dict:
    merged = json.loads(json.dumps(DEFAULTS))
    try:
        stored = json.loads(config_path().read_text())
    except (OSError, ValueError):
        return merged
    if not isinstance(stored, dict):
        return merged
    for key, value in stored.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        else:
            merged[key] = value
    # An existing install predates the wizard; only a file written by this
    # version (which always carries the flag) can be "setup pending".
    if "onboarded" not in stored and stored:
        merged["onboarded"] = True
    return merged


def save(settings: dict) -> None:
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(settings, indent=2) + "\n")


def update(patch: dict) -> dict:
    """Deep-merge a patch into the stored config (dicts merge, values replace)."""
    current = config()
    for key, value in patch.items():
        if isinstance(value, dict) and isinstance(current.get(key), dict):
            current[key].update(value)
        else:
            current[key] = value
    save(current)
    return current


def set_provider(name: str) -> dict:
    if name not in ("off", "piper", "sovits"):
        raise ValueError(f"unknown tts provider {name!r}")
    current = config()
    current["tts"] = name
    save(current)
    return current


def set_world(on: bool) -> dict:
    return update({"world": bool(on)})


def enabled() -> bool:
    settings = config()
    return (
        settings.get("tts", "off") != "off"
        and not (settings.get("muted") or {}).get("voice", False)
    )
