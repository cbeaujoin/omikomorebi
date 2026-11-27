"""The strict omi instruction: the only gate between the model and the avatar."""

from omikomorebi.agent import contract


def test_empty_answer():
    assert contract.normalize({}) == {
        "say": "",
        "bubble": "",
        "expression": "idle",
        "mood": "",
        "actions": [],
    }


def test_bubble_falls_back_to_say():
    omi = contract.normalize({"say": "hello"})
    assert omi["say"] == "hello"
    assert omi["bubble"] == "hello"


def test_explicit_bubble_wins_over_say():
    omi = contract.normalize({"say": "spoken", "bubble": "shown"})
    assert omi["say"] == "spoken"
    assert omi["bubble"] == "shown"


def test_text_is_flattened_and_bounded():
    omi = contract.normalize({"say": "a\nb\rc" + "x" * 300})
    assert omi["say"] == "a b c" + "x" * 235
    assert len(omi["say"]) == contract.MAX_BUBBLE


def test_unknown_expression_falls_back_to_idle():
    assert contract.normalize({"expression": "flying"})["expression"] == "idle"


def test_valid_expression_and_mood_pass():
    omi = contract.normalize({"expression": "thinking", "mood": "wink"})
    assert omi["expression"] == "thinking"
    assert omi["mood"] == "wink"


def test_unknown_mood_is_dropped():
    assert contract.normalize({"mood": "flying"})["mood"] == ""


def test_actions_are_typed_and_limited():
    raw = {
        "actions": [
            {"type": "move", "x": 1, "y": 2},
            {"type": "move", "x": 3, "y": 4},
            {"type": "move", "x": 5, "y": 6},
            {"type": "move", "x": 7, "y": 8},
            {"type": "move", "x": 9, "y": 10},  # a fifth is dropped
            {"type": "blink"},  # unknown type is dropped
            "nonsense",  # not an object is dropped
            {"type": "move", "x": "a", "y": 2},  # unparseable is dropped
        ]
    }
    assert contract.normalize(raw)["actions"] == [
        {"type": "move", "x": 1, "y": 2},
        {"type": "move", "x": 3, "y": 4},
        {"type": "move", "x": 5, "y": 6},
        {"type": "move", "x": 7, "y": 8},
    ]


def test_plain_drops_code_fences_and_stays_plain():
    out = contract.plain("done\n```sh\nrm -rf /\n```\nthanks")
    assert "rm -rf" not in out["bubble"]
    assert out["bubble"].startswith("done")
    assert out["bubble"].endswith("thanks")
    assert contract.normalize(out)["expression"] == "idle"


def test_envelope_parses_and_fills_the_short_fields():
    out = contract.envelope(
        '{"detail": "full answer", "bubble": "short", "say": "spoken", '
        '"expression": "speaking", "mood": "wink"}'
    )
    assert out["detail"] == "full answer"
    assert out["bubble"] == "short"
    assert contract.normalize(out)["mood"] == "wink"


def test_envelope_falls_back_to_detail_and_ignores_prose():
    out = contract.envelope('done\n{"detail": "the full answer"}')
    assert out["bubble"] == "the full answer"
    assert out["say"] == "the full answer"
    assert contract.envelope("just prose, no object") is None
