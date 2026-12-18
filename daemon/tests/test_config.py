"""The settings file: defaults, merge, persistence, provider switches, and the
one-time translation of the pre-layers position/world settings."""

import json

import pytest

from omikomorebi import config


def write_stored(payload: dict) -> None:
    path = config.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload))


def test_config_path_honours_xdg(sandbox):
    assert config.config_path() == sandbox / "config" / "omikomorebi" / "config.json"


def test_defaults_when_no_file(sandbox):
    settings = config.config()
    assert settings["tts"] == "off"
    assert settings["size"] == 240
    assert settings["eyes_follow"] is True
    assert settings["sleep_after"] == 0
    # The approval feature is gone: the ask-before-acting key is not a default.
    assert "agent_ask" not in settings
    assert settings["listen"] == {
        "seconds": 4.0,
        "language": "",
        "source": "",
        "always": False,
        "ptt": False,
        "ptt_key": "F8",
    }
    assert settings["muted"] == {"listen": False, "voice": False}
    # The display layers, named as in the spec.
    assert settings["position_mode"] == "smart_follow"
    assert settings["idle_activity"] == "balanced"
    assert settings["motion_profile"] == "normal"
    assert settings["motion_style"] == "calm"
    assert settings["motion_on"] is True
    # The old switches are gone, not deprecated aliases.
    assert "world" not in settings
    assert "world_dwell" not in settings
    assert "position" not in settings
    assert "motion" not in settings
    # The ink follows the theme until the user picks one.
    assert settings["ink"] == "theme"
    assert settings["media"]["animation"] == "party"
    assert settings["media"]["hide_video"] is True
    # The chat agent follows Omarchy's default until the user picks one; the
    # workspace is Omi's own folder and Omi is visible at startup.
    assert settings["agent"] == ""
    assert settings["agent_dir"].endswith("omikomorebi/agent")
    assert settings["start_hidden"] is False
    assert settings["reply"] == {"speak": True}
    assert settings["language"] == ""
    assert settings["onboarded"] is False
    assert settings["onboarding_version"] == ""
    assert settings["avatar"] == "omi"


def test_a_stored_avatar_survives(sandbox):
    config.update({"avatar": "omi"})
    assert config.config()["avatar"] == "omi"


def test_an_unknown_avatar_falls_back_to_the_default(sandbox):
    write_stored({"avatar": "not-a-character"})
    assert config.config()["avatar"] == "omi"


def test_a_stored_ink_survives_the_theme_default(sandbox):
    # 1.0.0 defaulted to the Omarchy preset and every config write stores the
    # whole merged dict, so existing users keep their green; only a fresh
    # install follows the theme.
    write_stored({"ink": "#9ece6a"})
    assert config.config()["ink"] == "#9ece6a"


def test_stored_overrides(sandbox):
    config.update({"size": 320, "ink": "#9ECE6A"})
    settings = config.config()
    assert settings["size"] == 320
    assert settings["ink"] == "#9ECE6A"
    assert settings["tts"] == "off"  # untouched keys keep their defaults


def test_nested_dicts_merge_not_replace(sandbox):
    config.update({"muted": {"listen": True}})
    settings = config.config()
    assert settings["muted"]["listen"] is True
    assert settings["muted"]["voice"] is False  # the sibling default survives


def test_broken_file_falls_back_to_defaults(sandbox):
    path = config.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("{not json")
    assert config.config()["tts"] == "off"
    assert config.config()["size"] == 240


def test_a_section_stored_as_a_scalar_keeps_its_defaults(sandbox):
    """A config.json saved with `"listen": "x"` (before `config set` checked
    types) must not hand a string to the readers that call `.get`."""
    write_stored({"listen": "x", "muted": None, "media": [1], "ink": "theme"})
    settings = config.config()
    assert settings["listen"] == config.DEFAULTS["listen"]
    assert settings["muted"] == config.DEFAULTS["muted"]
    assert settings["media"] == config.DEFAULTS["media"]
    assert settings["ink"] == "theme"  # the rest of the file is kept


