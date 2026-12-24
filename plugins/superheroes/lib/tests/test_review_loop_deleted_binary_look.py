import review_loop_looks as looks
from test_returning_review_c1l11 import PAYMENTS, Repo, _isolated_git  # noqa: F401
from test_review_loop_looks import stored


def test_binary_deletion_gets_two_looks_when_size_is_unknown(tmp_path):
    # axis: a binary deletion remains unsized when the line counter excludes whole-file deletions
    repo = Repo(tmp_path)
    repo.write("artifact.bin", "a\x00b\n")
    base = repo.commit("track a binary artifact")
    repo.git("rm", "artifact.bin")
    head = repo.commit("remove the binary artifact")

    changed = looks.change(repo.root, base, head)
    plan = looks.look_plan(changed, stored(PAYMENTS), "no", repo.root)

    assert changed["files"] == ["artifact.bin"]
    assert changed["binary"] == ["artifact.bin"]
    assert plan["riskClear"] is True
    assert plan["looks"] == 2
