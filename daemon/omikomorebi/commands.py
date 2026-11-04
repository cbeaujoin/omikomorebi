"""The ctl verbs: one JSON line in, one JSON line out.

The same dialect is spoken by the terminal (`omikomorebi-ctl`), the settings
card over the avatar connection, and anything else that wants to drive the
companion. Each verb is `fn(daemon, message) -> dict`; the table below is the
whole surface, and `handle` is the only entry point.
"""

from __future__ import annotations

import json
import threading
import time

from . import schema
from .chat import agentchat, agents
from . import config as configmod


# ----------------------------------------------------------------------- verbs


def _ask(daemon, message: dict) -> dict:
    return daemon.ask(str(message.get("text") or ""))


def _listen(daemon, message: dict) -> dict:
    return daemon.listen(float(message.get("seconds") or 4.0))


def _say(daemon, message: dict) -> dict:
    text = str(message.get("text") or "")[:schema.MAX_BUBBLE]
    daemon.set_bubble(text)
    return {"ok": True, "bubble": text}


def _config(daemon, message: dict) -> dict:
    settings = configmod.config()
    return {
        "ok": True,
        "config": settings,
        "agents": agents.catalogue(str(settings.get("agent") or "")),
    }


def _config_set(daemon, message: dict) -> dict:
    patch = message.get("patch")
    if not isinstance(patch, dict):
        return {"ok": False, "error": "patch must be an object"}
    settings = configmod.update(patch)
    daemon._apply_config(settings)
    # Editing never wakes: a sleeping Omi stays asleep while the settings
    # window is open (the gear is a face the QML side draws, not a state),
    # so closing the window returns to the sleeping face. Only a real turn
    # (ask, a successful listen) wakes him.
    return {
        "ok": True,
        "config": settings,
        "agents": agents.catalogue(str(settings.get("agent") or "")),
    }


def _mute(daemon, message: dict) -> dict:
    current = configmod.config()
    muted = dict(current.get("muted") or {})
    if "listen" in message:
        muted["listen"] = bool(message["listen"])
    if "voice" in message:
        muted["voice"] = bool(message["voice"])
    configmod.update({"muted": muted})
    # The baseline changed out from under the holders: recompute what
    # actually silences (sleep or media may still be holding a key), and
    # reply with the full config so the settings card's cache refreshes.
    daemon.mutes.apply()
    return {"ok": True, "muted": daemon.effective_muted(), "config": configmod.config()}


def _place(daemon, message: dict) -> dict:
    # The user dragged Omi there: adopt that spot, so the world does not
    # yank him back on its next dwell tick.
    try:
        x, y = int(message.get("x")), int(message.get("y"))
    except (TypeError, ValueError):
        return {"ok": False, "error": "place needs integer x and y"}
    daemon.last_move = (x, y)
    daemon._world_spot = (x, y)
    daemon._world_move_at = time.time()
    # Echo the spot so an external caller (a script, a future layout
    # command) can put Omi somewhere without a drag. The overlay's own
    # drag release sends the same coordinates, so this is a no-op there.
    daemon.push(f"move {x} {y}")
    return {"ok": True, "x": x, "y": y}


def _chat(daemon, message: dict) -> dict:
    action = str(message.get("action") or "history")
    if action == "send":
        return agentchat.send(str(message.get("text") or ""))
    if action == "reset":
        return agentchat.reset()
    return agentchat.history(
        int(message.get("limit") or 30), bool(message.get("full"))
    )


def _clear(daemon, message: dict) -> dict:
    """Forget the one conversation: the agent session Omi and you share."""
    result = agentchat.reset()
    daemon.set_bubble("")
    daemon.set_state("idle")
    daemon.turns = 0
    return result


def _tts_test(daemon, message: dict) -> dict:
    threading.Thread(
        target=daemon._speak, args=("Hello, I am Omi.",), name="tts-test", daemon=True
    ).start()
    return {"ok": True}


def _status(daemon, message: dict) -> dict:
    settings = configmod.config()
    return {
        "ok": True,
        "state": daemon.state,
        "bubble": daemon.bubble,
        "backend": daemon.brain.backend.describe() if daemon.brain.backend else "",
        "tts": settings.get("tts", "off"),
        "size": int(settings.get("size") or 240),
        "muted": daemon.effective_muted(),
        "position": list(daemon.last_move) if daemon.last_move else None,
        "media": daemon.media,
        "vanish": daemon.vanish,
        "motion": (settings.get("motion") or {}).get("style", "calm"),
        "placement": settings.get("position", "auto"),
        "turns": daemon.turns,
    }


def _cancel(daemon, message: dict) -> dict:
    daemon.cancel_event.set()
    daemon.stop_tts()
    daemon.set_state("idle")
    return {"ok": True}


def _world(daemon, message: dict) -> dict:
    settings = configmod.set_world(bool(message.get("enabled")))
    return {"ok": True, "world": settings.get("world")}


def _size(daemon, message: dict) -> dict:
    size = max(120, min(480, int(message.get("size") or 240)))
    configmod.update({"size": size})
    daemon.push(f"size {size}")
    daemon._world_move_at = 0.0
    return {"ok": True, "size": size}


def _tts(daemon, message: dict) -> dict:
    provider = str(message.get("provider") or "")
    try:
        settings = configmod.set_provider(provider)
    except ValueError as error:
        return {"ok": False, "error": str(error)}
    return {"ok": True, "tts": settings.get("tts")}


def _backend(daemon, message: dict) -> dict:
    backend = daemon.brain.backend
    return {
        "ok": True,
        "backend": backend.describe() if backend else "",
        "resolved": bool(backend),
    }


def _set(daemon, message: dict) -> dict:
    state = str(message.get("state") or "")
    if state not in schema.STATES:
        return {"ok": False, "error": f"unknown state {state!r}"}
    daemon.set_state(state)
    return {"ok": True, "state": state}


def _ping(daemon, message: dict) -> dict:
    return {"ok": True}


# -------------------------------------------------------------------- the table

_VERBS = {
    "ask": _ask,
    "listen": _listen,
    "say": _say,
    "config": _config,
    "config set": _config_set,
    "mute": _mute,
    "place": _place,
    "chat": _chat,
    "forget": _clear,
    "tts test": _tts_test,
    "status": _status,
    "cancel": _cancel,
    "world": _world,
    "size": _size,
    "tts": _tts,
    "reset": _clear,
    "backend": _backend,
    "set": _set,
    "ping": _ping,
}


def handle(daemon, line: str) -> dict:
    """One ctl line in, one JSON reply out."""
    try:
        message = json.loads(line)
    except ValueError:
        return {"ok": False, "error": "bad json"}
    if not isinstance(message, dict):
        return {"ok": False, "error": "bad json"}
    verb = _VERBS.get(str(message.get("cmd") or ""))
    if verb is None:
        return {"ok": False, "error": f"unknown command {str(message.get('cmd') or '')!r}"}
    return verb(daemon, message)
