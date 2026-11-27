"""The strict Omi instruction: what the model may make Omi do.

The model returns one JSON object; this module is the only gate between that
object and the avatar. Unknown moods are dropped, text is bounded, and a
malformed answer degrades to a plain bubble instead of a broken Omi.
"""

from __future__ import annotations

import json
import re

STATES = {
    "offline", "idle", "listening", "transcribing", "thinking",
    "speaking", "sleeping", "error",
}

MOODS = {
    "success", "wink", "laughing", "excited", "love", "shy", "confused",
    "skeptical", "sad", "crying", "angry", "mind-blown", "party",
}

ACTION_TYPES = {"move"}

MAX_BUBBLE = 240

_CODE_BLOCK = re.compile(r"```.*?```", re.S)


def _text(value, limit=MAX_BUBBLE) -> str:
    text = str(value or "").replace("\r", " ").replace("\n", " ").strip()
    return text[:limit]


def plain(text: str) -> dict:
    """An agent reply as the pet's instruction, without a second model call.

    Code fences are dropped (the chat carries the full reply); the rest is
    flattened and bounded by `normalize`.
    """
    clean = _CODE_BLOCK.sub(" ", str(text or ""))
    return {"say": clean, "bubble": clean}


def envelope(text: str) -> dict | None:
    """The agent's optional answer envelope: detail + the pet fields.

    Agents in Omi's workspace are instructed to end with one JSON object:
    ``detail`` (the full chat answer), ``bubble``/``say`` (the short view),
    ``expression`` and ``mood``. Fences and surrounding prose are tolerated;
    anything else returns None and the caller falls back to plain text.
    """
    raw = str(text or "").strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.startswith("json"):
            raw = raw[4:]
    start = raw.find("{")
    end = raw.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(raw[start:end + 1])
    except ValueError:
        return None
    if not isinstance(value, dict):
        return None
    detail = str(value.get("detail") or "")
    if not value.get("bubble"):
        value["bubble"] = detail
    if not value.get("say"):
        value["say"] = value.get("bubble") or detail
    if not (value.get("bubble") or value.get("detail")):
        return None
    return value


def normalize(raw: dict) -> dict:
    """A model answer → the only shape the avatar consumes."""
    mood = str(raw.get("mood") or "").strip()
    expression = str(raw.get("expression") or "idle").strip()
    actions = []
    for action in raw.get("actions") or []:
        if not isinstance(action, dict):
            continue
        kind = str(action.get("type") or "").strip()
        if kind not in ACTION_TYPES:
            continue
        try:
            actions.append(
                {"type": "move", "x": int(action.get("x")), "y": int(action.get("y"))}
            )
        except (TypeError, ValueError):
            continue
    return {
        "say": _text(raw.get("say")),
        "bubble": _text(raw.get("bubble") or raw.get("say")),
        "expression": expression if expression in STATES else "idle",
        "mood": mood if mood in MOODS else "",
        "actions": actions[:4],
    }
