"""Omi's own chat session.

Two backends share one contract: OpenCode gets a dedicated session in Omi's
workspace (through its service API), and every other agent runs headlessly in
that same folder while the daemon keeps the transcript. Switching agents
starts a fresh conversation; reset forgets the session.
"""

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from omikomorebi import config
from omikomorebi.agent import agentchat, agents
from omikomorebi.server import socket_path as server_socket_path


@pytest.fixture(autouse=True)
def fake_omarchy(monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(agents, "installed", lambda agent_id: True)
    agentchat._BUSY.clear()
    agentchat._PROCS.clear()
    agentchat._CANCEL.clear()
    agentchat._CACHE.update({"session": None, "messages": []})


@pytest.fixture(autouse=True)
def agents_menu(menu):
    """A roster for every chat test: the live machine's menu is the shell's,
    not a list of agents, so nothing here may depend on it. Codex and Muse
    (the only two agents that do not take stdin) come from the user overlay."""
    overlay = agents.overlay_path()
    overlay.parent.mkdir(parents=True, exist_ok=True)
    overlay.write_text(json.dumps({"version": 1, "agents": [
        {"id": "codex", "name": "Codex", "command": ["codex", "exec", "{prompt}"]},
        {"id": "muse", "name": "Muse Code",
         "command": ["muse", "exec", "--prompt-file", "{prompt_file}"]},
    ]}))
    return menu


@pytest.fixture
def workspace(tmp_path):
    path = tmp_path / "agent"
    config.update({"agent": "", "agent_dir": str(path)})
    return path


def _wait_idle(agent_id, timeout=3.0):
    deadline = time.time() + timeout
    while agentchat._BUSY.get(agent_id) and time.time() < deadline:
        time.sleep(0.01)


class FakeOpencode:
    """Just enough of opencode's service API for the session lifecycle."""

    def __init__(self):
        self.calls = []
        self.sessions = {}

    def __call__(self, path, payload=None):
        self.calls.append((path, payload))
        if path == "/api/session" and isinstance(payload, dict):
            session_id = "ses_omi"
            self.sessions[session_id] = {
                "id": session_id,
                "title": payload.get("title"),
                "location": payload.get("location"),
                "time": {"busy": 0, "idle": 1},
            }
            return {"data": self.sessions[session_id]}
        if path.startswith("/api/session/") and path.endswith("/message?limit=200&order=desc"):
            return {"data": [{"id": "m1", "type": "user", "text": "hi"}]}
        if path.startswith("/api/session/") and "/message" in path:
            return {"data": [{"id": "m1", "type": "user", "text": "hi"}]}
        if path.startswith("/api/session/") and path.endswith("/prompt"):
            return {"data": {}}
        if path.startswith("/api/session/"):
            session_id = path.rsplit("/", 1)[-1]
            return {"data": self.sessions.get(session_id)}
        raise AssertionError("unexpected opencode call: " + path)


# ------------------------------------------------------------------ opencode


def test_opencode_creates_omi_its_own_session_in_the_workspace(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)

    reply = agentchat.history(30, True)

    assert reply["ok"] is True
    assert reply["session"]["title"] == "Omi"
    create = [call for call in client.calls if call[0] == "/api/session"]
    assert create[0][1] == {
        "title": "Omi",
        "location": {"directory": str(workspace)},
    }
    state = json.loads(agentchat._state_path().read_text())
    assert state["agent"] == "opencode"
    assert state["session"] == "ses_omi"


def test_the_transcript_is_private(workspace):
    """chat.json keeps every user turn verbatim: 0600 in a 0700 folder."""
    agentchat._save({"agent": "", "session": "", "messages": [{"role": "user", "text": "hi"}]})
    path = agentchat._state_path()
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700
    assert [p.name for p in path.parent.iterdir()] == ["chat.json"]


def test_opencode_reuses_the_remembered_session(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)

    agentchat.history(30, True)
    agentchat.send("hello again")

    creates = [call for call in client.calls if call[0] == "/api/session"]
    prompts = [call for call in client.calls if call[0].endswith("/prompt")]
    assert len(creates) == 1  # the second call reused it
    assert len(prompts) == 1
    assert prompts[0][0] == "/api/session/ses_omi/prompt"
    # The first turn carries the inline contract.
    assert prompts[0][1]["text"].endswith("hello again")
    assert agentchat.PROTOCOL_START in prompts[0][1]["text"]


def test_opencode_moves_the_session_when_the_workspace_changes(workspace, monkeypatch, tmp_path):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)
    agentchat.history(30, True)

    moved = tmp_path / "elsewhere"
    config.update({"agent_dir": str(moved)})
    agentchat.history(30, True)

    moves = [call for call in client.calls if call[0].endswith("/move")]
    assert moves == [("/api/session/ses_omi/move", {"directory": str(moved)})]


def test_reset_forgets_the_session_pointer(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)
    agentchat.history(30, True)

    assert agentchat.reset()["ok"] is True
    state = json.loads(agentchat._state_path().read_text())
    assert state["session"] == ""

    agentchat.history(30, True)
    creates = [call for call in client.calls if call[0] == "/api/session"]
    assert len(creates) == 2  # a fresh session after the reset


