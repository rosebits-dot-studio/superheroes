"""Tests for `review_loop_prompts`: the approved wording and nothing else, every name filled (#2720)."""
import hashlib
import pathlib
import re

import pytest

import review_loop_prompts as prompts

FIXTURE = pathlib.Path(__file__).parent / "fixtures" / "review_loop_wording.md"
FIXTURE_SHA = "6fcbf2e9905a0d5e6da36887c992e5ce624f1cfdcb7a67b4819affe11fbe99f6"
CONSTANTS = ("LOOK", "START_A", "START_B", "TEST_RULES_LOOK", "TEST_RULES_JSON", "TEST_RULES_CHECK",
             "DELTA_LINE", "DELTA_OUT", "PART", "FOCUS", "GROUPS_LOOK", "FINDINGS_CHECK",
             "FINDINGS_AGAIN", "FIX", "FIXES_CHECK")
NAMES = {"diff": "/path/to/repo/change.diff", "calibration": "CALIBRATION-TEXT", "issue": "ISSUE-TEXT"}
BUILDERS = {
    "look_a": lambda note: prompts.look("A", NAMES, note=note),
    "look_b": lambda note: prompts.look("B", NAMES, note=note),
    "groups_look": lambda note: prompts.groups_look(NAMES, [["users.py"]], note=note),
    "findings_check": lambda note: prompts.findings_check(NAMES, 2, [], [], note=note),
    "fixes_check": lambda note: prompts.fixes_check(NAMES, "abc123", [], [], note=note),
}


@pytest.mark.parametrize("name", CONSTANTS)
def test_constant_equals_block(name):
    # axis: a constant that differs by one byte from its approved block
    data = FIXTURE.read_bytes()
    assert hashlib.sha256(data).hexdigest() == FIXTURE_SHA
    blocks = re.findall(r"^`````text\n(.*?)\n`````$", data.decode("utf-8"), re.S | re.M)
    assert len(blocks) == len(CONSTANTS)
    assert getattr(prompts, name) == blocks[CONSTANTS.index(name)]


def test_fill_is_single_pass():
    # axis: a filled value that is scanned again for names
    out = prompts.fill("{diff} / {issue}", {"diff": "{issue}", "issue": "ISSUE-TEXT"})
    assert out == "{issue} / ISSUE-TEXT"


def test_unknown_name_raises():
    # axis: a name with no value reaches a reviewer unfilled
    with pytest.raises(ValueError, match="calibration"):
        prompts.fill("{calibration}", {"diff": "users.py"})
    assert prompts.fill('{"findings": []}', {}) == '{"findings": []}'


def test_splice_needs_exactly_one_match():
    # axis: an edit of the wording whose text is missing or occurs twice
    assert prompts.splice("one two", "two", "three") == "one three"
    for text in ("one", "two two"):
        with pytest.raises(ValueError):
            prompts.splice(text, "two", "three")


@pytest.mark.parametrize("builder", sorted(BUILDERS))
def test_note_reaches_every_prompt(builder):
    # axis: the one-time note is lost, misplaced, or sent blank
    build = BUILDERS[builder]
    bullet = ("\n- One thing to look at this time, from the person who asked for this review: "
              "the retry path.\n\nYou can read and search")
    assert bullet in build("the retry path")
    assert "One thing to look at" not in build(None)
    assert build("  ") == build(None)


@pytest.mark.parametrize("builder", ["look_a", "look_b", "groups_look", "findings_check"])
def test_issue_reaches_the_findings_check_alone(builder):
    # axis: the check of the findings is not told what the change was asked to do, or a look is
    prompt = BUILDERS[builder](None)
    if builder == "findings_check":
        assert "- What the change was asked to do: ISSUE-TEXT." in prompt
    else:
        assert "asked to do" not in prompt and "ISSUE-TEXT" not in prompt


def test_test_rules_reach_look_a_and_findings_check_only():
    # axis: the test-rule lines are missing from look A or the check, or sent to look B
    first = prompts.look("A", NAMES, test_rules=True)
    assert prompts.START_A + "\n" + prompts.TEST_RULES_LOOK + "\n" in first
    assert prompts.TEST_RULES_JSON + '"notRead": [' in first
    check = prompts.findings_check(NAMES, 2, [], [], test_rules=True)
    assert "\n" + prompts.TEST_RULES_CHECK + "\nMerge findings that one fix would settle" in check
    second = prompts.look("B", NAMES, test_rules=True)
    assert prompts.TEST_RULES_LOOK not in second and '"tests"' not in second
    assert second == prompts.look("B", NAMES)
    # axis: with the test rules off, neither look A nor the check carries them
    plain = prompts.look("A", NAMES)
    assert prompts.TEST_RULES_LOOK not in plain and '"tests"' not in plain
    assert prompts.TEST_RULES_CHECK not in prompts.findings_check(NAMES, 2, [], [])


def test_returning_look_names_the_delta():
    # axis: a returning look keeps the whole-change wording, or the part does not stand for the delta
    text = prompts.look("A", NAMES, delta="DELTA-TEXT")
    assert "What changed since that review: DELTA-TEXT. Read all of it" in text
    assert "the whole change is in /path/to/repo/change.diff, for context." in text
    assert prompts.DELTA_OUT in text
    assert "neither touched nor newly exposes are out" not in text

    part = {"k": 1, "n": 3, "files": ["users.py", "accounts.py"]}
    reader = " holds the whole change, which is too large for one reader. Your part (1 of 3) is "
    both = prompts.look("B", NAMES, delta="DELTA-TEXT", part=part)
    assert "since that review: DELTA-TEXT" + reader + "users.py, accounts.py. Read all of it" in both
    assert "the whole change is in /path/to/repo/change.diff, for context." in both
    split = prompts.look("A", NAMES, part=part)
    assert ("- The change: /path/to/repo/change.diff" + reader
            + "users.py, accounts.py. Read all of it.") in split

    grouped = prompts.groups_look(NAMES, [["users.py", "a.py"], ["b.py"]], delta="DELTA-TEXT")
    assert "What changed since that review: DELTA-TEXT." in grouped
    assert "\nGroup 1: users.py, a.py\nGroup 2: b.py\n" in grouped


def test_lists_and_the_second_ask_are_written_out():
    # axis: lists are not written as JSON or `none`, or the second ask loses its ids
    rows = [{"id": "L1-1", "title": "é {diff}"}]
    listed = '[\n {\n  "id": "L1-1",\n  "title": "é {diff}"\n }\n]'
    assert prompts.fix(rows).endswith("The problems:\n" + listed)
    assert prompts.fix([]).endswith("The problems:\nnone")
    check = prompts.findings_check(NAMES, 2, rows, [])
    assert "2 independent review(s)" in check and "The findings:\n" + listed in check
    again = prompts.findings_check(NAMES, 2, rows, [], again=["L1-1", "L2-1"])
    assert again == check + ("\n\nYou gave no answer for these findings: L1-1, L2-1. Decide each one "
                             "the same way and return the same JSON for them alone.")
    fixes = prompts.fixes_check(NAMES, "abc123", rows, [])
    assert "`git diff abc123 HEAD`.\n\n" + listed in fixes and fixes.endswith("(may be empty):\nnone")
    assert "ISSUE-TEXT" not in fixes
