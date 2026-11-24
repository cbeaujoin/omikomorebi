"""Push to talk: hold a key, record through Omi's ear, release, ask the agent.

A fourth hands-free mode next to off / wake word / always listen. voxtype is
still the transcriber, but its own hotkeys and config are untouched: the key
belongs to Omi (``desktop.hotkey``) and the audio goes through ``ear`` like a
chat microphone. One capture at a time: while a PTT turn is running the wake
and always-listen loops stand down through the shared busy slot.
"""

from __future__ import annotations

import os
import threading
import time

from .. import config
from ..desktop import hotkey
from . import ear

# A key can be held longer than a sentence; this only bounds a lost release.
MAX_SECONDS = 30.0
# Hyprland can drop runtime binds on a config reload. Re-check now and then,
# and immediately after a settings patch via `tick(force=True)`.
CHECK_EVERY_S = 30.0


class PushToTalk:
    """The held-key capture state machine, plus its key's lifecycle."""

    def __init__(self, daemon) -> None:
        self.daemon = daemon
        self._lock = threading.Lock()
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None
        self._last_check = 0.0
        self._warned = False
        # Whether the key may be in Hyprland because we put it there. A daemon
        # started with push-to-talk off must not shell out to hyprctl at all.
        self._applied = False

    def enabled(self) -> bool:
        return bool((config.config().get("listen") or {}).get("ptt"))

    def active(self) -> bool:
        return self._thread is not None and self._thread.is_alive()

    def start(self) -> dict:
        """Begin a capture; the release half calls `stop`."""
        settings = config.config()
        listen = settings.get("listen") or {}
        if not listen.get("ptt"):
            return {"ok": False, "error": "push to talk is off"}
        if self.daemon.effective_muted().get("listen", False):
            return {"ok": False, "error": "listening is muted"}
        if self.daemon.ear_panel_open():
            return {"ok": False, "error": "the ear panel owns the microphone"}
        # One turn at a time: the wake ear owns the microphone when armed, and
        # a chat listen or an agent turn (thinking/speaking) is already under
        # way. Talking over either would have two captures or two agent asks
        # race on the same session.
        if self.daemon.wake.armed():
            return {"ok": False, "error": "the wake ear owns the microphone"}
        if self.daemon._always_busy:
            return {"ok": False, "error": "a turn is already in progress"}
        if self.daemon.state not in ("idle", "error"):
            return {"ok": False, "error": "Omi is busy"}
        with self._lock:
            if self.active():
                return {"ok": True, "recording": True}
            if not self.daemon.hold_turn("ptt"):
                return {"ok": False, "error": "a turn is already in progress"}
            self._stop = threading.Event()
            self.daemon.set_state("listening")
            self._thread = threading.Thread(
                target=self._run,
                args=(self._stop, dict(listen)),
                name="ptt-listen",
                daemon=True,
            )
            self._thread.start()
        return {"ok": True, "recording": True}

    def stop(self) -> dict:
        """Let go of the key: end the capture, keep the phrase."""
        with self._lock:
            if not self.active():
                return {"ok": False, "error": "not recording"}
            self._stop.set()
        return {"ok": True, "recording": False}

    def _run(self, stop: threading.Event, listen: dict) -> None:
        path = ""
        text = ""
        try:
            # `ear.hear` drops a cancelled capture: that is right for the chat
            # mic's second click, wrong here, where release is the end of a
            # normal sentence. Record and transcribe as two steps. The chat's
            # cancel button also ends this capture — but it is not a release,
            # so the phrase is dropped below rather than sent.
            path = ear.record(
                MAX_SECONDS,
                lambda: stop.is_set() or self.daemon.cancel_event.is_set(),
            )
            if self.daemon.cancel_event.is_set():
                self.daemon.cancel_event.clear()
            else:
                self.daemon.set_state("transcribing")
                language = str(listen.get("language") or "")
                try:
                    text = ear.transcribe(path, language)
                except Exception as error:  # noqa: BLE001 - voice is optional
                    print(f"omikomorebi: push-to-talk transcribe failed ({error})", flush=True)
                if text.lower().strip() in ear.NOISE:
                    text = ""
        except Exception as error:  # noqa: BLE001 - the ear is optional
            print(f"omikomorebi: push-to-talk capture failed ({error})", flush=True)
            self.daemon.set_state("error")
        finally:
            if path:
                try:
                    os.unlink(path)
                except OSError:
                    pass
            try:
                if text:
                    self.daemon.ask(text)
                elif self.daemon.state in ("listening", "transcribing"):
                    self.daemon.set_state("idle")
            finally:
                self.daemon.release_turn("ptt")

    def tick(self, force: bool = False) -> None:
        """Install or remove the key; `force` applies a settings change now."""
        now = time.monotonic()
        if not force and now - self._last_check < CHECK_EVERY_S:
            return
        self._last_check = now
        if self.enabled():
            self._applied = True
            if not hotkey.install():
                if not self._warned:
                    print(
                        f"omikomorebi: {hotkey.KEY} is taken or Hyprland is absent "
                        "— push to talk has no key",
                        flush=True,
                    )
                    self._warned = True
            else:
                self._warned = False
        elif self._applied:
            # Only ever unbind a key we may have installed: with the mode off
            # from the start, the daemon never touches Hyprland.
            # A hold whose release the unbind just swallowed must not record
            # until the 30 s cap.
            self._stop.set()
            hotkey.remove()
            self._applied = False
            self._warned = False

    def shutdown(self) -> None:
        """Stop the capture and take our key back out of Hyprland."""
        self._stop.set()
        if self._applied:
            hotkey.remove()
            self._applied = False

    def status(self) -> dict:
        return {
            "enabled": self.enabled(),
            "recording": self.active(),
            "key": hotkey.KEY,
            "bound": hotkey.installed(),
        }
