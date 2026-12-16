"""The system's authentication agent, which is the approval boundary.

The daemon and the agent run as the same user, so nothing the daemon can read
about a socket peer proves that the user is the one answering: every identity
scheme (peer pid, argv, cgroup, a compositor label, a launch record) was shown
to be replaceable. The only boundary a user plugin can reach is the system's
own: polkit asks the *user* — through the session's authentication agent,
which no same-user process can answer for them — and the daemon accepts the
decision only when polkit says so.

That costs one root-installed action file (the plugin cannot write
`/usr/share`) and a polkit agent in the session. Both are documented, and the
marketplace listing carries `manual-setup` because of it.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

ACTION = "io.github.cbeaujoin.omikomorebi.approve"
POLICY = ACTION + ".policy"
POLICY_DIR = Path("/usr/share/polkit-1/actions")
# daemon/omikomorebi/polkit.py -> the plugin folder.
PLUGIN = Path(__file__).resolve().parents[2]
SOURCE = PLUGIN / "polkit" / POLICY
# `pkcheck --allow-user-interaction` opens the agent's prompt and waits for it.
# The user has the whole prompt to answer in; a timeout here only ends a
# prompt nobody is at, and the answer is a refusal.
TIMEOUT = 300.0


def policy_path() -> Path:
    return POLICY_DIR / POLICY


def installed() -> bool:
    try:
        return policy_path().is_file()
    except OSError:
        return False


def current() -> bool:
    """Whether the installed action is the one this release ships."""
    try:
        return policy_path().read_bytes() == SOURCE.read_bytes()
    except OSError:
        return False


def start_time(pid: int) -> int:
    """That pid's start time (field 22 of /proc/<pid>/stat), or 0."""
    try:
        raw = Path(f"/proc/{pid}/stat").read_text()
    except OSError:
        return 0
    try:
        fields = raw[raw.rindex(")") + 2:].split()
        return int(fields[19])
    except (ValueError, IndexError):
        return 0


def authorize(details: dict | None = None) -> tuple[bool, str]:
    """Ask the system's agent; (allowed, why-not when refused).

    The reply is read from polkit's own result, not from a helper's exit code:
    `pkcheck` returns 0 as soon as a prompt is created, which would read as an
    approval. `gdbus` prints `(is_authorized, is_challenge, details)` and only
    `true` in the first slot is an answer.

    A refusal is final: the caller must not fall back to accepting the decision
    on the socket's word. A missing action, a missing `gdbus`, and an
    unanswered prompt are all refusals with a reason the card can print.
    """
    if not installed():
        return False, ("the polkit action is not installed; run "
                       "`omikomorebi-wire polkit install`")
    if not current():
        # An updated release ships a corrected action (this one is `auth_self`,
        # no cached consent). Accepting whatever file is installed would let an
        # upgraded machine keep authorising on the old policy, so the refusal
        # says what to run.
        return False, ("the installed polkit action is not this version's; run "
                       "`omikomorebi-wire polkit install`")
    found = shutil.which("gdbus") or "/usr/bin/gdbus"
    if not os.path.exists(found):
        return False, "gdbus is not installed"
    pid = os.getpid()
    # No details: polkit refuses them from an unprivileged caller, and the card
    # already shows the request. The subject is this daemon, which lives in the
    # user's session, so the agent prompts there.
    subject = (
        "('unix-process', {'pid': <uint32 %d>, 'start-time': <uint64 %d>})"
        % (pid, start_time(pid))
    )
    argv = [
        found, "call", "--system",
        "--dest", "org.freedesktop.PolicyKit1",
        "--object-path", "/org/freedesktop/PolicyKit1/Authority",
        "--method", "org.freedesktop.PolicyKit1.Authority.CheckAuthorization",
        subject, ACTION, "{}", "1", "",
    ]
    try:
        result = subprocess.run(argv, capture_output=True, text=True, timeout=TIMEOUT)
    except (OSError, subprocess.SubprocessError) as error:
        return False, f"the system could not ask ({error})"
    reply = (result.stdout or "").strip()
    if result.returncode == 0 and reply.startswith("((true"):
        return True, ""
    lines = (result.stderr or reply or "").strip().splitlines()
    return False, (lines[0][:200] if lines else "not authorized")


def status() -> dict:
    return {
        "action": ACTION,
        "installed": installed(),
        "policy": str(policy_path()),
        "source": str(SOURCE),
        "gdbus": shutil.which("gdbus") or "",
    }
