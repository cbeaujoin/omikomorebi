"""The installed character packs: ids, fallbacks, state faces, idle tiers."""

from omikomorebi import avatars, schema
from omikomorebi.desktop import activity


def test_the_expected_packs_are_installed():
    assert "ghostmi" in avatars.ids()
    assert "omi" in avatars.ids()
    assert avatars.default_id() == "ghostmi"
    assert avatars.valid("omi") is True
    assert avatars.valid("not-a-character") is False


def test_an_unknown_pack_falls_back_to_the_default():
    assert avatars.normalize("not-a-character") == "ghostmi"
    assert avatars.normalize(None) == "ghostmi"


def test_state_faces_are_schema_states_and_existing_modes():
    for avatar in avatars.ids():
        faces = avatars.state_faces(avatar)
        modes = avatars.modes(avatar)
        assert set(faces) <= schema.STATES
        assert all(mode in modes for mode in faces.values())


def test_idle_moods_exist_and_never_reuse_a_state_face():
    for avatar in avatars.ids():
        modes = set(avatars.modes(avatar))
        state_faces = set(avatars.state_faces(avatar).values())
        seen = set()
        for level, moods in avatars.idle_moods(avatar).items():
            assert level in activity.LEVELS
            for mood in moods:
                assert mood in modes
                assert mood not in state_faces
                assert mood not in seen
                seen.add(mood)


def test_the_default_pack_has_the_expected_tiers():
    # Ghostmi: the squash `spin` is on demand, not in the idle rotation, so
    # the cumulative pool is 4 calm, 10 balanced, 12 lively.
    assert len(activity.rotation_pool("calm", "ghostmi")) == 4
    assert len(activity.rotation_pool("balanced", "ghostmi")) == 10
    assert len(activity.rotation_pool("lively", "ghostmi")) == 12
    assert len(activity.rotation_pool("balanced", "omi")) == 13
