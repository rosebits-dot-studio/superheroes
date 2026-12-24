"""A dropped finding needs a citation to a positive source line."""
import pytest

import review_loop_answers as answers


@pytest.mark.parametrize("zero", ["0", "\u0660"])
def test_zero_line_citation_cannot_drop_a_finding(zero):
    # axis: a citation to line zero cannot settle an Important finding
    finding = {
        "severity": "Important",
        "title": "Lost write",
        "file": "users.py",
        "line": 1,
        "situation": "Two saves overlap",
        "effect": "One write is lost",
        "proof": "users.py:1",
        "fix": "Serialize the saves",
    }
    raised = answers.raise_findings("1", {"findings": [finding]})["raised"]
    payload = {
        "findings": [],
        "dropped": [{"id": "L1-1", "why": "users.py:%s guards it" % zero, "security": "no"}],
    }
    result = answers.check_findings(raised, payload)
    assert result["dropped"] == []
    assert result["ask"] == ["L1-1"]
