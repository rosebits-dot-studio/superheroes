from test_review_loop_inputs import github_links, in_repo


def test_a_fence_marker_in_a_closed_comment_links_no_example(tmp_path):
    # axis: an example's issue, in an HTML comment beside a fence-shaped line, taken as a link
    project = in_repo(tmp_path)
    project.pr["body"] = "<!--\n```\nCloses #98\n-->\n\nCloses #12.\n"
    project.pr["closingIssuesReferences"] = github_links(12)
    assert project.start()["issues"] == [12]
