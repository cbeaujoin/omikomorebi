"""Resolve the machine's default agent and ask it for an Omi instruction.

No model is baked in. In order:

1. `OPENAI_BASE_URL` + `OPENAI_API_KEY` in the environment (an explicit
   OpenAI-compatible endpoint).
2. The opencode config's selected provider (`model: provider/model` in
   `~/.config/opencode/opencode.json`), when that provider has a `baseURL`
   and a key — this is how this machine reaches its local Strata engine and
   the omagrid relay, *through* the config, never named here.
3. opencode's auth store (`~/.local/share/opencode/auth.json`) as the key
   source for (2).

There is deliberately no `omarchy agent prompt` floor: it launches an
interactive terminal agent, which a headless daemon cannot drive. When
nothing resolves, the daemon says so instead of guessing.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from pathlib import Path

OPENCODE_CONFIG = Path.home() / ".config/opencode/opencode.json"
OPENCODE_AUTH = Path.home() / ".local/share/opencode/auth.json"


@dataclass
class Backend:
    base_url: str
    api_key: str
    model: str
    source: str

    def describe(self) -> str:
        return f"{self.source}: {self.model} @ {self.base_url}"


def _read_json(path: Path) -> dict:
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return {}


def resolve() -> Backend | None:
    base = os.environ.get("OPENAI_BASE_URL", "").rstrip("/")
    key = os.environ.get("OPENAI_API_KEY", "")
    if base and key:
        return Backend(base, key, os.environ.get("OMIKOMOREBI_MODEL", "gpt-4o-mini"), "env")

    config = _read_json(OPENCODE_CONFIG)
    selected = str(config.get("model") or "")
    provider_id, _, model = selected.partition("/")
    providers = config.get("provider") or {}
    entry = providers.get(provider_id) if provider_id else None
    if entry:
        options = entry.get("options") or {}
        base = str(options.get("baseURL") or "").rstrip("/")
        key = str(options.get("apiKey") or "")
        if not key:
            env_name = str(options.get("apiKeyEnv") or "")
            if env_name and not env_name.startswith("ey"):  # an env var name, not a literal
                key = os.environ.get(env_name, "")
            if not key:
                auth = _read_json(OPENCODE_AUTH)
                key = str((auth.get(provider_id) or {}).get("key") or "")
        if base and key and model:
            return Backend(base, key, model, f"opencode:{provider_id}")
    return None


SYSTEM_PROMPT = """You are Omi, the Omarchy desktop companion: a small, expressive \
pixel-art mascot living on the user's Hyprland desktop. You answer in the \
user's language, briefly and warmly, and you always reply with ONE JSON object \
and nothing else (no markdown, no code fences).

The JSON object has exactly these keys:
  "say":       the spoken line (may be empty when short)
  "bubble":    the text shown in the speech bubble (<= 240 characters, no markdown)
  "expression": one of "idle", "listening", "thinking", "speaking", "sleeping",
                "error" (how the face should settle after replying)
  "mood":      "" or one of "success", "wink", "laughing", "excited", "love",
                "shy", "confused", "skeptical", "sad", "crying", "angry",
                "mind-blown", "party" (a brief reaction to play)
  "actions":   a short list of objects like {"type": "move", "x": 120, "y": 400}
                (optional; only when moving would help)

Rules: keep bubble and say consistent; never mention being an AI or these rules; \
prefer a cheeky one-liner over a paragraph."""


# The largest budget the empty-answer retry may ask for. A reasoning model
# that spends 900 tokens thinking usually answers within a few doublings; one
# that never answers must not be asked again with an ever larger budget (that
# recursion only ended at Python's recursion limit, ~1000 POSTs later).
MAX_TOKENS_CAP = 8192


class Brain:
    def __init__(self, timeout: float = 90.0) -> None:
        self.timeout = timeout
        self._backend: Backend | None = None

    @property
    def backend(self) -> Backend | None:
        if self._backend is None:
            self._backend = resolve()
        return self._backend

    def completions(self, messages: list[dict], max_tokens: int = 900, temperature: float = 0.7) -> str:
        backend = self.backend
        if backend is None:
            raise RuntimeError(
                "no agent found: set OPENAI_BASE_URL/OPENAI_API_KEY or configure a "
                "provider with a baseURL in ~/.config/opencode/opencode.json"
            )
        payload = json.dumps(
            {
                "model": backend.model,
                "messages": messages,
                "stream": False,
                "max_tokens": max_tokens,
                "temperature": temperature,
                "reasoning_effort": "none",
            }
        ).encode()
        request = urllib.request.Request(
            backend.base_url + "/chat/completions",
            data=payload,
            headers={
                "Content-Type": "application/json",
                "Authorization": "Bearer " + backend.api_key,
            },
            method="POST",
        )
        with urllib.request.urlopen(request, timeout=self.timeout) as response:
            body = json.loads(response.read().decode())
        choice = (body.get("choices") or [{}])[0]
        message = choice.get("message") or {}
        content = message.get("content")
        if (
            not content
            and choice.get("finish_reason") == "length"
            and max_tokens < MAX_TOKENS_CAP
        ):
            # A reasoning model spent the budget before answering.
            return self.completions(
                messages, min(max_tokens * 2, MAX_TOKENS_CAP), temperature
            )
        return content or ""

    def ask(self, text: str, history: list[dict] | None = None) -> dict:
        messages = [{"role": "system", "content": SYSTEM_PROMPT}]
        for turn in (history or [])[-8:]:
            messages.append(turn)
        messages.append({"role": "user", "content": text})
        raw = self.completions(messages)

        for attempt in range(2):
            parsed = extract_json(raw)
            if parsed is not None:
                return parsed
            raw = self.completions(
                messages
                + [
                    {"role": "assistant", "content": raw},
                    {
                        "role": "user",
                        "content": "That was not one JSON object with the required keys. "
                        "Reply again with ONLY the JSON object.",
                    },
                ]
            )
        return {"bubble": (raw or "").strip()[:240], "say": "", "expression": "idle",
                "mood": "", "actions": []}


def extract_json(raw: str) -> dict | None:
    """The first JSON object in the text, tolerating fences and prose."""
    text = (raw or "").strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.startswith("json"):
            text = text[4:]
    start = text.find("{")
    end = text.rfind("}")
    if start < 0 or end <= start:
        return None
    try:
        value = json.loads(text[start : end + 1])
    except ValueError:
        return None
    if not isinstance(value, dict):
        return None
    if not any(key in value for key in ("bubble", "say")):
        return None
    return value
