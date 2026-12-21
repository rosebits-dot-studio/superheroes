from test_mechanical_conflict_2704 import GENERATOR, MC, _identity, gen_world, git  # noqa: F401 (autouse: identity)
from test_returning_review_c1l11 import _isolated_git  # noqa: F401 (autouse: isolate Git configuration)


def test_resolve_leaves_an_existing_merge_with_empty_status_alone(tmp_path):
    # axis: a pending merge with empty porcelain status in the caller's checkout survives a resolution untouched,
    # since the resolver works in a scratch worktree of its own and never reads or writes the caller's state
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    git(world.root, "merge", "--no-ff", "--no-commit", "-s", "ours", world.base)
    assert git(world.root, "status", "--porcelain", "--untracked-files=all") == ""
    assert git(world.root, "rev-parse", "MERGE_HEAD") == world.base

    result = world.resolve()  # asserts the caller's checkout, index and merge state are as they were

    assert result["outcome"] == MC.OUTCOME_COMMITTED, result
    assert world.merge_in_progress()
    assert git(world.root, "rev-parse", "MERGE_HEAD") == world.base
    assert git(world.root, "rev-parse", "HEAD") == world.head
