"""First-load wiring: the user service and the CLI link.

Omarchy plugins have no installer step. The shell mounts this plugin, the
overlay runs `omikomorebi-wire auto`, and this makes the plugin whole:

  * `~/.local/bin/omikomorebi-ctl` -> the plugin's own CLI, so the documented
    keybinding works without a PATH edit.
  * `~/.local/bin/omikomorebi-wire` -> this helper, so the `omikomorebi-wire
    off|status|voice setup` that the README, Settings and the notifications
    name is a command the user can actually type.
  * a systemd user unit *linked* from the plugin folder (never copied), so
    `omarchy plugin update` keeps it current and the daemon starts at login.

The one thing that has to be easy to switch off is a service that starts at
login: `omikomorebi-wire off` records a marker and disables the unit, and every
later `auto` respects the marker. `on` forgets it. The marker lives in the
state dir rather than the config file on purpose: it must work while the
daemon is stopped, and it is not a companion setting the agent can change.

`omikomorebi-wire voice ...` provisions the optional voice workers
(docs/voice/tts/tts-kokoro-onnx.md): a Python 3.13 venv under the data dir, the worker
scripts copied out of the plugin, the Kokoro model/voice assets verified by
size + sha256, and a smoke synthesis. `voice pocket ...` is the opt-in third
engine (docs/voice/tts/tts-pocket.md): CPU torch from PyTorch's own index into
that same venv, and a pinned, license-checked model/tokenizer/voice catalog.
Nothing is ever installed into the plugin folder or the system Python.

Failures are printed to stderr. A wiring failure (`auto`, `on`, `off`,
which the shell runs where nobody sees stderr) is also shown once per login
session as a desktop notification with the one command that fixes it.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from .. import config, polkit
from ..agent import skills

# daemon/omikomorebi/setup/wire.py -> the plugin folder.
PLUGIN = Path(__file__).resolve().parents[3]
UNIT = PLUGIN / "systemd" / "omikomorebi.service"
CTL = PLUGIN / "bin" / "omikomorebi-ctl"
WIRE = PLUGIN / "bin" / "omikomorebi-wire"
SERVICE = "omikomorebi"


# ------------------------------------------------------------------- the paths


def _home() -> Path:
    return Path.home()


def _config_home() -> Path:
    raw = os.environ.get("XDG_CONFIG_HOME")
    return Path(raw) if raw else _home() / ".config"


def _state_home() -> Path:
    raw = os.environ.get("XDG_STATE_HOME")
    return Path(raw) if raw else _home() / ".local" / "state"


def _bin_home() -> Path:
    raw = os.environ.get("XDG_BIN_HOME")
    return Path(raw) if raw else _home() / ".local" / "bin"


def user_unit() -> Path:
    return _config_home() / "systemd" / "user" / f"{SERVICE}.service"


def ctl_link() -> Path:
    return _bin_home() / "omikomorebi-ctl"


def wire_link() -> Path:
    return _bin_home() / "omikomorebi-wire"


def wants_link() -> Path:
    """What `enable` adds; on a linked unit it points straight at the plugin."""
    return (
        _config_home() / "systemd" / "user" / "graphical-session.target.wants"
        / f"{SERVICE}.service"
    )


def off_marker() -> Path:
    return _state_home() / "omikomorebi" / "service-off"


def warned_marker() -> Path:
    runtime = os.environ.get("XDG_RUNTIME_DIR")
    root = Path(runtime) if runtime else _state_home() / "omikomorebi"
    return root / "wire-warned"


# ---------------------------------------------------------------- system tools


def run(argv: list[str], timeout: float = 20) -> subprocess.CompletedProcess:
    """The one subprocess seam, so tests never touch systemd."""
    return subprocess.run(argv, capture_output=True, text=True, timeout=timeout)


def _systemctl(*args: str) -> subprocess.CompletedProcess:
    return run(["systemctl", "--user", *args])


def _first_line(result: subprocess.CompletedProcess) -> str:
    text = (result.stderr or result.stdout or "").strip()
    return text.splitlines()[0] if text else f"exit status {result.returncode}"


def _last_line(result: subprocess.CompletedProcess) -> str:
    """The failing line of a tool's output (uv prints context first)."""
    text = (result.stderr or result.stdout or "").strip()
    if not text:
        return f"exit status {result.returncode}"
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line and not line.startswith(("Using ", "Resolved ", "Prepared ", "Installed ")):
            return line
    return text.splitlines()[-1].strip()


# ------------------------------------------------------------------- the links


def _ensure_bin_link(link: Path, source: Path) -> str | None:
    """Point `link` at the plugin's `source`; never replace a real file."""
    if link.is_symlink():
        target = Path(os.readlink(link))
        if target == source:
            return None
        # A link we made earlier dangles once the plugin moves: a reinstall
        # at another path, or a switch between a dev checkout and the
        # marketplace folder. A dead link to some plugin's same-named
        # `bin/` command is one of ours, wherever that plugin was, and so is
        # a dead link into this plugin folder (is_relative_to, not a string
        # prefix: `…/omikomorebi-old` is not `…/omikomorebi`). A live link,
        # or a dead one to anything else, is the user's.
        ours = (
            target.parts[-2:] == source.parts[-2:]
            or target.is_relative_to(PLUGIN)
        )
        if not target.exists() and ours:
            link.unlink()
            link.symlink_to(source)
            return None
        return f"{link} points at {target}; leaving it alone"
    if link.exists():
        return f"{link} is a real file; leaving it alone"
    try:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(source)
    except OSError as error:
        return f"cannot link {link}: {error}"
    return None


def ensure_ctl_link() -> str | None:
    """Point `omikomorebi-ctl` at this plugin; never replace a real file."""
    return _ensure_bin_link(ctl_link(), CTL)


def ensure_wire_link() -> str | None:
    """Point `omikomorebi-wire` at this plugin, the same way as the CLI."""
    return _ensure_bin_link(wire_link(), WIRE)


def ensure_bin_links() -> list[str]:
    """Both commands the docs tell the user to type; one problem per link."""
    return [p for p in (ensure_ctl_link(), ensure_wire_link()) if p]


def _clean_dead_unit() -> None:
    """Drop a unit symlink left behind by a removed plugin checkout."""
    unit = user_unit()
    if not unit.is_symlink() or unit.exists():
        return
    try:
        unit.unlink()
    except OSError:
        return
    _systemctl("daemon-reload")


def ensure_unit() -> str | None:
    """Link the plugin's unit into systemd and start it now.

    A regular unit file already at that path is the user's own (the old
    README asked for a copy): enable it, never overwrite it.
    """
    _clean_dead_unit()
    unit = user_unit()
    if not unit.exists():
        unit.parent.mkdir(parents=True, exist_ok=True)
        linked = _systemctl("link", str(UNIT))
        if linked.returncode != 0:
            return f"cannot link the service: {_first_line(linked)}"
        _systemctl("daemon-reload")
    started = _systemctl("enable", "--now", SERVICE)
    if started.returncode != 0:
        return f"cannot start the service: {_first_line(started)}"
    return None


