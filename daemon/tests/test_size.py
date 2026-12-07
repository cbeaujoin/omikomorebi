"""The character's size range: the QML inputs and the daemon must agree.

`qml/plugins/Size.js` is what the slider, the wheel and the right-drag use;
`config.SIZE_*` is what the CLI and the startup push use. The test reads the
JS constants, so a change on one side fails here instead of letting the
Settings slider and the daemon disagree.
"""

import json
import re
from pathlib import Path

from omikomorebi import config

PLUGIN = Path(__file__).resolve().parents[2]
SIZE_JS = PLUGIN / "qml" / "plugins" / "Size.js"


def test_the_qml_constants_match_the_daemon():
    text = SIZE_JS.read_text()
    values = {
        name: int(value)
        for name, value in re.findall(r"^var (MIN|MAX|STEP) = (\d+)$", text, re.M)
    }
    assert values == {
        "MIN": config.SIZE_MIN,
        "MAX": config.SIZE_MAX,
        "STEP": config.SIZE_STEP,
    }


def test_normalize_size_clamps_and_rounds():
    assert config.normalize_size(80) == config.SIZE_MIN
    assert config.normalize_size(999) == config.SIZE_MAX
    assert config.normalize_size(247.6) == 248
    assert config.normalize_size("nope") == 240


def test_config_clamps_a_stored_size(sandbox):
    path = config.config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"size": 400}))
    assert config.config()["size"] == config.SIZE_MAX


def test_updating_a_size_clamps_before_saving(sandbox):
    assert config.update({"size": 400})["size"] == config.SIZE_MAX
    assert config.config()["size"] == config.SIZE_MAX
    assert config.update({"size": 80})["size"] == config.SIZE_MIN
