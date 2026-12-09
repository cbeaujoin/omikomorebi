"""The no-agent brain: the empty-answer retry is bounded.

The endpoint is a stubbed `urlopen`; no network, no model.
"""

import io
import json

from omikomorebi.agent import brain


def _endpoint(monkeypatch, answer):
    """Every POST answers `answer(max_tokens)`; returns the budgets seen."""
    budgets = []

    def urlopen(request, timeout=None):
        budget = json.loads(request.data)["max_tokens"]
        budgets.append(budget)
        return io.BytesIO(json.dumps({"choices": [answer(budget)]}).encode())

    monkeypatch.setattr(brain.urllib.request, "urlopen", urlopen)
    return budgets


def _brain():
    b = brain.Brain()
    b._backend = brain.Backend("http://127.0.0.1:9", "k", "m", "test")
    return b


def test_an_endless_reasoner_stops_at_the_cap(monkeypatch):
    budgets = _endpoint(
        monkeypatch, lambda budget: {"message": {"content": ""}, "finish_reason": "length"}
    )

    assert _brain().completions([{"role": "user", "content": "hi"}]) == ""
    assert budgets == [900, 1800, 3600, 7200, brain.MAX_TOKENS_CAP]


def test_a_reasoner_that_answers_after_one_retry(monkeypatch):
    def answer(budget):
        if budget < 1800:
            return {"message": {"content": None}, "finish_reason": "length"}
        return {"message": {"content": "ok"}, "finish_reason": "stop"}

    budgets = _endpoint(monkeypatch, answer)

    assert _brain().completions([{"role": "user", "content": "hi"}]) == "ok"
    assert budgets == [900, 1800]
