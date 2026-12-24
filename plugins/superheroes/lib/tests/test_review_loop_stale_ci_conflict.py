from test_review_loop_test_line import FakeCi, ci_run, pull_request, wait_ci


def test_a_conflict_on_the_old_pushed_commit_still_asks_for_the_final_commit():
    # axis: CI only applies a conflict result to the commit whose mergeability GitHub reported
    ci = FakeCi([ci_run()])
    pr = pull_request(mergeable="CONFLICTING", headRefOid="c" * 40)

    line, want = wait_ci(ci, pr=pr)

    assert (line["result"], want, ci.reads) == (None, "push", 0)
