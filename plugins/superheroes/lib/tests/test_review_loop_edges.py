"""Edges of the new review program: what a fix, a later review or an odd name must not hide (#2720)."""
import hashlib
import json

import pytest

import review_loop_answers as answers
import review_loop_looks as looks
from review_loop_fakes import World, finding, look, settled
from test_returning_review_c1l11 import Repo
from test_review_loop import next_session, with_finding
from test_review_loop_inputs import git, in_repo


def result_of(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@pytest.mark.parametrize("name", ["notes.md"])
def test_a_files_touched_lines_are_told_whatever_its_name_or_text(tmp_path, name):
    # axis: which lines a change touches; lost for a path git writes another way, or cut short by an added line
    repo = Repo(tmp_path)
    repo.write(name, "one\ntwo\nthree\nfour\n")
    base = repo.commit("before")
    repo.write(name, "one\n++ two\nthree\nfour\nfive\n")
    got = looks.change(repo.root, base, repo.commit("after"))
    assert got["touched"] == {name: [1, 2, 5]}
    hits = [{"file": name, "line": line, "what": "w"} for line in (4, 5)]
    out = answers.take_hits(dict(finding(), id="L1-1", kind="k"), {"hits": hits}, got["touched"], 1)
    assert [row["line"] for row in out["raised"]] == [5] and [h["line"] for h in out["outside"]["hits"]] == [4]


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


def with_copy(tmp_path):
    """A review whose `pay.py`, in a risk area, is a proven copy when it starts, stopped at its first fix."""
    text = "value = 1\n"
    world = World(tmp_path / "w", base={"source.py": text}, change={"pay.py": text})
    world.engine.answers["look-A-1"] = look(finding())
    (tmp_path / "proof.json").write_text(json.dumps({"schema": "copy-proof/1", "copies": [{
        "file": "pay.py", "source": "source.py", "sha256": hashlib.sha256(text.encode("utf-8")).hexdigest()}]}))
    return world, world.run("--proof", str(tmp_path / "proof.json"))


def test_a_former_copy_changed_again_after_it_was_read_stops_the_review(tmp_path):
    # axis: a file read on an earlier head; taken as read after a later fix changed it
    world, out = with_copy(tmp_path)
    world.engine.answers["fixes-1"] = settled(ok=False)
    out = world.fix(out, commits=[world.project.commit({"users.py": "a = 3\n", "pay.py": "value = 2\n"})])
    assert (out["action"], out["turn"]) == ("fix", 2) and "look-B-1" in world.engine.keys(), out
    out = world.fix(out, commits=[world.project.commit({"users.py": "a = 4\n", "pay.py": "value = 3\n"})])
    assert out["ending"] == "not reviewed" and "unread:pay.py" in out["why"][0], out


def test_a_former_copy_that_is_gone_again_stops_nothing(tmp_path):
    # axis: a file that left the change; still holding the review as unread
    world, out = with_copy(tmp_path)
    for job in ("look-B-1", "look-B-1-again"):
        world.engine.answers[job] = look(notRead=["pay.py"])
    world.engine.answers["fixes-1"] = settled(ok=False)
    out = world.fix(out, commits=[world.project.commit({"users.py": "a = 3\n", "pay.py": "value = 2\n"})])
    git(world.root, "rm", "--quiet", "pay.py")
    out = world.fix(out, commits=[world.commit("a = 4\n")])
    assert (out["ending"], out["testsPassed"]) == ("reviewed", True), out


def test_the_first_looks_reading_does_not_stand_for_a_fixed_file_the_second_skipped(tmp_path):
    # axis: a file the first look read; taken as read after a fix rewrote it and the second look skipped it
    world = with_finding(tmp_path)
    for job in ("look-B-1", "look-B-1-again"):
        world.engine.answers[job] = look(notRead=["users.py"])
    out = world.fix(world.run(), commits=[world.project.commit({"users.py": "a = 3\n", "pay.py": "v = 1\n"})])
    assert out["ending"] == "not reviewed" and "unread:users.py" in out["why"][0], out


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


def test_a_closing_line_after_a_closed_fence_links_its_issue(tmp_path):
    # axis: the text after a code example; its closing line lost with the example
    project = in_repo(tmp_path)
    project.pr["body"] = "```\nCloses #98\n```\n\nCloses #12.\n\n~~~\nCloses #97\n"
    assert project.start()["issues"] == [12]
