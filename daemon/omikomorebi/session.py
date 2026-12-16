"""The shell that hosts the plugin: what it is, and how its launch names it.

The daemon must not grant the card's privileges to whatever connects and says
`hello`: any process of the user can do that, and the actions behind that role
are the user's own consent (answering a permission request, turning *ask before
acting* off, picking an agent that cannot ask). Labels a client chooses —
a layer namespace, an argv — identify a kind of process, not the shell.

So the identity comes from the launch. `Omikomorebi`'s overlay runs
`omikomorebi-wire` on every shell load, which makes that helper a child of the
shell: it records its own parent — pid and start time — in a private file, and
the daemon grants the overlay role only to the pid in that record, while it is
alive, unchanged (no pid reuse), really a shell, and the only such shell.

A manual `omikomorebi-wire` from a terminal has a terminal as its parent, which
is not a shell, so it leaves the record alone.

This is identification by launch context, and it is as far as a user-space
plugin can go: the daemon and the shell share a uid, so a process that can run
a shell of its own can present the same context. `docs/security.md` says what
that means and what a real privilege boundary would require.
"""

from __future__ import annotations

import json
import os
import time
from pathlib import Path

from . import private

# The pid the overlay named when it ran the helper (see record_launch): a
# detached process is reparented, so the parent pid would be the user manager.
shell_pid = 0

# Where systemd puts the graphical session: the compositor and the children it
# starts. A process an agent or a terminal starts lands in app.slice instead.
SESSION_SLICE = "/session.slice/"
# The shell is a Quickshell running Omarchy's profile; older releases shipped
# it as `omarchy-shell`, which needs no profile argument.
SHELL_EXES = ("quickshell", "omarchy-shell")


def _record_path() -> Path:
    base = os.environ.get("XDG_STATE_HOME") or str(Path.home() / ".local/state")
    return Path(base) / "omikomorebi" / "shell-launch.json"


def exe(pid: int) -> str:
    """The executable name of that pid, or ""."""
    try:
        return os.path.basename(os.readlink(f"/proc/{pid}/exe"))
    except OSError:
        return ""


def args(pid: int) -> list[str]:
    """That pid's command line, or []."""
    try:
        raw = Path(f"/proc/{pid}/cmdline").read_bytes()
    except OSError:
        return []
    return [part for part in raw.decode("utf-8", "replace").split("\0") if part]


def start_time(pid: int) -> int:
    """When that pid started (field 22 of /proc/<pid>/stat), or 0 if it is gone.

    A pid is reused; the start time is what makes "the same process" mean
    something across a shell restart.
    """
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return 0
    try:
        # The comm field is parenthesised and may contain spaces.
        fields = raw[raw.rindex(")") + 2:].split()
        return int(fields[19])
    except (ValueError, IndexError):
        return 0


def in_session(pid: int) -> bool:
    """Whether that process belongs to the graphical session's service."""
    try:
        return SESSION_SLICE in Path(f"/proc/{pid}/cgroup").read_text()
    except OSError:
        return False


def _profile(pid: int) -> bool:
    """Whether that Quickshell runs Omarchy's shell profile."""
    return any(
        "omarchy" in arg and arg.rstrip("/").endswith("/shell")
        for arg in args(pid)
    )


def is_shell(pid: int) -> bool:
    """Whether that pid is (this user's) Omarchy shell, by every process fact."""
    if pid <= 0 or start_time(pid) == 0:
        return False
    name = exe(pid)
    if name not in SHELL_EXES:
        return False
    if name == "quickshell" and not _profile(pid):
        return False
    return in_session(pid)


def candidates() -> frozenset[int]:
    """Every process that could be the shell, read from the process table.

    More than one means two shells (a real one and one launched through the
    compositor, say): the caller refuses rather than picks.
    """
    found: set[int] = set()
    try:
        entries = os.listdir("/proc")
    except OSError:
        return frozenset()
    for entry in entries:
        if not entry.isdigit():
            continue
        pid = int(entry)
        if is_shell(pid):
            found.add(pid)
    return frozenset(found)


def read_launch() -> dict:
    """The recorded launch, or {} when there is none or it is unreadable."""
    try:
        record = json.loads(_record_path().read_text())
    except (OSError, ValueError):
        return {}
    if not isinstance(record, dict):
        return {}
    try:
        return {
            "pid": int(record.get("pid") or 0),
            "started": int(record.get("started") or 0),
        }
    except (TypeError, ValueError):
        return {}


def record_launch(parent: int | None = None) -> dict:
    """Record the shell that launched this helper, if the pid is one.

    `omikomorebi-wire` is run by the overlay on every shell load, and the
    overlay names its own pid (`Quickshell.processId`) because a detached
    helper is reparented to the user manager — the parent pid would be gone.
    A manual run names nothing (or a terminal), which is not a shell, so it
    leaves the record as it was and cannot move the trust.
    """
    pid = int(parent) if parent is not None else int(shell_pid or os.getppid())
    if not is_shell(pid):
        return {}
    started = start_time(pid)
    if not started:
        return {}
    record = {"pid": pid, "started": started, "at": int(time.time())}
    try:
        private.write_text(_record_path(), json.dumps(record) + "\n")
    except OSError as error:
        print(f"omikomorebi: cannot record the shell launch ({error})", flush=True)
        return {}
    return {"pid": pid, "started": started}
