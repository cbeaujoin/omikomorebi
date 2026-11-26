#!/usr/bin/env python3
"""A stand-in for `tools/voice/wake/wakeword/wake_worker.py`: same protocol, no capture.

The daemon tests drive the events they need with `{"op":"simulate", ...}`,
which echoes the given event back — so a wake, an utterance or a crash can be
tested without a microphone, a model or ONNX.
"""

from __future__ import annotations

import json
import sys


def emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def main(argv: list[str]) -> int:
    if "--die" in argv:
        return 4
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        message = json.loads(line)
        op = str(message.get("op") or "")
        if op == "hello":
            emit(
                {
                    "event": "ready",
                    "protocol": 1,
                    "version": "fake-0.6.0",
                    "builtins": ["alexa", "ghostmi"],
                }
            )
            continue
        if op == "stop":
            break
        if op == "start":
            emit(
                {
                    "event": "armed",
                    "models": [item.get("id") for item in message.get("models") or []],
                }
            )
            if "--fatal" in argv:
                emit(
                    {
                        "event": "error",
                        "op": "capture",
                        "error": "capture ended: no target node",
                    }
                )
                break
            continue
        if op in ("accept", "drop"):
            continue
        if op in ("pause", "resume"):
            emit(
                {
                    "event": "paused" if op == "pause" else "resumed",
                    "reason": message.get("reason"),
                }
            )
            continue
        if op == "simulate":
            event = {"event": message.get("event")}
            for key, value in message.items():
                if key not in ("op", "event"):
                    event[key] = value
            emit(event)
            continue
        if op == "health":
            emit({"event": "health"})
            continue
        emit({"event": "error", "op": op, "error": f"unknown op {op}"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
