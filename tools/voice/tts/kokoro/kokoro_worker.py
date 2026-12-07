#!/usr/bin/env python3
"""The Kokoro-ONNX worker: one NDJSON line in, one out.

Why a process: `kokoro-onnx` needs numpy + onnxruntime and refuses Python
3.14+, while the daemon is stdlib-only on the system Python. The daemon drives
this program over stdio (docs/voice/tts/tts-kokoro-onnx.md); the only shared contract is
the JSON below.

    -> {"op":"hello","protocol":1}
    <- {"event":"ready","protocol":1,"version":"0.6.1","providers":["CPUExecutionProvider"]}

    -> {"op":"synth","id":7,"text":"Hello.","model":"…onnx","voices":"…bin",
        "voice":"af_heart","blend":"","speed":1.0,"lang":"en-us",
        "threads":0,"provider":"CPUExecutionProvider"}
    <- {"event":"chunk","id":7,"wav":"/tmp/omikomorebi-….wav",
        "sample_rate":24000,"duration":1.42}

    -> {"op":"voices","id":8,"voices":"…bin"}
    <- {"event":"voices","id":8,"voices":["af_heart","af_bella"]}

    -> {"op":"health","id":9}
    <- {"event":"health","id":9,"loaded":true,"providers":["…"]}

    -> {"op":"stop"}

One-shot modes, used by `omikomorebi-wire voice setup`:

    kokoro_worker.py --voices <voices-v1.0.bin>   # names, one per line
    kokoro_worker.py --smoke <model.onnx> <voices-v1.0.bin>

The model is loaded lazily on the first synth and kept for the process
lifetime; the daemon decides how long that is (`kokoro.keep_warm_s`).
"""

from __future__ import annotations

import argparse
import importlib.metadata
import json
import os
import sys
import tempfile
import wave

import numpy as np

SAMPLE_RATE = 24000  # Kokoro v1.0; create() also returns the real rate


def log(message: str) -> None:
    print(f"kokoro_worker: {message}", file=sys.stderr, flush=True)


def emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def write_wav(path: str, samples, rate: int) -> None:
    """float32 [-1, 1] → a 16-bit mono PCM WAV the daemon's wave reader knows."""
    pcm = np.clip(np.asarray(samples, dtype=np.float32) * 32767.0, -32768, 32767)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(int(rate))
        handle.writeframes(pcm.astype(np.int16).tobytes())


def voice_names(path: str) -> list[str]:
    """The style names in voices-v1.0.bin, without loading the model."""
    try:
        return sorted(np.load(path).files)
    except (OSError, ValueError) as error:
        raise RuntimeError(f"cannot read voices {path}: {error}") from error


