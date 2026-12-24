"""C1-L11e (WO-B): the doctrine says a stacked layer catches up at handback.

Read-only prose guards over the edited docs: a review session reads a stacked layer against the
lower-layer commit it pinned, a lower-layer move never stops or restarts it, and the layer catches up
before handback (a `--no-ff` merge, verify on the merged head, a returning review of the catch-up),
with the handback check refusing `stack-not-caught-up` until it has.
"""
import os
import re
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
_PLUGIN = os.path.dirname(_LIB)

if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

import transition_notes  # noqa: E402

_NATIVE_STACKS = os.path.join(_PLUGIN, "rubric", "native-stacks.md")
_REVIEW_SKILL = os.path.join(_PLUGIN, "skills", "review-code", "SKILL.md")
_ROUND_DRIVER = os.path.join(_PLUGIN, "skills", "review-code", "reference", "round-driver.md")
_HANDBACK = os.path.join(_PLUGIN, "skills", "workhorse", "reference", "handback.md")
_TRANSITION = os.path.join(_PLUGIN, "TRANSITION.md")


def _text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _flat(text):
    return " ".join(text.split())


def _slice(text, start_heading, end_heading):
    start = text.index(start_heading)
    end = text.index(end_heading, start + len(start_heading))
    return text[start:end]


def _stays_current():
    return _flat(_slice(_text(_NATIVE_STACKS), "## How a stack stays current", "## Anti-patterns"))


# --- rubric/native-stacks.md -----------------------------------------------------------------------

def test_native_stacks_names_the_pinned_commit_and_the_catch_up_at_handback():
    # axis: the section says the session reads the pinned lower-layer commit and the layer catches up at handback
    section = _stays_current()
    assert "the lower-layer commit it pinned when it started, for its whole run" in section
    assert "a lower-layer move never stops or restarts it" in section
    assert "before the layer hands back" in section
    assert "local `--no-ff` merge" in section
    assert "runs the calibrated verify on the merged head" in section


def test_native_stacks_reviews_the_catch_up_as_a_returning_review():
    # axis: the catch-up is a returning review of the layer's own changed lines, empty when none changed
    section = _stays_current()
    assert "returning review session" in section
    assert "only what the catch-up changed in the layer's own lines" in section
    assert "empty returning round that carries the earlier review" in section
    assert "re-checked against the caught-up head" in section


def test_native_stacks_names_the_handback_check_refusal():
    # axis: the handback check refuses stack-not-caught-up until the pushed head holds the lower layer's head
    section = _stays_current()
    assert "lib/vet_slot.py handback --pr <n> --repo <owner/name>" in section
    assert "`stack-not-caught-up`" in section


def _assert_mid_review_catch_up_is_refused(section):
    """The one sentence about an open review loop forbids; a match on its topic alone also takes the opposite rule."""
    about = [s for s in re.split(r"(?<=[.:]) ", section) if "review loop is open" in s]
    assert len(about) == 1, about
    rule = about[0]
    assert re.search(r"\bbrought current\b", rule), rule
    # every mention of the act is refused, and nothing in the sentence lets one method through
    assert not re.search(r"(?<!\bnot )(?<!\bnever )(?<!\bnot be )(?<!\bnever be )\bbrought current\b", rule), rule
    assert not re.search(r"\b(but|except|unless|only)\b", rule), rule
    assert bool(re.search(r"\bmerge", rule)) == bool(re.search(r"\brebas", rule)), rule


@pytest.mark.parametrize("rule", [
    "A layer is never brought current, by merge or rebase, while its review loop is open.",
    "A layer must not be brought current by rebase or merge while its review loop is open.",
    "While its review loop is open, a layer must never be brought current.",
])
def test_the_mid_review_guard_takes_any_wording_of_the_ban(rule):
    # axis: the guard reads which act is banned, not one phrasing of the ban
    _assert_mid_review_catch_up_is_refused(rule)


@pytest.mark.parametrize("rule", [
    "A layer is brought current by merge, but not by rebase, while its review loop is open.",
    "A layer is not brought current by rebase, but is by merge, while its review loop is open.",
    "A layer is not brought current by rebase while its review loop is open.",
    "A layer is brought current by merge while its review loop is open, and never rebased.",
    "A layer is not brought current, by merge or rebase, while its review loop is open unless the base moved.",
])
def test_the_mid_review_guard_refuses_any_wording_that_lets_a_method_through(rule):
    # axis: a negation on another act, one method left out, or an exception all permit a mid-review catch-up — see bite-proof record wo_2717_slim_builder
    with pytest.raises(AssertionError):
        _assert_mid_review_catch_up_is_refused(rule)


