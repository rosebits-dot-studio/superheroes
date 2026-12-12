"""The manifest's userConfig has the shape the mod's settingsFrom reads (#1814)."""

import json
import os
import re

_PLUGIN_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_the_manifest_user_config_has_the_shape_the_mod_reads():
    with open(os.path.join(_PLUGIN_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        config = json.load(f)["userConfig"]

    for key in ("autoCheckpointTokens", "autoCheckpointAllowance"):
        spec = config[key]
        assert all(isinstance(spec[field], (int, float)) for field in ("default", "min", "max"))
        assert spec["min"] <= spec["default"] <= spec["max"]
    mode = config["autoCheckpointMode"]
    assert mode["default"] in mode["options"]


def test_the_mod_tests_copy_of_the_shipped_user_config_equals_the_manifests():
    with open(os.path.join(_PLUGIN_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        shipped = json.load(f)["userConfig"]
    with open(os.path.join(_PLUGIN_ROOT, "hooks", "mod", "register.test.ts"), encoding="utf-8") as f:
        source = f.read()

    begin = source.find("// BEGIN shipped userConfig")
    assert begin != -1, "register.test.ts is missing the '// BEGIN shipped userConfig' marker"
    end = source.find("// END shipped userConfig", begin)
    assert end != -1, "register.test.ts is missing the '// END shipped userConfig' marker"
    quoted = re.search(r"`(.*?)`", source[begin:end], re.DOTALL)
    assert quoted, "no backtick-quoted JSON between the BEGIN and END shipped userConfig markers"
    try:
        copy = json.loads(quoted.group(1))
    except ValueError as e:
        raise AssertionError(f"the shipped userConfig copy in register.test.ts is not valid JSON: {e}")

    assert copy == shipped


def test_the_auto_checkpoint_mode_defaults_to_click_only():
    with open(os.path.join(_PLUGIN_ROOT, ".claude-plugin", "plugin.json"), encoding="utf-8") as f:
        mode = json.load(f)["userConfig"]["autoCheckpointMode"]

    assert mode["default"] == "click-only"
    assert {"auto", "click-only", "off"} <= set(mode["options"])
