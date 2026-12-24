import review_loop_looks as looks
from test_returning_review_c1l11 import PAYMENTS, Repo
from test_review_loop_looks import stored


def test_binary_change_gets_two_looks_when_size_is_unknown(tmp_path):
    # axis: Git's lack of a line count for a binary addition cannot reduce review to one look
    repo = Repo(tmp_path)
    base = repo.git("rev-parse", "main")
    repo.write("artifact.bin", "a\x00b\n")
    head = repo.commit("add a binary artifact")

    changed = looks.change(repo.root, base, head)
    plan = looks.look_plan(changed, stored(PAYMENTS), "no", repo.root)
    assert changed["files"] == ["artifact.bin"]
    assert plan["riskClear"] is True
    assert plan["looks"] == 2