# ------------------------------------------------------------------ headless


class Finished:
    def __init__(self, stdout="", stderr="", returncode=0):
        self.stdout = stdout
        self.stderr = stderr
        self.returncode = returncode


def test_headless_agent_runs_in_the_workspace_and_keeps_the_transcript(
    workspace, menu, monkeypatch
):
    config.update({"agent": "pi"})
    seen = {}

    def run(argv, cwd=None, *args, **kwargs):
        seen["argv"] = argv
        seen["cwd"] = cwd
        seen["stdin"] = kwargs.get("stdin_text")
        return Finished(stdout="hello from pi\n")

    monkeypatch.setattr(agentchat, "_run_command", run)

    assert agentchat.send("hi pi")["ok"] is True
    _wait_idle("pi")

    assert seen["argv"] == ["pi", "-p"]
    assert seen["stdin"].endswith("hi pi")
    assert agentchat.PROTOCOL_START in seen["stdin"]
    assert seen["cwd"] == str(workspace)
    history = agentchat.history(30, True)
    assert history["session"]["agent"] == "Pi"
    assert [(m["role"], m["text"]) for m in history["messages"]] == [
        ("user", "hi pi"),
        ("assistant", "hello from pi"),
    ]


def test_the_transcript_stores_the_users_words_not_the_contract(workspace, menu, monkeypatch):
    config.update({"agent": "claude"})
    prompts = []

    def run(argv, cwd=None, *args, **kwargs):
        prompts.append(kwargs.get("stdin_text") or "")
        return Finished(stdout="answer\n")

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("first")
    _wait_idle("claude")
    agentchat.send("second")
    _wait_idle("claude")

    stored = json.loads(agentchat._state_path().read_text())["messages"]
    assert [m["text"] for m in stored if m["role"] == "user"] == ["first", "second"]
    assert agentchat.PROTOCOL_START not in agentchat._state_path().read_text()
    # The agent still gets the contract on every headless turn, once.
    for prompt in prompts:
        assert prompt.count(agentchat.PROTOCOL_START) == 1
        assert prompt.index(agentchat.PROTOCOL_START) > prompt.find("User: first")


def test_an_old_transcript_with_the_contract_still_reads_clean(workspace, menu, monkeypatch):
    # chat.json written before the contract left the transcript.
    config.update({"agent": "claude"})
    agentchat._save({
        "agent": "claude", "session": "", "instructed": "",
        "messages": [
            {"role": "user", "text": agentchat._with_protocol("old question"), "id": "m1"},
            {"role": "assistant", "text": "old answer", "id": "m2"},
        ],
    })
    prompts = []
    monkeypatch.setattr(
        agentchat, "_run_command",
        lambda argv, cwd=None, *a, **kw: prompts.append(kw.get("stdin_text")) or Finished(stdout="ok\n"),
    )
    agentchat.send("new")
    _wait_idle("claude")

    assert "User: old question" in prompts[0]
    assert prompts[0].count(agentchat.PROTOCOL_START) == 1
    texts = [m["text"] for m in agentchat.history(30, True)["messages"]]
    assert texts == ["old question", "old answer", "new", "ok"]


def test_headless_context_replays_the_recent_turns(workspace, menu, monkeypatch):
    config.update({"agent": "claude"})
    prompts = []

    def run(argv, cwd=None, *args, **kwargs):
        prompts.append(kwargs.get("stdin_text") or "")
        return Finished(stdout="answer\n")

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("first")
    _wait_idle("claude")
    agentchat.send("second")
    _wait_idle("claude")

    assert "User: first" in prompts[-1]
    assert "Assistant: answer" in prompts[-1]
    assert prompts[-1].endswith("second")


def test_the_prompt_reaches_an_agent_that_only_takes_a_file(workspace, menu, monkeypatch):
    config.update({"agent": "muse"})
    seen = {}

    def run(argv, cwd=None, *args, **kwargs):
        path = Path(argv[-1])
        seen["argv"] = argv
        seen["stdin"] = kwargs.get("stdin_text")
        seen["text"] = path.read_text()
        seen["mode"] = oct(path.stat().st_mode)[-3:]
        return Finished(stdout="hi muse\n")

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("say ok")
    _wait_idle("muse")

    history = agentchat.history(30, True)
    assert history["messages"][-1]["text"] == "hi muse"
    assert seen["argv"][:2] == ["muse", "exec"]
    assert seen["argv"][2] == "--prompt-file"
    assert seen["stdin"] is None
    assert seen["text"].endswith("say ok")
    assert seen["mode"] == "600"
    assert not Path(seen["argv"][-1]).exists()  # the private file is cleaned up


def test_bypass_flags_need_an_explicit_opt_out(workspace, menu, monkeypatch):
    config.update({"agent": "claude"})
    seen = _capture_headless(monkeypatch)
    # Ask before acting: no bypass flag, and the prompts go to Omi's card.
    assert seen[:3] == ["claude", "-p", "--no-session-persistence"]
    assert seen[seen.index("--permission-prompt-tool") + 1] == agentchat.APPROVE_TOOL
    assert "--permission-mode" not in seen

    config.update({"agent_ask": False})
    assert _capture_headless(monkeypatch) == [
        "claude", "-p", "--no-session-persistence", "--permission-mode", "auto"
    ]


