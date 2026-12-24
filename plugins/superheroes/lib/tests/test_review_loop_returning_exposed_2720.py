import json

from review_loop_fakes import World
from test_review_loop import next_session, state_of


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
