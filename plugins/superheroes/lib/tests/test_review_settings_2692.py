"""#2692 order A: two review settings (items 22 and 23), both off by default, captured in the calibration pin.

A project that never stores either setting as JSON ``true`` gets today's pin: no ``reviewSettings`` key at all.
Fixtures follow ``test_calibration_pin_2502.py``: the default calibration store under a temp ``HOME``, no reader stubbed.
"""
import json
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import calibration_pin  # noqa: E402
import core_md  # noqa: E402
import mode_registry  # noqa: E402
import project_config as PC  # noqa: E402

_UNSET = object()
_SECRETS = {"name": "Secrets", "covers": ["secrets/*"], "why": "Holds keys.", "undo": "Hard: rotate the keys."}


def _core_file(repo):
    return os.path.join(mode_registry.project_store_dir(repo), "config", "core.md")


def _write_core(repo, no_sweep=_UNSET, ci_verify=_UNSET):
    config = {core_md.RISK_AREAS_KEY: [_SECRETS]}
    if no_sweep is not _UNSET:
        config["reviewNoSweep"] = no_sweep
    if ci_verify is not _UNSET:
        config["reviewCiVerify"] = ci_verify
    facts = {"verifyCommand": "npm test", "stackTags": ["node"], "threatModel": "single-user",
             "patterns": "- x: a.ts:1", "projectConfiguration": config}
    path = _core_file(repo)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(core_md.render_core(facts, "confirmed", "2026-06-26", "2026-06-26"))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    for var in ("SUPERHEROES_STORE_ROOT", "WORKHORSE_STORE_ROOT", "CLAUDE_CODE_REMOTE"):
        monkeypatch.delenv(var, raising=False)
    path = str(tmp_path / "repo")
    os.makedirs(path)
    subprocess.run(["git", "init", "-q", path], check=True)
    return path


def _session(tmp_path, name):
    folder = str(tmp_path / name)
    os.makedirs(folder)
    return folder


# (a) the registry items


@pytest.mark.parametrize("number, slug", [(22, "reviewNoSweep"), (23, "reviewCiVerify")])
def test_item_is_registered_boolean_default_off(number, slug):
    item = next(i for i in PC.ITEMS if i["slug"] == slug)
    assert item["number"] == number
    assert item["shape"] == "boolean"
    assert item["plugin_default"] is False
    assert item["home"] == PC.HOME_PROJECT_CONFIGURATION


def test_slug_constants_and_the_pin_slugs_agree():
    assert PC.REVIEW_NO_SWEEP_SLUG == "reviewNoSweep" and PC.REVIEW_CI_VERIFY_SLUG == "reviewCiVerify"
    assert dict(calibration_pin._SETTING_SLUGS) == {
        calibration_pin.NO_SWEEP: PC.REVIEW_NO_SWEEP_SLUG,
        calibration_pin.CI_VERIFY: PC.REVIEW_CI_VERIFY_SLUG,
    }
    assert (calibration_pin.REVIEW_SETTINGS_KEY, calibration_pin.NO_SWEEP, calibration_pin.CI_VERIFY) == (
        "reviewSettings", "noSweep", "ciVerify")


def test_ci_verify_setting_says_it_has_no_effect_in_its_name_and_its_record_label():
    item = next(i for i in PC.ITEMS if i["slug"] == "reviewCiVerify")
    assert "no effect" in item["name"] and "CI stands in" not in item["name"]
    import review_record_session as rs
    label = next(name for key, _pin, name in rs._SETTING_NAMES if key == "ciVerifyGate")
    assert "no effect" in label and "CI stands in" not in label


@pytest.mark.parametrize("slug", ["reviewNoSweep", "reviewCiVerify"])
def test_set_item_round_trips_true(tmp_path, slug):
    repo = str(tmp_path)
    store = str(tmp_path / "store")
    core_md.write(repo, {"verifyCommand": "npm test", "stackTags": ["node"], "threatModel": "single-user",
                         "patterns": "- x: a.ts:1"}, "confirmed", root=store, now="2026-06-26")
    got = PC.get_item(repo, slug, root=store)
    assert got["effective"] is False and got["source"] == "plugin-default"
    res = PC.set_item(repo, slug, True, root=store)
    assert res["action"] == "written", res
    got = PC.get_item(repo, slug, root=store)
    assert got["effective"] is True and got["source"] == "stamped"
    assert core_md.read_project_config_value(repo, slug, root=store)["value"] is True


# (b) the invariant: nothing stored, no key


def test_a_project_that_stores_neither_setting_has_no_review_settings_key(repo, tmp_path):
    _write_core(repo)
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert "reviewSettings" not in pin
    assert "reviewSettings" not in calibration_pin.load(str(tmp_path / "a"))
    assert calibration_pin.review_setting(pin, "noSweep") is False
    assert calibration_pin.review_setting(pin, "ciVerify") is False


# (c) stored true


