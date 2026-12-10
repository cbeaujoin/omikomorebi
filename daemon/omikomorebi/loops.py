"""The daemon's background loops: activity, the desktop, always-listen, media.

Plain functions of the daemon rather than methods: the server owns the socket
and the shared state, these own the clocks. Each runs in its own thread,
started by `Daemon.start()`, and degrades to a printed line when its
subsystem (the kit, Hyprland, the mic, MPRIS) is unavailable.
"""

from __future__ import annotations

import os
import threading
import time

from . import config, notify
from .agent import agentchat
from .desktop import hyprland, media, placement
from .voice import ear

# How long a loop waits after an error before its next try. A transient
# failure (a torn hyprctl reply, a race with a client thread) must not stop a
# loop for the rest of the session: the sleep timer lives in the activity
# loop, and the eyes, the roaming and the wake ear in the others.
RETRY_SECONDS = 2.0


class _Trouble:
    """One loop's error log: a line when the error changes, one when it clears.

    A loop retries forever, so printing every failure would flood the journal
    with the same line every few seconds.
    """

    def __init__(self, loop: str) -> None:
        self.loop = loop
        self.last = ""

    def failed(self, error: Exception) -> None:
        message = f"{type(error).__name__}: {error}"
        if message != self.last:
            print(f"omikomorebi: {self.loop} failed ({error}); retrying", flush=True)
            self.last = message

    def ok(self) -> None:
        if self.last:
            print(f"omikomorebi: {self.loop} recovered", flush=True)
            self.last = ""


# ------------------------------------------------------------------- activity


def activity_loop(daemon) -> None:
    """Rotate Omi's idle moods; sleeping stays quiet.

    Its own clock, unconditional: the mood rotation is not tied to Hyprland
    or to the desktop's 2 s cadence.
    """
    trouble = _Trouble("activity")
    while not daemon.stop_event.is_set():
        try:
            daemon.activity.step(daemon, config.config(), time.time())
            daemon.rest_step(time.time())
        except Exception as error:  # noqa: BLE001 - the activity is optional
            trouble.failed(error)
            daemon.stop_event.wait(RETRY_SECONDS)
            continue
        trouble.ok()
        daemon.stop_event.wait(1.0)


# ----------------------------------------------------------------------- gaze


def gaze_loop(daemon) -> None:
    """Feed the overlay the pointer, so the eyes can follow it.

    The overlay is a click-through layer: it only sees pointer events over the
    character's input mask. The daemon therefore reads Hyprland's global
    cursor. 4 Hz is enough for the gaze's 0.35 s ease. The point is re-sent
    every 2 s even when still, so a reconnected overlay catches up without a
    new hello-replay line. Nobody to look at it (no overlay connected, the
    plugin disabled, Omi vanished for a video) means no read at all.
    """
    last: tuple[int, int] | None = None
    sent_at = 0.0
    trouble = _Trouble("gaze")
    while not daemon.stop_event.is_set():
        try:
            settings = config.config()
            follow = bool(settings.get("eyes_follow", True))
            if (
                follow
                and daemon.state != "sleeping"
                and not daemon.vanish
                and not daemon.has_panel("settings")
                and daemon.overlay_connected()
            ):
                point = hyprland.cursor()
                now = time.time()
                if point is not None and (point != last or now - sent_at >= 2.0):
                    daemon.push(f"pointer {point[0]} {point[1]}")
                    last = point
                    sent_at = now
        except Exception as error:  # noqa: BLE001 - the gaze is optional
            trouble.failed(error)
            daemon.stop_event.wait(RETRY_SECONDS)
            continue
        trouble.ok()
        daemon.stop_event.wait(0.25)


# -------------------------------------------------------------------- desktop


def desktop_loop(daemon) -> None:
    """Watch the desktop and let the roaming policy move Omi.

    The clock owns only the cadence. The placement layer answers where the
    spots are, `Roaming` decides whether this tick moves Omi and where, and
    the loop does the daemon-side effects (the push and the log line). The
    pointer is read only for the one placement that steers with it.

    The desktop is read only when the answer can be used: `Roaming.decide`
    returns before looking at the snapshot when movement is not allowed, and
    with no overlay connected there is nobody to move.
    """
    trouble = _Trouble("desktop loop")
    while not daemon.stop_event.is_set():
        # The whole tick is guarded, the roaming decision included: it used to
        # run outside the try, so one exception there ended roaming for good.
        # The gate is inside it too, so a raise from either check is logged
        # and retried instead of ending the thread.
        try:
            if not (daemon.movement_allowed() and daemon.overlay_connected()):
                daemon.stop_event.wait(2.0)
                continue
            snap = hyprland.snapshot()
            settings = config.config()
            entry = placement.get(str(settings.get("position_mode") or "smart_follow"))
            cursor = hyprland.cursor() if entry.follows_cursor else None
            move = daemon.roaming.decide(
                snap, settings, time.time(), daemon.movement_allowed(), cursor
            )
        except Exception as error:  # noqa: BLE001 - the desktop is optional
            trouble.failed(error)
            daemon.stop_event.wait(RETRY_SECONDS)
            continue
        trouble.ok()
        if move is not None:
            daemon.push(f"move {move.spot[0]} {move.spot[1]}")
            print(
                f"omikomorebi: {move.reason} {move.spot[0]},{move.spot[1]}",
                flush=True,
            )
        daemon.stop_event.wait(2.0)


