#!/usr/bin/env python3
"""The openWakeWord worker: one NDJSON line in, one out.

Why a process: `openwakeword` needs numpy, scipy, scikit-learn and
onnxruntime, while the daemon is stdlib-only on the system Python. This
program owns the microphone and the model; the daemon owns policy (when to be
armed, when to pause, what a wake means).

    -> {"op":"hello","protocol":1}
    <- {"event":"ready","protocol":1,"version":"0.6.0",
        "models":["alexa","hey_jarvis"],"builtins":["alexa",...]}

    -> {"op":"start","source":"","models":[{"id":"ghostmi","path":"/…/model.onnx"}],
        "threshold":0.55,"score_floor":0.15,"cooldown_s":2.5,"input_gain":1.0,
        "vad":{"threshold":0.5,"min_silence_ms":1800,"max_utterance_s":15,
        "pre_roll_ms":300,"empty_ms":3000}}
    <- {"event":"armed","models":["ghostmi"]}

    <- {"event":"score","model":"ghostmi","score":0.41}
    <- {"event":"wake","model":"ghostmi","score":0.83}
    <- {"event":"utterance","wav":"/tmp/omikomorebi-….wav","speech_ms":1900,
        "total_ms":3100}
    <- {"event":"empty"}

    -> {"op":"pause","reason":"tts"}      <- {"event":"paused","reason":"tts"}
    -> {"op":"resume","reason":"tts"}     <- {"event":"resumed","reason":"tts"}
    -> {"op":"stop"}

Capture is 16 kHz mono s16 from `pw-record` (else `arecord`), the same
command the daemon's own ear uses, so PipeWire shares the mic with voxtype.
One-shot helpers used by `omikomorebi-wire voice setup`:

    wake_worker.py --download          # fetch the built-in ONNX models
    wake_worker.py --list              # JSON: builtins + their on-disk state
"""

from __future__ import annotations

import argparse
import collections
import json
import os
import glob
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import wave

SAMPLE_RATE = 16000
FRAME_MS = 80
FRAME_SAMPLES = SAMPLE_RATE * FRAME_MS // 1000  # 1280, openWakeWord's unit
PRE_ROLL_FRAMES = 4  # ~320 ms at 80 ms; the request says 300


def log(message: str) -> None:
    print(f"wake_worker: {message}", file=sys.stderr, flush=True)


def emit(payload: dict) -> None:
    sys.stdout.write(json.dumps(payload) + "\n")
    sys.stdout.flush()


def builtin_models() -> list[str]:
    import openwakeword

    return sorted(openwakeword.MODELS)


def record_command(source: str) -> list[str]:
    if shutil.which("pw-record"):
        command = ["pw-record", "--rate", str(SAMPLE_RATE), "--channels", "1", "--format", "s16"]
        if source:
            command += ["--target", source]
        return command + ["-"]
    if shutil.which("arecord"):
        return [
            "arecord", "-q", "-t", "raw", "-f", "S16_LE", "-r", str(SAMPLE_RATE),
            "-c", "1", "-",
        ]
    raise RuntimeError("no recorder: install pipewire (pw-record) or alsa-utils (arecord)")


def write_wav(path: str, frames: list[bytes]) -> None:
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes(b"".join(frames))


