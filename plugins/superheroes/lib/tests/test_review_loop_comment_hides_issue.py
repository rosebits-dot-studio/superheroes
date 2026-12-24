from test_review_loop_inputs import in_repo


def test_a_fence_marker_in_a_closed_comment_does_not_hide_the_issue(tmp_path):
    # axis: a visible closing line survives a fence-shaped line in a preceding HTML comment
    project = in_repo(tmp_path)
    project.pr["body"] = "<!--\n```\nCloses #98\n-->\n\nCloses #12.\n"
    assert project.start()["issues"] == [12]
