"""The companion workspace's OpenCode permission policy.

OpenCode's default policy allows every action, so an agent run from the chat
panel acts without asking. "Ask before acting" is this project's config:
commands, edits, web access, external directories and subagents wait for the
client (our chat panel, or OpenCode's own TUI) to answer Allow or Deny.

The plugin owns `<agent_dir>/opencode.json` whole: it writes exactly this
document and removes exactly this document. If a different file is already
there, it is left untouched — the user's own config wins, and the setting
simply has no effect. The rules use the V2 names (`permissions`, `shell`);
opencode 1.x's `permission`/`bash` are not supported, like the rest of the
service API this plugin drives.
"""

from __future__ import annotations

import json
from pathlib import Path

NAME = "opencode.json"

# Reads, globs and greps stay allowed: they are how the agent looks around.
# The default `.env` asks remain in OpenCode's base policy.
RULES = [
    {"action": "shell", "resource": "*", "effect": "ask"},
    {"action": "edit", "resource": "*", "effect": "ask"},
    {"action": "webfetch", "resource": "*", "effect": "ask"},
    {"action": "websearch", "resource": "*", "effect": "ask"},
    {"action": "external_directory", "resource": "*", "effect": "ask"},
    {"action": "subagent", "resource": "*", "effect": "ask"},
]


def source() -> str:
    return json.dumps(
        {"$schema": "https://opencode.ai/config.json", "permissions": RULES},
        indent=2,
    ) + "\n"


def apply(directory: Path, ask: bool) -> dict:
    """Write the policy, or remove only the file this module wrote."""
    target = Path(directory) / NAME
    text = source()
    try:
        current = target.read_text() if target.exists() else None
    except OSError as error:
        return {"ok": False, "error": str(error)}

    if ask:
        if current is not None and current != text:
            return {
                "ok": False,
                "error": f"{target} belongs to the user; left untouched",
            }
        if current != text:
            try:
                target.write_text(text)
            except OSError as error:
                return {"ok": False, "error": str(error)}
        return {"ok": True, "policy": "ask", "path": str(target)}

    if current == text:
        try:
            target.unlink()
        except OSError as error:
            return {"ok": False, "error": str(error)}
    return {"ok": True, "policy": "auto", "path": str(target)}