def test_update_deep_merges_and_persists(sandbox):
    settings = config.update({"motion_style": "jelly", "size": 180})
    assert settings["motion_style"] == "jelly"
    assert settings["motion_on"] is True  # default preserved by the merge
    assert settings["size"] == 180
    assert config.config()["motion_style"] == "jelly"


def test_set_provider(sandbox):
    assert config.set_provider("piper")["tts"] == "piper"
    assert config.set_provider("pocket")["tts"] == "pocket"
    assert config.set_provider("off")["tts"] == "off"
    # The soVITS arm is gone; the enum is closed to piper.
    for name in ("sovits", "sapi"):
        with pytest.raises(ValueError):
            config.set_provider(name)


def test_a_stored_sovits_choice_becomes_silence(sandbox):
    path = config.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('{"tts": "sovits", "sovits": {"url": "http://x"}}')
    settings = config.config()
    assert settings["tts"] == "off"
    assert "sovits" not in settings


def test_a_stored_a2ui_switch_is_dropped(sandbox):
    write_stored({"chat": {"a2ui": True}})
    assert "chat" not in config.config()


# A provider is never persisted with replies silenced. The two directions use
# different precedences: a stored mute wins on load, an explicit pick wins on
# write; `speak: true` with `tts: off` is a valid state in both.


def test_a_stored_speak_off_silences_a_provider(sandbox):
    write_stored({"tts": "piper", "reply": {"speak": False}})
    settings = config.config()
    assert settings["tts"] == "off"
    assert settings["reply"]["speak"] is False
    # The next write persists the normalized pair, not just the in-memory one.
    config.update({})
    raw = json.loads(config.config_path().read_text())
    assert raw["tts"] == "off"
    assert raw["reply"]["speak"] is False


def test_turning_speak_off_silences_an_existing_provider(sandbox):
    config.update({"tts": "kokoro"})
    assert config.config()["tts"] == "kokoro"
    settings = config.update({"reply": {"speak": False}})
    assert settings["tts"] == "off"
    assert settings["reply"]["speak"] is False
    assert config.config()["tts"] == "off"


def test_selecting_a_provider_turns_speak_back_on(sandbox):
    config.update({"reply": {"speak": False}})
    assert config.config()["tts"] == "off"
    settings = config.update({"tts": "pocket"})
    assert settings["tts"] == "pocket"
    assert settings["reply"]["speak"] is True
    assert config.config()["reply"]["speak"] is True
    # The dedicated provider verb obeys the same rule.
    config.update({"reply": {"speak": False}})
    assert config.set_provider("piper")["reply"]["speak"] is True
    assert config.config()["tts"] == "piper"


def test_speak_true_with_no_provider_is_preserved(sandbox):
    write_stored({"tts": "off", "reply": {"speak": True}})
    assert config.config()["reply"]["speak"] is True
    settings = config.update({"reply": {"speak": True}})
    assert settings["tts"] == "off"
    assert settings["reply"]["speak"] is True
    assert config.config() == settings


def test_enabled_matrix(sandbox):
    assert config.enabled() is False  # voice is off by default
    config.set_provider("piper")
    assert config.enabled() is True
    config.update({"muted": {"voice": True}})
    assert config.enabled() is False  # a muted mouth is not a mouth
    config.update({"muted": {"voice": False}})
    assert config.enabled() is True
    config.set_provider("off")
    assert config.enabled() is False


def test_an_upgraded_config_gets_the_wizard_once(sandbox):
    # An older file predates the wizard, but it has no version stamp for this
    # one: show setup once, then let `setup done` write both fields.
    write_stored({"size": 300, "onboarded": True})
    assert config.config()["onboarded"] is False


def test_a_current_version_stays_onboarded_across_restarts(sandbox):
    write_stored({
        "onboarded": True,
        "onboarding_version": config.ONBOARDING_VERSION,
    })
    assert config.config()["onboarded"] is True


