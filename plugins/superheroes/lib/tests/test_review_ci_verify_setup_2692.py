"""#2692 review round 1: a project with the CI-verify setting on and a declared CI workflow starts a review
with no local verify command; every other project with no command is still refused at Setup.

Fixtures follow ``test_review_settings_2692.py``: the default calibration store under a temp ``HOME``.
The Setup lines are run as ``test_review_only_removed_c1l3.py`` runs them.
"""
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_md  # noqa: E402
import mode_registry  # noqa: E402
import review_code_config  # noqa: E402
import test_review_only_removed_c1l3 as C1L3  # noqa: E402

_UNSET = object()


def _write_core(repo, ci_verify=_UNSET, workflow=_UNSET, verify=None):
    config = {}
    if ci_verify is not _UNSET:
        config["reviewCiVerify"] = ci_verify
    if workflow is not _UNSET:
        config["ciWorkflow"] = workflow
    facts = {"verifyCommand": verify, "stackTags": ["node"], "threatModel": "single-user",
             "patterns": "- x: a.ts:1", "projectConfiguration": config}
    path = os.path.join(mode_registry.project_store_dir(repo), "config", "core.md")
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(core_md.render_core(facts, "confirmed", "2026-06-26", "2026-06-26"))


@pytest.fixture
def repo(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path / "home"))
    for var in ("SUPERHEROES_STORE_ROOT", "WORKHORSE_STORE_ROOT", "CLAUDE_CODE_REMOTE"):
        monkeypatch.delenv(var, raising=False)
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", os.devnull)
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    path = str(tmp_path / "repo")
    os.makedirs(path)
    subprocess.run(["git", "init", "-q", path], check=True)
    return path


def test_the_setting_with_a_declared_workflow_lifts_the_no_command_refusal(repo):
    # axis: with no local command, the CI-verify setting on and a declared workflow let the review start — see bite-proof record i2692_ci_verify (H16)
    _write_core(repo, ci_verify=True, workflow="CI")
    out = review_code_config.resolve(repo)
    assert out["verifyRefusal"] is None and out["ciVerify"] is True and out["verifyCommand"] == "none", out


@pytest.mark.parametrize("ci_verify, workflow", [
    (_UNSET, "CI"), (False, "CI"), ("true", "CI"), (1, "CI"), (True, _UNSET), (True, ""),
], ids=["setting-absent", "setting-off", "setting-string", "setting-number", "no-workflow", "empty-workflow"])
def test_anything_short_of_both_keeps_the_no_command_refusal(repo, ci_verify, workflow):
    # axis: only the JSON boolean true and a readable declared workflow lift the refusal
    _write_core(repo, ci_verify=ci_verify, workflow=workflow)
    out = review_code_config.resolve(repo)
    assert out["verifyRefusal"]["reason"] == review_code_config.VERIFY_REFUSAL_REASON, out
    assert out["ciVerify"] is False and out["verifyCommand"] == "none"


def test_setup_reads_the_setting_through_the_pins_own_reader(repo, monkeypatch):
    # axis: Setup and pin capture share one reading rule for the setting, so the pin's reader decides — see bite-proof record i2692_ci_verify (H18)
    import calibration_pin
    _write_core(repo, ci_verify=True, workflow="CI")
    seen = []

    def reader(root, path):
        seen.append(path)
        return {}

    monkeypatch.setattr(calibration_pin, "review_settings_at", reader)
    out = review_code_config.resolve(repo)
    assert seen == [calibration_pin.mode_core(repo)]
    assert out["ciVerify"] is False and out["verifyRefusal"] is not None


def test_a_configured_command_is_kept_and_the_ci_flag_stays_off(repo):
    _write_core(repo, ci_verify=True, workflow="CI", verify="npm test")
    out = review_code_config.resolve(repo)
    assert out["verifyRefusal"] is None and out["verifyCommand"] == "npm test" and out["ciVerify"] is False


@C1L3.needs_jq
def test_setup_goes_on_with_none_when_the_resolver_reports_the_ci_mode():
    code, out, err = C1L3._run_verify_refusal(
        '{"verifyCommand": "none", "verifyRefusal": null, "ciVerify": true}')
    assert code == 0, (out, err)
    assert out == "none" and err == ""


@C1L3.needs_jq
@pytest.mark.parametrize("verify_json", [
    '{"verifyCommand": "none", "verifyRefusal": null, "ciVerify": false}',
    '{"verifyCommand": "none", "verifyRefusal": null}',
    '{"verifyCommand": "none", "verifyRefusal": {"reason": "verify-command-required", "message": "m"}, "ciVerify": true}',
], ids=["ci-off", "ci-absent", "refusal-wins"])
def test_setup_still_refuses_without_the_ci_mode(verify_json):
    code, out, err = C1L3._run_verify_refusal(verify_json)
    assert code == 1, (out, err)
    assert err.startswith("review-code: ")