class LiveKitStream:
    """One LiveKit-WakeWord v2 model: 1280-sample chunks + state tensors.

    The v2 export is self-contained (its own encoder), so it runs on
    onnxruntime alone: inputs `chunk` (1, 1280) and the state tensors, outputs
    `score` and `<state>_out`. Ported from `livekit.wakeword.model._Stream`, so
    the worker does not depend on the client package.
    """

    FRAME_SAMPLES = 1280
    WARMUP_FRAMES = 25  # 2 s of silence: the state every stream starts from

    def __init__(self, path: str) -> None:
        import numpy as np
        import onnxruntime as ort

        options = ort.SessionOptions()
        # onnxruntime 1.27's arm64 KleidiAI kernels return wrong values for
        # batch-1 convs; the config entry is ignored by versions without them.
        try:
            options.get_session_config_entry("mlas.disable_kleidiai")
        except Exception:  # noqa: BLE001 - older runtime
            options.add_session_config_entry("mlas.disable_kleidiai", "1")
        self.session = ort.InferenceSession(
            path, providers=["CPUExecutionProvider"], sess_options=options
        )
        inputs = self.session.get_inputs()
        if "chunk" not in {item.name for item in inputs}:
            raise ValueError(f"{path} is not a streaming wake word model")
        self._names = [out.name.removesuffix("_out") for out in self.session.get_outputs()[1:]]
        self._state = {
            item.name: np.zeros(
                item.shape, np.int64 if "int64" in item.type else np.float32
            )
            for item in inputs
            if item.name != "chunk"
        }
        cube = np.zeros((1, self.FRAME_SAMPLES), np.float32)
        for _ in range(self.WARMUP_FRAMES):
            self._step(cube)
        self._warm = dict(self._state)
        self._pending = np.zeros(0, np.float32)

    def _step(self, chunk) -> float:
        import numpy as np

        out = self.session.run(None, {"chunk": chunk, **self._state})
        self._state = dict(zip(self._names, out[1:]))
        return float(np.asarray(out[0]).reshape(-1)[0])

    def reset(self) -> None:
        import numpy as np

        self._state = dict(self._warm)
        self._pending = np.zeros(0, np.float32)

    def feed(self, audio) -> float:
        """The highest score among the 80 ms steps `audio` completes."""
        import numpy as np

        self._pending = np.concatenate([self._pending, audio.astype(np.float32)])
        best = 0.0
        while len(self._pending) >= self.FRAME_SAMPLES:
            best = max(best, self._step(self._pending[None, : self.FRAME_SAMPLES]))
            self._pending = self._pending[self.FRAME_SAMPLES :]
        return best


class ModelSet:
    """One `predict()` over openWakeWord models and LiveKit v2 models alike.

    The active model is a custom id from `wakewords/` (either engine) or a
    builtin name openWakeWord carries. Detecting the engine is a property of
    the file: a v2 model has a `chunk` input and needs no feature models.
    """

    def __init__(self, paths: list[tuple[str, str]]) -> None:
        import onnxruntime as ort

        legacy: list[str] = []
        livekit: dict[str, LiveKitStream] = {}
        for ident, path in paths:
            chunk_input = False
            try:
                session = ort.InferenceSession(
                    path, providers=["CPUExecutionProvider"]
                )
                chunk_input = "chunk" in {item.name for item in session.get_inputs()}
            except Exception:  # noqa: BLE001 - openWakeWord reports it better
                chunk_input = False
            if chunk_input:
                livekit[ident] = LiveKitStream(path)
            else:
                legacy.append(path if path else ident)
        self.livekit = livekit
        self.legacy = None
        if legacy:
            from openwakeword.model import Model

            self.legacy = Model(
                wakeword_models=legacy, inference_framework="onnx", vad_threshold=0.0
            )

    def predict(self, pcm):  # noqa: ANN001 - numpy array
        scores: dict[str, float] = {}
        if self.legacy is not None:
            scores.update(self.legacy.predict(pcm))
        if self.livekit:
            audio = pcm.astype("float32") / 32768.0
            for ident, stream in self.livekit.items():
                scores[ident] = stream.feed(audio)
        return scores

    def reset(self) -> None:
        if self.legacy is not None:
            self.legacy.reset()
        for stream in self.livekit.values():
            stream.reset()


