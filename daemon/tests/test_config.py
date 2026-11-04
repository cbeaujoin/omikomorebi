"""The settings file: defaults, merge, persistence, provider/world switches."""

import json

import pytest

from omikomorebi import config


def test_config_path_honours_xdg(sandbox):
    assert config.config_path() == sandbox / "config" / "omikomorebi" / "config.json"


def test_defaults_when_no_file(sandbox):
    settings = config.config()
    assert settings["tts"] == "off"
    assert settings["world"] is True
    assert settings["world_dwell"] == 20.0
    assert settings["size"] == 240
    assert settings["listen"] == {
        "seconds": 4.0,
        "language": "",
        "source": "",
        "always": False,
    }
    assert settings["muted"] == {"listen": False, "voice": False}
    assert settings["motion"] == {"on": True, "speed": 1.0, "style": "calm"}
    assert settings["position"] == "auto"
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


def test_update_deep_merges_and_persists(sandbox):
    settings = config.update({"motion": {"style": "jelly"}, "size": 180})
    assert settings["motion"]["style"] == "jelly"
    assert settings["motion"]["on"] is True  # default preserved by the merge
    assert settings["size"] == 180
    assert config.config()["motion"]["style"] == "jelly"


def test_set_provider(sandbox):
    assert config.set_provider("piper")["tts"] == "piper"
    assert config.set_provider("sovits")["tts"] == "sovits"
    assert config.set_provider("off")["tts"] == "off"
    with pytest.raises(ValueError):
        config.set_provider("sapi")


def test_set_world(sandbox):
    assert config.set_world(False)["world"] is False
    assert config.config()["world"] is False
    assert config.set_world(True)["world"] is True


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


def test_an_existing_config_counts_as_onboarded(sandbox):
    path = config.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"size": 300}))
    assert config.config()["onboarded"] is True


def test_an_explicit_setup_flag_is_honoured(sandbox):
    path = config.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"onboarded": False}))
    assert config.config()["onboarded"] is False
