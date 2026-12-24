import review_loop_answers as answers


def test_a_code_span_preserves_the_unread_range():
    # axis: a code-formatted range leaves the file unread only when a changed line is inside it
    payload = {"notRead": ["`notes.md:70-87`"], "tests": None}

    outside = answers.unread(payload, ["notes.md"], touched={"notes.md": [100]}, final=True)
    inside = answers.unread(payload, ["notes.md"], touched={"notes.md": [87]}, final=True)

    assert outside["files"] == []
    assert inside["files"] == ["notes.md"]