class Ear:
    """The capture + inference + utterance loop, one microphone, one model."""

    def __init__(self) -> None:
        self.model = None
        self.vad = None
        self.models: list[dict] = []
        self.threshold = 0.55
        self.score_floor = 0.15
        self.cooldown_s = 2.5
        self.input_gain = 1.0
        self.vad_cfg: dict = {}
        self.paused: set[str] = set()
        self.cooldown_until = 0.0
        self.process = None
        self.stopping = False
        self._thread: threading.Thread | None = None
        # The daemon decides whether a wake becomes a turn; the worker waits
        # for `accept` (or drops the frames) before capturing a command.
        self.accept = threading.Event()
        self._stale = False

    # ------------------------------------------------------------------ models

    def load(self, request: dict) -> None:
        from openwakeword.vad import VAD

        entries = [dict(item) for item in request.get("models") or []]
        self.models = entries
        paths = [
            (str(item.get("id") or ""), str(item.get("path") or item.get("id") or ""))
            for item in entries
        ]
        if not any(path for _, path in paths):
            raise RuntimeError("no wake models")
        self.model = ModelSet(paths)
        self.vad = VAD()
        self.threshold = float(request.get("threshold") or 0.55)
        self.score_floor = float(request.get("score_floor") or 0.15)
        self.cooldown_s = float(request.get("cooldown_s") or 2.5)
        self.input_gain = float(request.get("input_gain") or 1.0)
        self.vad_cfg = dict(request.get("vad") or {})
        engines = []
        if self.model.legacy is not None:
            engines.append("openwakeword")
        if self.model.livekit:
            engines.append(f"livekit ({', '.join(self.model.livekit)})")
        log(f"loaded {', '.join(path for _, path in paths)} [{', '.join(engines)}]")

    def _name(self, key: str) -> str:
        """The configured id for a prediction key (a path or a builtin name)."""
        base = os.path.basename(str(key))
        for item in self.models:
            ident = str(item.get("id") or "")
            path = str(item.get("path") or "")
            if key == path or key == ident:
                return ident or str(key)
            if ident and base.startswith(ident):
                return ident
        return base or str(key)

    # -------------------------------------------------------------- the loop

    def start(self, request: dict) -> None:
        if self.model is None:
            self.load(request)
        command = record_command(str(request.get("source") or ""))
        self.stopping = False
        self.process = subprocess.Popen(
            command, stdout=subprocess.PIPE, stderr=subprocess.PIPE
        )
        # The op loop keeps reading stdin (pause/resume/stop); inference and
        # capture run on their own thread so the two never block each other.
        self._thread = threading.Thread(target=self.run, name="wake-ear", daemon=True)
        self._thread.start()
        emit({"event": "armed", "models": [item["id"] for item in self.models]})

    def stop(self) -> None:
        self.stopping = True
        process = self.process
        self.process = None
        thread = self._thread
        self._thread = None
        if thread is not None and thread is not threading.current_thread():
            thread.join(timeout=2)
        if process is not None:
            try:
                process.terminate()
            except OSError:
                pass
            try:
                process.wait(timeout=2)
            except subprocess.TimeoutExpired:
                process.kill()

    def pause(self, reason: str) -> None:
        self.paused.add(reason)

    def resume(self, reason: str) -> None:
        self.paused.discard(reason)

    def _frame(self) -> bytes | None:
        if self.process is None or self.process.stdout is None:
            return None
        data = self.process.stdout.read(FRAME_SAMPLES * 2)
        if not data:
            return None
        if len(data) < FRAME_SAMPLES * 2:
            data += b"\x00" * (FRAME_SAMPLES * 2 - len(data))
        return data

    def _pcm(self, data: bytes):
        import numpy as np

        samples = np.frombuffer(data, dtype=np.int16)
        if self.input_gain != 1.0:
            samples = np.clip(samples.astype(np.float32) * self.input_gain, -32768, 32767)
            samples = samples.astype(np.int16)
        return samples

    def run(self) -> None:
        pre: collections.deque[bytes] = collections.deque(maxlen=PRE_ROLL_FRAMES)
        now = time.time()
        frames = 0
        while not self.stopping:
            data = self._frame()
            if data is None:
                # A dead capture (bad source, busy device) must say why: the
                # daemon reports it and retries with backoff.
                emit({"event": "error", "op": "capture", "error": self._capture_error()})
                break
            frames += 1
            if self.paused:
                self._stale = True
                continue
            if self._stale:
                # Inference was skipped (a pause, or a captured command): the
                # model's feature window still holds that audio and would
                # re-fire on the next frame.
                self.model.reset()
                self._stale = False
            scores = self.model.predict(self._pcm(data))
            best_key = max(scores, key=scores.get)
            best = float(scores[best_key])
            # Peaks are reported on their own frame (a short word can peak
            # between two modulo-5 frames); the rest of the floor is sampled
            # every ~400 ms so an idle room does not flood the socket.
            if best >= 0.5 or (frames % 5 == 0 and best >= self.score_floor):
                emit({"event": "score", "model": self._name(best_key), "score": round(best, 3)})
            if best < self.threshold or time.time() < self.cooldown_until:
                pre.append(data)
                continue
            name = self._name(best_key)
            emit({"event": "wake", "model": name, "score": round(best, 3)})
            self.cooldown_until = time.time() + self.cooldown_s
            # Wait for the daemon's verdict: a dropped wake must not capture
            # (and must not leave its audio in the feature window).
            self.accept.clear()
            if not self.accept.wait(0.6):
                pre.clear()
                self.model.reset()
                continue
            self.accept.clear()
            self._utterance(list(pre) + [data])
            self.model.reset()
            self.cooldown_until = time.time() + self.cooldown_s
            pre.clear()

    def _capture_error(self) -> str:
        process = self.process
        if process is None or process.stderr is None:
            return "capture ended"
        try:
            text = process.stderr.read().decode(errors="replace").strip()
        except (OSError, ValueError):
            text = ""
        lines = [line.strip() for line in text.splitlines() if line.strip()]
        return ("capture ended: " + lines[-1][:200]) if lines else "capture ended"

    def _utterance(self, frames: list[bytes]) -> None:
        """Capture the command after a wake, with silero deciding the end."""
        threshold = float(self.vad_cfg.get("threshold") or 0.5)
        silence_ms = float(self.vad_cfg.get("min_silence_ms") or 1800)
        max_ms = float(self.vad_cfg.get("max_utterance_s") or 15) * 1000.0
        empty_ms = float(self.vad_cfg.get("empty_ms") or 3000)
        silence_frames = max(1, int(silence_ms / FRAME_MS))
        empty_frames = max(1, int(empty_ms / FRAME_MS))
        max_frames = max(1, int(max_ms / FRAME_MS))

        started_at = time.time()
        speech_frames = 0
        quiet = 0
        waited = 0
        captured = 0
        while not self.stopping and captured < max_frames:
            data = self._frame()
            if data is None:
                break
            frames.append(data)
            captured += 1
            score = float(self.vad.predict(self._pcm(data), frame_size=FRAME_SAMPLES))
            if score >= threshold:
                speech_frames += 1
                quiet = 0
            elif speech_frames:
                quiet += 1
            elif waited < empty_frames:
                waited += 1
            if speech_frames and quiet >= silence_frames:
                break
            if not speech_frames and waited >= empty_frames:
                emit({"event": "empty"})
                return
        if not speech_frames:
            emit({"event": "empty"})
            return
        # Drop the trailing silence, keep a little of it for a natural end.
        keep = max(0, len(frames) - quiet)
        fd, path = tempfile.mkstemp(prefix="omikomorebi-wake-", suffix=".wav")
        os.close(fd)
        try:
            write_wav(path, frames[:keep])
        except Exception:
            try:
                os.unlink(path)
            except OSError:
                pass
            raise
        emit(
            {
                "event": "utterance",
                "wav": path,
                "speech_ms": speech_frames * FRAME_MS,
                "total_ms": int((time.time() - started_at) * 1000),
            }
        )


