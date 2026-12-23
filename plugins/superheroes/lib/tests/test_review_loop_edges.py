"""Edges of the new review program: what a fix, a later review or an odd name must not hide (#2720)."""
import json

import pytest

import review_loop_answers as answers
from review_loop_fakes import World, look
from test_review_loop import next_session


def result_of(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@pytest.mark.parametrize("entry_, left", [
    ("notes.md:70-87 (old), 95-120", True), ("notes.md:70-87 (old; 95-120 too)", True),
    ("notes.md (lines 70-87)", False), ("notes.md:70-87 (old).", False)])
def test_a_remark_never_hides_a_later_range(entry_, left):
    # axis: a range named after a remark; dropped, so that a changed line nobody read counts as read
    out = answers.unread({"notRead": [entry_], "tests": None}, ["notes.md"], touched={"notes.md": [100]})
    assert out["files"] == (["notes.md"] if left else [])


@pytest.mark.parametrize("entry_, left", [
    ("users.py (unchanged portions)", False), ("the unchanged parts of users.py", False),
    ("users.py: unchanged imports.", False), ("users.py (unchanged imports and the new validation block)", True),
    ("users.py (unchanged imports, validation block)", True), ("users.py (unchanged code near added checks)", True)])
def test_only_a_plain_unchanged_remark_clears_a_file_on_the_second_try(entry_, left):
    # axis: a remark that names unchanged parts and more; read as if nothing changed were left
    got = answers.unread({"notRead": [entry_], "tests": None}, ["users.py"], touched={"users.py": [3]}, final=True)
    assert got["files"] == (["users.py"] if left else [])


def test_a_refused_start_after_a_new_commit_leaves_no_pass(tmp_path):
    # axis: a second `start` after HEAD moved; the pass of the earlier commit left for the new one
    path = str(tmp_path / "result.json")
    world = World(tmp_path / "w")
    assert world.run("--result-file", path)["ending"] == "reviewed" and result_of(path)["action"] == "exit_clean"
    world.commit("a = 9\n")
    assert world.start("--result-file", path)["reason"] == "already-started"
    assert result_of(path)["action"] == "halt"


def test_a_returning_look_that_skips_a_line_put_back_leaves_it_unread(tmp_path):
    # axis: what a returning look reads; a line changed since the last review and no longer part of the change
    lines = ["x%d = 1\n" % i for i in range(1, 101)]
    changed = "".join(["x1 = 2\n", *lines[1:89], "x90 = 2\n", *lines[90:]])
    world = World(tmp_path, base={"notes.py": "".join(lines)}, change={"notes.py": changed})
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.commit("".join(["x1 = 2\n", *lines[1:]]), "notes.py")
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["notes.py:80-100"])
    out = world.run()
    assert (out["read"], out["ending"]) == ("changed", "not reviewed"), out