# ------------------------------------------------------------ the voice stack

# The published Kokoro assets (release `model-files-v1.1`), with the size and
# sha256 GitHub records for each. The destination name is always
# `kokoro-v1.0.onnx` so `kokoro.model` keeps one path across variants; the
# variant is recorded in `assets.json`.
VOICE_ASSETS = {
    "fp32": (
        "kokoro-v1.0.onnx",
        325505369,
        "beb0d1848dee9a49da392cc3df26958d46cfa35d321edf434f52949153f0df3a",
    ),
    "fp16": (
        "kokoro-v1.0.fp16.onnx",
        163527961,
        "f3a290d384fbb27966d462905c71a46cef9e5fd00516b40df32a0b4afe77ac96",
    ),
    "int8": (
        "kokoro-v1.0.int8.onnx",
        114119327,
        "ae315a79b623f244700e4afb9246c46a26066782e049ba174bf3ba433970ee9c",
    ),
}
VOICES_ASSET = (
    "voices-v1.0.bin",
    28214398,
    "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
)
# The pin for the wake engine (installed with --no-deps; see setup).
WAKE_SPEC = "openwakeword==0.6.0"
ASSET_BASE = (
    "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.1"
)
VOICE_TOOLS = PLUGIN / "tools" / "voice"
# The umbrella tree: shared runtime pins live in workers/, each engine owns
# its own program. The installed data dir deliberately stays flat.
WORKER_REQUIREMENTS = VOICE_TOOLS / "workers" / "requirements-runtime.in"
WORKER_SOURCES = {
    "kokoro_worker.py": VOICE_TOOLS / "tts" / "kokoro" / "kokoro_worker.py",
    "pocket_worker.py": VOICE_TOOLS / "tts" / "pocket" / "pocket_worker.py",
    "wake_worker.py": VOICE_TOOLS / "wake" / "wakeword" / "wake_worker.py",
}
# Pocket TTS is a separate, opt-in install (docs/voice/tts/tts-pocket.md): it
# adds CPU torch to the *same* venv, never a second one. The PyTorch CPU index
# is an extra index, because it does not carry Pocket's own dependencies.
POCKET_REQUIREMENTS = VOICE_TOOLS / "tts" / "pocket" / "requirements.in"
POCKET_CPU_INDEX = "https://download.pytorch.org/whl/cpu"
POCKET_CONFIG_TEMPLATE = VOICE_TOOLS / "tts" / "pocket" / "english.yaml.in"
# The model/tokenizer/embeddings are pinned by commit and sha256 so setup can
# be repeated offline and verify can detect a changed asset. The no-voice-
# cloning weights pair with the published precomputed embeddings.
POCKET_REPO = "kyutai/pocket-tts-without-voice-cloning"
POCKET_REVISION = "a7056f505a4a8ca72d8b5fb1440071d6f1a35739"
POCKET_HF_BASE = f"https://huggingface.co/{POCKET_REPO}/resolve/{POCKET_REVISION}"
# name → (hf path, size, sha256, destination under voice/pocket/)
POCKET_ASSETS = {
    "model": (
        "languages/english/model.safetensors",
        219029196,
        "4c56cbd171c63e8a26ea61f5d48b8a0cd8f3c51f4652c0ab9a19bfcced8c931d",
        "model.safetensors",
    ),
    "tokenizer": (
        "languages/english/tokenizer.json",
        245020,
        "f498428e1eafee50492f7be13dc9bfafcfc12e508cd0eb1b01c92ecd5d8c6687",
        "tokenizer.json",
    ),
    "alba": (
        "languages/english/embeddings/alba.safetensors",
        6244152,
        "5850f417028fb2bf6de31e5e395e56ee7a21ac0e52ef31aebd4a6a2847d72e9c",
        "voices/alba.safetensors",
    ),
    "anna": (
        "languages/english/embeddings/anna.safetensors",
        7620408,
        "626a19a37e3cbf5cac1e6893748c3f0dd2081b26b1ce787ae0deb42cb1ddb7f6",
        "voices/anna.safetensors",
    ),
    "azelma": (
        "languages/english/embeddings/azelma.safetensors",
        7178040,
        "3073cbb90cd659fbfe15aa38449ddd4588c6d6c1a1de64fa36422bbb95f96b4e",
        "voices/azelma.safetensors",
    ),
    "bill_boerst": (
        "languages/english/embeddings/bill_boerst.safetensors",
        6539064,
        "a4510681c5ca6ac978b9fee83fc8a0d6569f7627b380caab0c5d23c53e4c0607",
        "voices/bill_boerst.safetensors",
    ),
    "caro_davy": (
        "languages/english/embeddings/caro_davy.safetensors",
        5064504,
        "90309a130521328aa79f33b5ccc6008ba26163f621967455c0ed5c7b9e2854fd",
        "voices/caro_davy.safetensors",
    ),
    "charles": (
        "languages/english/embeddings/charles.safetensors",
        6195000,
        "007c66f069aa3a564139974e5d4e1e1902ae95d91e76963bee64f4309a75cf8f",
        "voices/charles.safetensors",
    ),
    "cosette": (
        "languages/english/embeddings/cosette.safetensors",
        6244152,
        "5f0a7ce2562a9320f026bd0694c8cc18f14e8140795f46e08eddb4f1fd410aed",
        "voices/cosette.safetensors",
    ),
    "daan": (
        "languages/english/embeddings/daan.safetensors",
        3884848,
        "7e9ecbae4bb8ec35e0b7ae2f29fa3e1791c53d6435c2033bce63c490ba0cdc18",
        "voices/daan.safetensors",
    ),
    "eponine": (
        "languages/english/embeddings/eponine.safetensors",
        6932280,
        "ea923ff050147966af1c7ebd0978fd16f099ead813dfcd1fd2f927d709307f50",
        "voices/eponine.safetensors",
    ),
    "estelle": (
        "languages/english/embeddings/estelle.safetensors",
        7571256,
        "20c008682e0ffff57fc642fa8c61f711b1789bd0f42c50d0d0c5e55ae09fbc67",
        "voices/estelle.safetensors",
    ),
    "eve": (
        "languages/english/embeddings/eve.safetensors",
        6145848,
        "4444e6c2671a068ce385bba95fa6dd079e6432e51979ad1bfccd48d618363412",
        "voices/eve.safetensors",
    ),
    "fantine": (
        "languages/english/embeddings/fantine.safetensors",
        6440760,
        "2c3cde0d2324a9bf4d77dc28f9bfb9fe78e8e1f8c29a412f035fb4855b09fda3",
        "voices/fantine.safetensors",
    ),
    "george": (
        "languages/english/embeddings/george.safetensors",
        5900088,
        "566330f66e20f95efd4fbea1e399e26dd84cf8e3ab1606e0114604e473dbc9fd",
        "voices/george.safetensors",
    ),
    "giovanni": (
        "languages/english/embeddings/giovanni.safetensors",
        4130608,
        "8a5c588994534e440928faf89b441167edcfecd627b5c2198b89202c7968a45f",
        "voices/giovanni.safetensors",
    ),
    "jane": (
        "languages/english/embeddings/jane.safetensors",
        7325496,
        "f802b7b0ce91578dc5448e1cdf4827695e64a34cc6b2f95989dc335082522887",
        "voices/jane.safetensors",
    ),
    "javert": (
        "languages/english/embeddings/javert.safetensors",
        6145848,
        "2bfe465c053195e9650cbdee889de3c941971ced3f2c69f71ad3e91cde202948",
        "voices/javert.safetensors",
    ),
    "jean": (
        "languages/english/embeddings/jean.safetensors",
        6096696,
        "61a8e5b72bdffc69d58b6dc070e0b2e46ad9fc70c420916ab19f40fe111287ec",
        "voices/jean.safetensors",
    ),
    "juergen": (
        "languages/english/embeddings/juergen.safetensors",
        6096696,
        "9ef4461c8ba702d1928ae5e75272035a7117efccf6c9fa2378b1da92b252f78f",
        "voices/juergen.safetensors",
    ),
    "lola": (
        "languages/english/embeddings/lola.safetensors",
        5457720,
        "52cd47116d987f6d938ae2450eacaeda93ac26d897325939d6db806383bfd19a",
        "voices/lola.safetensors",
    ),
    "marius": (
        "languages/english/embeddings/marius.safetensors",
        6244152,
        "05621a1fa88bfe110063dd6fd206d0262891e374a36a04edc309317e961f14c9",
        "voices/marius.safetensors",
    ),
    "mary": (
        "languages/english/embeddings/mary.safetensors",
        5949240,
        "fc75f7c7cefa8c0b1957ac564037dfaac053dd067ceeffff27982f87314b5a35",
        "voices/mary.safetensors",
    ),
    "michael": (
        "languages/english/embeddings/michael.safetensors",
        7128888,
        "9f6538650ed3b664ab847d05244f51f04db22ce7ea00e2b285f51d91d6308ce0",
        "voices/michael.safetensors",
    ),
    "paul": (
        "languages/english/embeddings/paul.safetensors",
        6833976,
        "940ebd4c051aec0a9f7802f5ba36f3265be68029f5ae01c4b1322d50cfb4e03d",
        "voices/paul.safetensors",
    ),
    "peter_yearsley": (
        "languages/english/embeddings/peter_yearsley.safetensors",
        3639088,
        "f0eb3f23bb8e2ce5203a27ee4369ebeba07eda564cecebd84ccbdb4d9507cbca",
        "voices/peter_yearsley.safetensors",
    ),
    "rafael": (
        "languages/english/embeddings/rafael.safetensors",
        6244152,
        "3d9879cf9bf95984ad6de1518e48de5a1165385690c0e98f075210cab61a2296",
        "voices/rafael.safetensors",
    ),
    "stuart_bell": (
        "languages/english/embeddings/stuart_bell.safetensors",
        5064504,
        "5f1131db588c711127179a65f9eaaeb23b1ff0f5d460352e066c447858abdeb8",
        "voices/stuart_bell.safetensors",
    ),
    "vera": (
        "languages/english/embeddings/vera.safetensors",
        6686520,
        "fe136ebb9c88b65803e73ab8fc04fcc7faaa5aa790559bdab3d2382826eea44a",
        "voices/vera.safetensors",
    ),
}
# Every upstream voice is pinned, including the three under non-commercial
# terms (cosette/Expresso, jean/EARS CC BY-NC and rafael/TEDx CC BY-NC-ND);
# their exact terms and attribution live in THIRD_PARTY.md. Nothing is
# vendored here: setup downloads the pinned files into the user's data dir.
POCKET_VOICES = tuple(
    name for name in POCKET_ASSETS if name not in ("model", "tokenizer")
)
# Upstream tags a few voices with their source language. Pocket still
# synthesizes through the pinned English checkpoint, so this is a display
# label, not a selectable text-language switch; everything else is English.
POCKET_VOICE_LANGUAGES = {
    "daan": "Dutch",
    "estelle": "French",
    "giovanni": "Italian",
    "juergen": "German",
    "lola": "Spanish",
    "rafael": "Portuguese",
}


