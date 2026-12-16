"""The socket server: one NDJSON line protocol for the avatar, the bar and ctl.

Avatar clients send `hello`, then receive pushed verbs:

    state <name>      mood <name>      move <x> <y>
    size <px>         ink <name>       avatar <id>
    mute <listen|voice> <0|1>          media <kind>
    vanish <0|1>      motion <style>   motionon <0|1>
    always <0|1>      musicmode <name>
    starthidden <0|1> bubble:<text>    tts:play {"file","envelope","duration"}

The settings card speaks the ctl dialect over the same avatar connection.
ctl clients send one JSON line (`{"cmd": "..."}`) and get one JSON line back;
`ask` blocks until the answer is ready, so the terminal shows it too.

The Daemon owns the socket and the shared state; the ctl verbs live in
`commands`, the background clocks in `loops`, the settings file in `config`,
and mute composition in `voice.mutes`.
"""

from __future__ import annotations

import json
import os
import re
import socket
import struct
import subprocess
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import commands, config, loops, omarchy
from .agent import agentchat, contract, policy, skills
from .agent.brain import Brain
from .desktop import activity, avatars, hyprland, placement, roaming
from .state import write
from .voice import ear, probe, ptt, speak
from .voice.mutes import Mutes, SLEEP_KEYS
from .voice.providers import kokoro, pocket
from .voice.wake import Wake


def bubble_seconds(text: str) -> float:
    """The speech bubble's reading pause, matched by Overlay.qml's bubbleReadMs."""
    return min(15.0, 2.2 + len(text) * 0.055)

SOCKET_NAME = "omikomorebi.sock"

# The room keeps ringing after the clip ends: the echo guard holds this long
# past the last sample before the wake ear may listen again.
ECHO_TAIL = 0.25

# How often a bubble that is being spoken re-checks whether the voice is done.
BUBBLE_SPEAK_POLL = 1.0


def runtime_dir() -> Path:
    """The session's private runtime folder, where the socket lives.

    Never `/tmp`: that fallback was world-writable, so another local user
    could create `/tmp/omikomorebi.sock` first and either block the daemon
    (its unlink fails) or answer ctl's requests. Without XDG_RUNTIME_DIR (a
    bare ssh or cron shell) this is logind's own per-user folder, which is
    what the variable names in a normal session.
    """
    run = os.environ.get("XDG_RUNTIME_DIR")
    return Path(run) if run else Path(f"/run/user/{os.getuid()}")


def socket_path() -> Path:
    return runtime_dir() / SOCKET_NAME


# The kernel's peer credentials on a unix socket: pid, uid, gid. `hello` is a
# client-declared role, so the daemon asks the kernel who is on the other end
# before it grants the overlay's privileges (answer a permission card, turn
# ask-before-acting off, pick an agent that cannot ask).
_SO_PEERCRED = getattr(socket, "SO_PEERCRED", None)
_PEER_CRED = struct.Struct("3i")
# The process that hosts the plugin: Omarchy's Quickshell shell. `omarchy-shell`
# is what older releases call it; a bare `quickshell` is only the shell when it
# runs the Omarchy profile (the voxtype OSD runs `-p /usr/share/voxtype/...`).
_OVERLAY_EXES = ("quickshell", "omarchy-shell")
# Where systemd puts the graphical session: the compositor and everything it
# starts. A process an agent or a terminal starts lands in app.slice instead,
# which is what makes this an identity and not a guess about a name.
_SESSION_SLICE = "/session.slice/"
# The overlay's permanent one-pixel surface (Overlay.qml). The compositor says
# which pid owns it, which is the launch identity: only the shell running this
# plugin paints it. Until that surface exists and names the peer, the answer is
# no — never a guess.
ANCHOR_NAMESPACE = "omikomorebi-anchor"
ANCHOR_WAIT = 3.0


def _peer_pid(conn: socket.socket) -> int:
    """The pid at the other end of a unix socket, when the kernel says it is us."""
    if _SO_PEERCRED is None:
        return 0
    try:
        raw = conn.getsockopt(socket.SOL_SOCKET, _SO_PEERCRED, _PEER_CRED.size)
    except OSError:
        return 0
    if len(raw) != _PEER_CRED.size:
        return 0
    pid, uid, _gid = _PEER_CRED.unpack(raw)
    return pid if uid == os.getuid() else 0


def _peer_exe(pid: int) -> str:
    try:
        return os.path.basename(os.readlink(f"/proc/{pid}/exe"))
    except OSError:
        return ""


def _peer_args(pid: int) -> list[str]:
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return []
    return [part for part in raw.decode("utf-8", "replace").split("\0") if part]


def _proc_entries() -> list[str]:
    try:
        return os.listdir("/proc")
    except OSError:
        return []


def _shell_profile(pid: int) -> bool:
    """Whether that Quickshell runs Omarchy's shell profile."""
    return any(
        "omarchy" in arg and arg.rstrip("/").endswith("/shell")
        for arg in _peer_args(pid)
    )


def _in_session(pid: int) -> bool:
    """Whether that process belongs to the graphical session's service."""
    try:
        return _SESSION_SLICE in Path(f"/proc/{pid}/cgroup").read_text()
    except OSError:
        return False


def _overlay_candidates() -> frozenset[int]:
    """Every process that could be the shell, read from the process table.

    Identity comes from where the session put the process, not from what a
    connection says: the shell is a Quickshell running Omarchy's shell profile
    *inside the compositor's service cgroup*. A process an agent or a terminal
    starts lives in app.slice, so it is not a candidate; a second candidate —
    a Quickshell launched through the compositor, say — makes the answer
    ambiguous, and an ambiguous answer is refused rather than guessed.
    """
    found: set[int] = set()
    for entry in _proc_entries():
        if not entry.isdigit():
            continue
        pid = int(entry)
        exe = _peer_exe(pid)
        if exe not in _OVERLAY_EXES:
            continue
        if exe == "quickshell" and not _shell_profile(pid):
            continue
        if not _in_session(pid):
            continue
        found.add(pid)
    return frozenset(found)


