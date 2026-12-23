"""C1-L11f (WO-F): a stacked light-lane layer has a moment to run the PR-mode handback check.

Read-only prose guards over handback.md: a stacked layer on any lane is opened as a draft and marked
ready only after the PR-mode handback check passes on its pushed head.
"""
import os
import re

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
_PLUGIN = os.path.dirname(_LIB)

_HANDBACK = os.path.join(_PLUGIN, "skills", "workhorse", "reference", "handback.md")


def _text(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _flat(text):
    return " ".join(text.split())


def _slice(text, start_heading, end_heading):
    start = text.index(start_heading)
    end = text.index(end_heading, start + len(start_heading))
    return text[start:end]


def _before_ready_paragraph():
    # the paragraph that opens "Before the ready marking" runs to the next paragraph, "When a PR closes"
    return _flat(_slice(_text(_HANDBACK), "Before the ready marking", "When a PR closes or is superseded"))


def _assert_a_stacked_layer_waits_as_a_draft(paragraph):
    """One sentence says both that the listed pull requests wait as drafts and that a stacked layer is one of them."""
    about = [s for s in re.split(r"(?<=\.) ", paragraph) if "a stacked layer on any lane" in s]
    assert len(about) == 1, about
    said, listed = about[0].split(":", 1) if ":" in about[0] else (about[0], "")
    # axis: the rule before the colon governs the list after it — see bite-proof record wo_2717_slim_builder
    assert re.search(r"\bdrafts?\b.*\bready only after\b.*\bcheck passes\b", said), said
    assert not re.search(r"\b(not|never)\b", said), said
    # the category ends at "any lane": an exception written after it would narrow the rule
    category = re.search(r"a stacked layer on any lane([^,.;:]*)(.*)", listed)
    assert category and not category.group(1).strip(" ."), about[0]
    # an exception set off by a comma narrows it too — see bite-proof record wo_2717_slim_builder
    assert not re.search(r"\b(except|excluding|unless|other than|but not|ready)\b", listed), listed


def test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft():
    # axis: handback.md says a stacked layer on any lane opens as a draft and is ready only after the PR-mode handback check passes
    _assert_a_stacked_layer_waits_as_a_draft(_before_ready_paragraph())


_WAITS = "Two kinds open as drafts and are marked ready only after that check passes: "


@pytest.mark.parametrize("paragraph", [
    _WAITS + "a light-lane pull request with a finding. A stacked layer opens ready, so a stacked layer on any lane skips it.",
    _WAITS + "a light-lane pull request with a finding, while a stacked layer on any lane opens ready.",
    _WAITS + "a stacked layer on any lane but not a light one.",
    "Two kinds do not open as drafts and are marked ready only after that check passes: a stacked layer on any lane.",
])
def test_the_draft_guard_refuses_a_rule_that_leaves_the_stacked_layer_out(paragraph):
    # axis: the draft rule and the stacked layer in one passage are not enough; the rule must govern the layer
    with pytest.raises(AssertionError):
        _assert_a_stacked_layer_waits_as_a_draft(paragraph)


def test_the_draft_guard_takes_another_wording_of_the_rule():
    # axis: the guard reads the rule's parts, not the page's sentence
    _assert_a_stacked_layer_waits_as_a_draft(
        "These wait as a draft and become ready only after the check passes: a light-lane one, and a stacked layer on any lane.")


def test_handback_before_ready_paragraph_names_the_stacked_light_lane_sequence():
    # axis: handback.md's before-ready paragraph gives the stacked light-lane sequence — push, open as a draft, run the PR-mode handback check, fix until ok, mark ready — see bite-proof record c1l11f_wo_f_light_ready
    paragraph = _before_ready_paragraph()
    assert "stacked light-lane layer" in paragraph
    assert "push, open the PR as a draft" in paragraph
    assert "run `vet_slot.py handback --pr <n> --repo <owner/name>` on it" in paragraph
    assert "until it prints `\"ok\": true`" in paragraph
    assert "then mark it ready" in paragraph
    draft = paragraph.index("open the PR as a draft")
    check = paragraph.index("run `vet_slot.py handback --pr <n> --repo <owner/name>` on it")
    assert draft < check < paragraph.index("until it prints") < paragraph.index("then mark it ready")