def test_a_plugin_update_reopens_setup_once(sandbox, monkeypatch):
    write_stored({
        "onboarded": True,
        "onboarding_version": config.ONBOARDING_VERSION,
    })
    assert config.config()["onboarded"] is True
    monkeypatch.setattr(config, "ONBOARDING_VERSION", "newer")
    assert config.config()["onboarded"] is False


def test_an_explicit_setup_flag_is_honoured(sandbox):
    write_stored({
        "onboarded": False,
        "onboarding_version": config.ONBOARDING_VERSION,
    })
    assert config.config()["onboarded"] is False


# ------------------------------------------------------------------ migration


@pytest.mark.parametrize(
    "legacy, mode",
    [
        ("auto", "smart_follow"),
        ("corners", "window_corners"),
        ("gaps", "whitespace"),
        ("still", "free_placement"),
    ],
)
def test_legacy_position_names_are_migrated(sandbox, legacy, mode):
    write_stored({"position": legacy})
    settings = config.config()
    assert settings["position_mode"] == mode
    assert "position" not in settings


@pytest.mark.parametrize(
    "dwell, profile",
    [
        (8, "energetic"),
        (10, "energetic"),
        (20, "normal"),
        (45, "calm"),
        (60, "calm"),
    ],
)
def test_legacy_world_dwell_maps_to_the_nearest_profile(sandbox, dwell, profile):
    write_stored({"world_dwell": dwell})
    settings = config.config()
    assert settings["motion_profile"] == profile
    assert "world_dwell" not in settings


def test_legacy_world_off_means_no_autonomous_moves(sandbox):
    write_stored({"world": False, "world_dwell": 8})
    settings = config.config()
    assert settings["motion_profile"] == "off"
    assert "world" not in settings


def test_legacy_motion_object_migrates(sandbox):
    write_stored({"motion": {"on": False, "speed": 1.0, "style": "jelly"}})
    settings = config.config()
    assert settings["motion_style"] == "jelly"
    assert settings["motion_on"] is False
    assert "motion" not in settings


def test_new_keys_win_over_migrated_values(sandbox):
    write_stored(
        {
            "position": "gaps",
            "position_mode": "screen_corners",
            "world_dwell": 60,
            "motion_profile": "energetic",
            "motion": {"on": False, "style": "jelly"},
            "motion_style": "bouncy",
            "motion_on": True,
            "idle_activity": "lively",
        }
    )
    settings = config.config()
    assert settings["position_mode"] == "screen_corners"
    assert settings["motion_profile"] == "energetic"
    assert settings["motion_style"] == "bouncy"
    assert settings["motion_on"] is True
    assert settings["idle_activity"] == "lively"
    assert "position" not in settings
    assert "world_dwell" not in settings
    assert "motion" not in settings


def test_idle_activity_off_is_kept(sandbox):
    config.update({"idle_activity": "off"})
    assert config.config()["idle_activity"] == "off"


def test_migration_is_idempotent_and_persists_on_the_first_write(sandbox):
    write_stored({"position": "corners", "world_dwell": 60})
    first = config.config()
    second = config.config()
    assert first == second
    assert second["position_mode"] == "window_corners"
    assert second["motion_profile"] == "calm"

    config.update({})
    raw = json.loads(config.config_path().read_text())
    assert "position" not in raw
    assert "world_dwell" not in raw
    assert raw["position_mode"] == "window_corners"
    assert raw["motion_profile"] == "calm"


def test_save_leaves_no_temporary_file(sandbox):
    path = config.config_path()
    config.update({"size": 300})
    assert path.exists()
    assert not path.with_name(path.name + ".tmp").exists()
    assert sorted(p.name for p in path.parent.iterdir()) == ["config.json"]


