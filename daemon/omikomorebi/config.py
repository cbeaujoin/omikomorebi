"""The companion's settings file: the single source of truth.

`~/.config/omikomorebi/config.json` (or `$XDG_CONFIG_HOME/omikomorebi/config.json`),
owned by the daemon. The settings card is a pure view that emits patches over
the socket, and ctl speaks the same dialect — everything lands in `update()`.

Voice has one invariant: a stored `reply.speak: false` means `tts: off`, and
choosing a provider turns speaking back on. `reply.speak: true` with `tts: off`
is a valid ready-but-silent state.

Onboarding is companion-owned: `onboarded` is only written by the `setup done`
verb together with the plugin version that the wizard was built for. A new
plugin version offers the wizard once; an ordinary restart never does.

The display settings are `position_mode` (where the character can sit),
`follow_active` (whether window switches re-anchor the window placements),
`motion_profile` (whether and how often it roams), `motion_style` (the visual
transit) and `idle_activity` (the idle mood rotation). The animation library
itself is the active kit. `avatar` selects the character pack; `motion_on`
switches the transit between animated and instant.
"""

from __future__ import annotations

import hashlib
import json
import os
import tempfile
import threading
from pathlib import Path

from .desktop import avatars

DEFAULT_MODEL = str(Path.home() / ".local/share/piper/voices/en_US-lessac-medium.onnx")

# The closed provider enum; anything else is silence.
TTS_PROVIDERS = ("off", "piper", "kokoro", "pocket")

# The old position names, mapped to the six position modes.
POSITION_ALIASES = {
    "auto": "smart_follow",
    "corners": "window_corners",
    "gaps": "whitespace",
    "still": "free_placement",
}

# The dwell each motion_profile stands for, used to read an old world_dwell.
PROFILE_SECONDS = {"calm": 60.0, "normal": 20.0, "energetic": 8.0}

# The character's box, shared with qml/plugins/Size.js (tests/test_size.py
# keeps the two in step): the Settings slider, the wheel, the right-drag and
# the CLI all live inside this range.
SIZE_MIN = 160
SIZE_MAX = 320
SIZE_STEP = 40

# The wizard is tied to the installed plugin version, not to a Boolean that a
# config patch can accidentally leave false forever. Bumping the manifest
# version therefore offers the setup card once after a real plugin update;
# reinstalling the same version does not.
PLUGIN_ROOT = Path(__file__).resolve().parents[2]


def plugin_version() -> str:
    """The manifest version, or "" when the manifest cannot be read."""
    try:
        manifest = json.loads((PLUGIN_ROOT / "manifest.json").read_text())
    except (OSError, ValueError):
        return ""
    return str(manifest.get("version") or "")


ONBOARDING_VERSION = plugin_version()


def code_fingerprint(root: Path = PLUGIN_ROOT) -> str:
    """A hash of the code a daemon runs: its Python and the voice workers.

    `omarchy plugin update` fast-forwards the folder and restarts nothing, so
    a daemon that started on the old files keeps serving the new QML.
    `omikomorebi-wire auto` compares this with what the running daemon
    reports in `status` and restarts it when they differ. The workers are in
    it because the daemon spawns them and holds them for its whole life.
    """
    digest = hashlib.sha256()
    files = [
        *(root / "daemon").glob("omikomorebi/**/*.py"),
        root / "daemon" / "run.py",
        *(root / "tools" / "voice").glob("**/*_worker.py"),
    ]
    for path in sorted(files):
        try:
            data = path.read_bytes()
        except OSError:
            continue
        digest.update(str(path.relative_to(root)).encode() + b"\0" + data + b"\0")
    return digest.hexdigest()[:16]


# What this process loaded; a later edit on disk does not change it.
RUNNING_CODE = code_fingerprint()


def normalize_size(value, fallback: int = 240) -> int:
    try:
        size = int(round(float(value)))
    except (TypeError, ValueError):
        return fallback
    return max(SIZE_MIN, min(SIZE_MAX, size))


# Every socket connection runs on its own thread, and update() is a
# read-modify-write: without one lock around it, two writers (a Settings patch
# and the chat thread adopting the default agent, a keybind's ctl during a
# slider drag) lose each other's change. Re-entrant, so set_provider() and
# update() can share it with save().
_LOCK = threading.RLock()


