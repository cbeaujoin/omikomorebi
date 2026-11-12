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

Failures are reported to the shell log and, once per login session, as a
desktop notification with the one command that fixes them.
"""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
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
    print("usage: omikomorebi-wire [auto|on|off|status [--json]]", file=sys.stderr)
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
