from test_mechanical_conflict_2704 import GENERATOR, gen_world, git
from test_returning_review_c1l11 import _isolated_git  # noqa: F401 (autouse: isolate Git configuration)


def test_resolve_leaves_an_existing_merge_with_empty_status_alone(tmp_path):
    # axis: a pending merge with empty porcelain status must survive a resolver refusal
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    git(world.root, "merge", "--no-ff", "--no-commit", "-s", "ours", world.base)
    assert world.status() == ""
    assert git(world.root, "rev-parse", "MERGE_HEAD") == world.base

    result = world.resolve()

    assert world.merge_in_progress(), result
    assert git(world.root, "rev-parse", "MERGE_HEAD") == world.base
    assert result["reason"] == "worktree-not-pristine"
    assert result["aborted"] is False
