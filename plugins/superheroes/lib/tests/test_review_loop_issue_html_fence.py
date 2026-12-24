from review_loop_inputs import issue_text
from test_review_loop_inputs import in_repo, read


def test_issue_example_after_raw_html_does_not_stop_startup(tmp_path):
    # axis: literal backticks inside raw HTML cannot expose a closing line inside the next code fence
    project = in_repo(tmp_path)
    project.pr["body"] = (
        "Closes #12.\n\n"
        "<div>\n```\n</div>\n\n"
        "```\nCloses #98\n\n```\n"
    )
    project.issues[12] = {"title": "Real issue", "body": "What: make the change\n\nDoD: verified"}

    ctx = project.start()
    asked = read(issue_text(ctx, project.session, run=project.run))

    assert ctx["issues"] == [12]
    assert "## Issue #12: Real issue" in asked