class Engine:
    """The loaded model, rebuilt when the paths or the session options change."""

    def __init__(self) -> None:
        self.kokoro = None
        self._key: tuple[str, str, int, str] | None = None

    def load(
        self, model: str, voices: str, threads: int = 0, provider: str = ""
    ) -> None:
        key = (model, voices, int(threads or 0), provider or "")
        if self.kokoro is not None and key == self._key:
            return
        import onnxruntime as rt
        from kokoro_onnx import Kokoro

        available = rt.get_available_providers()
        wanted = [provider] if provider and provider in available else []
        providers = wanted or available
        options = rt.SessionOptions()
        if threads:
            options.intra_op_num_threads = int(threads)
        session = rt.InferenceSession(model, providers=providers, sess_options=options)
        self.kokoro = Kokoro.from_session(session, voices)
        self._key = key

    def styles(self, voice: str, blend: str):
        """A voice id, or the weighted style vector for "a:60,b:40"."""
        if self.kokoro is None:
            raise RuntimeError("model not loaded")
        blend = str(blend or "").strip()
        if not blend:
            return voice
        total = 0.0
        parts = []
        for item in blend.split(","):
            name, _, weight = item.partition(":")
            name = name.strip()
            if not name:
                continue
            value = float(weight or 50)
            if value <= 0:
                continue
            parts.append((name, value))
            total += value
        if not parts or total <= 0:
            raise RuntimeError(f"bad voice blend {blend!r}")
        style = None
        for name, weight in parts:
            piece = self.kokoro.get_voice_style(name) * (weight / total)
            style = piece if style is None else style + piece
        return style

    def synth(self, request: dict) -> dict:
        model = str(request.get("model") or "")
        voices = str(request.get("voices") or "")
        if not model or not voices:
            raise RuntimeError("synth needs model and voices paths")
        if not (os.path.isfile(model) and os.path.isfile(voices)):
            raise RuntimeError(f"missing assets: {model} / {voices}")
        self.load(
            model,
            voices,
            threads=int(request.get("threads") or 0),
            provider=str(request.get("provider") or ""),
        )
        style = self.styles(
            str(request.get("voice") or "af_heart"), str(request.get("blend") or "")
        )
        speed = float(request.get("speed") or 1.0)
        lang = str(request.get("lang") or "en-us")
        samples, rate = self.kokoro.create(
            str(request.get("text") or ""), voice=style, speed=speed, lang=lang
        )
        fd, path = tempfile.mkstemp(prefix="omikomorebi-kokoro-", suffix=".wav")
        os.close(fd)
        try:
            write_wav(path, samples, rate)
        except Exception:
            try:
                os.unlink(path)
            except OSError:
                pass
            raise
        return {
            "event": "chunk",
            "wav": path,
            "sample_rate": int(rate),
            "duration": round(len(samples) / float(rate or 1), 3),
        }


def run(engine: Engine) -> int:
    for raw in sys.stdin:
        line = raw.strip()
        if not line:
            continue
        try:
            message = json.loads(line)
        except ValueError:
            log(f"bad line {line[:120]}")
            continue
        if not isinstance(message, dict):
            continue
        op = str(message.get("op") or "")
        request_id = message.get("id")
        try:
            if op == "hello":
                emit(
                    {
                        "event": "ready",
                        "protocol": 1,
                        "version": importlib.metadata.version("kokoro-onnx"),
                        "providers": _providers(),
                    }
                )
                continue
            if op == "stop":
                break
            if op == "voices":
                names = voice_names(str(message.get("voices") or ""))
                emit({"event": "voices", "id": request_id, "voices": names})
                continue
            if op == "health":
                emit(
                    {
                        "event": "health",
                        "id": request_id,
                        "loaded": engine.kokoro is not None,
                        "providers": _providers(),
                        "version": importlib.metadata.version("kokoro-onnx"),
                    }
                )
                continue
            if op == "synth":
                reply = engine.synth(message)
                reply["id"] = request_id
                emit(reply)
                continue
            raise RuntimeError(f"unknown op {op!r}")
        except Exception as error:  # noqa: BLE001 - report, never crash the loop
            log(f"{op} failed: {error}")
            emit({"event": "error", "id": request_id, "error": str(error)[:300]})
    return 0


def _providers() -> list[str]:
    import onnxruntime as rt

    return list(rt.get_available_providers())


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Kokoro-ONNX worker")
    parser.add_argument("--voices", metavar="BIN", help="list voice names and exit")
    parser.add_argument(
        "--smoke", nargs=2, metavar=("MODEL", "VOICES"), help="synthesize one clip"
    )
    args = parser.parse_args(argv)
    if args.voices:
        for name in voice_names(args.voices):
            print(name)
        return 0
    if args.smoke:
        engine = Engine()
        reply = engine.synth(
            {
                "text": "Hello. This is Kokoro from Omikomorebi.",
                "model": args.smoke[0],
                "voices": args.smoke[1],
                "voice": "af_heart",
                "speed": 1.0,
                "lang": "en-us",
            }
        )
        try:
            print(json.dumps({"ok": True, "duration": reply["duration"]}))
        finally:
            try:
                os.unlink(reply["wav"])
            except OSError:
                pass
        return 0
    return run(Engine())


if __name__ == "__main__":
    raise SystemExit(main())