def test_stored_true_for_no_sweep_alone(repo, tmp_path):
    _write_core(repo, no_sweep=True)
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert pin["reviewSettings"] == {"noSweep": True}
    assert calibration_pin.load(str(tmp_path / "a"))["reviewSettings"] == {"noSweep": True}
    assert calibration_pin.review_setting(pin, "noSweep") is True
    assert calibration_pin.review_setting(pin, "ciVerify") is False


def test_stored_true_for_ci_verify_alone(repo, tmp_path):
    _write_core(repo, ci_verify=True)
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert pin["reviewSettings"] == {"ciVerify": True}
    assert calibration_pin.review_setting(pin, "ciVerify") is True
    assert calibration_pin.review_setting(pin, "noSweep") is False


def test_stored_true_for_both(repo, tmp_path):
    _write_core(repo, no_sweep=True, ci_verify=True)
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert pin["reviewSettings"] == {"noSweep": True, "ciVerify": True}


def test_one_true_one_false_carries_only_the_true_one(repo, tmp_path):
    _write_core(repo, no_sweep=True, ci_verify=False)
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert pin["reviewSettings"] == {"noSweep": True}


# (d) anything but JSON true is off


@pytest.mark.parametrize("value", [False, "true", "True", 1, 0, None, [True], {"on": True}, "yes"])
@pytest.mark.parametrize("which", ["no_sweep", "ci_verify"])
def test_a_stored_value_that_is_not_json_true_adds_no_key(repo, tmp_path, which, value):
    _write_core(repo, **{which: value})
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert "reviewSettings" not in pin, pin.get("reviewSettings")


# E4: an absent, unreadable or corrupt core adds no key and raises nothing


def test_no_core_calibration_adds_no_key(repo, tmp_path):
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert pin["schema"] == calibration_pin.SCHEMA
    assert "reviewSettings" not in pin


def test_a_corrupt_core_adds_no_key(repo, tmp_path):
    path = _core_file(repo)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write("not core\n")
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert "reviewSettings" not in pin


def test_a_core_that_cannot_be_copied_adds_no_key(repo, tmp_path):
    os.makedirs(_core_file(repo))  # a folder where the file belongs: the copy records "unreadable"
    pin = calibration_pin.capture(repo, _session(tmp_path, "a"))
    assert pin["files"][calibration_pin.LABEL_CORE]["path"] is None
    assert "reviewSettings" not in pin


def test_review_settings_helper_never_raises_on_a_core_entry_without_a_path(repo):
    assert calibration_pin._review_settings(repo, {"path": None}) == {}
    assert calibration_pin._review_settings(repo, {}) == {}
    assert calibration_pin._review_settings(repo, None) == {}


# (e) review_setting truth table, E5


@pytest.mark.parametrize("pin, expected", [
    (None, False),
    ({}, False),
    ([], False),
    ("reviewSettings", False),
    ({"reviewSettings": None}, False),
    ({"reviewSettings": []}, False),
    ({"reviewSettings": [True]}, False),
    ({"reviewSettings": {}}, False),
    ({"reviewSettings": {"noSweep": False}}, False),
    ({"reviewSettings": {"noSweep": "true"}}, False),
    ({"reviewSettings": {"noSweep": 1}}, False),
    ({"reviewSettings": {"ciVerify": True}}, False),
    ({"reviewSettings": {"noSweep": True}}, True),
])
def test_review_setting_truth_table(pin, expected):
    assert calibration_pin.review_setting(pin, "noSweep") is expected


# (f) the pin reads the pinned copy


def test_the_pin_holds_the_value_read_at_capture_not_the_live_file(repo, tmp_path):
    _write_core(repo, no_sweep=True)
    session = _session(tmp_path, "a")
    first = calibration_pin.capture(repo, session)
    assert first["reviewSettings"] == {"noSweep": True}
    _write_core(repo, no_sweep=False)  # the live core flips after the session started
    again = calibration_pin.capture(repo, session)
    assert again == first
    assert again["reviewSettings"] == {"noSweep": True}
    with open(os.path.join(session, calibration_pin.PIN_DIR, calibration_pin.MANIFEST), encoding="utf-8") as fh:
        assert json.load(fh)["reviewSettings"] == {"noSweep": True}
    fresh = calibration_pin.capture(repo, _session(tmp_path, "b"))
    assert "reviewSettings" not in fresh


def test_the_setting_is_read_from_the_pinned_copy_not_the_live_path(repo, tmp_path, monkeypatch):
    _write_core(repo, ci_verify=True)
    seen = []
    real = core_md.read_project_config_value

    def spy(cwd, key, root=None, path=None):
        seen.append((key, path))
        return real(cwd, key, root=root, path=path)

    monkeypatch.setattr(core_md, "read_project_config_value", spy)
    session = _session(tmp_path, "a")
    pin = calibration_pin.capture(repo, session)
    pinned = pin["files"][calibration_pin.LABEL_CORE]["path"]
    assert pinned and pinned != _core_file(repo) and pinned.startswith(session)
    review = [(slug, path) for slug, path in seen if slug.startswith("review")]
    assert [slug for slug, _ in review] == ["reviewNoSweep", "reviewCiVerify"]
    assert all(path == pinned for _, path in review)
