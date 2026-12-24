# Structural check that bootstrap skills omit retired reconciliation + surface the coalesced nudge.
import os
import re
import pytest

from skill_surface import surface_text

_SKILLS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "skills")

BOOTSTRAP_NO_RECONCILE_SKILLS = [
    "review-init", "review-code", "test-pilot-init",
]
NUDGE_SKILLS = ["review-init", "old-loop-setup",
                "test-pilot-init", "test-pilot-plan", "test-pilot-execute"]
# A full-lane review's page runs no nudge; the old loop's setup page still does.
_OLD_LOOP_SETUP = os.path.join(_SKILLS, "review-code", "reference", "setup.md")
# Snippet N uses $ROOT_DIR; these run skills must define it (the review-crew skills + test-pilot-init already do).
ROOTDIR_SKILLS = ["test-pilot-plan", "test-pilot-execute"]


def _skill(name):
    if name == "old-loop-setup":
        with open(_OLD_LOOP_SETUP, encoding="utf-8") as fh:
            return fh.read()
    return surface_text(name)


# NOTE: Both test functions below are STRUCTURAL string-presence checks only.
# They verify the required substrings exist (or are absent) somewhere in the skill file, but do NOT
# verify correct placement or gating of the snippet (e.g. that Snippet N is in the resolver block).
@pytest.mark.parametrize("name", BOOTSTRAP_NO_RECONCILE_SKILLS)
def test_bootstrap_skill_does_not_reconcile_mode(name):
    body = _skill(name)
    assert "reconcile --mode" not in body, (
        f"{name} bootstrap must not invoke reconcile --mode — authoritative mode writes belong "
        "on configure's owner-authorized migration path only (FR-3/#1136)"
    )


@pytest.mark.parametrize("name", NUDGE_SKILLS)
def test_run_surfaces_coalesced_nudge(name):
    body = _skill(name)
    assert "mode_reconcile.py" in body and re.search(
        r'^[ \t]*NUDGE_MSG=[^\n]*mode_reconcile\.py"?[ \t]+signals\b',
        body,
        re.MULTILINE,
    ), f"{name} must surface the coalesced reconcile nudge via mode_reconcile signals (FR-7/8)"


@pytest.mark.parametrize("name", ROOTDIR_SKILLS)
def test_nudge_skill_defines_root_dir(name):
    assert re.search(
        r"^[ \t]*ROOT_DIR=",
        _skill(name),
        re.MULTILINE,
    ), f"{name} must assign ROOT_DIR before the nudge snippet uses $ROOT_DIR"
