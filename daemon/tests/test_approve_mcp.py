"""The permission-prompt MCP server Claude starts: JSON-RPC over stdio.

The daemon side is a throwaway unix socket in the sandbox that answers one
`approve` line; the server runs as the script Claude would start.
"""

import json
import socket
import subprocess
import sys
import threading

from omikomorebi.agent import agentchat


def _fake_daemon(path, decision):
    server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    server.bind(str(path))
    server.listen(1)
    seen = []

    def serve():
        conn, _ = server.accept()
        with conn:
            seen.append(json.loads(conn.makefile("r").readline()))
            conn.sendall((json.dumps({"ok": True, "decision": decision}) + "\n").encode())
        server.close()

    threading.Thread(target=serve, daemon=True).start()
    return seen


def _run(requests, sock, token=""):
    lines = "".join(json.dumps(r) + "\n" for r in requests)
    argv = [sys.executable, str(agentchat.APPROVE_SCRIPT), "--socket", str(sock)]
    if token:
        argv += ["--token", token]
    result = subprocess.run(
        argv, input=lines, capture_output=True, text=True, timeout=10,
    )
    return [json.loads(line) for line in result.stdout.splitlines()]


def test_handshake_lists_the_one_tool(tmp_path):
    replies = _run([
        {"jsonrpc": "2.0", "id": 1, "method": "initialize",
         "params": {"protocolVersion": "2025-06-18", "capabilities": {}, "clientInfo": {"name": "t"}}},
        {"jsonrpc": "2.0", "method": "notifications/initialized"},
        {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
        {"jsonrpc": "2.0", "id": 3, "method": "nope"},
    ], tmp_path / "none.sock")
    assert [r["id"] for r in replies] == [1, 2, 3]
    assert replies[0]["result"]["protocolVersion"] == "2025-06-18"
    assert [t["name"] for t in replies[1]["result"]["tools"]] == ["approve"]
    assert replies[2]["error"]["code"] == -32601


def test_a_call_relays_to_the_daemon_and_returns_its_decision(tmp_path):
    sock = tmp_path / "d.sock"
    allow = {"behavior": "allow", "updatedInput": {"command": "ls"}}
    seen = _fake_daemon(sock, allow)
    replies = _run([{
        "jsonrpc": "2.0", "id": 7, "method": "tools/call",
        "params": {"name": "approve", "arguments": {
            "tool_name": "Bash", "input": {"command": "ls"}, "tool_use_id": "t1"}},
    }], sock, token="run-1")
    # The run's token rides with the request: the daemon answers the turn
    # that asked, never a process that merely found the socket.
    assert seen == [{"cmd": "approve", "tool": "Bash",
                     "input": {"command": "ls"}, "token": "run-1"}]
    assert json.loads(replies[0]["result"]["content"][0]["text"]) == allow


def test_no_daemon_means_deny(tmp_path):
    replies = _run([{
        "jsonrpc": "2.0", "id": 1, "method": "tools/call",
        "params": {"name": "approve", "arguments": {"tool_name": "Bash", "input": {}}},
    }], tmp_path / "missing.sock")
    assert json.loads(replies[0]["result"]["content"][0]["text"])["behavior"] == "deny"