# ---------------------------------------------------------------- always-listen


def always_allowed(daemon) -> bool:
    settings = config.config()
    listen_cfg = settings.get("listen") or {}
    # Effective, not baseline: sleep and music hold the ear shut too.
    muted = daemon.effective_muted().get("listen", False)
    return (
        bool(listen_cfg.get("always"))
        and not muted
        and not daemon._always_busy
        and daemon.state == "idle"
        # Same ear-panel rule as the wake worker: settings, setup and the
        # menu pause it; the chat does not, so hands-free works while typing.
        and not daemon.ear_panel_open()
        # One capture loop, one microphone: while the wake ear is armed it
        # owns the stream. When it cannot arm (no model, a worker backing
        # off) this falls back to continuous listening, which is the only
        # reason both settings may ever be true at once.
        and not daemon.wake.armed()
    )


def always_loop(daemon) -> None:
    """Capture continuously while "Always listen" is on and Omi is idle."""
    while not daemon.stop_event.is_set():
        if not always_allowed(daemon):
            daemon.stop_event.wait(0.6)
            continue
        settings = config.config()
        listen_cfg = settings.get("listen") or {}
        source = str(listen_cfg.get("source") or "")
        if not source:
            source = ear.default_source()
        try:
            ear.stream(
                lambda: always_allowed(daemon),
                lambda path: on_phrase(daemon, path),
                source,
            )
        except Exception as error:  # noqa: BLE001 - the ear is optional
            print(f"omikomorebi: always-listen stopped ({error})", flush=True)
            daemon.stop_event.wait(2.0)
        daemon.stop_event.wait(0.3)


def on_phrase(daemon, path: str) -> None:
    if not always_allowed(daemon):
        daemon.stats.count("always.drop")
        try:
            os.unlink(path)
        except OSError:
            pass
        return
    if not daemon.hold_turn("always"):
        daemon.stats.count("always.drop")
        try:
            os.unlink(path)
        except OSError:
            pass
        return
    daemon.stats.count("always.phrase")
    language = str((config.config().get("listen") or {}).get("language") or "")

    def run() -> None:
        text = ""
        started = time.perf_counter()
        try:
            text = ear.transcribe(path, language)
        except Exception as error:  # noqa: BLE001 - voice is optional
            daemon.stats.measure(
                "transcribe", time.perf_counter() - started, ok=False
            )
            daemon.stats.count("transcribe.error")
            print(f"omikomorebi: always-listen transcribe failed ({error})", flush=True)
        else:
            daemon.stats.measure(
                "transcribe",
                time.perf_counter() - started,
                ok=True,
                chars=len(text),
            )
            daemon.stats.count("transcribe.ok")
        finally:
            try:
                os.unlink(path)
            except OSError:
                pass
        try:
            if (
                not daemon.stop_event.is_set()
                and text
                and text.lower().strip() not in ear.NOISE
            ):
                daemon.ask(text)
        finally:
            daemon.release_turn("always")

    threading.Thread(target=run, name="always-transcribe", daemon=True).start()


# ----------------------------------------------------------------- push to talk


def ptt_loop(daemon) -> None:
    """Keep the PTT key in step with the mode, even after a compositor reload."""
    while not daemon.stop_event.is_set():
        try:
            daemon.ptt.tick()
        except Exception as error:  # noqa: BLE001 - a key must not kill the daemon
            print(f"omikomorebi: push-to-talk key failed ({error})", flush=True)
        daemon.stop_event.wait(2.0)


# ---------------------------------------------------------------------- wake