def test_claude_gets_omis_approval_tool_only_while_asking(workspace, menu, monkeypatch):
    config.update({"agent": "claude"})
    argv = _capture_headless(monkeypatch)
    servers = json.loads(argv[argv.index("--mcp-config") + 1])["mcpServers"]
    server = servers["omikomorebi"]
    assert server["args"][0] == str(agentchat.APPROVE_SCRIPT)
    assert Path(server["args"][0]).is_file()
    assert server["args"][1:3] == ["--socket", str(server_socket_path())]
    # A token per run: a request from another process of the same user
    # cannot attach itself to Omi's turn.
    assert server["args"][3] == "--token"
    assert len(server["args"][4]) == 32

    config.update({"agent_ask": False})
    assert "--permission-prompt-tool" not in _capture_headless(monkeypatch)


def test_other_headless_agents_get_no_approval_tool(workspace, menu, monkeypatch):
    config.update({"agent": "codex"})
    assert "--permission-prompt-tool" not in _capture_headless(monkeypatch)


def _hold_a_claude_run(monkeypatch):
    """A fake running claude turn: request_permission needs one to ask."""
    monkeypatch.setitem(agentchat._PROCS, "claude", object())
    config.update({"agent": "claude"})


def _ask_in_background(tool, tool_input, **kwargs):
    out = []
    thread = threading.Thread(
        target=lambda: out.append(agentchat.request_permission(tool, tool_input, **kwargs))
    )
    thread.start()
    deadline = time.time() + 2
    while not agentchat._PENDING and time.time() < deadline and thread.is_alive():
        time.sleep(0.01)
    return thread, out


