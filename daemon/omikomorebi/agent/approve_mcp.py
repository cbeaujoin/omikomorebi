"""Claude Code's permission prompt, answered on Omi's permission card.

A headless `claude -p` has no terminal to ask in: left alone it denies
every tool call that needs approval. With `--permission-prompt-tool` it
calls an MCP tool instead, and this file is that tool: a stdio MCP server
with one tool, `approve`, that forwards the request to the daemon
(`{"cmd": "approve"}` on its socket) and waits for the user to press
Allow or Deny on the chat card, the same card OpenCode's requests use.

It runs as a script (`python3 approve_mcp.py --socket PATH --token HEX`),
started by Claude, so it imports nothing from the package and stays
stdlib-only. The token is the one Claude's own run registered with the
daemon: a request carrying no token, or another run's, is denied instead of
being answered on Omi's card. The protocol is newline-delimited JSON-RPC 2.0
on stdin/stdout.
"""

from __future__ import annotations

import json
import socket
import sys

SERVER = {"name": "omikomorebi", "version": "1"}
TOOL = {
    "name": "approve",
    "description": "Ask the desktop companion's user to allow or deny a tool call.",
    "inputSchema": {
        "type": "object",
        "properties": {
            "tool_name": {"type": "string"},
            "input": {"type": "object"},
            "tool_use_id": {"type": "string"},
        },
        "required": ["tool_name", "input"],
    },
}
# Longer than the daemon's own wait, so the daemon's "no answer" wins.
SOCKET_TIMEOUT = 600.0


def ask_daemon(path: str, tool: str, tool_input: dict, token: str = "") -> dict:
    """The daemon's decision, already in Claude's allow/deny shape."""
    try:
        with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as conn:
            conn.settimeout(SOCKET_TIMEOUT)
            conn.connect(path)
            line = json.dumps({"cmd": "approve", "tool": tool,
                               "input": tool_input, "token": token})
            conn.sendall(line.encode() + b"\n")
            reply = json.loads(conn.makefile("r", encoding="utf-8").readline() or "{}")
    except (OSError, ValueError) as error:
        return {"behavior": "deny", "message": f"the companion could not ask: {error}"}
    decision = reply.get("decision") if isinstance(reply, dict) else None
    if isinstance(decision, dict) and decision.get("behavior") in {"allow", "deny"}:
        return decision
    return {"behavior": "deny", "message": str((reply or {}).get("error") or "not allowed")}


def answer(message: dict, path: str, token: str = "") -> dict | None:
    """One JSON-RPC request in, its response out (None for a notification)."""
    method = message.get("method")
    rid = message.get("id")
    if rid is None:
        return None
    if method == "initialize":
        params = message.get("params") or {}
        result = {
            "protocolVersion": str(params.get("protocolVersion") or "2025-06-18"),
            "capabilities": {"tools": {}},
            "serverInfo": SERVER,
        }
    elif method == "ping":
        result = {}
    elif method == "tools/list":
        result = {"tools": [TOOL]}
    elif method == "tools/call":
        params = message.get("params") or {}
        args = params.get("arguments") or {}
        if params.get("name") != TOOL["name"]:
            return {"jsonrpc": "2.0", "id": rid,
                    "error": {"code": -32602, "message": "unknown tool"}}
        tool_input = args.get("input") if isinstance(args.get("input"), dict) else {}
        decision = ask_daemon(path, str(args.get("tool_name") or ""), tool_input, token)
        result = {"content": [{"type": "text", "text": json.dumps(decision)}]}
    else:
        return {"jsonrpc": "2.0", "id": rid,
                "error": {"code": -32601, "message": f"unknown method {method!r}"}}
    return {"jsonrpc": "2.0", "id": rid, "result": result}


def main(argv: list[str]) -> int:
    path = argv[argv.index("--socket") + 1] if "--socket" in argv else ""
    token = argv[argv.index("--token") + 1] if "--token" in argv else ""
    for raw in sys.stdin:
        raw = raw.strip()
        if not raw:
            continue
        try:
            message = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(message, dict):
            continue
        response = answer(message, path, token)
        if response is not None:
            sys.stdout.write(json.dumps(response) + "\n")
            sys.stdout.flush()
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
