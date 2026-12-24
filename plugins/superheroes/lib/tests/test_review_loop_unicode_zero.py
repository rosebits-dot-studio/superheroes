import review_loop_answers as answers
from test_review_loop_answers import _drop, _raised


def test_unicode_zero_cannot_drop_a_finding():
    # axis: a zero source line cannot settle a finding when written with a non-ASCII digit
    raised = _raised(1)
    invalid = answers.check_findings(raised, {
        "findings": [], "dropped": [_drop("users.py:\u0660 guards it")],
    })
    assert invalid["dropped"] == []
    assert invalid["ask"] == ["L1-1"]

    valid = answers.check_findings(raised, {
        "findings": [], "dropped": [_drop("users.py:\u0661 guards it")],
    })
    assert [row["id"] for row in valid["dropped"]] == ["L1-1"]
    assert valid["ask"] == []
