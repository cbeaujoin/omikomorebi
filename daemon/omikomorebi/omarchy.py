"""Which Omarchy this desktop runs, and where the plugin shows it.

`omarchy version` prints the installed release (`4.6.0-1`). The plugin does not
gate on it — a partial upgrade can pair a 4.6 shell with a 4.5 helper, and the
surfaces that break us are features, not numbers (`docs/compatibility.md`) — but
it is worth carrying: the About card prints it and the agent's context names it,
so a report says which machine it came from without asking.

Read once per daemon: the answer changes across a restart, not during one, and
a client connect (the hello replay) must not wait on a subprocess twice.
"""

from __future__ import annotations

import subprocess

# `omarchy version` is a shell script; a slow or broken one must not hold the
# hello replay, and an empty answer is a card that simply omits the row.
TIMEOUT = 3.0
_CACHE: str | None = None


def version() -> str:
    """The installed Omarchy release, or "" when it cannot be read."""
    global _CACHE
    if _CACHE is None:
        _CACHE = _read()
    return _CACHE


def _read() -> str:
    try:
        result = subprocess.run(
            ["omarchy", "version"],
            capture_output=True,
            text=True,
            timeout=TIMEOUT,
        )
    except (OSError, subprocess.SubprocessError):
        return ""
    if result.returncode != 0:
        return ""
    for line in (result.stdout or "").splitlines():
        if line.strip():
            return line.strip()[:40]
    return ""


def context() -> str:
    """The desktop block for the agent's instructions, or "" when unknown.

    The agent answers questions about this desktop, so it should know the
    release it is describing: a triage answer that names 4.6 instead of asking
    is a shorter turn, and a bug report carries it.
    """
    found = version()
    if not found:
        return ""
    return (
        "## The desktop\n\n"
        f"This machine runs Omarchy {found}. `omarchy version` prints that "
        "release, and `omarchy commands --all` lists everything the desktop "
        "can do. When the user reports a problem, name the release with it.\n"
    )
