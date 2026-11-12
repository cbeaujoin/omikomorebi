"""Manual placement: only the user moves the character."""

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