def config_path() -> Path:
    root = os.environ.get("XDG_CONFIG_HOME")
    base = Path(root) if root else Path.home() / ".config"
    return base / "omikomorebi" / "config.json"


DEFAULTS = {
    "tts": "off",  # off | piper | kokoro | pocket
    "size": 240,  # the character's box, px (Overlay's omiSize)
    # The eyes look toward the pointer (the daemon feeds the global cursor).
    "eyes_follow": True,
    # The character pack: omi (the official Omarchy mascot) or ghostmi (the
    # original MIT character). Unknown ids fall back to the index default.
    "avatar": "omi",
    # The chat panel's agent. "" means "not chosen yet": while Omarchy has a
    # default agent, Omi adopts it here once on his first resolve, after which
    # this is Omi's own choice. The folder is Omi's own session home (OpenCode
    # gets a dedicated session there).
    "agent": "",
    "agent_dir": str(Path.home() / ".local/share/omikomorebi/agent"),
    # The agent skills this plugin links into ~/.agents/skills: off by default;
    # auto (the user turns it on in Settings) links the plugin's own skill and
    # Mocchi's, when installed. This is the explicit opt-in for touching a
    # directory outside the plugin.
    "skills": "off",
    # Omi's reply language (a display name, e.g. "Français"); empty means
    # "match the user". The first-run wizard sets it with the STT language.
    "language": "",
    # False until the first-run wizard is finished or skipped. Both this flag
    # and the version are owned by the `setup done` verb, never by a config
    # patch; the effective value is `onboarded_at_version()` below.
    "onboarded": False,
    "onboarding_version": "",  # manifest version that completed setup
    "start_hidden": False,  # show Omi when the shell starts; true = hide
    # `ptt` is the fourth hands-free mode: hold F8, record through Omi's ear,
    # release to ask. It shares the microphone with `always` and `wakeword`,
    # so the settings card treats the three as one choice.
    "listen": {
        "seconds": 4.0,
        "language": "",
        "source": "",
        "always": False,
        "ptt": False,
        "ptt_key": "F8",  # Hyprland key syntax, e.g. F8 or ALT + F8
    },
    "muted": {"listen": False, "voice": False},
    # Whether the agent's reply is voiced when a TTS provider is on and the
    # voice is not muted. The bubble always shows the reply.
    "reply": {"speak": True},
    # The five display layers, named as in the spec: where Omi sits, the
    # idle state's animation pool, the cadence of his own moves, and the
    # visual transit style (plus the old on/off switch for that transit).
    "position_mode": "smart_follow",  # the seven placements
    # Reactive follows: re-anchor when the active window changes. Screen
    # placements ignore it; smart follow uses the cursor for its side.
    "follow_active": True,
    "idle_activity": "balanced",  # off | calm | balanced | lively
    "motion_profile": "normal",  # off | calm | normal | energetic
    "motion_style": "calm",  # calm | bouncy | jelly | rolling | teleport | matrix…
    "motion_on": True,  # the visual transit animation, independent of the cadence
    # Minutes of quiet before falling asleep; 0 keeps the character awake.
    "sleep_after": 0,
    # Ask before the agent runs a command, edits, or reaches the web. Writes
    # the companion workspace's opencode.json; off leaves OpenCode's default.
    "agent_ask": True,
    "media": {
        "mute_voice": False,
        "mute_listen": False,
        "hide_video": True,  # hide for video and fullscreen windows
        "animation": "party",  # the kit face while music plays
    },
    "ink": "#9ece6a",  # the Omarchy preset; "theme" follows the shell accent
    "piper": {"model": DEFAULT_MODEL, "length_scale": 1.0, "volume": 1.0},
    # The Kokoro-ONNX provider (docs/voice/tts/tts-kokoro-onnx.md): a worker process, so
    # none of these are read until the provider registers. The block exists
    # now so the settings shape and the defaults are stable before the code.
    "kokoro": {
        # Empty means "the worker's own models folder" under XDG_DATA_HOME,
        # resolved at use time so a moved data dir keeps working; a path here
        # pins a file the provisioner did not install.
        "model": "",
        "voices": "",
        "quantization": "fp32",  # fp32 | fp16 | int8 (fp32 on x86 without AVX-512)
        "voice": "af_heart",
        "blend": "",  # "af_bella:60,af_sky:40" wins over `voice` when set
        "speed": 1.0,  # 0.5–2.0
        "lang": "en-us",
        "keep_warm_s": 120,  # 0 = unload just after the line
        "providers": ["CPUExecutionProvider"],
        "threads": 0,  # 0 = let the worker decide
        "chunking": "sentence",
    },
    # Pocket TTS (docs/voice/tts/tts-pocket.md): a worker in the same venv as
    # Kokoro, with pinned local weights/tokenizer/embeddings. CC BY model and
    # per-voice licenses; the picker offers the whole pinned catalog.
    "pocket": {
        "voice": "marius",  # pinned CC0 embedding from kyutai/tts-voices
        # Describes the pinned English assets, not a selectable TTS language.
        "language": "english",
        "quantize": False,  # int8 weights: smaller RSS, slightly slower
        "keep_warm_s": 120,  # 0 = unload just after the line
    },
    # The wake word (docs/voice/wake/wakeword-openwakeword.md): a worker process with its
    # own model. Off by default; disabled means no process, no mic, no ONNX.
    "wakeword": {
        "enabled": False,
        "model": "ghostmi",  # a custom id under wakewords/, or a builtin name
        "threshold": 0.55,
        "source": "",  # mic; empty = the same resolution as the ear
        "input_gain": 1.0,
        "cooldown_s": 2.5,
        "score_report_floor": 0.15,
        "vad": {
            "threshold": 0.5,
            "min_silence_ms": 1800,
            "max_utterance_s": 15,
            "pre_roll_ms": 300,
            "empty_ms": 3000,
        },
        "pause_on_media": False,
        "keep_capture_when_paused": True,
        # The echo guard is a correctness invariant: "off" exists for a user
        # who knows they are on headphones and wants it gone.
        "echo_guard": "always",
    },
}


