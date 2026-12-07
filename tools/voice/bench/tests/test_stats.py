"""The CLI view of the bench reply: table by default, raw JSON on request."""

import json


def reply(*, enabled: bool = False) -> dict:
    return {
        "ok": True,
        "tts": "off",
        "providers": {
            "piper": {"ok": True, "voice_count": 1, "detail": ""},
            "kokoro": {"ok": False, "detail": "missing model", "voice_count": 0},
            "pocket": {"ok": False, "detail": "missing model", "voice_count": 6},
        },
        "rss": {
            "daemon": 25.5,
            "workers": {
                "kokoro": {"pid": 1234, "mib": 310.2},
                "pocket": {"pid": 5678, "mib": 178.3},
            },
        },
        "stats": {
            "enabled": enabled,
            "ring": 256,
            "measures": (
                {
                    "speak.ttfa": {"samples": 2, "median": 0.51, "max": 0.62},
                }
                if enabled
                else {}
            ),
            "counts": {"wake.accept": 3} if enabled else {},
        },
    }


def test_disabled_table(stats_cli, capsys):
    assert stats_cli.print_stats(reply()) == 0
    out = capsys.readouterr().out
    assert out.startswith("engine: off\n")
    assert "piper    ok  voices=1" in out
    assert "kokoro   missing  missing model" in out
    assert "pocket   missing  voices=6  missing model" in out
    assert "daemon   25.5 MiB" in out
    assert "kokoro   310.2 MiB (pid 1234)" in out
    assert "pocket   178.3 MiB (pid 5678)" in out
    assert "stats    off  ring=256" in out
    assert "speak.ttfa" not in out


def test_enabled_table(stats_cli, capsys):
    assert stats_cli.print_stats(reply(enabled=True)) == 0
    out = capsys.readouterr().out
    assert "stats    on  ring=256" in out
    assert "speak.ttfa n=2  median=0.510  max=0.620" in out
    assert "wake.accept 3" in out


def test_json_is_the_raw_reply(stats_cli, monkeypatch, capsys):
    data = reply(enabled=True)
    monkeypatch.setattr(stats_cli, "call", lambda payload: data)
    assert stats_cli.main(["--json"]) == 0
    assert json.loads(capsys.readouterr().out) == data


def test_an_error_reply_is_a_failure(stats_cli, capsys):
    assert stats_cli.print_stats({"ok": False, "error": "unknown command"}) == 1
    assert "unknown command" in capsys.readouterr().err
