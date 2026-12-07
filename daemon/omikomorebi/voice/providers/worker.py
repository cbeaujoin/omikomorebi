"""One worker process, speaking the NDJSON dialect.

Both voice workers are ordinary programs: one JSON object per line on stdin,
one per line on stdout, logs on stderr. This module owns the unglamorous
parts — spawn, the hello handshake, matching replies to requests, draining
stderr into the journal, and a clean stop — so a provider only has to say
what it wants synthesized.

Deliberately small and stdlib-only: a worker is an optimisation. The daemon
must keep working when one is missing, slow, or dead.
"""

from __future__ import annotations

import json
import subprocess
import threading
import time
from typing import Callable

PROTOCOL = 1


class WorkerError(RuntimeError):
    """The worker could not start, died, timed out, or answered an error."""


class Worker:
    """A child process with a request/response protocol over its stdio."""

    def __init__(
        self,
        argv: list[str],
        name: str,
        *,
        hello: dict | None = None,
        ready_timeout: float = 120.0,
        on_event: Callable[[dict], None] | None = None,
    ) -> None:
        self.argv = list(argv)
        self.name = name
        self.hello = dict(hello or {"op": "hello", "protocol": PROTOCOL})
        self.ready_timeout = ready_timeout
        self.on_event = on_event
        self._process: subprocess.Popen | None = None
        self._ready: dict | None = None
        self._ready_event = threading.Event()
        self._pending: dict[int, dict] = {}
        self._next_id = 0
        self._lock = threading.Lock()
        self._write_lock = threading.Lock()

    # ------------------------------------------------------------- lifecycle

    def start(self) -> dict:
        """Spawn and wait for `ready`; raises `WorkerError` on any failure."""
        if self.alive():
            return self._ready or {}
        try:
            self._process = subprocess.Popen(
                self.argv,
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                text=True,
                bufsize=1,
            )
        except OSError as error:
            raise WorkerError(f"{self.name}: cannot start ({error})") from error
        self._ready = None
        self._ready_event.clear()
        threading.Thread(
            target=self._read_stdout, name=f"{self.name}-out", daemon=True
        ).start()
        threading.Thread(
            target=self._log_stderr, name=f"{self.name}-err", daemon=True
        ).start()
        try:
            self.send(self.hello)
        except WorkerError:
            self.close()
            raise
        deadline = time.time() + self.ready_timeout
        while time.time() < deadline:
            if self._ready_event.wait(0.1):
                break
            if self._process is None or self._process.poll() is not None:
                self.close()
                raise WorkerError(f"{self.name}: exited before it was ready")
        else:
            self.close()
            raise WorkerError(
                f"{self.name}: no ready event within {self.ready_timeout:.0f}s"
            )
        ready = self._ready or {}
        if ready.get("event") == "error":
            self.close()
            raise WorkerError(f"{self.name}: {ready.get('error')}")
        return ready

    def alive(self) -> bool:
        return self._process is not None and self._process.poll() is None

    @property
    def pid(self) -> int | None:
        """The live child's pid, or None; used only for a /proc RSS read."""
        process = self._process
        return (
            process.pid
            if process is not None and process.poll() is None
            else None
        )

    def close(self, timeout: float = 5.0) -> None:
        process = self._process
        self._process = None
        self._ready = None
        self._ready_event.clear()
        if process is not None:
            try:
                payload = json.dumps({"op": "stop"}) + "\n"
                if process.stdin is not None:
                    process.stdin.write(payload)
                    process.stdin.flush()
            except (OSError, ValueError):
                pass
            try:
                if process.stdin is not None:
                    process.stdin.close()
            except OSError:
                pass
            try:
                process.wait(timeout=timeout)
            except subprocess.TimeoutExpired:
                process.terminate()
                try:
                    process.wait(timeout=2)
                except subprocess.TimeoutExpired:
                    process.kill()
        with self._lock:
            pending = list(self._pending.values())
            self._pending.clear()
        for slot in pending:
            slot["reply"] = {"event": "error", "error": f"{self.name}: stopped"}
            slot["event"].set()

    # --------------------------------------------------------------- protocol

    def send(self, payload: dict) -> None:
        process = self._process
        if process is None or process.stdin is None or process.poll() is not None:
            raise WorkerError(f"{self.name}: not running")
        line = json.dumps(payload) + "\n"
        with self._write_lock:
            try:
                process.stdin.write(line)
                process.stdin.flush()
            except (OSError, ValueError) as error:
                raise WorkerError(f"{self.name}: write failed ({error})") from error

    def request(self, payload: dict, *, timeout: float = 120.0) -> dict:
        """Send one request and wait for its reply, matched by id."""
        if not self.alive():
            raise WorkerError(f"{self.name}: not running")
        with self._lock:
            self._next_id += 1
            request_id = self._next_id
            slot = {"event": threading.Event(), "reply": None}
            self._pending[request_id] = slot
        message = dict(payload)
        message["id"] = request_id
        try:
            self.send(message)
        except WorkerError:
            with self._lock:
                self._pending.pop(request_id, None)
            raise
        if not slot["event"].wait(timeout):
            with self._lock:
                self._pending.pop(request_id, None)
            raise WorkerError(f"{self.name}: no answer within {timeout:.0f}s")
        reply = slot["reply"] or {}
        if reply.get("event") == "error":
            raise WorkerError(f"{self.name}: {reply.get('error')}")
        return reply

    # ----------------------------------------------------------------- threads

    def _read_stdout(self) -> None:
        process = self._process
        if process is None or process.stdout is None:
            return
        for raw in process.stdout:
            line = raw.strip()
            if not line:
                continue
            try:
                message = json.loads(line)
            except ValueError:
                print(f"omikomorebi: {self.name}: bad line {line[:120]}", flush=True)
                continue
            if not isinstance(message, dict):
                continue
            if "id" in message:
                with self._lock:
                    slot = self._pending.pop(int(message["id"]), None)
                if slot is not None:
                    slot["reply"] = message
                    slot["event"].set()
                else:
                    print(
                        f"omikomorebi: {self.name}: late reply {message['id']}",
                        flush=True,
                    )
                continue
            if message.get("event") == "ready":
                self._ready = message
                self._ready_event.set()
                continue
            if self.on_event is not None:
                try:
                    self.on_event(message)
                except Exception as error:  # noqa: BLE001 - a worker must not kill us
                    print(f"omikomorebi: {self.name}: event failed ({error})", flush=True)
        # The stream ended: nothing else will answer.
        with self._lock:
            pending = list(self._pending.values())
            self._pending.clear()
        for slot in pending:
            slot["reply"] = {"event": "error", "error": f"{self.name}: exited"}
            slot["event"].set()

    def _log_stderr(self) -> None:
        process = self._process
        if process is None or process.stderr is None:
            return
        for raw in process.stderr:
            line = raw.strip()
            if line:
                print(f"omikomorebi: {self.name}: {line}", flush=True)
