import pytest

import review_loop_answers as answers
from test_review_loop_answers import _drop, _raised


@pytest.mark.parametrize("zero", ["0", "\u0660"])
def test_drop_requires_a_positive_line_number(zero):
    # axis: citing line zero leaves a raised finding for the findings check to answer again
    raised = _raised(1)
    invalid = answers.check_findings(raised, {
        "findings": [], "dropped": [_drop("The existing guard is at users.py:" + zero)],
    })
    assert invalid["dropped"] == []
    assert invalid["ask"] == ["L1-1"]

    valid = answers.check_findings(raised, {
        "findings": [], "dropped": [_drop("The existing guard is at users.py:1")],
    })
    assert [row["id"] for row in valid["dropped"]] == ["L1-1"]
    assert valid["ask"] == []
