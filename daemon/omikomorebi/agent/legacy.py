"""The legacy managed `opencode.json`: a frozen tombstone, removed once.

Versions before 1.1.1 wrote a plugin-owned `<agent_dir>/opencode.json` with
all-`ask` permission rules (`agent/policy.py`, deleted in this release). The
approval feature is gone, and without those rules OpenCode acts by default —
so the file is a stale artifact of the old design. This module holds a
byte-exact copy of that document (sha256 pinned in `test_legacy.py`) and
removes it **only** on an exact byte match: a foreign or differing file is
never touched, merged, or rewritten. This is the only code path that ever
deletes a user-visible `opencode.json`.
"""

from __future__ import annotations

import json
from pathlib import Path

NAME = "opencode.json"

# The six ask rules the deleted policy.py wrote, frozen byte-for-byte.
MANAGED_RULES = [
    {"action": "shell", "resource": "*", "effect": "ask"},
    {"action": "edit", "resource": "*", "effect": "ask"},
    {"action": "webfetch", "resource": "*", "effect": "ask"},
    {"action": "websearch", "resource": "*", "effect": "ask"},
    {"action": "external_directory", "resource": "*", "effect": "ask"},
    {"action": "subagent", "resource": "*", "effect": "ask"},
]


def managed_document() -> str:
    """The managed document exactly as the old `policy.source()` wrote it.

    indent=2 JSON plus a trailing newline — 594 bytes, sha256 pinned by the
    tests. Do not reformat: the byte match is the whole safety story.
    """
    document = {
        "$schema": "https://opencode.ai/config.json",
        "permissions": MANAGED_RULES,
    }
    return json.dumps(document, indent=2) + "\n"


def remove_if_managed(path: Path) -> bool:
    """Unlink `path` only when its bytes exactly match the managed document.

    Returns True only when the file existed, matched byte-for-byte, and was
    removed. A missing file is a no-op; a foreign or differing file is left
    untouched — never merged, never rewritten.
    """
    try:
        current = path.read_bytes()
    except OSError:
        # Missing (or unreadable, or a directory): nothing we own here.
        return False
    if current != managed_document().encode("utf-8"):
        return False
    try:
        path.unlink()
    except OSError:
        return False
    return True