def _couple_voice(settings: dict, *, provider_wins: bool = False) -> None:
    """Keep the two voice settings coherent, in place.

    A load or a normal merge lets `reply.speak: false` silence the provider; an
    explicit provider pick turns speaking back on. `tts: off` never touches
    `reply.speak`, so "ready but silent" survives every path.
    """
    if settings.get("tts", "off") == "off":
        return
    reply = settings.get("reply")
    if not isinstance(reply, dict):
        reply = {}
        settings["reply"] = reply
    if provider_wins:
        reply["speak"] = True
    elif not bool(reply.get("speak", True)):
        settings["tts"] = "off"


def _provider_selected(patch: dict) -> bool:
    """Whether a patch is an explicit provider pick rather than a mute."""
    reply = patch.get("reply")
    # "Stop speaking" is the stronger, visible choice: it wins even if the
    # same patch carries a provider.
    if isinstance(reply, dict) and "speak" in reply and not bool(reply["speak"]):
        return False
    return patch.get("tts") in TTS_PROVIDERS and patch["tts"] != "off"


def _nearest_profile(seconds) -> str:
    """The motion_profile closest to an old `world_dwell` value."""
    try:
        value = float(seconds)
    except (TypeError, ValueError):
        return "normal"
    return min(PROFILE_SECONDS, key=lambda name: abs(PROFILE_SECONDS[name] - value))


