"""Omi's own chat session.

Two backends share one contract: OpenCode gets a dedicated session in Omi's
workspace (through its service API), and every other agent runs headlessly in
that same folder while the daemon keeps the transcript. Switching agents
starts a fresh conversation; reset forgets the session.
"""

import json
import threading
import time

import pytest

from omikomorebi import config
from omikomorebi.chat import agentchat, agents


@pytest.fixture(autouse=True)
def fake_omarchy(monkeypatch):
    monkeypatch.setattr(agents, "default_agent", lambda: "opencode")
    monkeypatch.setattr(agents, "installed", lambda agent_id: True)
    agentchat._BUSY.clear()
    agentchat._PROCS.clear()
    agentchat._CANCEL.clear()
    agentchat._CACHE.update({"session": None, "messages": []})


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
    assert reply["session"]["title"] == "Ghostmi"
    create = [call for call in client.calls if call[0] == "/api/session"]
    assert create[0][1] == {
        "title": "Ghostmi",
        "location": {"directory": str(workspace)},
    }
    state = json.loads(agentchat._state_path().read_text())
    assert state["agent"] == "opencode"
    assert state["session"] == "ses_omi"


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
    workspace, monkeypatch
):
    config.update({"agent": "pi"})
    seen = {}

    def run(argv, cwd=None, *args, **kwargs):
        seen["argv"] = argv
        seen["cwd"] = cwd
        return Finished(stdout="hello from pi\n")

    monkeypatch.setattr(agentchat, "_run_command", run)

    assert agentchat.send("hi pi")["ok"] is True
    _wait_idle("pi")

    assert seen["argv"][0] == "pi"
    assert seen["argv"][1] == "-p"
    assert seen["argv"][2].endswith("hi pi")
    assert agentchat.PROTOCOL_START in seen["argv"][2]
    assert seen["cwd"] == str(workspace)
    history = agentchat.history(30, True)
    assert history["session"]["agent"] == "Pi"
    assert [(m["role"], m["text"]) for m in history["messages"]] == [
        ("user", "hi pi"),
        ("assistant", "hello from pi"),
    ]


def test_headless_context_replays_the_recent_turns(workspace, monkeypatch):
    config.update({"agent": "claude"})
    prompts = []

    def run(argv, cwd=None, *args, **kwargs):
        prompts.append(argv[-1])
        return Finished(stdout="answer\n")

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("first")
    _wait_idle("claude")
    agentchat.send("second")
    _wait_idle("claude")

    assert "User: first" in prompts[-1]
    assert "Assistant: answer" in prompts[-1]
    assert prompts[-1].endswith("second")


def test_a_second_message_while_the_agent_works_is_refused(workspace, monkeypatch):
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


def test_a_failed_run_still_answers_with_its_error(workspace, monkeypatch):
    config.update({"agent": "pi"})

    def run(argv, cwd=None, *args, **kwargs):
        return Finished(stderr="boom", returncode=2)

    monkeypatch.setattr(agentchat, "_run_command", run)
    agentchat.send("hi")
    _wait_idle("pi")

    history = agentchat.history(30, True)
    assert history["messages"][-1]["text"] == "boom"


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


def test_instruction_files_are_written_for_the_common_agents(workspace):
    directory = agentchat.agent_dir()
    assert directory == workspace
    for name in agentchat.INSTRUCTION_FILES:
        text = (workspace / name).read_text()
        assert "Output format" in text
        assert "never use the question tool" in text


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

    assert agentchat.character_name() == "Ghostmi"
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


# --------------------------------------------------------------- A2UI surfaces


def _ui_block(surface="route"):
    return {
        "detail": "pick one",
        "bubble": "pick one",
        "ui": [
            {"version": "1.0",
             "createSurface": {"surfaceId": surface, "catalogId": "c",
                               "dataModel": {"choice": ""}}},
            {"version": "1.0",
             "updateComponents": {"surfaceId": surface, "components": [
                 {"id": "root", "component": "Text", "text": "hi"}]}},
        ],
    }


def test_ui_block_is_withheld_while_the_setting_is_off():
    config.update({"chat": {"a2ui": False}})
    raw = json.dumps(_ui_block())
    assert agentchat.ui_enabled() is False
    assert agentchat._ui_payload(raw) == []


def test_ui_block_travels_when_the_setting_is_on():
    config.update({"chat": {"a2ui": True}})
    block = _ui_block()
    assert agentchat._ui_payload(json.dumps(block)) == block["ui"]


def test_ui_block_must_be_a_list_of_objects():
    config.update({"chat": {"a2ui": True}})
    assert agentchat._ui_payload(json.dumps({"detail": "x", "ui": "nope"})) == []
    assert agentchat._ui_payload(json.dumps({"detail": "x", "ui": ["a", {}, None]})) == [{}]
    assert agentchat._ui_payload("not json at all") == []


def test_ui_block_is_capped_and_logged(capsys):
    config.update({"chat": {"a2ui": True}})
    huge = {"detail": "x", "ui": [{"version": "1.0", "createSurface": {
        "surfaceId": "s", "catalogId": "c", "dataModel": {"blob": "x" * agentchat.MAX_UI}}}]}
    assert agentchat._ui_payload(json.dumps(huge)) == []
    assert "dropped a" in capsys.readouterr().out


def test_shape_forwards_the_ui_block():
    config.update({"chat": {"a2ui": True}})
    shaped = agentchat._shape({"id": "omi"}, False, [
        {"role": "assistant", "text": "hi", "ui": [{"version": "1.0"}]},
        {"role": "user", "text": "hello"},
    ])
    assert shaped["messages"][0]["ui"] == [{"version": "1.0"}]
    assert shaped["messages"][1]["ui"] == []


def test_a_control_press_reads_as_an_action_not_json():
    assert agentchat._display_user('[ui] pick {"choice":"leftovers"}') == "picked leftovers"
    assert agentchat._display_user('[ui] go') == "pressed go"
    assert agentchat._display_user(
        '[ui] save {"name":"Omi","size":240}'
    ) == "pressed save (name: Omi, size: 240)"
    # Not a control press: untouched.
    assert agentchat._display_user("hello [ui]") == "hello [ui]"


def test_a_control_press_inside_the_first_turn_is_still_shaped():
    wrapped = agentchat._with_protocol('[ui] pick {"choice":"ramen"}')
    assert agentchat._display_user(wrapped) == "picked ramen"


def test_the_reply_language_is_part_of_the_contract():
    config.update({"language": "Français"})
    text = agentchat.instructions()
    assert "Always answer in Français" in text
    assert "{{language}}" not in text


def test_an_empty_reply_language_matches_the_user():
    config.update({"language": ""})
    text = agentchat.instructions()
    assert "Answer in the user's language" in text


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