def _anchor_owner() -> int:
    """The pid the compositor says owns the plugin's anchor surface, or 0."""
    try:
        return hyprland.layer_pid(ANCHOR_NAMESPACE)
    except Exception:  # noqa: BLE001 - no compositor, no trusted identity
        return 0


def _peer_is_overlay(conn: socket.socket) -> bool:
    """Whether this connection is the shell that hosts the plugin.

    Any process of the user can connect to the session socket and say `hello`,
    which used to be the only proof it took to be the overlay — enough to answer
    a pending permission request, or to switch ask-before-acting off through the
    card's own ctl dialect. The role is granted only when three answers agree,
    and refused until they do:

    * the kernel names the peer's pid (same uid);
    * the process table says that pid is the one Omarchy-profile Quickshell in
      the session's cgroup;
    * the compositor says that pid owns the plugin's anchor surface — the
      launch identity, since only the shell running this plugin paints it.

    The anchor surface is mapped for the plugin's whole life, so the answer is
    available at startup, while Omi is hidden, and after a shell restart. If it
    is not there yet, the daemon waits briefly for it once; an ambiguous or
    missing anchor is a refusal, never a guess.
    """
    pid = _peer_pid(conn)
    if not pid:
        return False
    if _overlay_candidates() != {pid}:
        return False
    deadline = time.monotonic() + ANCHOR_WAIT
    while True:
        owner = _anchor_owner()
        if owner:
            return owner == pid
        if time.monotonic() > deadline:
            return False
        time.sleep(0.05)