def _migrate(stored: dict) -> dict:
    """Translate a pre-layers settings file, once.

    The read is pure, so the old keys simply stop being merged. A new key
    that is already present always wins over a mapped legacy value.
    """
    migrated = dict(stored)
    dwell = migrated.pop("world_dwell", None)
    world = migrated.pop("world", None)
    position = migrated.pop("position", None)
    motion = migrated.pop("motion", None)
    # The self-hosted soVITS arm was removed (no native, testable backend);
    # a stored choice falls back to silence and its knobs are dropped.
    migrated.pop("sovits", None)
    if str(migrated.get("tts") or "") == "sovits":
        migrated["tts"] = "off"
    # The agent-composed chat controls (A2UI) moved to the feat/a2ui branch;
    # their `chat` switch is dropped.
    migrated.pop("chat", None)

    if position is not None and "position_mode" not in migrated:
        migrated["position_mode"] = POSITION_ALIASES.get(str(position), "smart_follow")
    if "motion_profile" not in migrated:
        if world is False:
            # The old `world` switch turned off autonomous moves; that is
            # exactly what motion_profile "off" means today.
            migrated["motion_profile"] = "off"
        elif dwell is not None:
            migrated["motion_profile"] = _nearest_profile(dwell)
    if isinstance(motion, dict):
        # The visual transit used to live in a nested object; `speed` was
        # never read, so it is simply dropped.
        if "motion_style" not in migrated and motion.get("style"):
            migrated["motion_style"] = str(motion["style"])
        if "motion_on" not in migrated and motion.get("on") is not None:
            migrated["motion_on"] = bool(motion["on"])
    # A migrated config is a config: carry the voice invariant into the merge.
    _couple_voice(migrated)
    return migrated


def onboarded_at_version(settings: dict) -> bool:
    """Whether this exact plugin version has completed the wizard.

    Comparing versions (rather than trusting a Boolean alone) is what stops a
    shell restart from reopening setup, while still showing it once after a
    plugin update that may have changed the questions.
    """
    return (
        settings.get("onboarded") is True
        and str(settings.get("onboarding_version", "")) == ONBOARDING_VERSION
    )


def config() -> dict:
    merged = json.loads(json.dumps(DEFAULTS))
    try:
        raw = json.loads(config_path().read_text())
    except (OSError, ValueError):
        raw = {}
    if not isinstance(raw, dict):
        raw = {}
    for key, value in _migrate(raw).items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key].update(value)
        elif isinstance(merged.get(key), dict):
            # A section stored as anything but an object (a hand edit, or a
            # write from before `config set` checked types) keeps its
            # defaults: every reader calls `.get` on it.
            continue
        else:
            merged[key] = value
    # An existing install predates the wizard, so it was onboarded once — but
    # without a matching version it still gets the new wizard after an update.
    if raw and "onboarded" not in raw:
        merged["onboarded"] = True
    merged["onboarded"] = onboarded_at_version(merged)
    merged["onboarding_version"] = str(merged.get("onboarding_version", ""))
    # A hand-edited or removed pack never leaves the daemon without a face.
    merged["avatar"] = avatars.normalize(merged.get("avatar"))
    # The provider enum is closed: anything unregistered is silence. The
    # coupling runs after that, so an unknown provider cannot leave a stale
    # "speak" flag behind.
    if merged.get("tts") not in TTS_PROVIDERS:
        merged["tts"] = "off"
    _couple_voice(merged)
    # The Kokoro knobs are bounded here, like the size: a hand-edited config
    # (or an agent) cannot push the worker out of the library's own range.
    kokoro = merged.get("kokoro")
    if not isinstance(kokoro, dict):
        kokoro = json.loads(json.dumps(DEFAULTS["kokoro"]))
    try:
        speed = float(kokoro.get("speed", 1.0))
    except (TypeError, ValueError):
        speed = 1.0
    kokoro["speed"] = max(0.5, min(2.0, speed))
    if kokoro.get("quantization") not in ("fp32", "fp16", "int8"):
        kokoro["quantization"] = "fp32"
    try:
        warm = int(float(kokoro.get("keep_warm_s", 120)))
    except (TypeError, ValueError):
        warm = 120
    kokoro["keep_warm_s"] = max(0, min(3600, warm))
    merged["kokoro"] = kokoro
    # Pocket's knobs are bounded too. Phase 8 provisions English only, so a
    # hand-edited language cannot point the worker at unprovisioned assets.
    pocket = merged.get("pocket")
    if not isinstance(pocket, dict):
        pocket = json.loads(json.dumps(DEFAULTS["pocket"]))
    if pocket.get("language") not in ("english",):
        pocket["language"] = "english"
    pocket["quantize"] = bool(pocket.get("quantize"))
    try:
        pocket_warm = int(float(pocket.get("keep_warm_s", 120)))
    except (TypeError, ValueError):
        pocket_warm = 120
    pocket["keep_warm_s"] = max(0, min(3600, pocket_warm))
    merged["pocket"] = pocket
    # Same treatment for the wake word: a hand-edited threshold cannot make
    # the detector meaningless or deaf.
    wake = merged.get("wakeword")
    if not isinstance(wake, dict):
        wake = json.loads(json.dumps(DEFAULTS["wakeword"]))

    def clamp(value, fallback):
        try:
            return float(value)
        except (TypeError, ValueError):
            return fallback

    wake["enabled"] = bool(wake.get("enabled"))
    wake["threshold"] = max(0.05, min(0.99, clamp(wake.get("threshold"), 0.55)))
    wake["cooldown_s"] = max(0.5, min(15.0, clamp(wake.get("cooldown_s"), 2.5)))
    wake["input_gain"] = max(0.1, min(8.0, clamp(wake.get("input_gain"), 1.0)))
    wake["score_report_floor"] = max(
        0.0, min(1.0, clamp(wake.get("score_report_floor"), 0.15))
    )
    vad = wake.get("vad")
    if not isinstance(vad, dict):
        vad = {}
    vad["threshold"] = max(0.05, min(0.99, clamp(vad.get("threshold"), 0.5)))
    vad["min_silence_ms"] = max(
        400, min(5000, int(clamp(vad.get("min_silence_ms"), 1800)))
    )
    vad["max_utterance_s"] = max(
        3, min(30, int(clamp(vad.get("max_utterance_s"), 15)))
    )
    vad["pre_roll_ms"] = max(0, min(2000, int(clamp(vad.get("pre_roll_ms"), 300))))
    vad["empty_ms"] = max(500, min(10000, int(clamp(vad.get("empty_ms"), 3000))))
    wake["vad"] = vad
    if wake.get("echo_guard") not in ("always", "off"):
        wake["echo_guard"] = "always"
    merged["wakeword"] = wake
    # A size written by an older build (or by hand) is brought into the range
    # every other input uses.
    merged["size"] = normalize_size(merged.get("size"))
    return merged


