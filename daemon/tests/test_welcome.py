"""The voice sample's welcome-line catalog.

Tests stay offline: Languages.js is read as data to catch drift between the
picker and the daemon, and every phrase comes from a local constant.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from omikomorebi import config
from omikomorebi.voice import welcome


def test_the_catalog_covers_every_language_the_picker_offers():
    source = (Path(__file__).parents[2] / "qml/plugins/cards/Languages.js").read_text(
        encoding="utf-8"
    )
    block = source.split("var languages = [", 1)[1].split("]", 1)[0]
    codes = set(re.findall(r'code:\s*"([a-z]+)"', block))
    assert codes == set(welcome.MESSAGES)


@pytest.mark.parametrize(
    ("language", "expected"),
    [
        ("English", "Hello, I am Omi."),
        ("Français", "Bonjour, je suis Omi."),
        ("fr", "Bonjour, je suis Omi."),
        ("French", "Bonjour, je suis Omi."),
        ("fr-CA", "Bonjour, je suis Omi."),
        ("zh_Hans", "你好，我是 Omi。"),
        ("Русский", "Привет, я Оми."),
        ("日本語", "こんにちは、オミです。"),
        ("", "Hello, I am Omi."),
        ("klingon", "Hello, I am Omi."),
    ],
)
def test_phrase_accepts_both_picker_vocabularies(language, expected):
    assert welcome.phrase(language) == expected


def test_sample_prefers_the_reply_language(sandbox):
    config.update({"language": "Español", "listen": {"language": "de"}})
    assert welcome.sample() == {
        "text": "Hola, soy Omi.",
        "language": "Español",
        "code": "es",
        "source": "reply",
    }


def test_sample_uses_hearing_language_only_when_replies_match(sandbox):
    config.update({"language": "", "listen": {"language": "Türkçe"}})
    assert welcome.sample() == {
        "text": "Merhaba, ben Omi.",
        "language": "Türkçe",
        "code": "tr",
        "source": "hearing",
    }


def test_sample_stays_english_without_a_language_hint(sandbox):
    config.update({"language": "", "listen": {"language": ""}})
    assert welcome.sample()["text"] == "Hello, I am Omi."
    assert welcome.sample()["source"] == "default"