def run(ear: Ear) -> int:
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
        try:
            if op == "hello":
                emit(
                    {
                        "event": "ready",
                        "protocol": 1,
                        "version": _version(),
                        "builtins": builtin_models(),
                    }
                )
                continue
            if op == "stop":
                ear.stop()
                break
            if op == "start":
                ear.start(message)
                continue
            if op == "pause":
                ear.pause(str(message.get("reason") or "manual"))
                emit({"event": "paused", "reason": message.get("reason")})
                continue
            if op == "resume":
                ear.resume(str(message.get("reason") or "manual"))
                emit({"event": "resumed", "reason": message.get("reason")})
                continue
            if op == "accept":
                ear.accept.set()
                continue
            if op == "drop":
                ear.accept.clear()
                continue
            if op == "health":
                emit(
                    {
                        "event": "health",
                        "loaded": ear.model is not None,
                        "capturing": ear.process is not None,
                        "paused": sorted(ear.paused),
                    }
                )
                continue
            if op == "simulate":  # the fake worker's hook; harmless here
                continue
            raise RuntimeError(f"unknown op {op!r}")
        except Exception as error:  # noqa: BLE001 - report, keep the loop alive
            log(f"{op} failed: {error}")
            emit({"event": "error", "op": op, "error": str(error)[:300]})
    ear.stop()
    return 0


def _version() -> str:
    import importlib.metadata

    try:
        return importlib.metadata.version("openwakeword")
    except Exception:  # noqa: BLE001 - version is cosmetic
        return ""


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="openWakeWord worker")
    parser.add_argument("--download", action="store_true", help="fetch built-ins")
    parser.add_argument("--list", action="store_true", help="print the model state")
    args = parser.parse_args(argv)
    if args.download:
        from openwakeword.utils import download_models

        download_models()
        print(json.dumps({"ok": True, "builtins": builtin_models()}))
        return 0
    if args.list:
        import openwakeword

        available = []
        models_dir = os.path.join(
            os.path.dirname(os.path.abspath(openwakeword.__file__)),
            "resources",
            "models",
        )
        for name in builtin_models():
            found = bool(glob.glob(os.path.join(models_dir, f"{name}*.onnx")))
            available.append({"id": name, "path": name, "downloaded": found})
        print(json.dumps({"builtins": available, "models_dir": models_dir}))
        return 0
    return run(Ear())


if __name__ == "__main__":
    raise SystemExit(main())