class Daemon:
    def __init__(self, sock: Path | None = None, state: Path | None = None) -> None:
        self.socket_path = sock or socket_path()
        self.state_path = state or None
        self.brain = Brain()
        # The voice bench is dev tooling under tools/voice/bench/, not an Omi
        # feature. The loader binds its meter here; it stays disabled until
        # the bench environment is set, and the gate is refreshed in `start()`
        # and on every `_apply_config`. Providers share the same meter.
        self.stats = probe.load()
        # The wake ear; it owns its worker and learns policy from config.
        self.wake = Wake(self)
        self._clients: list[socket.socket] = []
        self._lock = threading.Lock()
        self._threads: list[threading.Thread] = []
        self._threads_lock = threading.Lock()
        self.stop_event = threading.Event()
        self._server: socket.socket | None = None
        self.state = "offline"
        self.bubble = ""
        self._bubble_token = 0
        # True from the moment a reply is handed to the TTS thread until the
        # last clip has played: the bubble holds its line while the voice is
        # still saying it.
        self._speaking = False
        # Which TTS thread owns that flag (a stale thread must not clear it
        # for a line that started after it).
        self._speak_token = 0
        # Voice turns now live in the agent session; this is only a counter
        # for `ctl status` (the reply memory is the session's own context).
        self.turns = 0
        # When the last real turn happened (a chat send, a listen, an ask, a
        # wake). The optional quiet timer sleeps the character from here.
        self.last_turn = time.time()
        self.cancel_event = threading.Event()
        self._tts_process: subprocess.Popen | None = None
        self.roaming = roaming.Roaming()
        self.activity = activity.Activity()
        # OpenCode is parked on a permission request. The watcher sets it, the
        # bubble and the bar read it, and it holds off the sleep. `permission_
        # notified` says whether the desktop notification already fired, so a
        # request is announced once — later, if the chat was in front.
        self.permission_pending = False
        self.permission_notified = False
        # The mood the client is showing, if any. The idle rotation avoids
        # repeating it; the client reverts to the state face on its own.
        self.mood = ""
        # Overlay panels by owning connection. While one is up, the settings
        # card for instance, Omi neither roams nor rotates his idle face.
        # Scoping by connection means hiding the overlay cannot leave the
        # pause behind just because the bar is still connected.
        self.panels: dict[int, set[str]] = {}
        # Client threads write `panels` while the loop threads read it; an
        # unlocked read raised "dictionary changed size during iteration".
        self._panels_lock = threading.Lock()
        self.media = "none"
        self.vanish = False
        self._always_busy = False
        # Who owns a capture/ask turn ("wake", "always", "ptt"). The wake ear
        # disarms on every tick while it is off, and its cleanup must not end
        # a turn another owner is holding.
        self._turn_owner: str | None = None
        self._turn_lock = threading.Lock()
        self.ptt = ptt.PushToTalk(self)
        # Mutes: the config's `muted` booleans are the baseline (the user's
        # standing intent); holders add on top — sleep closes the ears and
        # the mouth, media holds whatever its settings ask for. Release
        # recomputes from the baseline, so a user write mid-hold survives.
        self.mutes = Mutes(self._muted_now, self._on_mutes_changed)

    # ---------------------------------------------------------------- lifecycle

    def start(self) -> None:
        # A fresh install has no settings file: write the defaults with the
        # first-run wizard pending, so the overlay introduces Omi on open.
        self.stop_event.clear()
        if not config.config_path().exists():
            config.update({"onboarded": False})
        self.stats.configure(config.config())  # the tool's gate, not a setting
        if not self.socket_path.parent.is_dir():
            raise SystemExit(
                f"omikomorebi: no runtime folder at {self.socket_path.parent}; "
                "run the daemon in a login session (XDG_RUNTIME_DIR)"
            )
        try:
            self.socket_path.unlink()
        except FileNotFoundError:
            pass
        server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        server.bind(str(self.socket_path))
        os.chmod(str(self.socket_path), 0o600)
        server.listen(8)
        self._server = server
        self._spawn(self._accept_loop, "accept")
        self.set_state("idle")
        # A stale policy from an earlier version must not keep asking (or a
        # freshly enabled one must be in place before the first chat turn).
        self._apply_policy(config.config())
        self._apply_skills(config.config())
        if hyprland.available():
            self.ptt.tick(force=True)
        # The mood rotation is not tied to Hyprland: it runs even when there
        # is no desktop to read. The desktop clock only needs a compositor.
        self._spawn(lambda: loops.activity_loop(self), "activity")
        if hyprland.available():
            self._spawn(lambda: loops.gaze_loop(self), "gaze")
            self._spawn(lambda: loops.desktop_loop(self), "desktop")
            self._spawn(lambda: loops.ptt_loop(self), "ptt-key")
        self._spawn(lambda: loops.media_loop(self), "media")
        self._spawn(lambda: loops.permission_loop(self), "permission")
        self._spawn(lambda: loops.always_loop(self), "always-listen")
        self._spawn(lambda: loops.wake_loop(self), "wake")

    def _spawn(self, target, name: str) -> threading.Thread:
        thread = threading.Thread(target=target, name=name, daemon=True)
        thread.start()
        with self._threads_lock:
            self._threads.append(thread)
        return thread

    def stop(self) -> None:
        self.stop_event.set()
        server = self._server
        try:
            server.close() if server else None
        finally:
            # Wake every client read, then let the loops and handlers drain.
            with self._lock:
                clients = list(self._clients)
                self._clients.clear()
            for conn in clients:
                try:
                    conn.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass
                try:
                    conn.close()
                except OSError:
                    pass
            kokoro.shutdown()
            pocket.shutdown()
            self.wake.shutdown()
            # The key is Hyprland's, not a config file: a stopped daemon must
            # not leave F8 running ctl commands into a dead socket.
            self.ptt.shutdown()
            # The bar keeps drawing the user's character while the daemon is
            # down: mirror "offline" with the configured avatar and ink, not
            # the state file's bare defaults (Ghostmi in the theme accent).
            self.state = "offline"
            self.bubble = ""
            # No daemon is left to answer it, so a pending permission goes
            # with the state: the bar must stop pulsing for an answer that
            # can no longer be given until the next start.
            self.permission_pending = False
            try:
                self._mirror()
            except OSError:
                pass
            try:
                self.socket_path.unlink()
            except FileNotFoundError:
                pass
            with self._threads_lock:
                threads = list(self._threads)
            for thread in threads:
                if thread is not threading.current_thread():
                    thread.join(timeout=0.1)

    def _accept_loop(self) -> None:
        assert self._server is not None
        while not self.stop_event.is_set():
            try:
                conn, _ = self._server.accept()
            except OSError:
                return
            self._spawn(lambda conn=conn: self._serve(conn), "client")

    def _serve(self, conn: socket.socket) -> None:
        avatar = False
        try:
            stream = conn.makefile("r", encoding="utf-8")
            for raw in stream:
                line = raw.strip()
                if not line:
                    continue
                if line == "hello" and not avatar:
                    if not _peer_is_overlay(conn):
                        print(
                            "omikomorebi: refused hello from a process that is not"
                            " the shell's overlay",
                            flush=True,
                        )
                        self._reply(
                            conn,
                            {"ok": False,
                             "error": "hello is for the shell's overlay"},
                        )
                        break
                    avatar = True
                    print("omikomorebi: avatar client connected", flush=True)
                    with self._lock:
                        self._clients.append(conn)
                    self._push_to(conn, "state " + self.state)
                    # The bubble is on-screen text, not state: a reconnecting
                    # overlay starts clean instead of replaying the last line.
                    if self.roaming.spot is not None:
                        self._push_to(
                            conn,
                            f"move {self.roaming.spot[0]} {self.roaming.spot[1]}",
                        )
                    settings = config.config()
                    self._push_to(conn, f"size {int(settings.get('size') or 240)}")
                    self._push_to(conn, "ink " + str(settings.get("ink") or "theme"))
                    self._push_to(conn, "avatar " + str(settings.get("avatar") or avatars.default_id()))
                    muted = self.effective_muted()
                    self._push_to(conn, "mute listen " + ("1" if muted.get("listen") else "0"))
                    self._push_to(conn, "mute voice " + ("1" if muted.get("voice") else "0"))
                    self._push_to(conn, "media " + self.media)
                    self._push_to(conn, "vanish " + ("1" if self.vanish else "0"))
                    self._push_to(conn, "motion " + str(settings.get("motion_style") or "calm"))
                    self._push_to(conn, "motionon " + ("1" if settings.get("motion_on", True) else "0"))
                    self._push_to(conn, "always " + ("1" if (settings.get("listen") or {}).get("always") else "0"))
                    self._push_to(conn, "wake " + ("1" if self.wake.armed() else "0"))
                    self._push_to(conn, "musicmode " + str((settings.get("media") or {}).get("animation") or "party"))
                    # The overlay's boot card: 1 = stay hidden when the shell
                    # starts, 0 = show Omi (the default).
                    self._push_to(conn, "starthidden " + ("1" if settings.get("start_hidden") else "0"))
                    # The desktop's own release, for the About card and a bug
                    # report; the plugin never gates on it.
                    self._push_to(conn, "omarchy " + omarchy.version())
                    continue
                if avatar:
                    if line.startswith("{"):
                        # The settings card speaks the same ctl dialect over
                        # the avatar connection; one JSON line, one reply.
                        # Long verbs (dictation waits on the mic, then on the
                        # agent) run on their own thread, so the chat's
                        # history polls keep flowing while they work.
                        if self._long_command(line):
                            threading.Thread(
                                target=self._answer,
                                args=(conn, line),
                                name="avatar-command",
                                daemon=True,
                            ).start()
                            continue
                        self._reply(conn, self._handle(line, overlay=True))
                        continue
                    self._avatar_verb(line)
                    if line == "bye":
                        break
                    continue
                self._reply(conn, self._handle(line))
                break
        except OSError:
            pass
        finally:
            with self._lock:
                if conn in self._clients:
                    self._clients.remove(conn)
                last = not self._clients
            try:
                conn.close()
            except OSError:
                pass
            self.clear_panels()
            if avatar and last:
                if self.bubble:
                    # No overlay is left to show it; forget the stale line so a
                    # later summon or status call does not resurrect it.
                    self.set_bubble("")

    @staticmethod
    def _long_command(line: str) -> bool:
        try:
            message = json.loads(line)
        except ValueError:
            return False
        return (
            isinstance(message, dict)
            and message.get("cmd") in {"listen", "ask"}
        )

    def _answer(self, conn: socket.socket, line: str) -> None:
        # Only the avatar connection hands lines to a thread.
        self._reply(conn, self._handle(line, overlay=True))

    def _avatar_verb(self, line: str) -> None:
        if line == "poke":
            self.show_mood("wink")
        elif line == "cancel":
            self.cancel_event.set()
            self.stop_tts()
            self.set_state("idle")

    def _apply_config(self, settings: dict) -> None:
        """Live-apply the parts the avatar and the loop care about."""
        # Refresh the bench gate here, never from a span, so a disabled
        # daemon records nothing.
        self.stats.configure(settings)
        size = config.normalize_size(settings.get("size"))
        self.push(f"size {size}")
        self.push("ink " + str(settings.get("ink") or "theme"))
        avatar = str(settings.get("avatar") or avatars.default_id())
        self.push("avatar " + avatar)
        # The patch may have touched the baseline: push what actually
        # silences now (baseline OR any active holder).
        muted = self.effective_muted()
        self.push("mute listen " + ("1" if muted.get("listen") else "0"))
        self.push("mute voice " + ("1" if muted.get("voice") else "0"))
        self.push("motion " + str(settings.get("motion_style") or "calm"))
        self.push("motionon " + ("1" if settings.get("motion_on", True) else "0"))
        self.push("always " + ("1" if (settings.get("listen") or {}).get("always") else "0"))
        self.push("musicmode " + str((settings.get("media") or {}).get("animation") or "party"))
        # The key lives in Hyprland, not in a user config: apply the new mode now.
        self.ptt.tick(force=True)
        # A provider switch reaps the old worker: the engine's RAM belongs to
        # the engine that is actually selected.
        if str(settings.get("tts") or "off") != kokoro.id:
            kokoro.shutdown()
        if str(settings.get("tts") or "off") != pocket.id:
            pocket.shutdown()
        self.roaming.reset_dwell()
        self._apply_policy(settings)
        self._apply_skills(settings)
        # The bar reads the mirrored file, not the socket: write the new
        # avatar/state so its face changes with the overlay's.
        self._mirror()

    def _apply_skills(self, settings: dict) -> None:
        """Link the plugin's skills (and Mocchi's, if installed) on startup
        and whenever the setting changes. A failure is logged, never fatal."""
        try:
            result = skills.heal(str(settings.get("skills") or "auto") != "off")
        except OSError as error:
            print(f"omikomorebi: skills not linked ({error})", flush=True)
            return
        for problem in result.get("problems") or []:
            print(f"omikomorebi: skills not linked ({problem})", flush=True)

    def _apply_policy(self, settings: dict) -> None:
        """Keep the workspace's OpenCode permission policy in step."""
        try:
            result = policy.apply(agentchat.agent_dir(), bool(settings.get("agent_ask")))
        except OSError as error:
            print(f"omikomorebi: permission policy not applied ({error})", flush=True)
            return
        if not result.get("ok"):
            print(
                f"omikomorebi: permission policy not applied ({result.get('error')})",
                flush=True,
            )

    # ------------------------------------------------------------------- mutes

    def _muted_now(self) -> dict:
        return dict((config.config().get("muted")) or {})

    def effective_muted(self) -> dict:
        """What actually silences: the baseline OR any active holder."""
        muted = self._muted_now()
        for key in self.mutes.held_keys():
            muted[key] = True
        return muted

    def _voice_on(self) -> bool:
        """TTS may speak: a provider is set and the effective voice mute is
        off (a media or sleep hold counts as a mute even when the baseline
        says otherwise)."""
        return config.enabled() and not self.effective_muted().get("voice", False)

    def _on_mutes_changed(self) -> None:
        muted = self.effective_muted()
        self.push("mute listen " + ("1" if muted.get("listen") else "0"))
        self.push("mute voice " + ("1" if muted.get("voice") else "0"))

    # --------------------------------------------------------------- state

    def push(self, line: str) -> None:
        with self._lock:
            clients = list(self._clients)
        for conn in clients:
            self._push_to(conn, line)

    @staticmethod
    def _push_to(conn: socket.socket, line: str) -> None:
        try:
            conn.sendall((line.replace("\n", " ") + "\n").encode())
        except OSError:
            pass

    @staticmethod
    def _reply(conn: socket.socket, payload: dict) -> None:
        try:
            conn.sendall((json.dumps(payload) + "\n").encode())
        except OSError:
            pass

    def show_mood(self, name: str) -> None:
        """Put a mood on the active character's face, if the pack has it."""
        settings = config.config()
        avatar = str(settings.get("avatar") or avatars.default_id())
        if name not in avatars.modes(avatar):
            return
        self.mood = name
        self.push("mood " + name)

    @property
    def panel_open(self) -> bool:
        """Whether an overlay panel is up (the settings card pauses Omi)."""
        return any(self._panel_sets())

    def _panel_sets(self) -> list[frozenset[str]]:
        """A consistent copy of every connection's open panels."""
        with self._panels_lock:
            return [frozenset(names) for names in self.panels.values()]

    def has_panel(self, name: str) -> bool:
        return any(name in names for names in self._panel_sets())

    # Panels that close the ears. The chat is deliberately not here: it is
    # the conversation surface, and a hands-free mode must keep working while
    # it is open. Settings, setup and the menu do pause the ears — you are
    # configuring Omi then, not talking to him.
    EAR_BLOCKING_PANELS = frozenset({"settings", "setup", "menu"})

    def ear_panel_open(self) -> bool:
        """Whether an open panel should keep the ears shut."""
        return any(
            self.EAR_BLOCKING_PANELS.intersection(names)
            for names in self._panel_sets()
        )

    # ------------------------------------------------------------------ wake

    def wake_allowed(self, settings: dict | None = None) -> bool:
        """May the wake ear capture right now (mutes, sleep, panels)?

        Deliberately not `_always_busy`: the busy slot is held by the wake
        turn itself, and the ear must keep capturing the command while it is
        set. `begin_wake_turn` checks the slot for the trigger.
        """
        return (
            not self.effective_muted().get("listen", False)
            and self.state != "sleeping"
            and not self.ear_panel_open()
        )

    def hold_turn(self, owner: str) -> bool:
        """Take the one-capture/one-ask slot, or say it is taken."""
        with self._turn_lock:
            if self._always_busy:
                return False
            self._turn_owner = owner
            self._always_busy = True
            return True

    def release_turn(self, owner: str) -> None:
        """Release the slot only if this owner still holds it."""
        with self._turn_lock:
            if self._turn_owner != owner:
                return
            self._turn_owner = None
            self._always_busy = False

    def begin_wake_turn(self) -> bool:
        """The ear heard its name: show it, and hold the turn slot."""
        if not self.wake_allowed():
            return False
        if self.state not in ("idle", "error", "listening"):
            return False
        if not self.hold_turn("wake"):
            return False
        self.set_state("listening")
        return True

    def end_wake_turn(self) -> None:
        """No command after all (or the ear gave up): free the wake's slot.

        Only a turn the wake itself began may be ended here. A manual listen
        or a push-to-talk capture also puts the daemon in `listening`, and the
        wake supervisor ticks twice a second even while its ear is off — so
        without the ownership check it cleared that state within half a
        second, and the record control on screen flashed instead of showing
        the whole capture.
        """
        if self._turn_owner != "wake":
            return
        self.release_turn("wake")
        if self.state == "listening":
            self.set_state("idle")

    @staticmethod
    def _strip_wake(text: str, model: str) -> str:
        """Drop a leading wake word the command capture may have kept."""
        cleaned = str(text or "").strip()
        model = str(model or "")
        for name in {model, model.replace("_", " ")}:
            name = name.strip()
            if not name:
                continue
            match = re.match(
                r"^[\s,.;:!?\-]*" + re.escape(name) + r"[\s,.;:!?\-]*",
                cleaned,
                re.IGNORECASE,
            )
            if match:
                return cleaned[match.end():].strip()
        return cleaned

    def take_utterance(self, wav: str) -> dict:
        """One wake-triggered command: transcribe the worker's WAV, then ask.

        Runs on the wake thread. The capture belongs to the worker; this owns
        the state, the language pin, the noise filter and the turn itself.
        """
        try:
            # Only a turn the wake began may speak: a stale clip (a worker bug,
            # or a command captured after a cancel) is dropped, not answered.
            if self.state != "listening" or not self.wake_allowed():
                try:
                    os.unlink(wav)
                except OSError:
                    pass
                self.set_state("idle")
                return {"ok": False, "error": "no wake turn"}
            settings = config.config()
            language = str((settings.get("listen") or {}).get("language") or "")
            self.set_state("transcribing")
            started = time.perf_counter()
            try:
                text = ear.transcribe(wav, language)
            except Exception as error:  # noqa: BLE001 - reported to the bubble
                self.stats.measure(
                    "transcribe", time.perf_counter() - started, ok=False
                )
                self.stats.count("transcribe.error")
                self.set_state("error")
                self.set_bubble("I cannot hear: " + str(error)[:160])
                return {"ok": False, "error": str(error)}
            else:
                self.stats.measure(
                    "transcribe",
                    time.perf_counter() - started,
                    ok=True,
                    chars=len(text),
                )
                self.stats.count("transcribe.ok")
            finally:
                try:
                    os.unlink(wav)
                except OSError:
                    pass
            model = str((settings.get("wakeword") or {}).get("model") or "")
            text = self._strip_wake(text, model)
            if text:
                # Shape only, like _speak: the journal outlives `forget` and
                # is readable by wheel/adm/systemd-journal members.
                print(f"omikomorebi: wake heard {len(text)} chars", flush=True)
            if not text or text.lower() in ear.NOISE:
                self.set_state("idle")
                return {"ok": True, "heard": ""}
            return self.ask(text)
        finally:
            self.release_turn("wake")

    def overlay_connected(self) -> bool:
        """Whether any overlay is listening: pushes with no reader are waste."""
        with self._lock:
            return bool(self._clients)

    def movement_allowed(self) -> bool:
        """Idle, no bubble, no panel: the roaming policy's gate."""
        return self.state == "idle" and not self.bubble and not self.panel_open

    def set_panel(self, name: str, open: bool) -> None:
        """Record an overlay panel for this connection; closing the last one
        restarts the dwell."""
        was_open = self.panel_open
        owner = threading.get_ident()
        with self._panels_lock:
            names = self.panels.setdefault(owner, set())
            if open:
                names.add(name)
            else:
                names.discard(name)
                if not names:
                    self.panels.pop(owner, None)
        if not self.panel_open:
            self.roaming.defer()
        if self.panel_open != was_open:
            state = "paused" if self.panel_open else "resumed"
            print(f"omikomorebi: {state} ({name})", flush=True)

    def clear_panels(self) -> None:
        """Forget the panels this connection opened (called on disconnect)."""
        with self._panels_lock:
            dropped = self.panels.pop(threading.get_ident(), None)
        if dropped is None:
            return
        if not self.panel_open:
            self.roaming.defer()
            print("omikomorebi: resumed (disconnect)", flush=True)

    def set_state(self, state: str) -> None:
        if state not in contract.STATES:
            return
        previous = self.state
        self.state = state
        # Any state but sleep is activity: a turn, a panel-free wake, a listen.
        # The quiet timer counts from here.
        if state != "sleeping":
            self.last_turn = time.time()
        self.push("state " + state)
        # Sleeping closes the ears and the mouth; any other state releases
        # whatever the sleep held (a no-op when the sleep is not engaged).
        if state == "sleeping":
            self.mutes.engage("sleep", SLEEP_KEYS)
            # The first sleep only: tuck Omi into an empty corner. An
            # already-sleeping Omi told to sleep again pushes nothing.
            if previous != "sleeping":
                self._tuck()
        else:
            self.mutes.release("sleep")
        self._mirror()

    def note_turn(self) -> None:
        """A real turn: wake a sleeping character and restart the quiet clock."""
        self.last_turn = time.time()
        if self.state == "sleeping":
            self.set_state("idle")

    def set_permission_pending(self, active: bool) -> None:
        """Raise or clear the "waiting on you" cue.

        A request is a reason to stay awake, and both edges restart the quiet
        clock: the sleep countdown should start when the request is dealt
        with, not from mid-turn. `loops.permission_notify` owns the desktop
        notification: a request is announced once, and later than this if the
        chat had the user's attention when it arrived.
        """
        active = bool(active)
        if active == self.permission_pending:
            return
        self.permission_pending = active
        self.permission_notified = False
        self.note_turn()
        self._mirror()
        self.push("permission " + ("1" if active else "0"))

    def rest_step(self, now: float) -> None:
        """Fall asleep after the configured quiet spell.

        Only a quiet, idle, panel-free character sleeps: a card, music or a
        video is a reason to stay awake. The setting is in minutes; 0 is off.
        `set_state` has already restarted the clock for every turn.
        """
        if self.state != "idle" or self.panel_open or self.vanish:
            return
        if self.media != "none":
            return
        # A request is the opposite of quiet: the user has not dealt with the
        # turn yet, so the character stays up to hold the bubble.
        if self.permission_pending:
            return
        try:
            minutes = float(config.config().get("sleep_after") or 0)
        except (TypeError, ValueError):
            return
        if minutes > 0 and now - self.last_turn >= minutes * 60:
            self.set_state("sleeping")

    def _tuck(self) -> None:
        # Sleeping leaves the window he is ignoring behind: the emptiest
        # corner, whatever the position mode is (free placement included). No
        # free spot keeps Omi where he is. The move bookkeeping matches a
        # user drag: the motion layer will not yank the sleeping Omi away,
        # and the dwell clock starts on the wake.
        settings = config.config()
        spot = placement.empty_corner(
            hyprland.snapshot(),
            int(settings.get("size") or hyprland.OMI_BOX),
            self.roaming.spot,
        )
        if spot is None:
            return
        self.roaming.on_move(*spot)
        self.push(f"move {spot[0]} {spot[1]}")

    def set_bubble(self, text: str) -> None:
        self.bubble = text
        self.push("bubble:" + text)
        self._mirror()
        self._bubble_token += 1
        if not text:
            return
        self._arm_bubble(self._bubble_token, bubble_seconds(text))

    def _arm_bubble(self, token: int, delay: float) -> None:
        """(Re)start the reading clock for one bubble."""
        timer = threading.Timer(delay, self._expire_bubble, args=(token,))
        timer.daemon = True
        timer.start()

    def _expire_bubble(self, token: int) -> None:
        """Clear a bubble after its reading pause, so movement resumes."""
        if token != self._bubble_token or not self.bubble:
            return
        if self._speaking:
            # The voice is still reading the line: keep it up and ask again.
            self._arm_bubble(token, BUBBLE_SPEAK_POLL)
            return
        self.bubble = ""
        self.push("bubble:")
        self._mirror()

    def _mirror(self) -> None:
        if self.state_path is not None:
            settings = config.config()
            write(
                self.state_path,
                self.state,
                self.bubble,
                str(settings.get("avatar") or avatars.default_id()),
                str(settings.get("ink") or "theme"),
                self.permission_pending,
            )

    # --------------------------------------------------------------------- ctl

    def _handle(self, line: str, overlay: bool = False) -> dict:
        return commands.handle(self, line, overlay=overlay)

    # --------------------------------------------------------------------- ask

    def listen(self, seconds: float = 0.0) -> dict:
        """Capture and transcribe through voxtype, then ask what was heard."""
        settings = config.config()
        if self.effective_muted().get("listen", False):
            return {"ok": False, "error": "listening is muted"}
        listen = settings.get("listen") or {}
        if seconds <= 0:
            seconds = float(listen.get("seconds") or 4.0)
        language = str(listen.get("language") or "")
        if self.cancel_event.is_set():
            self.cancel_event.clear()
        self.set_state("listening")
        try:
            text = ear.hear(
                seconds,
                language,
                cancel=self.cancel_event.is_set,
                source=str(listen.get("source") or ""),
            )
        except Exception as error:  # noqa: BLE001 - reported to the caller
            self.set_state("error")
            self.set_bubble("I cannot hear: " + str(error)[:180])
            return {"ok": False, "error": str(error)}
        if self.cancel_event.is_set():
            # The chat's microphone button was clicked again: stop, keep no
            # partial sentence, leave no turn behind.
            self.cancel_event.clear()
            self.set_state("idle")
            return {"ok": False, "error": "cancelled"}
        if not text:
            self.set_state("idle")
            return {"ok": False, "error": "heard nothing"}
        self.set_state("transcribing")
        answer = self.ask(text)
        answer["heard"] = text
        return answer

    def ask(self, text: str) -> dict:
        """One voice/dictation turn: into Omi's agent session, back as the bubble."""
        text = text.strip()
        if not text:
            return {"ok": False, "error": "empty prompt"}
        self.cancel_event.clear()
        self.set_state("thinking")
        self.set_bubble("")

        reply = agentchat.ask(
            text,
            timeout=agentchat.ASK_TIMEOUT,
            cancel=self.cancel_event.is_set,
        )
        if self.cancel_event.is_set() or reply.get("error") == "cancelled":
            if reply.get("error") == "cancelled":
                # The wait was abandoned, not the turn: the agent is still
                # running and its session is still busy, so the next ask would
                # be refused ("already working") while the status says idle.
                # Stop it the way the chat's own stop button does.
                agentchat.interrupt()
            self.set_state("idle")
            return {"ok": False, "error": "cancelled"}
        if not reply.get("ok"):
            if reply.get("fallback") and self.brain.backend is not None:
                # No agent is reachable: keep the companion answering on its
                # own, with the strict-JSON voice path.
                return self._ask_companion(text)
            self.set_state("error")
            self.set_bubble("My agent stopped: " + str(reply.get("error"))[:180])
            return {"ok": False, "error": str(reply.get("error"))}

        return self.deliver(str(reply.get("text") or ""))

    def deliver(self, text: str) -> dict:
        """Normalize one agent reply and apply it: bubble, face, voice."""
        envelope = contract.envelope(text)
        return self._deliver(envelope if envelope is not None else contract.plain(text))

    def deliver_last(self) -> None:
        """Bubble the reply of a turn that finished behind our back.

        A chat turn lands in the session asynchronously: the panel shows it,
        and until now nothing else did. When the watcher sees the turn end,
        this delivers the newest message the way a voice turn delivers its
        own reply — once, because the state transition is the dedup key.
        """
        reply = agentchat.history(limit=1)
        messages = reply.get("messages") or []
        last = messages[0] if messages else None
        # The shaped message carries the display text (the detail, what the
        # panel shows) and the raw envelope; the bubble is the envelope's.
        text = str((last or {}).get("raw") or (last or {}).get("text") or "")
        if last is not None and last.get("role") == "assistant" and text:
            self.deliver(text)
        else:
            self.set_state("idle")

    def _ask_companion(self, text: str) -> dict:
        """The no-agent fallback: the strict-JSON voice brain."""
        try:
            instruction = self.brain.ask(text)
        except Exception as error:  # noqa: BLE001 - reported to the caller
            self.set_state("error")
            self.set_bubble("My brain stopped: " + str(error)[:180])
            return {"ok": False, "error": str(error)}
        return self._deliver(instruction)

    def _deliver(self, instruction: dict) -> dict:
        """Normalize one instruction, apply it, and speak it if configured."""
        omi = contract.normalize(instruction)
        if self.cancel_event.is_set():
            self.set_state("idle")
            return {"ok": False, "error": "cancelled"}

        settings = config.config()
        # The second mood gate: `contract.normalize` already dropped anything
        # outside the shared vocabulary; the activity level decides whether
        # this Omi is allowed to show this one. A refused mood is not pushed:
        # he stays on the idle/state face.
        allowed = activity.reaction_pool(
            str(settings.get("idle_activity") or activity.DEFAULT_LEVEL),
            str(settings.get("avatar") or avatars.default_id()),
        )
        if omi["mood"] and omi["mood"] in allowed:
            self.show_mood(omi["mood"])
        for action in omi["actions"]:
            if action["type"] == "move":
                # The same rule as `place`: the agent names a spot too, and
                # "move to 99999 99999" must not park Omi off every screen.
                size = config.normalize_size(settings.get("size"))
                x, y = hyprland.clamp_to_monitors(action["x"], action["y"], size)
                self.roaming.on_move(x, y)
                self.push(f"move {x} {y}")
        self.set_bubble(omi["bubble"])
        # The agent may have put Omi to sleep during the turn ("omi go to
        # sleep"); the sleeping expression keeps that state instead of
        # waking him on the way out. Every other answer returns to idle.
        self.set_state("sleeping" if omi["expression"] == "sleeping" else "idle")
        speak = bool((settings.get("reply") or {}).get("speak", True))
        if speak and self._voice_on() and (omi["say"] or omi["bubble"]):
            self._speaking = True
            self._speak_token += 1
            threading.Thread(
                target=self._speak_for_bubble,
                args=(omi["say"] or omi["bubble"], self._speak_token),
                name="tts",
                daemon=True,
            ).start()
        self.turns += 1
        return {
            "ok": True,
            "bubble": omi["bubble"],
            "say": omi["say"],
            "mood": omi["mood"],
            "expression": omi["expression"],
        }

    # ------------------------------------------------------------------- voice

    def _speak_for_bubble(self, text: str, token: int) -> None:
        """Speak one line, then give the bubble its full reading pause.

        The bubble's clock keeps running while the voice talks (see
        `_expire_bubble`); once the room is quiet the line gets the same
        reading pause it would have had if it had never been spoken.
        """
        try:
            self._speak(text)
        finally:
            if token == self._speak_token:
                self._speaking = False
                if self.bubble:
                    self._arm_bubble(self._bubble_token, bubble_seconds(self.bubble))

    def _speak(self, text: str) -> None:
        """Synthesize and play one spoken line, chunk by chunk.

        The first chunk decides whether there is anything to play: a synth
        failure before it is a silent skip, exactly like a single-clip reply
        before streaming. The next chunk is synthesized while the current one
        plays, so a slow engine never leaves a gap between sentences. A failed
        later chunk stops the line and keeps what was already heard.
        """
        started = time.perf_counter()
        settings = config.config()
        engine = speak.provider(settings)
        if engine is None:
            self.stats.measure("speak.preflight", time.perf_counter() - started, ok=False)
            print("omikomorebi: voice off for this line (voice output is off)", flush=True)
            return
        pieces = speak.chunk_texts(text, engine.id)
        if not pieces:
            self.stats.measure(
                "speak.preflight", time.perf_counter() - started, ok=True, pieces=0
            )
            return
        self.stats.measure(
            "speak.preflight",
            time.perf_counter() - started,
            ok=True,
            pieces=len(pieces),
        )
        # One line per spoken turn: two of these for one answer means two
        # turns reached the voice, not a playback problem. No text, only shape.
        print(
            f"omikomorebi: speaking {len(text)} chars in {len(pieces)} piece(s) "
            f"via {engine.id}",
            flush=True,
        )
        # The echo guard: the worker must not hear the companion's own voice.
        # Paused before synthesis (a wake could land while the first clip
        # renders) and released only after the room's tail has died down.
        guard = str((settings.get("wakeword") or {}).get("echo_guard") or "always")
        if guard != "off":
            self.wake.pause("tts")
        produced: list[str] = []
        pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="tts-synth")

        # One wrapper around the provider call: the timing lives here, in the
        # synth thread, so a slow clip is attributed to synthesis and not to
        # the playback it was queued behind.
        def timed_synthesize(piece: str):
            chunk_started = time.perf_counter()
            clip = speak.synthesize(piece, settings)
            self.stats.measure(
                "speak.synth",
                time.perf_counter() - chunk_started,
                chars=len(piece),
            )
            return clip

        future = pool.submit(timed_synthesize, pieces[0])
        try:
            chunk = future.result()
        except Exception as error:  # noqa: BLE001 - voice is optional
            pool.shutdown(wait=True, cancel_futures=True)
            self.stats.count("speak.error")
            print(f"omikomorebi: voice off for this line ({error})", flush=True)
            return
        produced.append(chunk.wav)
        self.stats.measure("speak.first_chunk", time.perf_counter() - started)
        try:
            self.set_state("speaking")
            total = len(pieces)
            for index in range(total):
                if index:
                    try:
                        chunk = future.result()
                    except Exception as error:  # noqa: BLE001 - partial is fine
                        self.stats.count("speak.chunk_error")
                        print(
                            f"omikomorebi: voice chunk skipped ({error})", flush=True
                        )
                        break
                    produced.append(chunk.wav)
                if index + 1 < total:
                    # One slot of look-ahead: the worker stamps the next clip
                    # while this one is audible.
                    future = pool.submit(timed_synthesize, pieces[index + 1])
                self.push(
                    "tts:play "
                    + json.dumps(
                        {
                            "file": chunk.wav,
                            "envelope": speak.envelope(chunk.wav),
                            "duration": round(chunk.duration, 2),
                            # A streamed reply is several clips; the overlay
                            # may ignore these, but it never has to guess.
                            "seq": index + 1,
                            "parts": total,
                        }
                    )
                )
                play_started = time.perf_counter()
                process = speak.play(chunk.wav)
                self._tts_process = process
                if index == 0:
                    # Time to first audio: the gap a user actually hears.
                    self.stats.measure("speak.ttfa", time.perf_counter() - started)
                if process is not None:
                    process.wait()
                self.stats.measure(
                    "speak.playback",
                    time.perf_counter() - play_started,
                    audio=round(chunk.duration, 2),
                    seq=index + 1,
                    played=process is not None,
                )
                self.stats.count("speak.chunk")
                if self.cancel_event.is_set():
                    break
            self.stats.measure("speak.total", time.perf_counter() - started)
            self.stats.count("speak.line")
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
            # A chunk that was prefetched but never played is still ours.
            if future.done() and not future.cancelled():
                try:
                    extra = future.result()
                except Exception:  # noqa: BLE001 - already logged where it mattered
                    extra = None
                if extra is not None and extra.wav not in produced:
                    try:
                        os.unlink(extra.wav)
                    except OSError:
                        pass
            self._tts_process = None
            for path in produced:
                try:
                    os.unlink(path)
                except OSError:
                    pass
            if self.state == "speaking":
                self.set_state("idle")
            if guard != "off":
                time.sleep(ECHO_TAIL)
                self.wake.resume("tts")

    def stop_tts(self) -> None:
        process = self._tts_process
        if process is not None:
            try:
                process.terminate()
            except OSError:
                pass
