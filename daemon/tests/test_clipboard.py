"""The primary selection: read only on demand, cleaned and bounded."""

from omikomorebi.desktop import clipboard


class Done:
    def __init__(self, stdout=""):
        self.stdout = stdout


def test_selection_is_cleaned_and_trimmed(monkeypatch):
    monkeypatch.setattr(
        clipboard.subprocess, "run", lambda *args, **kwargs: Done("  hello \x1b[31mworld  ")
    )

    assert clipboard.selection() == "hello [31mworld"


def test_selection_is_bounded(monkeypatch):
    monkeypatch.setattr(
        clipboard.subprocess, "run", lambda *args, **kwargs: Done("abcdefghij")
    )

    assert clipboard.selection(4) == "abcd"


def test_an_unreadable_selection_is_empty(monkeypatch):
    def fail(*args, **kwargs):
        raise OSError("no wl-paste")

    monkeypatch.setattr(clipboard.subprocess, "run", fail)

    assert clipboard.selection() == ""