def pocket_voice_label(name: str) -> str:
    """The picker's `name (language)` text for a pinned voice id."""
    return f"{name} ({POCKET_VOICE_LANGUAGES.get(name, 'English')})"


def _data_home() -> Path:
    raw = os.environ.get("XDG_DATA_HOME")
    return Path(raw) if raw else _home() / ".local" / "share"


def voice_root() -> Path:
    return _data_home() / "omikomorebi" / "voice"


def voice_python() -> Path:
    return voice_root() / "venv" / "bin" / "python"


def voice_manifest_path() -> Path:
    return voice_root() / "assets.json"


def voice_manifest() -> dict:
    try:
        raw = json.loads(voice_manifest_path().read_text())
    except (OSError, ValueError):
        return {}
    return raw if isinstance(raw, dict) else {}


def _write_voice_manifest(payload: dict) -> None:
    tmp = voice_manifest_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(payload, indent=2) + "\n")
    os.replace(tmp, voice_manifest_path())


def _uv() -> str:
    """The uv binary, wherever the user's shell or mise put it."""
    found = shutil.which("uv")
    if found:
        return found
    for candidate in (_bin_home() / "uv", _home() / ".cargo" / "bin" / "uv"):
        if candidate.is_file():
            return str(candidate)
    return ""


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def _asset_online(name: str, size: int, digest: str, dest: Path, mirror: str) -> None:
    """Download one asset, verifying its size and sha256 before it lands."""
    url = f"{(mirror or ASSET_BASE).rstrip('/')}/{name}"
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.is_file() and dest.stat().st_size == size and _sha256(dest) == digest:
        print(f"omikomorebi-wire: {name} is already installed", file=sys.stderr)
        return
    part = dest.with_name(dest.name + ".part")
    hasher = hashlib.sha256()
    received = 0
    print(f"omikomorebi-wire: downloading {name} ({size / 1e6:.0f} MB)", file=sys.stderr)
    with urllib.request.urlopen(url, timeout=60) as response, part.open("wb") as out:
        while True:
            block = response.read(1 << 20)
            if not block:
                break
            out.write(block)
            hasher.update(block)
            received += len(block)
            if received % (32 << 20) < (1 << 20):
                print(
                    f"omikomorebi-wire:   {received / 1e6:.0f}/{size / 1e6:.0f} MB",
                    file=sys.stderr,
                )
    if received != size:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{name}: size {received} != {size}")
    if hasher.hexdigest() != digest:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{name}: sha256 {hasher.hexdigest()} != {digest}")
    os.replace(part, dest)