def save(settings: dict) -> None:
    # Nothing reaches disk with a provider on and replies silenced, even if a
    # caller bypassed update()/set_provider().
    _couple_voice(settings)
    path = config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    # A temp file of its own per write: a shared "config.json.tmp" let one
    # writer move another's half-written file into place, and the next read
    # of that torn file fell back to the defaults and saved them. The lock
    # is the same one update()/set_provider() hold (re-entrant), so a direct
    # caller of save() cannot interleave with a read-modify-write either.
    with _LOCK:
        fd, tmp = tempfile.mkstemp(
            dir=path.parent, prefix=path.name + ".", suffix=".tmp"
        )
        try:
            with os.fdopen(fd, "w") as handle:
                handle.write(json.dumps(settings, indent=2) + "\n")
            os.replace(tmp, path)
        except BaseException:
            try:
                os.unlink(tmp)
            except OSError:
                pass
            raise


def update(patch: dict) -> dict:
    """Deep-merge a patch into the stored config (dicts merge, values replace)."""
    if "size" in patch:
        patch = dict(patch)
        patch["size"] = normalize_size(patch["size"])
    with _LOCK:
        current = config()
        for key, value in patch.items():
            if isinstance(value, dict) and isinstance(current.get(key), dict):
                current[key].update(value)
            else:
                current[key] = value
        _couple_voice(current, provider_wins=_provider_selected(patch))
        save(current)
    return current


def set_provider(name: str) -> dict:
    if name not in TTS_PROVIDERS:
        raise ValueError(f"unknown tts provider {name!r}")
    with _LOCK:
        current = config()
        current["tts"] = name
        # Selecting a provider is the explicit opposite of muting replies: it
        # turns speaking back on instead of silencing the newly chosen engine.
        _couple_voice(current, provider_wins=True)
        save(current)
    return current


def enabled() -> bool:
    settings = config()
    return (
        settings.get("tts", "off") != "off"
        and not (settings.get("muted") or {}).get("voice", False)
    )
