"""Mute composition: a baseline plus named holders that add on top.

The config's `muted` booleans are the *baseline*: the user's standing
intent, what the settings card and `ctl mute` write. Holders (sleep, media)
silence keys temporarily without touching it — a key is effectively muted
when the baseline holds it or any active holder does. Because release just
recomputes from the baseline, a write the user makes mid-hold survives the
release (the snapshot-and-restore model used to clobber it). Sleep closes
the ears and the mouth; media holds whatever its settings ask for, and
re-engages when those settings change mid-playback.
"""

from __future__ import annotations

# What sleeping closes: the ears and the mouth.
SLEEP_KEYS = ("listen", "voice")


class Mutes:
    def __init__(self, read_muted, on_change=None) -> None:
        self._read = read_muted
        self._on_change = on_change
        self._holders: dict[str, set[str]] = {}

    def engage(self, source: str, keys) -> None:
        """Hold exactly `keys` for `source`. Re-engaging updates the set
        mid-hold (media settings toggled while music plays); an empty set
        drops the source. A no-op, without a fire, when nothing changed."""
        keys = set(keys)
        if not keys:
            if source in self._holders:
                del self._holders[source]
                self._fire()
            return
        if self._holders.get(source) == keys:
            return
        self._holders[source] = keys
        self._fire()

    def release(self, source: str) -> None:
        """Drop `source`'s keys: the baseline speaks again for them."""
        if source in self._holders:
            del self._holders[source]
            self._fire()

    def held_keys(self) -> set[str]:
        held: set[str] = set()
        for keys in self._holders.values():
            held.update(keys)
        return held

    def is_active(self, source: str) -> bool:
        return source in self._holders

    def effective(self, key: str) -> bool:
        """Muted for `key`: the baseline holds it, or a holder does."""
        return bool((self._read() or {}).get(key, False)) or key in self.held_keys()

    def apply(self) -> None:
        """The baseline changed out from under the holders (the user wrote
        the config): recompute and push the effective values."""
        self._fire()

    def _fire(self) -> None:
        if self._on_change is not None:
            self._on_change()
