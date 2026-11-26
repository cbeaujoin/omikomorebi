#!/usr/bin/env python3
"""A stand-in for `tools/voice/tts/kokoro/kokoro_worker.py`: same protocol, no ONNX.

Used by the daemon tests so the worker contract (handshake, id-matched
replies, error events, slow requests, crashes) is exercised without numpy,
onnxruntime or a 310 MB model. It writes a real 24 kHz WAV so the daemon's
envelope/duration path is exercised too.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import time
import wave

RATE = 24000


def emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def write_wav(path: str) -> None:
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(RATE)
        handle.writeframes(b"\x00\x00" * int(RATE * 0.2))


def main(argv: list[str]) -> int:
    if "--die" in argv:
        return 3
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        message = json.loads(line)
        op = str(message.get("op") or "")
        request_id = message.get("id")
        if op == "hello":
            emit(
                {
                    "event": "ready",
                    "protocol": 1,
                    "version": "fake-0.6.1",
                    "providers": ["CPUExecutionProvider"],
                }
            )
            continue
        if op == "stop":
            break
        if op == "voices":
            emit({"event": "voices", "id": request_id, "voices": ["af_heart", "ff_siwis"]})
            continue
        if op == "health":
            emit({"event": "health", "id": request_id, "loaded": True})
            continue
        if op == "synth":
            text = str(message.get("text") or "")
            if text == "boom":
                emit({"event": "error", "id": request_id, "error": "boom"})
                continue
            if text == "slow":
                time.sleep(2.0)
            fd, path = tempfile.mkstemp(prefix="fake-kokoro-", suffix=".wav")
            os.close(fd)
            write_wav(path)
            emit(
                {
                    "event": "chunk",
                    "id": request_id,
                    "wav": path,
                    "sample_rate": RATE,
                    "duration": 0.2,
                }
            )
            continue
        emit({"event": "error", "id": request_id, "error": f"unknown op {op}"})
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
