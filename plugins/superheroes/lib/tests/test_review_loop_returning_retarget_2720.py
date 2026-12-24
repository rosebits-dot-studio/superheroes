from review_loop_fakes import World
from test_review_loop import next_session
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