def test_concurrent_updates_never_lose_a_setting(sandbox):
    """Every connection is a thread: two writers on different keys must both
    land, and neither may ever read a torn file and fall back to defaults."""
    import threading

    config.update({"ink": "theme"})
    errors = []
    torn = []

    def writer(key, values):
        try:
            for value in values:
                config.update({key: value})
                if config.config()["ink"] != "theme":
                    torn.append(key)
        except Exception as error:  # noqa: BLE001
            errors.append(error)

    threads = [
        threading.Thread(target=writer, args=("size", [160, 200, 240, 280] * 50)),
        threading.Thread(target=writer, args=("sleep_after", [0, 5, 15, 30] * 50)),
        threading.Thread(target=writer, args=("eyes_follow", [True, False] * 100)),
    ]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert errors == []
    assert torn == []
    final = config.config()
    assert (final["ink"], final["size"], final["sleep_after"], final["eyes_follow"]) == (
        "theme", 280, 30, False,
    )
    assert sorted(p.name for p in config.config_path().parent.iterdir()) == ["config.json"]


def test_the_config_is_private(sandbox):
    """0600 in a 0700 folder: not readable by other users even with a 0755 home."""
    config.update({"size": 300})
    path = config.config_path()
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700


def test_a_folder_from_an_older_build_is_tightened(sandbox):
    path = config.config_path()
    path.parent.mkdir(parents=True)
    path.parent.chmod(0o755)
    path.write_text("{}")
    path.chmod(0o644)
    config.update({"size": 300})
    assert path.stat().st_mode & 0o777 == 0o600
    assert path.parent.stat().st_mode & 0o777 == 0o700


def test_kokoro_is_an_accepted_provider_and_its_knobs_are_bounded(sandbox):
    config.update(
        {
            "tts": "kokoro",
            "kokoro": {"speed": 9, "keep_warm_s": -5, "quantization": "nope"},
        }
    )
    settings = config.config()
    assert settings["tts"] == "kokoro"
    assert settings["kokoro"]["speed"] == 2.0
    assert settings["kokoro"]["keep_warm_s"] == 0
    assert settings["kokoro"]["quantization"] == "fp32"
    assert config.set_provider("kokoro")["tts"] == "kokoro"


def test_pocket_is_an_accepted_provider_and_its_knobs_are_bounded(sandbox):
    config.update(
        {
            "tts": "pocket",
            "pocket": {
                "voice": "javert",
                "language": "klingon",
                "quantize": "yes",
                "keep_warm_s": -5,
            },
        }
    )
    settings = config.config()
    assert settings["tts"] == "pocket"
    assert settings["pocket"] == {
        "voice": "javert",
        "language": "english",
        "quantize": True,
        "keep_warm_s": 0,
    }
    config.update({"pocket": {"keep_warm_s": 99999}})
    assert config.config()["pocket"]["keep_warm_s"] == 3600
    assert config.set_provider("pocket")["tts"] == "pocket"


def test_an_unknown_provider_still_means_silence(sandbox):
    write_stored({"tts": "whisper"})
    assert config.config()["tts"] == "off"


def test_wakeword_knobs_are_bounded(sandbox):
    config.update(
        {
            "wakeword": {
                "enabled": "yes",
                "threshold": 3,
                "cooldown_s": 0,
                "input_gain": 99,
                "score_report_floor": -1,
                "vad": {
                    "min_silence_ms": 10,
                    "max_utterance_s": 99,
                    "pre_roll_ms": -5,
                    "empty_ms": 1,
                },
                "echo_guard": "sometimes",
            }
        }
    )
    wake = config.config()["wakeword"]
    assert wake["enabled"] is True
    assert wake["threshold"] == 0.99
    assert wake["cooldown_s"] == 0.5
    assert wake["input_gain"] == 8.0
    assert wake["score_report_floor"] == 0.0
    assert wake["vad"]["min_silence_ms"] == 400
    assert wake["vad"]["max_utterance_s"] == 30
    assert wake["vad"]["pre_roll_ms"] == 0
    assert wake["vad"]["empty_ms"] == 500
    assert wake["echo_guard"] == "always"
