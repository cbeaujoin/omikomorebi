"""The wake word: an armed ear, as present as the settings allow.

The daemon owns *when* the ear is armed; the worker owns capture and
inference (docs/voice/wake/wakeword-openwakeword.md). This module is the seam:

- **arm** only while the setting is on, a model exists, listening is not
  muted, Omi is not asleep, no panel is open and no turn is in flight;
- **stop** (not pause) when any of that stops holding, so a muted or sleeping
  companion has no microphone handle at all;
- **pause/resume** by reason for the echo guard, so a playback reason and an
  utterance reason compose instead of clobbering each other;
- **backoff** on a crash: 2 s → 30 s, capped, so a broken install cannot spin.

A wake event is logged here in phase 3; phase 4 hands the utterance to the
daemon's transcription. Nothing in this module writes config.
"""

from __future__ import annotations

import json
import os
import threading
import time

from .. import config
from . import paths
from .providers import worker as workers

# What openWakeWord ships, used when the provisioner has not recorded a list
# yet (an older install, or a checkout run without `wire voice setup`).
BUILTIN_FALLBACK = ("alexa", "hey_jarvis", "hey_mycroft", "timer", "weather")

BACKOFF_CAP = 30.0
TEST_SECONDS = 30.0


class Wake:
    """One armed ear: the worker's lifecycle plus the gating policy."""

    def __init__(self, daemon) -> None:
        self.daemon = daemon
        self._worker: workers.Worker | None = None
        self._lock = threading.RLock()
        # One tick at a time: the supervisor and a ctl/card call can arrive
        # together, and two concurrent starts would leak a worker (two mic
        # captures, one handle).
        self._tick_lock = threading.Lock()
        self._failures = 0
        self._next_attempt = 0.0
        self._paused: set[str] = set()
        self._armed = False
        self._armed_event = threading.Event()
        self._wakes = 0
        self._last_score = 0.0
        self._last_wake = ""
        self._last_error = ""
        self._verbose_until = 0.0
        self._test_until = 0.0
        self._test_scores: list[float] = []
        self._test_wakes = 0
        self._test_pushed = False
        self._last_test_push = 0.0
        self._signature: tuple | None = None
        # When the daemon accepted the last wake (perf_counter): the next
        # utterance or empty event closes the detect → VAD-end span.
        self._accepted_at = 0.0

    # ---------------------------------------------------------------- the paths

    def worker_argv(self) -> list[str]:
        """The command `wire voice setup` installs; tests replace this."""
        return [str(paths.venv_python()), str(paths.data_dir() / "wake_worker.py")]

    def manifest(self) -> dict:
        try:
            raw = json.loads(paths.manifest_path().read_text())
        except (OSError, ValueError):
            return {}
        return raw if isinstance(raw, dict) else {}

    def models(self) -> list[dict]:
        """Custom models on disk first, then the built-ins the venv carries."""
        rows: list[dict] = []
        root = paths.wakewords_dir()
        for meta in sorted(root.glob("*/meta.json")):
            try:
                data = json.loads(meta.read_text())
            except (OSError, ValueError):
                continue
            model = meta.parent / "model.onnx"
            if not model.is_file():
                continue
            rows.append(
                {
                    "id": meta.parent.name,
                    "text": str(data.get("label") or meta.parent.name),
                    "path": str(model),
                    "builtin": False,
                    "available": True,
                    "threshold": data.get("recommended_threshold"),
                }
            )
        recorded = self.manifest().get("wake_models")
        if not isinstance(recorded, list):
            recorded = [{"id": name, "downloaded": False} for name in BUILTIN_FALLBACK]
        for item in recorded:
            name = str((item or {}).get("id") or "")
            if not name:
                continue
            if any(row["id"] == name for row in rows):
                continue
            downloaded = bool((item or {}).get("downloaded"))
            rows.append(
                {
                    "id": name,
                    "text": name.replace("_", " "),
                    "path": name,  # a builtin is loaded by name
                    "builtin": True,
                    "available": downloaded,
                    "threshold": None,
                }
            )
        return rows

    def fallback_model(self, wanted: str) -> str | None:
        """An installed model to arm instead of `wanted`, or None to keep it.

        The default `ghostmi` is not shipped yet (its download is still a
        plan, docs/voice/wake/wakeword-ghostmi-download.md), so on a fresh
        install turning the ear on armed nothing and only retried in the
        background. The wizard already swaps an unavailable choice for one
        from the list; the Settings toggle and `wake on` do the same here, at
        the moment the user turns the ear on. An installed choice is kept.
        """
        rows = self.models()
        if any(row["id"] == wanted and row.get("available") for row in rows):
            return None
        return next((row["id"] for row in rows if row.get("available")), None)

    def installed(self) -> bool:
        return (
            paths.venv_python().is_file()
            and (paths.data_dir() / "wake_worker.py").is_file()
            and any(row.get("available") for row in self.models())
        )

    # ------------------------------------------------------------------ status

    def settings(self) -> dict:
        return dict(config.config().get("wakeword") or {})

    def armed(self) -> bool:
        return self._armed

    def worker_pid(self) -> int | None:
        """The live ear's pid, or None; used only by the stats read."""
        worker = self._worker
        return worker.pid if worker is not None else None

    def status(self) -> dict:
        cfg = self.settings()
        worker = self._worker
        missing = []
        if not paths.venv_python().is_file():
            missing.append("venv")
        if not (paths.data_dir() / "wake_worker.py").is_file():
            missing.append("worker")
        if not any(row.get("available") for row in self.models()):
            missing.append("model")
        chosen = next(
            (row for row in self.models() if row["id"] == str(cfg.get("model") or "")),
            None,
        )
        return {
            "ok": not missing,
            "enabled": bool(cfg.get("enabled")),
            "armed": self._armed,
            "running": worker is not None and worker.alive(),
            "paused": sorted(self._paused),
            "model": str(cfg.get("model") or ""),
            "model_available": bool(chosen and chosen.get("available")),
            "threshold": float(cfg.get("threshold") or 0.55),
            "source": str(cfg.get("source") or ""),
            "wakes": self._wakes,
            "last_score": self._last_score,
            "last_wake": self._last_wake,
            "last_error": self._last_error,
            "test": self.test_summary(),
            "detail": "missing " + ", ".join(missing) if missing else "",
        }

    # --------------------------------------------------------------- lifecycle

    def tick(self, wait: float = 0.0) -> None:
        """Called by the supervisor loop: arm, hold, re-arm, or stand down.

        `wait` makes a caller that needs an accurate `status()` (a config
        change from the card or ctl) wait up to that long for the worker's
        `armed` event; the supervisor passes 0 and never blocks.
        """
        with self._tick_lock:
            self._tick_locked(wait)

    def _tick_locked(self, wait: float) -> None:
        self._pump_test(time.time())
        settings = config.config()
        cfg = dict(settings.get("wakeword") or {})
        if (
            not cfg.get("enabled")
            or not self.installed()
            or not self._allowed(settings)
        ):
            self._disarm()
            return
        with self._lock:
            worker = self._worker
            signature = self._signature
            next_attempt = self._next_attempt
        now = time.time()
        if worker is not None and worker.alive():
            if signature == self._signature_of(cfg):
                return
            # The settings changed under the worker (a new model, source or
            # threshold): a user action, so the backoff starts fresh.
            self._disarm()
        elif worker is not None:
            # It died on its own (a capture error already recorded, or a
            # crash): count it once, drop the handle, and wait out the backoff.
            if now >= next_attempt:
                self._fail(workers.WorkerError("wake worker exited"))
            with self._lock:
                self._worker = None
                self._signature = None
                self._armed = False
            worker.close()
            return
        elif now < next_attempt:
            return
        try:
            self._start(cfg)
        except Exception as error:  # noqa: BLE001 - an ear is optional
            self._fail(error)
            return
        if wait > 0:
            self._armed_event.wait(wait)

    @staticmethod
    def _signature_of(cfg: dict) -> tuple:
        """Everything a running worker was started with."""
        return (
            str(cfg.get("model") or ""),
            float(cfg.get("threshold") or 0.55),
            str(cfg.get("source") or ""),
            float(cfg.get("input_gain") or 1.0),
            float(cfg.get("cooldown_s") or 2.5),
            float(cfg.get("score_report_floor") or 0.15),
            json.dumps(cfg.get("vad") or {}, sort_keys=True),
        )

    def _allowed(self, settings: dict) -> bool:
        # One gate for the ear and for a turn: the daemon owns the policy.
        return self.daemon.wake_allowed(settings)

    def _start(self, cfg: dict) -> None:
        chosen = self._chosen(cfg)
        if chosen is None:
            raise RuntimeError(f"no wake model named {cfg.get('model')!r}")
        process = workers.Worker(
            self.worker_argv(),
            "wake",
            hello={"op": "hello", "protocol": 1},
            ready_timeout=60.0,
            on_event=self._on_event,
        )
        process.start()
        self._armed_event.clear()
        process.send(
            {
                "op": "start",
                "source": str(cfg.get("source") or ""),
                "models": [chosen],
                "threshold": float(cfg.get("threshold") or 0.55),
                "score_floor": float(cfg.get("score_report_floor") or 0.15),
                "cooldown_s": float(cfg.get("cooldown_s") or 2.5),
                "input_gain": float(cfg.get("input_gain") or 1.0),
                "vad": dict(cfg.get("vad") or {}),
            }
        )
        with self._lock:
            self._worker = process
            self._signature = self._signature_of(cfg)

    def _chosen(self, cfg: dict) -> dict | None:
        wanted = str(cfg.get("model") or "")
        for row in self.models():
            if row["id"] == wanted and row.get("available"):
                return {"id": row["id"], "path": row["path"]}
        return None

    def _disarm(self) -> None:
        self._armed_event.clear()
        # A pending turn (a capture in flight, or one the daemon's mute just
        # interrupted) must not keep the busy slot.
        self.daemon.end_wake_turn()
        with self._lock:
            worker = self._worker
            self._worker = None
            was = self._armed
            self._armed = False
            self._failures = 0
            self._next_attempt = 0.0
            self._signature = None
        if worker is not None:
            worker.close()
        if was:
            self._push_armed(False)

    def _fail(self, error: Exception) -> None:
        self._last_error = str(error)[:200]
        self._failures += 1
        delay = min(BACKOFF_CAP, 2.0 ** min(self._failures, 5))
        self._next_attempt = time.time() + delay
        self._armed = False
        self._push_armed(False)
        if self._failures == 1:
            print(f"omikomorebi: wake unavailable ({error}); retrying in {delay:.0f}s", flush=True)

    def shutdown(self) -> None:
        self._disarm()

    def pause(self, reason: str) -> None:
        with self._lock:
            self._paused.add(reason)
            worker = self._worker
        if worker is not None and worker.alive():
            try:
                worker.send({"op": "pause", "reason": reason})
            except workers.WorkerError:
                pass

    def resume(self, reason: str) -> None:
        with self._lock:
            # Only an actual pause needs the op: the PTT hold resumes on
            # every turn, paused or not.
            was_paused = reason in self._paused
            self._paused.discard(reason)
            worker = self._worker
        if was_paused and worker is not None and worker.alive():
            try:
                worker.send({"op": "resume", "reason": reason})
            except workers.WorkerError:
                pass

    def begin_test(self, seconds: float = TEST_SECONDS) -> float:
        """Open a calibration window: live scores in the journal and a summary.

        The summary is pushed once a second (`waketest {json}`) and kept in
        `status()`; the card and `wake test` both render it.
        """
        now = time.time()
        self._verbose_until = now + seconds
        self._test_until = now + seconds
        self._test_scores = []
        self._test_wakes = 0
        self._test_pushed = False
        self._last_test_push = 0.0
        return seconds

    def stop_test(self) -> dict:
        """Close the calibration window early; the next tick pushes the summary.

        The card's play/stop control needs this: the window is otherwise a
        fixed 30 s, and a stop button that only hid the summary would leave
        the journal verbose for the rest of the run.
        """
        if not self._test_until:
            return self.test_summary()
        now = time.time()
        self._test_until = now
        self._verbose_until = min(self._verbose_until, now)
        return self.test_summary()

    def test_summary(self) -> dict:
        """Samples, median, max and wakes for the current/last test window."""
        scores = sorted(self._test_scores)
        return {
            "active": self._test_until > 0 and time.time() < self._test_until,
            "seconds_left": max(0, int(self._test_until - time.time()))
            if self._test_until
            else 0,
            "samples": len(scores),
            "median": round(scores[len(scores) // 2], 2) if scores else 0.0,
            "max": round(scores[-1], 2) if scores else 0.0,
            "wakes": self._test_wakes,
        }

    def _pump_test(self, now: float) -> None:
        """Push the live summary once a second, and one final line."""
        if not self._test_until:
            return
        if now >= self._test_until:
            if not self._test_pushed:
                self._push("waketest " + json.dumps(self.test_summary()))
                self._test_pushed = True
            self._test_until = 0.0
            return
        if now - self._last_test_push >= 1.0:
            self._push("waketest " + json.dumps(self.test_summary()))
            self._last_test_push = now

    def _push(self, line: str) -> None:
        try:
            self.daemon.push(line)
        except Exception:  # noqa: BLE001 - a push must never kill the ear
            pass

    # ------------------------------------------------------------------ events

    def _on_event(self, event: dict) -> None:
        kind = str(event.get("event") or "")
        if kind == "armed":
            self._armed_event.set()
            with self._lock:
                self._armed = True
                self._failures = 0
                self._last_error = ""
            self._push_armed(True)
            print(
                "omikomorebi: wake armed ("
                + ", ".join(str(name) for name in event.get("models") or [])
                + ")",
                flush=True,
            )
            return
        if kind == "score":
            self._last_score = float(event.get("score") or 0.0)
            if self._test_until and time.time() < self._test_until:
                self._test_scores.append(self._last_score)
                if len(self._test_scores) > 2000:
                    self._test_scores = self._test_scores[-1000:]
            if time.time() < self._verbose_until:
                print(
                    f"omikomorebi: wake score {self._last_score:.2f} "
                    f"({event.get('model') or '?'})",
                    flush=True,
                )
            return
        if kind == "wake":
            self._on_wake(event)
            return
        if kind == "utterance":
            self._on_utterance(event)
            return
        if kind == "empty":
            self.daemon.stats.count("wake.empty")
            if self._accepted_at:
                self.daemon.stats.measure(
                    "wake.detect_to_empty", time.perf_counter() - self._accepted_at
                )
                self._accepted_at = 0.0
            self.resume("utterance")
            self.daemon.end_wake_turn()
            print("omikomorebi: wake heard nothing", flush=True)
            return
        if kind == "error":
            self.daemon.stats.count("wake.error")
            self._last_error = str(event.get("error") or "")[:200]
            print(f"omikomorebi: wake worker error ({self._last_error})", flush=True)
            with self._lock:
                worker = self._worker
                self._worker = None
                self._signature = None
                self._armed = False
            self.daemon.end_wake_turn()
            if worker is not None:
                worker.close()
            self._fail(RuntimeError(self._last_error))
            return

    def _send(self, payload: dict) -> None:
        """Best effort: a dropped ear must not raise into the reader."""
        with self._lock:
            worker = self._worker
        if worker is not None and worker.alive():
            try:
                worker.send(payload)
            except workers.WorkerError:
                pass

    def _on_wake(self, event: dict) -> None:
        started = time.perf_counter()
        stats = self.daemon.stats
        if not self._allowed(config.config()):
            stats.count("wake.drop")
            stats.count("wake.drop.not_allowed")
            self._send({"op": "drop"})
            print("omikomorebi: wake dropped (not allowed now)", flush=True)
            return
        # A turn needs an idle companion: a wake while thinking or speaking
        # would fight the turn that is already in flight.
        if self.daemon.state not in ("idle", "error"):
            stats.count("wake.drop")
            stats.count("wake.drop.state")
            self._send({"op": "drop"})
            print(
                f"omikomorebi: wake dropped (state {self.daemon.state})", flush=True
            )
            return
        if not self.daemon.begin_wake_turn():
            stats.count("wake.drop")
            stats.count("wake.drop.busy")
            self._send({"op": "drop"})
            print("omikomorebi: wake dropped (a turn is in flight)", flush=True)
            return
        self._send({"op": "accept"})
        stats.count("wake.accept")
        try:
            score = float(event.get("score") or 0.0)
        except (TypeError, ValueError):
            score = 0.0
        stats.measure("wake.decision", time.perf_counter() - started, score=score)
        self._accepted_at = time.perf_counter()
        # The command is being captured on the same stream: no second wake
        # until it is handed over.
        self.pause("utterance")
        self._wakes += 1
        if self._test_until and time.time() < self._test_until:
            self._test_wakes += 1
            # The detection itself is a sample: a peak must never be missing
            # from the summary because the modulo-5 frame missed it.
            self._test_scores.append(float(event.get("score") or 0.0))
        self._last_score = float(event.get("score") or self._last_score)
        self._last_wake = time.strftime("%H:%M:%S")
        print(
            f"omikomorebi: wake {event.get('model') or '?'} "
            f"{self._last_score:.2f}",
            flush=True,
        )

    def _on_utterance(self, event: dict) -> None:
        """Hand the command clip to the daemon's transcription."""
        stats = self.daemon.stats
        stats.count("wake.utterance")
        if self._accepted_at:
            stats.measure(
                "wake.detect_to_vad", time.perf_counter() - self._accepted_at
            )
            self._accepted_at = 0.0
        for name, key in (("wake.capture", "total_ms"), ("wake.speech", "speech_ms")):
            try:
                stats.measure(name, float(event.get(key) or 0) / 1000.0)
            except (TypeError, ValueError):
                pass
        self.resume("utterance")
        path = str(event.get("wav") or "")
        handler = getattr(self.daemon, "take_utterance", None)
        if callable(handler) and path:
            threading.Thread(
                target=handler, args=(path,), name="wake-utterance", daemon=True
            ).start()
            return
        if path:
            try:
                os.unlink(path)
            except OSError:
                pass
        print(
            f"omikomorebi: wake utterance {event.get('speech_ms')} ms "
            "(no turn handler)",
            flush=True,
        )

    def _push_armed(self, armed: bool) -> None:
        try:
            self.daemon.push("wake " + ("1" if armed else "0"))
        except Exception:  # noqa: BLE001 - a push must never kill the ear
            pass
