"""Manual: only the user moves the character.

The config mode string stays ``free_placement`` (the published name, with the
old ``still`` alias) so an existing config keeps working; the module is named
for what the Movement UI calls it.
"""

from __future__ import annotations

FOLLOWS_WINDOWS = False
FOLLOWS_CURSOR = False
ROAMS = False


def candidates(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    current: tuple[int, int] | None = None,
) -> list[tuple[int, int]]:
    return []