def _asset_copy(name: str, size: int, digest: str, dest: Path, source: Path) -> None:
    """Offline install: copy from `--from-dir`, same checks as the download."""
    origin = source / name
    if not origin.is_file():
        raise RuntimeError(f"{origin} is missing")
    dest.parent.mkdir(parents=True, exist_ok=True)
    part = dest.with_name(dest.name + ".part")
    shutil.copyfile(origin, part)
    copied = part.stat().st_size
    if copied != size:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{origin}: size {copied} != {size}")
    if _sha256(part) != digest:
        part.unlink(missing_ok=True)
        raise RuntimeError(f"{origin}: sha256 mismatch")
    os.replace(part, dest)


def _voice_names(python: Path, voices: Path) -> list[str]:
    result = run(
        [
            str(python),
            "-c",
            "import sys, numpy; print(*sorted(numpy.load(sys.argv[1]).files), sep=chr(10))",
            str(voices),
        ],
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(
            "cannot read the voice list: " + _first_line(result)
        )
    return [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]


def _wake_models(python: Path, worker: Path) -> list[dict]:
    """Download openWakeWord's built-in models and record what landed."""
    fetched = run([str(python), str(worker), "--download"], timeout=900)
    if fetched.returncode != 0:
        raise RuntimeError("cannot fetch the wake models: " + _first_line(fetched))
    listed = run([str(python), str(worker), "--list"], timeout=120)
    if listed.returncode != 0:
        raise RuntimeError("cannot list the wake models: " + _first_line(listed))
    try:
        payload = json.loads(listed.stdout or "{}")
    except ValueError as error:
        raise RuntimeError("the wake worker printed no model list") from error
    return [dict(item) for item in payload.get("builtins") or []]


def voice_status() -> dict:
    root = voice_root()
    manifest = voice_manifest()
    model = root / "models" / "kokoro-v1.0.onnx"
    voices = root / "models" / "voices-v1.0.bin"
    python = voice_python()
    version = ""
    if python.is_file():
        result = run([str(python), "--version"], timeout=20)
        version = (result.stdout or result.stderr or "").strip()
    wake_models = [
        item for item in manifest.get("wake_models") or [] if item.get("downloaded")
    ]
    return {
        "ok": python.is_file()
        and (root / "kokoro_worker.py").is_file()
        and (root / "wake_worker.py").is_file()
        and model.is_file()
        and voices.is_file(),
        "root": str(root),
        "venv": python.is_file(),
        "python": str(python),
        "pythonVersion": version,
        "worker": (root / "kokoro_worker.py").is_file(),
        "wakeWorker": (root / "wake_worker.py").is_file(),
        "wakeModels": len(wake_models),
        "model": str(model),
        "modelSize": model.stat().st_size if model.is_file() else 0,
        "voices": str(voices),
        "voicesSize": voices.stat().st_size if voices.is_file() else 0,
        "quantization": manifest.get("quantization", ""),
        "voiceNames": manifest.get("voice_names", []),
        "installedAt": manifest.get("installed_at", ""),
        "freeBytes": shutil.disk_usage(root).free if root.exists() else shutil.disk_usage(_home()).free,
    }


def voice_setup(
    quantization: str = "fp32",
    *,
    from_dir: str = "",
    mirror: str = "",
    upgrade: bool = False,
    smoke: bool = True,
) -> int:
    """Install/refresh the runtime venv, the worker and the Kokoro assets."""
    quant = quantization if quantization in VOICE_ASSETS else "fp32"
    uv = _uv()
    if not uv:
        return _report(["uv is not installed; install it, then run voice setup again"])
    root = voice_root()
    try:
        root.mkdir(parents=True, exist_ok=True)
        free = shutil.disk_usage(root).free
        if free < 5 * (1 << 30):
            return _report([f"not enough disk under {root}: {free / 1e9:.1f} GB free (need 5 GB)"])
        python = voice_python()
        if not python.is_file():
            created = run([uv, "venv", "--python", "3.13", str(root / "venv")], timeout=300)
            if created.returncode != 0:
                return _report([f"cannot create the venv: {_first_line(created)}"])
        requirements = WORKER_REQUIREMENTS
        install = [uv, "pip", "install", "--python", str(python), "-r", str(requirements)]
        if upgrade:
            install.append("-U")
        installed = run(install, timeout=1800)
        if installed.returncode != 0:
            return _report(
                [
                    "cannot install the runtime: "
                    + _last_line(installed)
                ]
            )
        # openWakeWord hard-requires tflite-runtime on Linux, which has no
        # wheel for Python 3.13 and which the ONNX path never imports; its
        # real dependencies are in the requirements file.
        wake = run(
            [uv, "pip", "install", "--python", str(python), "--no-deps",
             WAKE_SPEC],
            timeout=600,
        )
        if wake.returncode != 0:
            return _report(["cannot install the wake engine: " + _last_line(wake)])
        for name, source in WORKER_SOURCES.items():
            shutil.copyfile(source, root / name)
        model_name, model_size, model_sha = VOICE_ASSETS[quant]
        voices_name, voices_size, voices_sha = VOICES_ASSET
        models = root / "models"
        model_dest = models / "kokoro-v1.0.onnx"
        voices_dest = models / "voices-v1.0.bin"
        if from_dir:
            _asset_copy(model_name, model_size, model_sha, model_dest, Path(from_dir))
            _asset_copy(voices_name, voices_size, voices_sha, voices_dest, Path(from_dir))
        else:
            _asset_online(model_name, model_size, model_sha, model_dest, mirror)
            _asset_online(voices_name, voices_size, voices_sha, voices_dest, mirror)
        names = _voice_names(python, voices_dest)
        wake_models = _wake_models(python, root / "wake_worker.py")
    except Exception as error:  # noqa: BLE001 - reported, not raised at the CLI
        return _report([str(error)])
    manifest = {
        "version": 1,
        "installed_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "quantization": quant,
        "source": "local" if from_dir else "download",
        "assets": {
            "model": {
                "name": model_name,
                "size": model_size,
                "sha256": model_sha,
                "path": str(model_dest),
            },
            "voices": {
                "name": voices_name,
                "size": voices_size,
                "sha256": voices_sha,
                "path": str(voices_dest),
            },
        },
        "voice_names": names,
        "wake_models": wake_models,
    }
    _write_voice_manifest(manifest)
    problems = []
    if smoke:
        result = run(
            [str(python), str(root / "kokoro_worker.py"), "--smoke", str(model_dest), str(voices_dest)],
            timeout=600,
        )
        if result.returncode != 0:
            problems.append("smoke synthesis failed: " + _first_line(result))
    _report(problems)
    if not problems:
        print(
            f"omikomorebi-wire: kokoro ready ({quant}, {len(names)} voices) "
            f"in {root}",
            file=sys.stderr,
        )
    return 1 if problems else 0


def voice_verify() -> int:
    manifest = voice_manifest()
    assets = manifest.get("assets") or {}
    if not assets:
        return _report(["no voice install recorded; run voice setup first"])
    problems = []
    for label, record in assets.items():
        path = Path(str(record.get("path") or ""))
        if not path.is_file():
            problems.append(f"{label}: {path} is missing")
            continue
        if path.stat().st_size != int(record.get("size") or 0):
            problems.append(f"{label}: size changed ({path})")
            continue
        if _sha256(path) != str(record.get("sha256") or ""):
            problems.append(f"{label}: sha256 mismatch ({path})")
    if not voice_python().is_file():
        problems.append(f"venv missing ({voice_python()})")
    if not (voice_root() / "kokoro_worker.py").is_file():
        problems.append(f"worker missing ({voice_root() / 'kokoro_worker.py'})")
    if not (voice_root() / "wake_worker.py").is_file():
        problems.append(f"wake worker missing ({voice_root() / 'wake_worker.py'})")
    if not problems:
        print(voice_manifest_path())
    return _report(problems)


def voice_remove() -> int:
    """Unlink exactly what setup recorded, and nothing else."""
    root = voice_root()
    manifest = voice_manifest()
    paths = [str(record.get("path") or "") for record in (manifest.get("assets") or {}).values()]
    paths += [
        str(root / "kokoro_worker.py"),
        str(root / "wake_worker.py"),
        str(voice_manifest_path()),
    ]
    problems = []
    for raw in paths:
        if not raw:
            continue
        path = Path(raw)
        if not str(path).startswith(str(root)):
            problems.append(f"refusing to remove {path} (outside {root})")
            continue
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as error:
            problems.append(f"cannot remove {path}: {error}")
    # The venv is entirely ours; the models folder may hold a voice the user
    # dropped in by hand, so it is only removed when it is empty.
    venv = root / "venv"
    if venv.is_dir():
        shutil.rmtree(venv, ignore_errors=True)
    models = root / "models"
    if models.is_dir():
        try:
            models.rmdir()
        except OSError:
            pass
    try:
        root.rmdir()
    except OSError:
        pass
    return _report(problems)


# ------------------------------------------------------------- pocket (phase 8)


def _pocket_dir() -> Path:
    return voice_root() / "pocket"


def _pocket_nvidia_wheels(python: Path) -> list[str]:
    """Guard the CPU-index install: no CUDA wheels may enter the shared venv."""
    result = run(
        [
            str(python),
            "-c",
            "from importlib.metadata import distributions;"
            "print(*sorted(d.metadata['Name'] for d in distributions()"
            " if d.metadata['Name'].startswith('nvidia-')), sep=chr(10))",
        ],
        timeout=60,
    )
    if result.returncode != 0:
        return ["cannot inspect the venv: " + _first_line(result)]
    return [line.strip() for line in (result.stdout or "").splitlines() if line.strip()]


def pocket_status() -> dict:
    """The `voice pocket status` report; no imports from the engine."""
    root = _pocket_dir()
    manifest = voice_manifest()
    records = manifest.get("pocket_assets") or {}
    model = root / "model.safetensors"
    return {
        "ok": all(
            Path(str(record.get("path") or "")).is_file() for record in records.values()
        )
        and bool(records)
        and (root / "english.yaml").is_file()
        and (voice_root() / "pocket_worker.py").is_file(),
        "root": str(root),
        "model": str(model),
        "modelSize": model.stat().st_size if model.is_file() else 0,
        "config": str(root / "english.yaml"),
        "worker": (voice_root() / "pocket_worker.py").is_file(),
        "voices": list(manifest.get("pocket_voices") or []),
        "installedAt": manifest.get("pocket_installed_at", ""),
        "source": manifest.get("pocket_source", ""),
    }


def _pocket_space_needed(python: Path) -> int:
    """Bytes a Pocket setup may write: missing pins plus a fresh-venv budget.

    The flat 5 GB preflight was sized for a first install, but it also refused
    a refresh on a disk that already held the venv, weights and most voices.
    Only the files that are absent (or have the wrong size) need room; a fresh
    install additionally needs CPU torch in the shared venv.
    """
    needed = 256 * (1 << 20)  # .part downloads, the worker and the YAML
    if not python.is_file():
        needed += 2 * (1 << 30)  # CPU torch and the rest of the pins
    root = _pocket_dir()
    for _label, (_name, size, _digest, relative) in POCKET_ASSETS.items():
        dest = root / relative
        if not dest.is_file() or dest.stat().st_size != size:
            needed += size
    return needed


def pocket_setup(
    *, from_dir: str = "", mirror: str = "", smoke: bool = True
) -> int:
    """Add Pocket TTS to the existing voice venv and pin its assets."""
    uv = _uv()
    if not uv:
        return _report(["uv is not installed; install it, then run voice pocket setup again"])
    try:
        root = voice_root()
        root.mkdir(parents=True, exist_ok=True)
        python = voice_python()
        free = shutil.disk_usage(root).free
        needed = _pocket_space_needed(python)
        if free < needed:
            return _report(
                [
                    f"not enough disk under {root}: {free / 1e9:.1f} GB free "
                    f"(need {needed / 1e9:.1f} GB for missing Pocket files)"
                ]
            )
        if not python.is_file():
            created = run([uv, "venv", "--python", "3.13", str(root / "venv")], timeout=300)
            if created.returncode != 0:
                return _report([f"cannot create the venv: {_first_line(created)}"])
        # `--index` adds the CPU wheel index while PyPI stays the default:
        # Pocket needs dependencies (einops, typer) the CPU index does not carry.
        install = [
            uv,
            "pip",
            "install",
            "--python",
            str(python),
            "--index",
            POCKET_CPU_INDEX,
            "-r",
            str(POCKET_REQUIREMENTS),
        ]
        installed = run(install, timeout=1800)
        if installed.returncode != 0:
            return _report(["cannot install Pocket TTS: " + _last_line(installed)])
        nvidia = _pocket_nvidia_wheels(python)
        if nvidia:
            return _report(["CUDA wheels in the venv: " + ", ".join(nvidia)])
        shutil.copyfile(
            VOICE_TOOLS / "tts" / "pocket" / "pocket_worker.py",
            root / "pocket_worker.py",
        )
        pocket = _pocket_dir()
        records: dict[str, dict] = {}
        for label, (hf_path, size, digest, relative) in POCKET_ASSETS.items():
            dest = pocket / relative
            if from_dir:
                _asset_copy(hf_path, size, digest, dest, Path(from_dir))
            else:
                _asset_online(hf_path, size, digest, dest, mirror or POCKET_HF_BASE)
            records[label] = {
                "name": hf_path,
                "size": size,
                "sha256": digest,
                "path": str(dest),
            }
        # The pinned upstream YAML is rewritten to local paths: the worker
        # never calls Hugging Face at synthesis time.
        template = POCKET_CONFIG_TEMPLATE.read_text()
        config_text = (
            template.replace("__POCKET_MODEL__", str(pocket / "model.safetensors"))
            .replace("__POCKET_TOKENIZER__", str(pocket / "tokenizer.json"))
        )
        if "__POCKET_" in config_text:
            raise RuntimeError("the Pocket config template has an unresolved placeholder")
        config_path = pocket / "english.yaml"
        config_path.parent.mkdir(parents=True, exist_ok=True)
        config_path.write_text(config_text)
    except Exception as error:  # noqa: BLE001 - reported, not raised at the CLI
        return _report([str(error)])
    manifest = voice_manifest()
    manifest["pocket_assets"] = records
    manifest["pocket_voices"] = list(POCKET_VOICES)
    manifest["pocket_installed_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    manifest["pocket_source"] = "local" if from_dir else "download"
    _write_voice_manifest(manifest)
    problems = []
    if smoke:
        result = run(
            [
                str(python),
                str(root / "pocket_worker.py"),
                "--smoke",
                str(config_path),
                str(pocket / "voices" / "marius.safetensors"),
            ],
            timeout=600,
        )
        if result.returncode != 0:
            problems.append("smoke synthesis failed: " + _first_line(result))
    _report(problems)
    if not problems:
        print(
            f"omikomorebi-wire: pocket ready ({len(POCKET_VOICES)} voices) in {pocket}",
            file=sys.stderr,
        )
    return 1 if problems else 0


def pocket_verify() -> int:
    """Check the pinned Pocket assets without importing torch."""
    manifest = voice_manifest()
    records = manifest.get("pocket_assets") or {}
    if not records:
        return _report(["no Pocket install recorded; run voice pocket setup first"])
    problems = []
    for label, record in records.items():
        path = Path(str(record.get("path") or ""))
        if not path.is_file():
            problems.append(f"pocket {label}: {path} is missing")
            continue
        if path.stat().st_size != int(record.get("size") or 0):
            problems.append(f"pocket {label}: size changed ({path})")
            continue
        if _sha256(path) != str(record.get("sha256") or ""):
            problems.append(f"pocket {label}: sha256 mismatch ({path})")
    config_path = _pocket_dir() / "english.yaml"
    if not config_path.is_file():
        problems.append(f"pocket config missing ({config_path})")
    elif "__POCKET_" in config_path.read_text():
        problems.append(f"pocket config has an unresolved placeholder ({config_path})")
    if not voice_python().is_file():
        problems.append(f"venv missing ({voice_python()})")
    if not (voice_root() / "pocket_worker.py").is_file():
        problems.append(f"pocket worker missing ({voice_root() / 'pocket_worker.py'})")
    if not problems:
        print(voice_manifest_path())
    return _report(problems)


def pocket_remove() -> int:
    """Unlink Pocket's own assets and manifest keys; leave Kokoro/wake alone."""
    manifest = voice_manifest()
    records = manifest.get("pocket_assets") or {}
    paths = [str(record.get("path") or "") for record in records.values()]
    paths += [
        str(_pocket_dir() / "english.yaml"),
        str(voice_root() / "pocket_worker.py"),
    ]
    problems = []
    root = voice_root()
    for raw in paths:
        if not raw:
            continue
        path = Path(raw)
        if not path.is_relative_to(root):
            problems.append(f"refusing to remove {path} (outside {root})")
            continue
        try:
            path.unlink()
        except FileNotFoundError:
            pass
        except OSError as error:
            problems.append(f"cannot remove {path}: {error}")
    for key in ("pocket_assets", "pocket_voices", "pocket_installed_at", "pocket_source"):
        manifest.pop(key, None)
    if voice_manifest_path().is_file():
        _write_voice_manifest(manifest)
    pocket = _pocket_dir()
    for folder in (pocket / "voices", pocket):
        try:
            folder.rmdir()
        except OSError:
            pass
    return _report(problems)


# -------------------------------------------------------------------- the verbs


def _daemon_status(timeout: float = 1.0) -> dict | None:
    """The running daemon's `status` reply, or None when nothing answers."""
    # The daemon's own rule (server.runtime_dir): the session's runtime
    # folder, never a shared /tmp.
    run_dir = os.environ.get("XDG_RUNTIME_DIR") or f"/run/user/{os.getuid()}"
    client = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    client.settimeout(timeout)
    try:
        client.connect(os.path.join(run_dir, "omikomorebi.sock"))
        client.sendall(b'{"cmd": "status"}\n')
        line = client.makefile("r", encoding="utf-8").readline()
        reply = json.loads(line) if line else None
    except (OSError, ValueError):
        return None
    finally:
        client.close()
    return reply if isinstance(reply, dict) else None


def restart_if_stale() -> str | None:
    """Restart a daemon still running the code from before an update.

    `omarchy plugin update` changes the folder and nothing else; this runs on
    the next shell load (`auto`). A daemon that does not answer is starting
    or stopped, and systemd owns that; one that answers without `code` is
    from a release before the fingerprint existed, so it is stale too.
    """
    reply = _daemon_status()
    if not reply or not reply.get("ok"):
        return None
    if reply.get("code") == config.code_fingerprint():
        return None
    restarted = _systemctl("try-restart", SERVICE)
    if restarted.returncode != 0:
        return f"cannot restart the service: {_first_line(restarted)}"
    return None


def refresh_workers() -> list[str]:
    """Re-copy a provisioned voice worker whose plugin source changed.

    `voice setup` copies the workers into the data dir once, so without
    this an update never reaches them. Only a worker that is already there
    is refreshed: a machine without the voice stack gains nothing.
    """
    root = voice_root()
    refreshed = []
    for name, source in WORKER_SOURCES.items():
        dest = root / name
        if not dest.is_file() or not source.is_file():
            continue
        try:
            if _sha256(dest) == _sha256(source):
                continue
            shutil.copyfile(source, dest)
        except OSError:
            continue
        refreshed.append(name)
    return refreshed


def _installed_unit() -> bool:
    return user_unit().exists() or user_unit().is_symlink()


def auto() -> int:
    """Make the plugin whole, unless the user asked the service to stay off."""
    if polkit.installed() and not polkit.current():
        # The daemon refuses an allow on a stale action; say so where it is
        # visible instead of leaving the card to discover it.
        print("omikomorebi-wire: the polkit action is not this version's; run "
              "`omikomorebi-wire polkit install`", file=sys.stderr)
    problems = ensure_bin_links()
    # Workers first: a restart below then spawns the new ones.
    refresh_workers()
    if not off_marker().exists():
        problem = ensure_unit() or restart_if_stale()
        if problem:
            problems.append(problem)
    return _report_wiring(problems)


def on() -> int:
    try:
        off_marker().unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        return _report_wiring([f"cannot clear the off marker: {error}"])
    return auto()


def start() -> int:
    """Start the service for a summon, unless the user switched it off.

    The overlay's open() and the bar click used to run `systemctl --user
    start` themselves, so the next summon (or the boot fallback after a shell
    restart) undid Settings → Daemon service → off: `disable` never blocks
    `start`. This verb is the one place that knows about the marker. It is
    quiet on purpose: a summon is not a wiring failure worth a notification.
    """
    if off_marker().exists():
        return 0
    started = _systemctl("start", SERVICE)
    if started.returncode != 0:
        print(f"omikomorebi-wire: cannot start the service: {_first_line(started)}",
              file=sys.stderr)
        return 1
    return 0


def off() -> int:
    marker = off_marker()
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("The user asked the service not to start.\n")
    except OSError as error:
        return _report_wiring(
            [f"cannot record the off marker: {error}"],
            "Omikomorebi could not stop its service",
        )
    problems = ensure_bin_links()
    if _installed_unit():
        stopped = _systemctl("disable", "--now", SERVICE)
        if stopped.returncode != 0:
            problems.append(f"cannot stop the service: {_first_line(stopped)}")
        # `disable` also undoes a unit that `systemctl link` created (that
        # is its documented undo), so the definition disappears. Put it
        # back: off stops and disables the service, it does not uninstall
        # it, and `on` enables the linked unit again.
        if not user_unit().exists():
            relinked = _systemctl("link", str(UNIT))
            if relinked.returncode != 0:
                problems.append(f"cannot keep the service: {_first_line(relinked)}")
            _systemctl("daemon-reload")
    return _report_wiring(problems, "Omikomorebi could not stop its service")


def _points_into_plugin(link: Path) -> bool:
    """A link this plugin made: its target lies inside the plugin folder."""
    if not link.is_symlink():
        return False
    return Path(os.readlink(link)).is_relative_to(PLUGIN)


def unwire(only_dead: bool = False) -> list[str]:
    """Remove the links that point into this plugin folder; return them.

    Never a real file and never a link to anywhere else. With `only_dead`,
    only links whose target is already gone (the folder was removed).
    """
    removed = []
    for link in (ctl_link(), wire_link(), wants_link(), user_unit(), skills.link_for(skills.OWN)):
        if not _points_into_plugin(link):
            continue
        if only_dead and link.exists():
            continue
        try:
            link.unlink()
        except OSError:
            continue
        removed.append(str(link))
    if any(path.startswith(str(user_unit().parent)) for path in removed):
        try:
            _systemctl("daemon-reload")
        except (OSError, subprocess.SubprocessError):
            pass
    return removed


def uninstall() -> int:
    """Undo the first-load wiring, to run *before* `omarchy plugin remove`.

    `omarchy plugin remove` only unloads the QML and deletes the folder: it
    does not stop the user service, which would keep running from deleted
    files (PTT key bound, mic open, Hyprland polled) until logout, and it
    leaves the CLI, unit, wants and skill links dangling. Settings, state and
    the agent workspace are kept.
    """
    problems = []
    if _installed_unit():
        stopped = _systemctl("disable", "--now", SERVICE)
        if stopped.returncode != 0:
            problems.append(f"cannot stop the service: {_first_line(stopped)}")
    for path in unwire():
        print(f"omikomorebi-wire: removed {path}", file=sys.stderr)
    return _report(problems)


def plugin_removed() -> bool:
    """The plugin folder is gone: `omarchy plugin remove` ran under us."""
    return not (PLUGIN / "manifest.json").exists()


def _enabled_state() -> tuple[bool, bool]:
    """(enabled, active) from systemd, best effort."""
    try:
        enabled = _systemctl("is-enabled", SERVICE)
        active = _systemctl("is-active", SERVICE)
    except (OSError, subprocess.SubprocessError):
        return (False, False)
    return (
        (enabled.stdout or "").strip() == "enabled",
        (active.stdout or "").strip() == "active",
    )


def status() -> dict:
    enabled, active = _enabled_state()
    link = ctl_link()
    target = ""
    if link.is_symlink():
        target = str(Path(os.readlink(link)))
    helper = wire_link()
    unit = user_unit()
    return {
        "ok": True,
        "service": "off" if off_marker().exists() else "on",
        "enabled": enabled,
        "active": active,
        "unit": str(unit),
        "unitLinked": unit.is_symlink(),
        "unitTarget": str(Path(os.readlink(unit))) if unit.is_symlink() else "",
        "unitManual": unit.exists() and not unit.is_symlink(),
        "ctl": str(link),
        "ctlTarget": target,
        "wire": str(helper),
        "wireTarget": str(Path(os.readlink(helper))) if helper.is_symlink() else "",
    }


def wakeword_install(source: str) -> int:
    """Install a trained model folder (`model.onnx` + `meta.json`)."""
    folder = Path(source).expanduser()
    model = folder / "model.onnx"
    meta_path = folder / "meta.json"
    if not model.is_file() or not meta_path.is_file():
        return _report([f"{folder} needs model.onnx and meta.json"])
    try:
        meta = json.loads(meta_path.read_text())
    except ValueError as error:
        return _report([f"{meta_path}: {error}"])
    ident = str(meta.get("id") or "").strip()
    if not ident or "/" in ident or ident.startswith("."):
        return _report([f"{meta_path}: no usable id"])
    target = voice_root() / "wakewords" / ident
    target.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(model, target / "model.onnx")
    shutil.copyfile(meta_path, target / "meta.json")
    print(
        f"omikomorebi-wire: installed {ident} in {target} "
        f"(threshold {meta.get('recommended_threshold', '?')})",
        file=sys.stderr,
    )
    return 0


def wakeword_list() -> int:
    root = voice_root() / "wakewords"
    for meta_path in sorted(root.glob("*/meta.json")):
        try:
            meta = json.loads(meta_path.read_text())
        except ValueError:
            continue
        metrics = (meta.get("metrics") or {})
        print(
            f"{meta_path.parent.name:12} {str(meta.get('label') or ''):12} "
            f"threshold={meta.get('recommended_threshold', '?')} "
            f"recall={metrics.get('recall', '?')} "
            f"fa/h={metrics.get('fa_per_hour', '?')}"
        )
    return 0


def _report(problems: list[str]) -> int:
    """Print the problems for the terminal the verb was typed in.

    The voice, Pocket and wake-word verbs only ever run from a terminal (the
    cards say "run … in a terminal"), so stderr is where the user looks. They
    must not raise the service notification: its title would be wrong, and
    it would use up the once-per-login marker that a real wiring failure
    later in the session needs.
    """
    for problem in problems:
        print(f"omikomorebi-wire: {problem}", file=sys.stderr)
    return 1 if problems else 0


def _report_wiring(
    problems: list[str], summary: str = "Omikomorebi could not start its service"
) -> int:
    """`auto`/`on`/`off`: also notify, because the shell runs them unseen."""
    code = _report(problems)
    if problems:
        _warn_once(summary, problems[0])
    return code


def _warn_once(summary: str, detail: str) -> None:
    marker = warned_marker()
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        if marker.exists():
            return
        marker.write_text(detail + "\n")
    except OSError:
        pass
    if shutil.which("omarchy-notification-send"):
        subprocess.run(
            ["omarchy-notification-send", "-u", "normal", summary,
             detail + " — run omikomorebi-wire status"],
            capture_output=True,
            text=True,
        )


def polkit_status() -> dict:
    """Where the action file stands, and whether `pkcheck` is there to use it."""
    return polkit.status()


def polkit_install() -> int:
    """Install the polkit action (root-owned, so `sudo` asks the user).

    The plugin cannot write `/usr/share`, and it must not quietly raise its own
    privileges: the install is one explicit command the user runs, and the
    daemon refuses every approval until it has been run.
    """
    if polkit.installed() and polkit.current():
        print(f"polkit action already installed: {polkit.policy_path()}")
        return 0
    if not polkit.SOURCE.is_file():
        print(f"omikomorebi-wire: the action file is missing: {polkit.SOURCE}",
              file=sys.stderr)
        return 1
    result = run(["sudo", "install", "-Dm644", str(polkit.SOURCE),
                  str(polkit.policy_path())])
    if result.returncode != 0:
        print(f"omikomorebi-wire: cannot install the polkit action: "
              f"{_first_line(result)}", file=sys.stderr)
        return 1
    print(f"polkit action installed: {polkit.policy_path()}")
    return 0


def polkit_remove() -> int:
    if not polkit.installed():
        print("polkit action is not installed")
        return 0
    result = run(["sudo", "rm", "-f", str(polkit.policy_path())])
    if result.returncode != 0:
        print(f"omikomorebi-wire: cannot remove the polkit action: "
              f"{_first_line(result)}", file=sys.stderr)
        return 1
    print(f"polkit action removed: {polkit.policy_path()}")
    return 0


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    command = args[0] if args else "auto"
    if command == "auto":
        return auto()
    if command == "on":
        return on()
    if command == "off":
        return off()
    if command == "uninstall":
        return uninstall()
    if command == "start":
        return start()
    if command == "polkit":
        action = args[1] if len(args) > 1 else "status"
        if action == "install":
            return polkit_install()
        if action == "remove":
            return polkit_remove()
        if action != "status":
            print(f"omikomorebi-wire: unknown polkit action {action!r}", file=sys.stderr)
            return 2
        info = polkit_status()
        if "--json" in args:
            print(json.dumps(info))
        else:
            print(f"action:  {info['action']}")
            print(f"policy:  {info['policy']}"
                  + ("" if info["installed"] else "  (not installed)"))
            print(f"gdbus:   {info['gdbus'] or 'missing'}")
        return 0
    if command == "status":
        info = status()
        if "--json" in args:
            print(json.dumps(info))
        else:
            print(f"service: {info['service']} (enabled={info['enabled']}, "
                  f"active={info['active']})")
            print(f"unit:    {info['unit']}"
                  + (" (linked)" if info["unitLinked"] else "")
                  + (" (your own copy)" if info["unitManual"] else ""))
            print(f"ctl:     {info['ctl']}"
                  + (f" -> {info['ctlTarget']}" if info["ctlTarget"] else ""))
            print(f"wire:    {info['wire']}"
                  + (f" -> {info['wireTarget']}" if info["wireTarget"] else ""))
        return 0
    if command == "voice":
        action = args[1] if len(args) > 1 else "status"
        if action == "pocket":
            sub = args[2] if len(args) > 2 else "status"
            if sub == "status":
                info = pocket_status()
                if "--json" in args:
                    print(json.dumps(info))
                else:
                    print(f"root:   {info['root']}")
                    print(f"model:  {info['model']}"
                          + (f" ({info['modelSize'] / 1e6:.0f} MB)" if info["modelSize"] else ""))
                    print(f"config: {info['config']}")
                    print(f"worker: {'installed' if info['worker'] else 'missing'}")
                    print("voices: " + ", ".join(info["voices"]))
                return 0
            if sub == "setup":
                from_dir = ""
                if "--from-dir" in args:
                    index = args.index("--from-dir")
                    if index + 1 < len(args):
                        from_dir = args[index + 1]
                mirror = ""
                if "--mirror" in args:
                    index = args.index("--mirror")
                    if index + 1 < len(args):
                        mirror = args[index + 1]
                return pocket_setup(
                    from_dir=from_dir,
                    mirror=mirror,
                    smoke="--no-smoke" not in args,
                )
            if sub == "verify":
                return pocket_verify()
            if sub == "remove":
                return pocket_remove()
            print(
                "usage: omikomorebi-wire voice pocket "
                "[status [--json]|setup [--from-dir DIR] [--mirror URL] "
                "[--no-smoke]|verify|remove]",
                file=sys.stderr,
            )
            return 2
        if action == "status":
            info = voice_status()
            if "--json" in args:
                print(json.dumps(info))
            else:
                print(f"root:   {info['root']}")
                print(f"venv:   {info['pythonVersion'] or 'missing'}")
                print(f"worker: {'installed' if info['worker'] else 'missing'}")
                print(
                    f"model:  {info['model']}"
                    + (f" ({info['modelSize'] / 1e6:.0f} MB)" if info["modelSize"] else "")
                    + (f" [{info['quantization']}]" if info["quantization"] else "")
                )
                print(
                    f"voices: {len(info['voiceNames'])}"
                    + (f" ({info['voicesSize'] / 1e6:.0f} MB)" if info["voicesSize"] else "")
                )
                if info["voiceNames"]:
                    print("        " + ", ".join(info["voiceNames"]))
            return 0
        if action == "setup":
            quant = "fp32"
            if "--quant" in args:
                index = args.index("--quant")
                if index + 1 < len(args):
                    quant = args[index + 1]
            from_dir = ""
            if "--from-dir" in args:
                index = args.index("--from-dir")
                if index + 1 < len(args):
                    from_dir = args[index + 1]
            mirror = ""
            if "--mirror" in args:
                index = args.index("--mirror")
                if index + 1 < len(args):
                    mirror = args[index + 1]
            return voice_setup(
                quant,
                from_dir=from_dir,
                mirror=mirror,
                upgrade="--upgrade" in args,
                smoke="--no-smoke" not in args,
            )
        if action == "verify":
            return voice_verify()
        if action == "remove":
            return voice_remove()
        print(
            "usage: omikomorebi-wire voice [status [--json]|setup "
            "[--quant fp32|fp16|int8] [--from-dir DIR] [--mirror URL] [--upgrade]|"
            "pocket [status|setup|verify|remove]|verify|remove]",
            file=sys.stderr,
        )
        return 2
    if command == "wakeword":
        action = args[1] if len(args) > 1 else "list"
        if action == "install":
            if len(args) < 3:
                print("usage: omikomorebi-wire wakeword install <dir>", file=sys.stderr)
                return 2
            return wakeword_install(args[2])
        if action == "list":
            return wakeword_list()
        print(
            "usage: omikomorebi-wire wakeword [install <dir>|list]",
            file=sys.stderr,
        )
        return 2
    print(
        "usage: omikomorebi-wire [auto|on|off|uninstall|status [--json]|voice ...|wakeword ...]",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
