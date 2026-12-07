"""Localized welcome lines for the voice sample.

`tts test` used to speak a hardcoded English sentence, whatever language the
user had chosen. This table keeps that probe useful in every language the
reply/hearing pickers offer. It is plain data plus a small resolver, so the
daemon stays stdlib-only and no voice engine learns a new config key.

Reply language wins because it is the one that shapes spoken answers. When it
is empty ("Match the user"), the hearing language is the best hint available;
otherwise the sample stays English. Unknown hints fall back to English rather
than guessing: Pocket's pinned checkpoint speaks English even when a voice's
source label says French or Portuguese.
"""

from __future__ import annotations

import re
from typing import NamedTuple

from .. import config


class Welcome(NamedTuple):
    code: str
    name: str
    key: str
    text: str


# Kept in the same order as Languages.js: `code` for the hearing picker,
# `name`/`key` for the reply picker, which stores a display name.
MESSAGES: dict[str, Welcome] = {
    "en": Welcome("en", "English", "English", "Hello, I am Omi."),
    "da": Welcome("da", "Dansk", "Danish", "Hej, jeg er Omi."),
    "de": Welcome("de", "Deutsch", "German", "Hallo, ich bin Omi."),
    "es": Welcome("es", "Español", "Spanish", "Hola, soy Omi."),
    "fi": Welcome("fi", "Suomi", "Finnish", "Hei, olen Omi."),
    "fr": Welcome("fr", "Français", "French", "Bonjour, je suis Omi."),
    "it": Welcome("it", "Italiano", "Italian", "Ciao, sono Omi."),
    "nl": Welcome("nl", "Nederlands", "Dutch", "Hallo, ik ben Omi."),
    "no": Welcome("no", "Norsk", "Norwegian", "Hei, jeg er Omi."),
    "pl": Welcome("pl", "Polski", "Polish", "Cześć, jestem Omi."),
    "pt": Welcome("pt", "Português", "Portuguese", "Olá, eu sou Omi."),
    "sv": Welcome("sv", "Svenska", "Swedish", "Hej, jag är Omi."),
    "tr": Welcome("tr", "Türkçe", "Turkish", "Merhaba, ben Omi."),
    "ar": Welcome("ar", "العربية", "Arabic", "مرحبًا، أنا أومي."),
    "zh": Welcome("zh", "中文", "Chinese", "你好，我是 Omi。"),
    "hi": Welcome("hi", "हिन्दी", "Hindi", "नमस्ते, मैं ओमी हूँ।"),
    "ja": Welcome("ja", "日本語", "Japanese", "こんにちは、オミです。"),
    "ko": Welcome("ko", "한국어", "Korean", "안녕하세요, 저는 오미입니다."),
    "ru": Welcome("ru", "Русский", "Russian", "Привет, я Оми."),
    "uk": Welcome("uk", "Українська", "Ukrainian", "Привіт, я Омі."),
}

_BY_LABEL: dict[str, str] = {}
for _row in MESSAGES.values():
    _BY_LABEL[_row.name.casefold()] = _row.code
    _BY_LABEL[_row.key.casefold()] = _row.code


def _resolve(language: str) -> str:
    """Map a display name, code, or voxtype hint to a catalog code."""
    raw = str(language or "").strip()
    if not raw:
        return "en"
    key = raw.casefold()
    if key in MESSAGES:
        return key
    if key in _BY_LABEL:
        return _BY_LABEL[key]
    # Hearing hints can be `fr-CA`, `zh_Hans` or even `en,fr`. Take the first
    # piece we recognize instead of inventing a dialect we have no line for.
    for piece in re.split(r"[,;/\s_\-]+", raw):
        part = piece.casefold()
        if part in MESSAGES:
            return part
        if part in _BY_LABEL:
            return _BY_LABEL[part]
    return "en"


def phrase(language: str = "") -> str:
    """The welcome line for a display name, code or voxtype hint."""
    return MESSAGES[_resolve(language)].text


def sample(settings: dict | None = None) -> dict:
    """Choose the sample line from the current reply/hearing language.

    The extra fields travel with the `tts test` reply so the CLI can say which
    line it asked the engine to speak; no config key is added for the probe.
    """
    settings = config.config() if settings is None else settings
    reply = str(settings.get("language") or "")
    hearing = str((settings.get("listen") or {}).get("language") or "")
    chosen = reply or hearing
    row = MESSAGES[_resolve(chosen)]
    return {
        "text": row.text,
        "language": chosen,
        "code": row.code,
        "source": "reply" if reply else ("hearing" if hearing else "default"),
    }
