"""Mute composition: the config baseline plus named holders that add on top
of it. Holders only add — a release recomputes from the baseline, so a user
write made mid-hold survives. Each test runs against a throwaway store."""

from omikomorebi.voice import mutes


def make_mutes(initial):
    store = dict(initial)
    fires = []
    muted = mutes.Mutes(lambda: dict(store), lambda: fires.append(1))
    return muted, store, fires


def user_write(m, store, key, value):
    """A user write: the baseline changes out from under the holders."""
    store[key] = value
    m.apply()


def test_engage_holds_and_fires():
    m, store, fires = make_mutes({"listen": False, "voice": False})
    m.engage("sleep", mutes.SLEEP_KEYS)
    assert m.effective("listen") is True
    assert m.effective("voice") is True
    assert store == {"listen": False, "voice": False}  # the baseline never moves
    assert fires == [1]


def test_release_recomputes_and_fires():
    m, store, fires = make_mutes({"listen": False, "voice": False})
    m.engage("sleep", mutes.SLEEP_KEYS)
    fires.clear()
    m.release("sleep")
    assert m.effective("listen") is False
    assert m.effective("voice") is False
    assert store == {"listen": False, "voice": False}
    assert fires == [1]


def test_baseline_mute_holds_without_any_holder():
    m, _, fires = make_mutes({"listen": False, "voice": True})
    assert m.effective("voice") is True
    assert m.effective("listen") is False
    assert fires == []  # the baseline is not a holder


def test_double_engage_is_a_no_op():
    m, _, fires = make_mutes({})
    m.engage("sleep", mutes.SLEEP_KEYS)
    fires.clear()
    m.engage("sleep", mutes.SLEEP_KEYS)
    assert fires == []
    m.release("sleep")
    fires.clear()
    m.release("sleep")
    assert fires == []


def test_release_of_an_unknown_source_is_a_no_op():
    m, _, fires = make_mutes({})
    m.release("media")
    assert fires == []
    m.engage("sleep", ())  # empty keys, unknown source: a no-op
    assert fires == []


def test_user_write_during_a_hold_survives_the_release():
    """The bug: an explicit mute during a sleep hold used to be clobbered
    when the sleep released. The baseline now wins back on its own."""
    m, store, fires = make_mutes({"listen": False, "voice": False})
    m.engage("sleep", mutes.SLEEP_KEYS)
    user_write(m, store, "voice", True)  # the user mutes voice while asleep
    m.release("sleep")
    assert m.effective("voice") is True  # the user's mute survived the wake
    assert m.effective("listen") is False
    assert store == {"listen": False, "voice": True}


def test_user_unmute_during_a_hold_survives_the_release():
    m, store, _ = make_mutes({"listen": True, "voice": False})
    m.engage("sleep", mutes.SLEEP_KEYS)
    user_write(m, store, "listen", False)  # the user unmutes listening while asleep
    m.release("sleep")
    assert m.effective("listen") is False  # the unmute survived the wake
    assert store == {"listen": False, "voice": False}


def test_reengage_updates_the_held_keys_mid_hold():
    m, _, fires = make_mutes({"listen": False, "voice": False})
    m.engage("media", ["voice"])
    assert m.effective("voice") is True
    assert m.effective("listen") is False
    fires.clear()
    m.engage("media", ["voice", "listen"])  # the settings changed mid-playback
    assert m.effective("listen") is True
    assert fires == [1]
    m.engage("media", [])  # both settings off: the source drops
    assert m.effective("listen") is False
    assert m.effective("voice") is False
    assert not m.is_active("media")


def test_holders_compose_by_key():
    m, _, _ = make_mutes({"listen": False, "voice": False})
    m.engage("sleep", mutes.SLEEP_KEYS)
    m.engage("media", ["voice"])
    m.release("sleep")
    assert m.effective("voice") is True  # media still holds it
    assert m.effective("listen") is False  # sleep was the only holder
    m.release("media")
    assert m.effective("voice") is False
    assert m.effective("listen") is False


def test_held_keys_and_is_active():
    m, _, _ = make_mutes({})
    assert m.held_keys() == set()
    assert not m.is_active("sleep")
    m.engage("sleep", mutes.SLEEP_KEYS)
    m.engage("media", ["voice"])
    assert m.held_keys() == {"listen", "voice"}
    assert m.is_active("sleep")
    m.release("sleep")
    assert m.held_keys() == {"voice"}
    assert not m.is_active("sleep")
    assert m.is_active("media")
