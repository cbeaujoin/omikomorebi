"""The installed character packs.

A character is an `omi-kit` v1 data file (`kit.json`) plus this project's
metadata (`app.json`): the daemon state→mode table, the idle-mood tiers, the
face anchors, and the motion capability. The kit stays pure design data; this
module is the only place the daemon reads either file.

`vendor/avatars/index.json` lists the packs and names the default. Missing or
unknown packs fall back to the default, so a hand-edited config can never
leave the daemon without a face.
"""

from __future__ import annotations

import json
import math
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DIR = ROOT / "vendor" / "avatars"
# Keep in sync with `vendor/avatars/index.json`; used when the index is unreadable.
FALLBACK = "omi"


@lru_cache(maxsize=1)
def index() -> dict:
    try:
        data = json.loads((DIR / "index.json").read_text())
    except (OSError, ValueError):
        return {"default": FALLBACK, "avatars": []}
    return data if isinstance(data, dict) else {"default": FALLBACK, "avatars": []}


@lru_cache(maxsize=1)
def default_id() -> str:
    value = str(index().get("default") or "")
    return value if value in ids() else FALLBACK


@lru_cache(maxsize=1)
def ids() -> tuple[str, ...]:
    out = []
    for entry in index().get("avatars") or []:
        if isinstance(entry, dict) and entry.get("id"):
            out.append(str(entry["id"]))
    return tuple(out)


def normalize(avatar: object) -> str:
    """The installed id to use, or the default when the value is unknown."""
    value = str(avatar or "")
    return value if value in ids() else default_id()


def valid(avatar: object) -> bool:
    return str(avatar or "") in ids()


def _read(avatar: str, name: str) -> dict:
    try:
        data = json.loads((DIR / avatar / name).read_text())
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


@lru_cache(maxsize=8)
def app(avatar: str) -> dict:
    return _read(normalize(avatar), "app.json")


@lru_cache(maxsize=8)
def kit(avatar: str) -> dict:
    return _read(normalize(avatar), "kit.json")


def state_faces(avatar: object) -> dict[str, str]:
    table = app(str(avatar)).get("state_faces") or {}
    return {str(k): str(v) for k, v in table.items() if v}


def idle_moods(avatar: object) -> dict[str, tuple[str, ...]]:
    table = app(str(avatar)).get("idle_moods") or {}
    return {
        str(level): tuple(str(mood) for mood in moods or ())
        for level, moods in table.items()
    }


@lru_cache(maxsize=8)
def modes(avatar: str) -> dict[str, dict]:
    """id → mode metadata (`hold`, `kind`) for one pack."""
    out: dict[str, dict] = {}
    for mode in kit(avatar).get("modes") or []:
        if isinstance(mode, dict) and mode.get("id"):
            out[str(mode["id"])] = mode
    return out


def hold(avatar: object, mode_id: str) -> float:
    mode = modes(str(avatar)).get(mode_id)
    if mode is None:
        return 1.5
    held = mode.get("hold")
    if isinstance(held, (int, float)) and math.isfinite(held) and held > 0:
        return float(held)
    return 1.6