def wake_loop(daemon) -> None:
    """Arm or stand down the wake worker.

    The policy (enabled, installed, muted, asleep, panel, busy, backoff) lives
    in `voice/wake.py`; this clock only asks it, so a crash is retried off the
    socket path and a mute releases the microphone within half a second.
    """
    trouble = _Trouble("wake loop")
    while not daemon.stop_event.is_set():
        try:
            daemon.wake.tick()
        except Exception as error:  # noqa: BLE001 - the ear is optional
            trouble.failed(error)
            daemon.stop_event.wait(RETRY_SECONDS)
            continue
        trouble.ok()
        daemon.stop_event.wait(0.5)


# ------------------------------------------------------------------------ media


def media_loop(daemon) -> None:
    """Watch MPRIS + fullscreen: music gets a face, video/fullscreen vanish."""
    while not daemon.stop_event.is_set():
        try:
            apply_media(daemon, media.status())
        except Exception as error:  # noqa: BLE001 - media is optional
            print(f"omikomorebi: media check failed ({error})", flush=True)
        daemon.stop_event.wait(3.0)


def apply_media(daemon, info: dict) -> None:
    kind = str(info.get("kind") or "none")
    fullscreen = bool(info.get("fullscreen"))
    settings = config.config()
    media_cfg = settings.get("media") or {}

    vanish = bool(media_cfg.get("hide_video", True)) and (
        fullscreen or kind == "video"
    )
    if vanish != daemon.vanish:
        daemon.vanish = vanish
        daemon.push("vanish " + ("1" if vanish else "0"))
        print(
            "omikomorebi: " + ("hiding for fullscreen/video" if vanish else "visible again"),
            flush=True,
        )

    if kind != daemon.media:
        daemon.media = kind
        daemon.push("media " + kind)
        print("omikomorebi: media " + kind, flush=True)

    # Music can contain the wake phrase too; the option is off by default,
    # but when it is on the ear stands down with the mutes.
    wake_cfg = settings.get("wakeword") or {}
    if kind == "music" and wake_cfg.get("pause_on_media") is True:
        daemon.wake.pause("media")
    else:
        daemon.wake.resume("media")

    if kind == "music":
        # While music plays, the configured mutes hold. Re-engaged every
        # tick with the current settings, so a toggle mid-playback applies:
        # turning one off drops that key, turning the last one off releases
        # the holder (an empty engage), and the baseline speaks again. When
        # it stops, the holder releases either way. Sleep composes by key.
        keys = []
        if media_cfg.get("mute_voice"):
            keys.append("voice")
        if media_cfg.get("mute_listen"):
            keys.append("listen")
        daemon.mutes.engage("media", keys)
    else:
        daemon.mutes.release("media")


# --------------------------------------------------------- the permission watch


def permission_step(daemon) -> None:
    """Follow a live chat turn until OpenCode has nothing left to ask.

    The watcher is armed by a turn and disarmed here the moment the session is
    idle with nothing pending, so an idle companion costs nothing. A request
    the user answered, a session that died, or a service that went away all
    clear the cue: a stale "needs you" is worse than no cue at all.
    """
    info = agentchat.watch()
    if not info.get("ok"):
        if daemon.permission_pending:
            daemon.set_permission_pending(False)
        return
    pending = list(info.get("permissions") or [])
    daemon.set_permission_pending(bool(pending))
    if pending:
        # Re-send the line while the request holds: a reconnected overlay
        # catches up without the hello replay growing (the same rule as the
        # `pointer` verb). The push is idempotent on the client.
        daemon.push("permission 1")
    # The face follows the turn, not the cue: working while the session is
    # busy, idle once it is quiet. A pending request outranks both on the
    # face (OmiAvatar.attention), so this only sets the state underneath.
    busy = bool(info.get("busy"))
    if busy and daemon.state == "idle":
        daemon.set_state("thinking")
    elif not busy and daemon.state == "thinking":
        # The turn ended: bubble its reply the way a voice turn does, or
        # simply return to idle when there is nothing to deliver.
        daemon.deliver_last()


def permission_notify(daemon) -> None:
    """Announce a pending request on the desktop, once.

    Held back while the chat panel has the user's attention, and raised the
    moment they close it without answering: that is exactly the case the
    bubble and the bar cannot reach (a fullscreen window, another workspace).
    """
    if not daemon.permission_pending or daemon.permission_notified:
        return
    if daemon.has_panel("chat"):
        return
    daemon.permission_notified = True
    notify.ask()


def permission_loop(daemon) -> None:
    """Poll the live chat turn for a request; the panel's poll is not enough."""
    while not daemon.stop_event.is_set():
        try:
            permission_step(daemon)
            permission_notify(daemon)
        except Exception as error:  # noqa: BLE001 - the chat is optional
            print(f"omikomorebi: permission watch failed ({error})", flush=True)
        daemon.stop_event.wait(2.0)
