import pytest

import review_loop_answers as answers
from test_review_loop_answers import _drop, _raised


@pytest.mark.parametrize("digits", ["\u0660", "0\u0660"])
def test_a_citation_to_numeric_zero_cannot_drop_a_finding(digits):
    # axis: an Important finding remains open when its only citation has numeric line zero
    result = answers.check_findings(_raised(1), {
        "findings": [],
        "dropped": [_drop(f"The existing guard is at users.py:{digits}")],
    })
    assert result["dropped"] == []
    assert result["ask"] == ["L1-1"]
