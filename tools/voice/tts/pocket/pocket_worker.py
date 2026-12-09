#!/usr/bin/env python3
"""The Pocket TTS worker: one NDJSON line in, one out.

Why a process: `pocket-tts` needs torch and a tokenizer while the daemon is
stdlib-only on the system Python. The daemon drives this program over stdio
(docs/voice/tts/tts-pocket.md); the JSON below is the only shared contract.

    -> {"op":"hello","protocol":1}
    <- {"event":"ready","protocol":1,"version":"4.0.1"}

    -> {"op":"synth","id":7,"text":"Hello.","config":"…english.yaml",
        "voice":"…voices/marius.safetensors","quantize":false,"language":"english"}
    <- {"event":"chunk","id":7,"wav":"/tmp/omikomorebi-….wav",
        "sample_rate":24000,"duration":1.42}

    -> {"op":"health","id":8}
    <- {"event":"health","id":8,"loaded":true,"version":"4.0.1"}

    -> {"op":"stop"}

One-shot mode, used by `omikomorebi-wire voice pocket verify`:

    pocket_worker.py --smoke <english.yaml> <voice.safetensors>

The model is loaded lazily on the first synth and kept for the process
lifetime; the daemon decides how long that is (`pocket.keep_warm_s`). Voice
states are cached for the same lifetime. Only pinned local embeddings are
accepted: the worker never fetches a URL and never clones a voice from audio.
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

SAMPLE_RATE = 24000


def log(message: str) -> None:
    print(f"pocket_worker: {message}", file=sys.stderr, flush=True)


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


def quiet_nnpack() -> None:
    """Switch torch's NNPACK convolutions off before the model loads.

    On a CPU NNPACK does not support, torch tries it on every convolution and
    logs "Could not initialize NNPACK! Reason: Unsupported hardware." each
    time; the daemon relays worker stderr, so a few utterances put hundreds
    of these lines in the journal. CPU convolutions have other kernels
    (oneDNN, the native one), which is what such a CPU runs anyway.
    """
    try:
        import torch

        torch.backends.nnpack.set_flags(False)
    except Exception:  # noqa: BLE001 - an old torch without the switch
        pass


def version() -> str:
    try:
        return importlib.metadata.version("pocket-tts")
    except importlib.metadata.PackageNotFoundError:
        return "unknown"


class Engine:
    """The loaded model and its cached voice states."""

    def __init__(self) -> None:
        self.model = None
        self.sample_rate = SAMPLE_RATE
        self._key: tuple[str, bool] | None = None
        self._states: dict[str, object] = {}

    def load(self, config_path: str, quantize: bool = False) -> None:
        key = (config_path, bool(quantize))
        if self.model is not None and key == self._key:
            return
        quiet_nnpack()
        from pocket_tts import TTSModel

        if not os.path.isfile(config_path):
            raise RuntimeError(f"missing pocket config: {config_path}")
        # A local YAML with local weights_path/tokenizer_path: no network at
        # synthesis time, and no predefined voice names (which need hf://).
        self.model = TTSModel.load_model(config=config_path, quantize=bool(quantize))
        self.sample_rate = int(getattr(self.model, "sample_rate", SAMPLE_RATE))
        self._key = key
        self._states.clear()

    def state(self, voice_path: str):
        """Import a pinned embedding once; each line reuses the same state."""
        if self.model is None:
            raise RuntimeError("model not loaded")
        path = str(voice_path or "")
        if not path or not os.path.isfile(path):
            raise RuntimeError(f"missing pocket voice embedding: {path}")
        if not path.endswith(".safetensors"):
            raise RuntimeError("pocket accepts pinned embeddings, not audio prompts")
        if path not in self._states:
            self._states[path] = self.model.get_state_for_audio_prompt(path)
        return self._states[path]

    def synth(self, request: dict) -> dict:
        config_path = str(request.get("config") or "")
        if not config_path:
            raise RuntimeError("synth needs a config path")
        self.load(config_path, bool(request.get("quantize")))
        state = self.state(str(request.get("voice") or ""))
        audio = self.model.generate_audio(state, str(request.get("text") or ""))
        samples = np.asarray(
            audio.detach().cpu().numpy() if hasattr(audio, "detach") else audio,
            dtype=np.float32,
        ).reshape(-1)
        if samples.size == 0:
            raise RuntimeError("pocket returned no audio")
        rate = self.sample_rate
        fd, path = tempfile.mkstemp(prefix="omikomorebi-pocket-", suffix=".wav")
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
            "sample_rate": rate,
            "duration": round(samples.size / float(rate or 1), 3),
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
                emit({"event": "ready", "protocol": 1, "version": version()})
                continue
            if op == "stop":
                break
            if op == "health":
                emit(
                    {
                        "event": "health",
                        "id": request_id,
                        "loaded": engine.model is not None,
                        "version": version(),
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


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Pocket TTS worker")
    parser.add_argument(
        "--smoke",
        nargs=2,
        metavar=("CONFIG", "VOICE"),
        help="synthesize one clip with the local config and embedding",
    )
    args = parser.parse_args(argv)
    if args.smoke:
        engine = Engine()
        reply = engine.synth(
            {
                "text": "Hello. This is Pocket TTS from Omikomorebi.",
                "config": args.smoke[0],
                "voice": args.smoke[1],
                "quantize": False,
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