def test_native_stacks_keeps_never_bring_current_mid_review():
    # axis: the section keeps the rule that a layer is not brought current while its review loop is open
    section = _stays_current()
    _assert_mid_review_catch_up_is_refused(section)
    assert "`moved`" in section


def test_native_stacks_holds_no_stop_and_restart_wording():
    # axis: the section has no retired token and no stop, abandon or new-session wording for a lower-layer move
    section = _stays_current()
    for banned in ("stack-lower-moved", "stack-lower-ahead", "starts a new session", "abandoned"):
        assert banned not in section, banned


def test_native_stacks_pushes_a_layer_before_its_review():
    # axis: a layer is pushed with its draft PR open before review-code starts, and pushed again
    # after local fix commits before a fresh review session (#2622)
    section = _flat(_slice(_text(_NATIVE_STACKS), "## A layer is pushed before its review", "## Anti-patterns"))
    assert "pushes the layer's branch and has its draft pull request open" in section
    assert "before `review-code` starts on a layer" in section
    assert "pushes them again before any fresh review session" in section
    assert "`no-pull-request`" in section


# --- review-code ----------------------------------------------------------------------------------

def test_review_code_docs_hold_no_retired_stack_tokens():
    # axis: neither the review-code skill nor the round-driver reference keeps a retired token or identifier
    for path in (_REVIEW_SKILL, _ROUND_DRIVER):
        text = _text(path)
        for banned in ("stack-lower-moved", "stack-lower-ahead", "stackLower", "STACK_LOWER"):
            assert banned not in text, (os.path.basename(path), banned)


def test_review_code_skill_says_the_session_reads_the_pinned_base_and_catches_up_at_handback():
    # axis: the stacked-PR line names the pinned base, that a move never stops the review, and the returning review
    line = _text(_REVIEW_SKILL).split("- **A stacked pull request:**", 1)[1]
    text = _flat(re.split(r"\n(?=- |#+ )", line, maxsplit=1)[0])  # up to the next bullet, the next heading or the end
    assert "pins the base commit" in text
    assert "never stops the review" in text
    assert "catches up at handback" in text
    assert "returning review" in text
    assert "rubric/native-stacks.md` § How a stack stays current" in text


# --- the builder's catch-up rules (native-stacks.md) ------------------------------------------------

def test_native_stacks_layer_lane_names_the_catch_up_before_handback():
    # axis: a layer's own lane steps say it catches up before handback, as § How a stack stays current says
    step = _flat(_slice(_text(_NATIVE_STACKS), "3. **Catch up.**", "4. **Hand back.**"))
    assert "Before handback, bring the layer current with the layer below" in step
    assert "(#how-a-stack-stays-current)" in step
    assert "`stack-not-caught-up`" in _stays_current()


def test_native_stacks_names_the_catch_up_between_review_sessions():
    # axis: the catch-up never happens inside an open review loop, after handback included
    section = _stays_current()
    _assert_mid_review_catch_up_is_refused(section)
    assert "After handback, a catch-up" in section
    assert "`--no-ff` merge" in section
    assert "returning review" in section
    assert "start a new session" not in section


# --- handback.md and TRANSITION.md ------------------------------------------------------------------

def test_handback_reference_names_the_pr_mode_handback_check():
    # axis: handback.md has the builder run the PR-mode handback check, naming its stacked-layer refusal
    text = _flat(_text(_HANDBACK))
    assert "vet_slot.py\" handback --pr <n> --repo <owner/name>" in text
    assert "`stack-not-caught-up`" in text


def test_transition_has_the_catch_up_note_and_no_retired_token():
    # axis: TRANSITION.md carries the catch-up subsection (wherever release day moved it) and never the retired lower-layer-moved token
    text = transition_notes.transition_text(_PLUGIN)
    heading = "### Review: a stacked layer catches up at handback"
    start = text.index(heading)
    following = re.search(r"^#{2,3} ", text[start + len(heading):], re.M)
    end = start + len(heading) + following.start() if following else len(text)
    note = text[start:end]
    assert "stack-lower-moved" not in note
