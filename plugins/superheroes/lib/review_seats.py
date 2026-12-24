#!/usr/bin/env python3
"""The one home of the review seat-to-dimension association: which agent seat reviews which lens.

A leaf (imports no plugin module): dispatch (`round_driver`, `review_round_policy`) and the learning
loop's tally (`review_learning`) both read it, so a seat rename or a lens change is made here once.
It is also the one home of the names the tally shows for the review program's own reviewers.
"""
import re

# The five shared code-leg reviewers, each to its agent-file stem.
AGENT_SUFFIX = {"architecture-reviewer": "architecture", "code-reviewer": "code",
                "security-reviewer": "security", "test-role": "test",
                "premortem-reviewer": "premortem"}
# A seat stem (or a finding's policy-subject word) to its rubric dimension label.
SUBJECT_FALLBACK = {
    "test": "Test",
    "security": "Security",
    "code": "Code",
    "architecture": "Architecture",
    "failure": "Failure-Mode",
    "premortem": "Failure-Mode",
}


def dimension_label(seat):
    """The rubric dimension label a seat reviews, or None for a seat outside the shared five."""
    stem = AGENT_SUFFIX.get(seat)
    return SUBJECT_FALLBACK.get(stem.split("-")[0].lower()) if isinstance(stem, str) and stem else None


# The lower-cased dimension label to its seat (the inverse of `dimension_label`).
DIMENSION_SEAT = {dimension_label(seat).lower(): seat for seat in AGENT_SUFFIX}


# The review program's reviewers: each tally name with the form of its row names.
_LOOP_ROWS = (
    ("look A", r"look-a-[0-9]+"),
    ("look B", r"look-b-[0-9]+"),
    ("look over the groups", r"look-groups"),
    ("check of the findings", r"check-[0-9]+"),
    ("check of the fixes", r"fixes-[0-9]+"),
)
LOOP_REVIEWERS = tuple(reviewer for reviewer, _form in _LOOP_ROWS)


def loop_reviewer(name):
    """The tally name of a review program's reviewer row, or None for any other name (a search, a tests row, a seat)."""
    if not isinstance(name, str):
        return None
    for reviewer, form in _LOOP_ROWS:
        # axis: a row is a reviewer only by its whole name, in any case, perhaps asked again
        if re.fullmatch(form + r"(?:-again)?", name, re.IGNORECASE | re.ASCII):
            return reviewer
    return None
