"""Free placement: Omi only moves when the user moves him.

Both hooks return `None`, so neither a follow nor an autonomous tick ever
pushes a spot. The user's drags still land (the daemon adopts them), and the
one-shot sleep tuck still runs.
"""

from __future__ import annotations


def spot(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    return None


def tick(
    active: dict,
    box: int,
    mx: int,
    my: int,
    mw: int,
    mh: int,
    others: list[dict],
    cursor: tuple[int, int] | None,
    current: tuple[int, int] | None = None,
) -> tuple[int, int] | None:
    return None
