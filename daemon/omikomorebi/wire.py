"""First-load wiring: the user service and the CLI link.

Omarchy plugins have no installer step. The shell mounts this plugin, the
overlay runs `omikomorebi-wire auto`, and this makes the plugin whole:

  * `~/.local/bin/omikomorebi-ctl` -> the plugin's own CLI, so the documented
    keybinding works without a PATH edit.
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
size + sha256, and a smoke synthesis. Nothing is ever installed into the
plugin folder or the system Python.

Failures are reported to the shell log and, once per login session, as a
desktop notification with the one command that fixes them.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

# daemon/omikomorebi/wire.py -> the plugin folder.
PLUGIN = Path(__file__).resolve().parents[2]
UNIT = PLUGIN / "systemd" / "omikomorebi.service"
CTL = PLUGIN / "bin" / "omikomorebi-ctl"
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


def ensure_ctl_link() -> str | None:
    """Point `omikomorebi-ctl` at this plugin; never replace a real file."""
    link = ctl_link()
    if link.is_symlink():
        target = Path(os.readlink(link))
        if target == CTL:
            return None
        # A link we made earlier can dangle after the plugin moved. Only
        # relink when the dead target is ours; someone else's link is theirs.
        if not target.exists() and str(target).startswith(str(PLUGIN)):
            link.unlink()
            link.symlink_to(CTL)
            return None
        return f"{link} points at {target}; leaving it alone"
    if link.exists():
        return f"{link} is a real file; leaving it alone"
    try:
        link.parent.mkdir(parents=True, exist_ok=True)
        link.symlink_to(CTL)
    except OSError as error:
        return f"cannot link {link}: {error}"
    return None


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
    "wake_worker.py": VOICE_TOOLS / "wake" / "wakeword" / "wake_worker.py",
}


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
    tmp = voice_manifest_path().with_suffix(".tmp")
    tmp.write_text(json.dumps(manifest, indent=2) + "\n")
    os.replace(tmp, voice_manifest_path())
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


# -------------------------------------------------------------------- the verbs


def _installed_unit() -> bool:
    return user_unit().exists() or user_unit().is_symlink()


def auto() -> int:
    """Make the plugin whole, unless the user asked the service to stay off."""
    problems = []
    problem = ensure_ctl_link()
    if problem:
        problems.append(problem)
    if not off_marker().exists():
        problem = ensure_unit()
        if problem:
            problems.append(problem)
    return _report(problems)


def on() -> int:
    try:
        off_marker().unlink()
    except FileNotFoundError:
        pass
    except OSError as error:
        return _report([f"cannot clear the off marker: {error}"])
    return auto()


def off() -> int:
    marker = off_marker()
    try:
        marker.parent.mkdir(parents=True, exist_ok=True)
        marker.write_text("The user asked the service not to start.\n")
    except OSError as error:
        return _report([f"cannot record the off marker: {error}"])
    problems = []
    problem = ensure_ctl_link()
    if problem:
        problems.append(problem)
    if _installed_unit():
        stopped = _systemctl("disable", "--now", SERVICE)
        if stopped.returncode != 0:
            problems.append(f"cannot stop the service: {_first_line(stopped)}")
    return _report(problems)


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
    for problem in problems:
        print(f"omikomorebi-wire: {problem}", file=sys.stderr)
    if problems:
        _warn_once("Omikomorebi could not start its service", problems[0])
        return 1
    return 0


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


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:])
    command = args[0] if args else "auto"
    if command == "auto":
        return auto()
    if command == "on":
        return on()
    if command == "off":
        return off()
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
        return 0
    if command == "voice":
        action = args[1] if len(args) > 1 else "status"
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
            "verify|remove]",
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
        "usage: omikomorebi-wire [auto|on|off|status [--json]|voice ...|wakeword ...]",
        file=sys.stderr,
    )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