def test_a_claude_request_shows_on_the_card_and_once_allows_it(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    thread, out = _ask_in_background("Bash", {"command": "touch hello.txt"})

    rows = agentchat.history(30, True)["permissions"]
    assert [(row["title"], row["detail"]) for row in rows] == [
        ("Run a command", "command: touch hello.txt")
    ]

    reply = agentchat.reply_permission(rows[0]["id"], "once")
    thread.join(2)
    assert reply["ok"] is True
    # The answered row leaves the reply's own list, not only the next poll's.
    assert reply["permissions"] == []
    assert out == [{"behavior": "allow", "updatedInput": {"command": "touch hello.txt"}}]
    assert agentchat.history(30, True)["permissions"] == []


def test_reject_and_silence_deny(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    thread, out = _ask_in_background("Write", {"file_path": "/tmp/x", "content": "y"})
    request_id = agentchat.history(30, True)["permissions"][0]["id"]
    agentchat.reply_permission(request_id, "reject")
    thread.join(2)
    assert out[0]["behavior"] == "deny"

    assert agentchat.request_permission("Write", {"file_path": "/tmp/x"}, timeout=0.05) == {
        "behavior": "deny", "message": "the user did not answer in time",
    }


def test_always_allows_the_same_command_again_until_reset(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    thread, _ = _ask_in_background("Bash", {"command": "ls"})
    agentchat.reply_permission(agentchat.history(30, True)["permissions"][0]["id"], "always")
    thread.join(2)

    assert agentchat.request_permission("Bash", {"command": "ls"}, timeout=0.05)["behavior"] == "allow"
    # Another command is another question.
    assert agentchat.request_permission("Bash", {"command": "rm -rf x"}, timeout=0.05)["behavior"] == "deny"

    agentchat.reset()
    assert agentchat.request_permission("Bash", {"command": "ls"}, timeout=0.05)["behavior"] == "deny"


def test_no_run_means_no_card(workspace, menu):
    config.update({"agent": "claude"})
    assert agentchat.request_permission("Bash", {"command": "ls"}, timeout=5)["behavior"] == "deny"
    assert agentchat._PENDING == {}


def test_stopping_the_run_denies_its_open_request(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    monkeypatch.setattr(agentchat, "_stop_process", lambda process, grace=0.3: None)
    thread, out = _ask_in_background("Bash", {"command": "sleep 100"})
    agentchat.interrupt()
    thread.join(2)
    assert out[0]["behavior"] == "deny"


def test_the_watcher_sees_a_claude_request(workspace, menu, monkeypatch):
    # The bar cue, the bubble hold and the notification read this probe:
    # a Claude request must be in it, not only OpenCode's.
    _hold_a_claude_run(monkeypatch)
    thread, _ = _ask_in_background("Bash", {"command": "ls"})
    info = agentchat.watch()
    assert info["ok"] is True
    assert [row["title"] for row in info["permissions"]] == ["Run a command"]
    agentchat.reply_permission(info["permissions"][0]["id"], "once")
    thread.join(2)
    assert agentchat.watch()["permissions"] == []


def test_a_second_answer_to_a_real_request_resolves_quietly(workspace, menu, monkeypatch):
    # Timed out or settled, the request is answered; a click that lands after
    # is still a click, not a failure.
    _hold_a_claude_run(monkeypatch)
    thread, _ = _ask_in_background("Bash", {"command": "ls"})
    request_id = agentchat.history(30, True)["permissions"][0]["id"]
    agentchat.reply_permission(request_id, "once")
    thread.join(2)
    reply = agentchat.reply_permission(request_id, "once")
    assert reply["ok"] is True and reply["resolved"] is True
    assert reply["permissions"] == []


def test_an_id_the_daemon_never_issued_is_refused(workspace, menu):
    # A decision names a request the daemon issued; a made-up id is not a
    # stale click, and must not count as an answer.
    reply = agentchat.reply_permission("omi" + "0" * 16, "once")
    assert reply["ok"] is False
    assert "unknown permission request" in reply["error"]


def test_an_answered_request_is_not_listed_as_pending(workspace, menu):
    # The waiting thread drops the entry in its `finally`, which can run after
    # reply_permission has already built its answer: an entry whose event is
    # set is answered, and an answered request is not pending.
    config.update({"agent": "claude"})
    request_id = "omi" + "0" * 16
    entry = {"agent": "claude", "tool": "Write", "input": {},
             "title": "Write a file", "detail": "/tmp/x",
             "event": threading.Event(), "decision": "once"}
    entry["event"].set()
    with agentchat._LOCK:
        agentchat._PENDING[request_id] = entry
    try:
        assert agentchat._local_permissions("claude") == []
        assert agentchat.history(30, True)["permissions"] == []
    finally:
        with agentchat._LOCK:
            agentchat._PENDING.pop(request_id, None)


def _slow_child(seconds: float) -> list[str]:
    return [sys.executable, "-c",
            f"import time; time.sleep({seconds}); print('done')"]


def test_a_wait_for_the_user_extends_the_run(workspace):
    # The limit covers the agent's work, not the time the user takes to
    # answer a permission card: granted seconds push the deadline back.
    result = agentchat._run_command(_slow_child(0.4), ".", 0.2, extra=lambda: 0.6)
    assert "done" in result.stdout


def test_a_run_without_an_answer_is_stopped_at_the_limit(workspace):
    with pytest.raises(subprocess.TimeoutExpired):
        agentchat._run_command(_slow_child(30), ".", 0.2)


def test_the_answer_wait_is_recorded_for_its_run(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    thread, _ = _ask_in_background("Write", {"file_path": "/tmp/x"})
    request_id = agentchat.history(30, True)["permissions"][0]["id"]
    time.sleep(0.05)
    agentchat.reply_permission(request_id, "once")
    thread.join(2)
    assert agentchat._WAITED.get("claude", 0.0) >= 0.05


def test_a_request_must_carry_its_runs_token(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    monkeypatch.setitem(agentchat._RUN_TOKEN, "claude", "run-token")
    # Another process of the same user has no token: no card, and a denial.
    assert agentchat.request_permission("Bash", {"command": "ls"}, timeout=2) == {
        "behavior": "deny", "message": "no companion turn is running",
    }

    thread, out = _ask_in_background("Bash", {"command": "ls"}, token="run-token")
    rows = agentchat.history(30, True)["permissions"]
    assert [row["detail"] for row in rows] == ["command: ls"]
    agentchat.reply_permission(rows[0]["id"], "once")
    thread.join(2)
    assert out[0]["behavior"] == "allow"


def test_the_card_shows_every_argument_and_names_what_it_hides():
    # A marketplace review called this out: the card showed one field, so a
    # Write showed the path and hid the content it would write.
    title, detail = agentchat._describe(
        "Write", {"file_path": "/tmp/x", "content": "hello", "timeout": 1000}
    )
    assert title == "Write a file"
    assert "file_path: /tmp/x" in detail.splitlines()
    assert "content: hello" in detail.splitlines()
    assert detail.splitlines()[-1] == "… 1 more argument not shown"


def test_a_long_argument_is_cut_with_a_marker():
    _, detail = agentchat._describe("Bash", {"command": "echo " + "x" * 2000})
    assert detail.startswith("command: echo ")
    assert detail.endswith(" …")
    assert len(detail) <= agentchat.DETAIL_LIMIT


def test_always_pins_the_tools_target_not_the_whole_tool():
    one = agentchat._always_key("Write", {"file_path": "/a", "content": "one"})
    two = agentchat._always_key("Write", {"file_path": "/b", "content": "one"})
    same_file = agentchat._always_key("Write", {"file_path": "/a", "content": "two"})
    assert one != two
    assert one == same_file
    assert agentchat._always_key("Bash", {"command": "ls"}) != agentchat._always_key(
        "Bash", {"command": "rm x"}
    )


def test_always_without_a_target_pins_the_exact_request():
    one = agentchat._always_key("Task", {"prompt": "do a"})
    assert one != agentchat._always_key("Task", {"prompt": "do b"})
    assert one == agentchat._always_key("Task", {"prompt": "do a"})


def test_the_card_names_what_always_pins(workspace, menu, monkeypatch):
    _hold_a_claude_run(monkeypatch)
    thread, _ = _ask_in_background("Write", {"file_path": "/tmp/x", "content": "y"})
    rows = agentchat.history(30, True)["permissions"]
    assert rows[0]["scope"] == "this file"
    agentchat.reply_permission(rows[0]["id"], "once")
    thread.join(2)


def _capture_headless(monkeypatch):
    seen = {}

    def run(argv, cwd=None, *args, **kwargs):
        seen["argv"] = argv
        return Finished(stdout="ok\n")

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("hi")
    _wait_idle(agentchat.selected_agent())
    return seen["argv"]


def test_a_second_message_while_the_agent_works_is_refused(workspace, menu, monkeypatch):
    config.update({"agent": "codex"})
    release = threading.Event()

    def run(argv, cwd=None, *args, **kwargs):
        release.wait(2)
        return Finished(stdout="done\n")

    monkeypatch.setattr(agentchat, "_run_command", run)
    assert agentchat.send("one")["ok"] is True
    assert agentchat.send("two")["ok"] is False
    release.set()
    _wait_idle("codex")


def test_a_failed_run_still_answers_with_its_error(workspace, menu, monkeypatch):
    config.update({"agent": "pi"})

    def run(argv, cwd=None, *args, **kwargs):
        return Finished(stderr="boom", returncode=2)

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("hi")
    _wait_idle("pi")

    history = agentchat.history(30, True)
    assert history["messages"][-1]["text"] == "boom"
    # An error is shown as written, not as Markdown.
    assert history["messages"][-1]["plain"] is True


def test_an_answer_is_markdown_and_an_error_is_plain(workspace, menu, monkeypatch):
    config.update({"agent": "pi"})
    replies = iter([
        Finished(stdout="**done**\n"),
        Finished(stderr="cannot read ~/a or ~/b", returncode=1),
        Finished(returncode=3),
    ])
    monkeypatch.setattr(
        agentchat, "_run_command", lambda argv, cwd=None, *a, **k: next(replies)
    )
    for text in ("one", "two", "three"):
        agentchat.send(text)
        _wait_idle("pi")

    answers = [m for m in agentchat.history(30, True)["messages"] if m["role"] == "assistant"]
    assert [(m["text"], m["plain"]) for m in answers] == [
        ("**done**", False),
        ("cannot read ~/a or ~/b", True),
        ("Pi exited with status 3", True),
    ]


def test_switching_agents_starts_a_fresh_transcript(workspace, monkeypatch):
    monkeypatch.setattr(
        agentchat, "_run_command", lambda argv, cwd=None, *args, **k: Finished(stdout="ok\n")
    )
    config.update({"agent": "pi"})
    agentchat.send("hi")
    _wait_idle("pi")
    assert agentchat.history(30)["messages"]

    config.update({"agent": "claude"})
    assert agentchat.history(30)["messages"] == []


# ------------------------------------------------------------------ the edges


def test_an_agent_without_a_headless_mode_says_so(workspace):
    config.update({"agent": "hermes"})
    reply = agentchat.history()
    assert reply["ok"] is False
    assert "terminal" in reply["error"]
    assert "Hermes" in reply["error"]


def test_no_agent_at_all_says_so(workspace, monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "")
    reply = agentchat.send("hello")
    assert reply["ok"] is False
    assert "no agent is set" in reply["error"]


def test_an_unknown_agent_says_so(workspace):
    config.update({"agent": "nope"})
    reply = agentchat.history()
    assert reply["ok"] is False
    assert "unknown agent" in reply["error"]


# --------------------------------------------------------------------- ask


class AskOpencode:
    """Opencode service fake whose second history call carries the reply."""

    def __init__(self):
        self.sent = False

    def __call__(self, path, payload=None):
        if path == "/api/session":
            return {"data": {"id": "ses_omi", "title": "Omi",
                             "time": {"busy": 0, "idle": 1}}}
        if path.endswith("/prompt"):
            self.sent = True
            return {"data": {}}
        if "/message" in path:
            rows = [{"id": "m1", "type": "user", "text": "hello",
                     "time": {"created": 1}}]
            if self.sent:
                rows.append({
                    "id": "m2",
                    "type": "assistant",
                    "content": [{"type": "text", "text": "the answer"}],
                    "time": {"created": 2},
                })
            return {"data": rows}
        if path.startswith("/api/session/"):
            return {"data": {"id": "ses_omi", "title": "Omi",
                             "time": {"busy": 0, "idle": 1}}}
        raise AssertionError("unexpected opencode call: " + path)


def test_opencode_ask_returns_the_new_assistant_turn(workspace, monkeypatch):
    client = AskOpencode()
    monkeypatch.setattr(agentchat, "_request", client)
    monkeypatch.setattr(agentchat, "WAIT_INTERVAL", 0.01)
    reply = agentchat.ask("hello", timeout=2.0)
    assert reply == {
        "ok": True,
        "text": "the answer",
        "sent": True,
        "agent": "opencode",
    }


def test_headless_ask_returns_the_thread_reply(workspace, monkeypatch):
    config.update({"agent": "pi"})
    monkeypatch.setattr(
        agentchat,
        "_run_command",
        lambda argv, cwd=None, *args, **kwargs: Finished(stdout="pi says hi\n"),
    )
    monkeypatch.setattr(agentchat, "WAIT_INTERVAL", 0.01)
    reply = agentchat.ask("hello", timeout=2.0)
    assert reply == {
        "ok": True,
        "text": "pi says hi",
        "sent": True,
        "agent": "pi",
    }


def test_ask_without_an_agent_reports_the_fallback(workspace, monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "")
    reply = agentchat.ask("hello")
    assert reply["ok"] is False
    assert reply["fallback"] is True
    assert "no agent is set" in reply["error"]


def test_ask_times_out(workspace, monkeypatch):
    config.update({"agent": "pi"})
    monkeypatch.setattr(
        agentchat, "_run_command",
        lambda argv, cwd=None, *args, **kwargs: Finished(stdout="late"),
    )
    monkeypatch.setattr(agentchat, "WAIT_INTERVAL", 0.01)
    monkeypatch.setattr(
        agentchat,
        "history",
        lambda limit=30, full=False: {
            "ok": True, "chat": True, "session": {}, "busy": True,
            "messages": [{"role": "user", "text": "hello", "id": "u1"}],
        },
    )
    reply = agentchat.ask("hello", timeout=0.05)
    assert reply["ok"] is False
    assert "too long" in reply["error"]
    _wait_idle("pi")


def test_ask_can_be_cancelled(workspace, monkeypatch):
    config.update({"agent": "pi"})
    monkeypatch.setattr(
        agentchat, "_run_command",
        lambda argv, cwd=None, *args, **kwargs: Finished(stdout="late"),
    )
    monkeypatch.setattr(agentchat, "WAIT_INTERVAL", 0.01)
    monkeypatch.setattr(
        agentchat,
        "history",
        lambda limit=30, full=False: {
            "ok": True, "chat": True, "session": {}, "busy": True,
            "messages": [{"role": "user", "text": "hello", "id": "u1"}],
        },
    )
    reply = agentchat.ask("hello", timeout=2.0, cancel=lambda: True)
    assert reply["error"] == "cancelled"
    _wait_idle("pi")


def test_message_text_shows_the_envelope_detail():
    message = {
        "type": "assistant",
        "content": [{
            "type": "text",
            "text": '{"detail": "the full answer", "bubble": "short"}',
        }],
    }
    assert agentchat._message_text(message) == "the full answer"


def test_its_own_workspace_carries_the_contract(sandbox):
    directory = agentchat.agent_dir()
    assert directory == Path(sandbox) / "share" / "omikomorebi" / "agent"
    for name in agentchat.INSTRUCTION_FILES:
        text = (directory / name).read_text()
        assert text.startswith(agentchat.MANAGED_MARKER)
        assert "Output format" in text


def test_a_managed_file_is_kept_up_to_date(sandbox):
    directory = agentchat.agent_dir()
    (directory / "AGENTS.md").write_text(agentchat.MANAGED_MARKER + "\nstale\n")
    agentchat._ensure_instructions(directory)
    assert (directory / "AGENTS.md").read_text() == agentchat.instructions()


def test_a_user_file_inside_the_workspace_is_left_alone(sandbox):
    directory = agentchat.agent_dir()
    (directory / "CLAUDE.md").write_text("# My notes\n")
    agentchat._ensure_instructions(directory)
    assert (directory / "CLAUDE.md").read_text() == "# My notes\n"
    assert (directory / "AGENTS.md").exists()  # the ones Omi owns are written


def test_a_user_workspace_keeps_its_own_files(workspace):
    directory = agentchat.agent_dir()
    (directory / "AGENTS.md").write_text("# My agent\n")
    agentchat._ensure_instructions(workspace)
    assert (directory / "AGENTS.md").read_text() == "# My agent\n"
    assert not (directory / "CLAUDE.md").exists()
    assert not (directory / "GEMINI.md").exists()


def test_send_instructs_only_the_first_turn_of_a_session(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)
    agentchat.send("first")
    agentchat.send("second")
    prompts = [call for call in client.calls if call[0].endswith("/prompt")]
    assert agentchat.PROTOCOL_START in prompts[0][1]["text"]
    assert prompts[0][1]["text"].endswith("first")
    assert agentchat.PROTOCOL_START not in prompts[1][1]["text"]
    assert prompts[1][1]["text"] == "second"


def test_user_protocol_is_hidden_from_the_panel():
    text = agentchat._with_protocol("hello")
    assert agentchat.PROTOCOL_START in text
    message = {"type": "user", "text": text}
    assert agentchat._message_text(message) == "hello"
    legacy = agentchat.INSTRUCTIONS + "\n\nUser: older style"
    assert agentchat._message_text({"type": "user", "text": legacy}) == "older style"


class EnvelopeOpencode(AskOpencode):
    def __call__(self, path, payload=None):
        if "/message" in path and self.sent:
            return {"data": [
                {"id": "m1", "type": "user", "text": "hello",
                 "time": {"created": 1}},
                {"id": "m2", "type": "assistant",
                 "content": [{"type": "text", "text":
                              '{"detail": "the full answer", "bubble": "short", '
                              '"say": "spoken", "expression": "speaking", '
                              '"mood": "wink"}'}],
                 "time": {"created": 2}},
            ]}
        return super().__call__(path, payload)


def test_opencode_ask_returns_the_raw_envelope_not_the_shaped_detail(
    workspace, monkeypatch
):
    client = EnvelopeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)
    monkeypatch.setattr(agentchat, "WAIT_INTERVAL", 0.01)
    reply = agentchat.ask("hello", timeout=2.0)
    assert reply["ok"] is True
    assert json.loads(reply["text"])["bubble"] == "short"
    history = agentchat.history(30, True)
    assistant = [m for m in history["messages"] if m["role"] == "assistant"][-1]
    assert assistant["text"] == "the full answer"


def test_instructions_template_is_shipped():
    assert agentchat.INSTRUCTIONS_PATH.exists()
    for marker in (
        "Output format",
        "never use the question tool",
        "## Voice",
        "Standing answers",
    ):
        assert marker in agentchat.INSTRUCTIONS


def test_protocol_carries_the_reply_language(workspace):
    config.update({"language": "Français"})
    text = agentchat._with_protocol("hi")
    assert "Always answer in Français" in text


def test_the_agent_name_follows_the_active_character():
    from omikomorebi import config

    assert agentchat.character_name() == "Omi"
    config.update({"avatar": "omi"})
    assert agentchat.character_name() == "Omi"


# ------------------------------------------------------------------- interrupt


def test_interrupt_uses_opencodes_own_stop(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)

    reply = agentchat.interrupt()

    assert reply == {
        "ok": True,
        "chat": True,
        "cancelled": True,
        "session": "ses_omi",
    }
    stops = [call for call in client.calls if call[0].endswith("/interrupt")]
    assert stops == [("/api/session/ses_omi/interrupt", {})]


def test_interrupt_flags_a_headless_run(workspace):
    config.update({"agent": "pi"})

    reply = agentchat.interrupt()

    assert reply == {"ok": True, "chat": True, "cancelled": False}
    assert agentchat._CANCEL["pi"].is_set()


def test_interrupt_stops_a_run_left_over_from_another_agent(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)
    stopped = []
    monkeypatch.setattr(
        agentchat, "_stop_process", lambda process, grace=0.3: stopped.append(process)
    )
    leftover = object()
    agentchat._PROCS["pi"] = leftover

    reply = agentchat.interrupt()

    assert reply["cancelled"] is True
    assert stopped == [leftover]
    assert agentchat._CANCEL["pi"].is_set()


# ------------------------------------------------------------------ permissions


def _with_permissions(client, requests):
    def request(path, payload=None):
        if path.endswith("/permission") and payload is None:
            client.calls.append((path, payload))
            return {"data": requests}
        return client(path, payload)

    return request


def test_history_shapes_pending_permission_requests(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(
        agentchat,
        "_request",
        _with_permissions(client, [{
            "id": "per_1",
            "sessionID": "ses_omi",
            "action": "bash",
            "resources": ["git status", "ls"],
            "message": "Run git status?",
        }]),
    )

    reply = agentchat.history(30, False)

    assert reply["permissions"] == [{
        "id": "per_1",
        "title": "Run git status?",
        "detail": "git status\nls",
    }]


def test_history_without_permissions_is_empty(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)

    assert agentchat.history(30, False)["permissions"] == []


def test_permission_reply_posts_the_decision(workspace, monkeypatch):
    client = FakeOpencode()
    calls = []

    def request(path, payload=None):
        calls.append((path, payload))
        if "/permission/" in path:
            return None
        return client(path, payload)

    monkeypatch.setattr(agentchat, "_request", request)

    reply = agentchat.reply_permission("per_1", "once")

    assert reply["ok"] is True
    assert (
        "/api/session/ses_omi/permission/per_1/reply",
        {"decision": "once"},
    ) in calls


def test_permission_reply_rejects_bad_input(workspace, monkeypatch):
    client = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", client)

    assert agentchat.reply_permission("nope", "once")["ok"] is False
    assert agentchat.reply_permission("per_1", "maybe")["ok"] is False


def test_permissions_are_opencode_only(workspace):
    config.update({"agent": "pi"})

    reply = agentchat.reply_permission("per_1", "once")

    assert reply["ok"] is False
    assert "opencode" in reply["error"]


def test_the_reply_language_is_part_of_the_contract():
    config.update({"language": "Français"})
    text = agentchat.instructions()
    assert "Always answer in Français" in text
    assert "{{language}}" not in text


def test_an_empty_reply_language_matches_the_user():
    config.update({"language": ""})
    text = agentchat.instructions()
    assert "Answer in the user's language" in text


def test_the_contract_names_the_desktop_release():
    # The agent answers questions about this machine: the release it is
    # describing belongs in the contract, so a report carries it.
    text = agentchat.instructions()
    assert "## The desktop" in text
    assert "Omarchy 4.6.0-1" in text
    assert "{{omarchy}}" not in text


def test_a_language_change_reinstructs_the_session(monkeypatch, workspace):
    class FakeOpencode:
        def __init__(self):
            self.prompts = []

        def __call__(self, path, payload=None):
            if path.endswith("/prompt"):
                self.prompts.append(payload["text"])
                return {"data": {}}
            if path == "/api/session":
                return {"data": {"id": "ses_lang", "title": "Omi", "time": {"busy": 0, "idle": 1}}}
            if "message?limit" in path:
                return {"data": []}
            return {"data": {}}

    fake = FakeOpencode()
    monkeypatch.setattr(agentchat, "_request", fake)
    monkeypatch.setattr(agentchat, "_opencode_session", lambda directory: ("ses_lang", {}))
    config.update({"language": "English"})
    agentchat._opencode_send("hello")
    assert agentchat.PROTOCOL_START in fake.prompts[0]
    agentchat._opencode_send("again")
    assert agentchat.PROTOCOL_START not in fake.prompts[1]
    # Switching the language must be seen: the next turn carries the contract.
    config.update({"language": "Français"})
    agentchat._opencode_send("bonjour")
    assert agentchat.PROTOCOL_START in fake.prompts[2]
    assert "Always answer in Français" in fake.prompts[2]


# ------------------------------------------------------------- the permission watch


def test_watch_reports_busy_and_pending(monkeypatch, workspace):
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "opencode")
    monkeypatch.setattr(
        agentchat,
        "_opencode_session",
        lambda directory: ("ses_omi", {"time": {"busy": 5, "idle": 1}}),
    )
    pending = [{"id": "per_1", "title": "run ls", "detail": "bash ls"}]
    monkeypatch.setattr(agentchat, "_permissions", lambda session_id: pending)

    info = agentchat.watch()

    assert info["ok"] is True
    assert info["busy"] is True
    assert info["permissions"] == pending


def test_watch_reports_a_quiet_session(monkeypatch, workspace):
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "opencode")
    monkeypatch.setattr(
        agentchat,
        "_opencode_session",
        lambda directory: ("ses_omi", {"time": {"busy": 1, "idle": 9}}),
    )
    monkeypatch.setattr(agentchat, "_permissions", lambda session_id: [])

    info = agentchat.watch()

    assert info == {"ok": True, "busy": False, "permissions": []}


def test_watch_reports_a_quiet_headless_agent(monkeypatch):
    """Another agent is not refused: it is quiet, and quiet is a state."""
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "claude")
    assert agentchat.watch() == {"ok": True, "busy": False, "permissions": []}


def test_watch_swallows_an_unreachable_service(monkeypatch, workspace):
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "opencode")

    def broken(directory):
        raise RuntimeError("the opencode service is not running")

    monkeypatch.setattr(agentchat, "_opencode_session", broken)
    assert agentchat.watch() == {"ok": False}


def test_watch_needs_no_arming(monkeypatch):
    """The watcher probes unconditionally: a request between polls is still seen."""
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "opencode")
    monkeypatch.setattr(
        agentchat, "_opencode_session", lambda directory: ("ses_omi", {"time": {}})
    )
    monkeypatch.setattr(agentchat, "_permissions", lambda session_id: [])
    assert agentchat.watch() == {"ok": True, "busy": False, "permissions": []}


def test_a_resolved_request_is_not_an_error(monkeypatch, workspace):
    """Clicking a request OpenCode already resolved must not read as a failure.

    The id is gone by the time it is clicked — answered in the TUI, expired,
    or answered twice — and a 404 for it is the *answer*, not an error.
    """
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "opencode")
    monkeypatch.setattr(
        agentchat, "_opencode_session", lambda directory: ("ses_omi", {})
    )

    def client(path, payload=None):
        if path.endswith("/reply"):
            raise RuntimeError(
                'opencode API 404: {"_tag":"PermissionNotFoundError",'
                '"requestID":"per_gone","message":"not found"}'
            )
        return {"data": []}

    monkeypatch.setattr(agentchat, "_request", client)

    reply = agentchat.reply_permission("per_gone", "once")

    assert reply["ok"] is True
    assert reply["resolved"] is True
    assert reply["permissions"] == []


def test_a_reply_carries_the_requests_that_remain(monkeypatch, workspace):
    """The panel must drop a resolved row at once, not on the next poll."""
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "opencode")
    monkeypatch.setattr(
        agentchat, "_opencode_session", lambda directory: ("ses_omi", {})
    )

    def client(path, payload=None):
        if path.endswith("/reply"):
            return {"data": {}}
        return {"data": [{"id": "per_other", "action": "shell", "resources": ["ls"]}]}

    monkeypatch.setattr(agentchat, "_request", client)

    reply = agentchat.reply_permission("per_x", "once")

    assert reply["ok"] is True
    assert [row["id"] for row in reply["permissions"]] == ["per_other"]


def test_watch_reports_a_headless_run(monkeypatch):
    """Headless agents park on nothing, but they do run: busy is the run."""
    monkeypatch.setattr(agentchat, "selected_agent", lambda: "claude")
    agentchat._BUSY["claude"] = True
    try:
        assert agentchat.watch() == {"ok": True, "busy": True, "permissions": []}
    finally:
        agentchat._BUSY["claude"] = False
    assert agentchat.watch() == {"ok": True, "busy": False, "permissions": []}
