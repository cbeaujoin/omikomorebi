"""Where Omi sits: the position modes and the idle wander kind.

A mode is a module exposing `sticky(...)`, the spot to take when following the
active window. `spot()` adds the parts every mode shares: the monitor
fallback, `still` (no movement at all), the wander kind, and clamping.

Adding a mode is one file plus one entry in `MODES` — and a settings button.

Sleeping is not a mode: `sleep_spot()` is the one-shot tuck into an empty
corner that runs when Omi falls asleep, whatever mode the user chose.
"""

from __future__ import annotations

from ..stage import OMI_BOX, monitor
from . import auto, common, corners, gaps, sleep, still, wander
from .sleep import sleep_spot

MODES = {"auto": auto, "corners": corners, "gaps": gaps, "still": still}


def spot(
    snap: dict,
    box: int = OMI_BOX,
    mode: str = "auto",
    current: tuple[int, int] | None = None,
    sticky: bool = True,
) -> tuple[int, int] | None:
    """Where Omi's box should sit, as its global top-left.

    `mode` is the user's position behaviour (`auto`, `corners`, `gaps`,
    `still`); `sticky=False` is the idle wander kind. Every candidate avoids
    the cursor and every mapped window, including the active one.
    """
    entry = monitor(snap)
    if not entry:
        return None
    mx = int(entry.get("x", 0))
    my = int(entry.get("y", 0))
    mw = int(entry.get("width", 0))
    mh = int(entry.get("height", 0))
    if mw <= 0 or mh <= 0:
        return None
    if mode == "still":
        return None

    active = snap.get("active") or {}
    # Every mapped window is avoided, including the active one.
    others = [
        client
        for client in snap.get("clients") or []
        if client.get("mapped") and not client.get("hidden")
    ]
    cursor = snap.get("cursor")

    if not sticky:
        found = wander.spot(box, mx, my, mw, mh, others, cursor, current)
        return common.clamp(found, mx, my, mw, mh, box) if found else None

    strategy = MODES.get(mode, auto)
    found = strategy.sticky(
        active, box, mx, my, mw, mh, others, cursor, current
    )
    if found is None:
        found = wander.spot(box, mx, my, mw, mh, others, cursor, current)
    return common.clamp(found, mx, my, mw, mh, box) if found else None
