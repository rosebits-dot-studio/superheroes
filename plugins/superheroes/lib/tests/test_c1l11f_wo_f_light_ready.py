"""C1-L11f (WO-F): a stacked light-lane layer has a moment to run the PR-mode handback check.

Read-only prose guards over handback.md: a stacked layer on any lane is opened as a draft and marked
ready only after the PR-mode handback check passes on its pushed head.
"""
import os
import re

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


def test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft():
    # axis: handback.md says a stacked layer on any lane opens as a draft and is ready only after the PR-mode handback check passes
    paragraph = _before_ready_paragraph()
    assert "open as drafts and are marked ready only after that PR-mode check passes" in paragraph
    # the category ends at "any lane": an exception written after it would narrow the rule
    category = re.search(r"a stacked layer on any lane([^,.;:]*)(.*?)\.(?= |$)", paragraph)
    assert category and not category.group(1).strip(), category
    # an exception set off by a comma narrows it too — see bite-proof record wo_2717_slim_builder
    assert not re.search(r"\b(except|excluding|unless|other than|but not)\b", category.group(2)), category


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
