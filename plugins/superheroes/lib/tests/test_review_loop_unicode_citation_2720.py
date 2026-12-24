import review_loop_answers as answers
from test_review_loop_answers import _drop, _raised


def test_unicode_zero_cannot_drop_a_finding():
    # axis: a Unicode digit for zero leaves the finding open and a positive Unicode line resolves it
    raised = _raised(1)
    zero = answers.check_findings(raised, {
        "findings": [], "dropped": [_drop(f"users.py:{chr(0x0660)} guards it")],
    })
    assert zero["dropped"] == []
    assert zero["ask"] == ["L1-1"]

    one = answers.check_findings(raised, {
        "findings": [], "dropped": [_drop(f"users.py:{chr(0x0661)} guards it")],
    })
    assert [row["id"] for row in one["dropped"]] == ["L1-1"]
    assert one["ask"] == []
