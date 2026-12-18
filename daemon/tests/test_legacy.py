"""The legacy cleanup's tombstone: the frozen managed document and its
exact-match-only removal. The old `agent/policy.py` is gone; this module is
its byte-exact record, so the one-shot startup cleanup can tell its own stale
`opencode.json` from a file the user owns. Nothing here may ever merge or
rewrite — unlink on an exact byte match, or leave it alone.
"""

import hashlib

from omikomorebi.agent import legacy

# sha256 of the 594-byte managed document the deleted policy.py wrote
# (Task 1's byte capture, reviewer-verified). Any drift in
# managed_document() breaks this pin.
MANAGED_SHA256 = "615907613a5d4b5e9fde0d4a97d77c678b4f6489f9e80806295dc1cd8a4e40d6"

MANAGED_BYTES = b"""{
  "$schema": "https://opencode.ai/config.json",
  "permissions": [
    {
      "action": "shell",
      "resource": "*",
      "effect": "ask"
    },
    {
      "action": "edit",
      "resource": "*",
      "effect": "ask"
    },
    {
      "action": "webfetch",
      "resource": "*",
      "effect": "ask"
    },
    {
      "action": "websearch",
      "resource": "*",
      "effect": "ask"
    },
    {
      "action": "external_directory",
      "resource": "*",
      "effect": "ask"
    },
    {
      "action": "subagent",
      "resource": "*",
      "effect": "ask"
    }
  ]
}
"""


def test_the_frozen_bytes_are_the_old_managed_document():
    assert len(MANAGED_BYTES) == 594
    assert hashlib.sha256(MANAGED_BYTES).hexdigest() == MANAGED_SHA256


def test_managed_document_is_byte_identical_to_the_frozen_bytes():
    assert legacy.managed_document().encode("utf-8") == MANAGED_BYTES


def test_remove_if_managed_unlinks_an_exact_match(tmp_path):
    target = tmp_path / legacy.NAME
    target.write_bytes(MANAGED_BYTES)
    assert legacy.remove_if_managed(target) is True
    assert not target.exists()


def test_remove_if_managed_leaves_a_foreign_file_untouched(tmp_path):
    target = tmp_path / legacy.NAME
    foreign = b'{"permissions": [{"action": "*", "effect": "allow"}]}\n'
    target.write_bytes(foreign)
    assert legacy.remove_if_managed(target) is False
    assert target.read_bytes() == foreign


def test_remove_if_managed_leaves_a_differing_file_untouched(tmp_path):
    target = tmp_path / legacy.NAME
    # One rule flipped: close enough to tempt a merge, far enough to refuse.
    differing = MANAGED_BYTES.replace(b'"effect": "ask"', b'"effect": "allow"', 1)
    assert differing != MANAGED_BYTES
    target.write_bytes(differing)
    assert legacy.remove_if_managed(target) is False
    assert target.read_bytes() == differing


def test_remove_if_managed_is_a_noop_on_a_missing_file(tmp_path):
    target = tmp_path / legacy.NAME
    assert legacy.remove_if_managed(target) is False
    assert not target.exists()


def test_remove_if_managed_leaves_a_directory_untouched(tmp_path):
    target = tmp_path / legacy.NAME
    target.mkdir()
    assert legacy.remove_if_managed(target) is False
    assert target.is_dir()