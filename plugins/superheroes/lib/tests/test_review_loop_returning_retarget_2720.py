import json

from review_loop_fakes import World
from test_review_loop import next_session, state_of
from test_review_loop_inputs import git


def test_a_new_session_reviews_the_changes_exposed_by_retargeting(tmp_path):
    # axis: an unchanged head can expose an unreviewed file when the PR base changes
    world = World(tmp_path)
    git(world.root, "branch", "release", world.head())
    world.project.push("release")
    head = world.commit("flag = True\n", "flag.py")
    world.project.pr.update(baseRefName="release", headRefOid=head)
    read_pr = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(
        read_pr(ctx), baseRefName=world.project.pr["baseRefName"]
    )
    first = world.run()
    assert (first["read"], first["ending"]) == ("full", "reviewed"), first

    next_session(world)
    world.project.pr["baseRefName"] = "main"
    assert world.head() == head
    out = world.run()

    assert out["read"] in ("changed", "full"), out
    assert "look-A-1" in world.engine.keys()


def test_retarget_after_tests_pass_stops_a_returning_review(tmp_path):
    # axis: a saved local pass must not clear a returning review after the PR changes base
    world = World(tmp_path / "project")
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    result = tmp_path / "result.json"
    assert world.start("--result-file", str(result))["action"] == "run-tests"
    assert state_of(world)["read"] == "none"
    assert world.call("tests")["action"] == "again"
    assert state_of(world)["line"]["result"] == "pass"

    read_pr = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(read_pr(ctx), baseRefName="release")
    out = world.call("next")

    assert (out["ending"], out["testsPassed"]) == ("not reviewed", False), out
    assert json.loads(result.read_text())["action"] == "halt"


def test_a_pull_request_that_cannot_be_read_stops_no_returning_review(tmp_path):
    # axis: the look at the base after a saved pass; a read that fails taken for another base
    world = World(tmp_path / "project")
    world.run()
    next_session(world)
    world.start()
    world.call("tests")
    world.seams["pull_request"] = lambda ctx: None
    out = world.call("next")
    assert (out["read"], out["ending"], out["testsPassed"]) == ("none", "reviewed", True), out
