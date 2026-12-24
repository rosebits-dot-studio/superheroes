"""What counts as read in the new review program (#2720): skipped files, ranges, binaries and test files."""
import json
import os

import pytest

import review_loop_answers as answers
import review_loop_flow as flow
from review_loop_fakes import World, entry, finding, listed, look
from test_review_loop import next_session, ruling, with_finding
from test_review_loop_inputs import git

RULES = {"CLAUDE.md": "Tests that cannot fail are Review-Enforced.\n"}
TEST_FILE = {"tests/test_users.py": "def test_a():\n    assert 1\n"}


def told(name, catches="a wrong answer"):
    return [{"file": name, "catches": catches}]


def test_a_change_of_mode_alone_that_every_look_skipped_is_not_read(tmp_path):
    # axis: a file whose mode alone changed; taken as read by a look that says it skipped it
    world = World(tmp_path)
    os.chmod(os.path.join(world.root, "users.py"), 0o755)
    git(world.root, "commit", "--quiet", "-a", "-m", "mode")
    git(world.root, "mv", "users.py", "people.py")
    git(world.root, "commit", "--quiet", "-m", "name")
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["people.py"])
    out = world.run()
    assert "look-A-1-again" in world.engine.keys()
    assert out["ending"] == "not reviewed" and "unread:people.py" in out["why"][0], out


@pytest.mark.parametrize("entry, left", [
    ("users.py", True), ("users.py:10-20", False), ("users.py (unchanged)", False)])
def test_a_file_with_no_changed_line_is_unread_only_when_it_is_skipped_whole(entry, left):
    # axis: an entry on a file with no changed line; every one, or none, taken as skipping it
    out = answers.unread({"notRead": [entry], "tests": None}, ["users.py"], touched={"users.py": []}, final=True)
    assert out["files"] == (["users.py"] if left else [])


def test_a_range_of_a_second_mention_never_stands_for_the_first(tmp_path):
    # axis: an entry that names one file twice; judged by its last range alone
    lines = "".join("x%d = 1\n" % i for i in range(1, 121))
    world = World(tmp_path, base={"notes.py": lines}, change={"notes.py": lines.replace("x105 = 1", "x105 = 2")})
    world.engine.answers["look-A-1"] = look(notRead=["notes.py:100-110 and notes.py:10-20"])
    assert world.run()["ending"] == "reviewed"
    assert "look-A-1-again" in world.engine.keys()


def with_rules(tmp_path, *rows):
    """Two looks under written test rules; look A answers with each of `rows` in turn."""
    world = World(tmp_path, base=RULES, change=TEST_FILE)
    for job, tests in zip(("look-A-1", "look-A-1-again"), rows):
        world.engine.answers[job] = look(tests=tests)
    return world, world.run(replay="yes")


def test_the_second_looks_reading_never_stands_for_the_account_of_a_changed_test(tmp_path):
    # axis: a changed test look A gave no account of; settled by a look that was never asked for one
    world, out = with_rules(tmp_path, [], [])
    assert out["ending"] == "not reviewed" and "unread:tests/test_users.py" in out["why"][0], out
    assert world.record()["ending"]["codeRead"] is False


def test_a_test_accounted_for_at_the_second_try_holds_nothing(tmp_path):
    # axis: an account given when look A was asked again; the first miss still held against the review
    world, out = with_rules(tmp_path, [], told("tests/test_users.py"))
    assert (out["ending"], out["testsPassed"]) == ("reviewed", True), out
    assert world.record()["ending"]["codeRead"] is True


@pytest.mark.parametrize("more", [{"mandatory": True}, {"round": "1"}, {"round": True}, {"reason": None}])
def test_a_result_with_another_shape_is_never_replaced(tmp_path, more):
    # axis: a file that is almost a result; replaced because the loose reader takes it for one
    path = tmp_path / "result.json"
    text = json.dumps(dict({"action": "halt", "round": 1, "reason": "why"}, **more))
    path.write_text(text)
    flow.write_result_file(str(path), "exit_clean", 1, "reviewed")
    assert path.read_text() == text


def test_a_file_a_later_fix_took_out_again_holds_nothing(tmp_path):
    # axis: a skipped file of the returning patch that a fix undid; still holding the review as unread
    world = World(tmp_path)
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.project.commit({"extra.py": "x = 1\n", "users.py": "a = 7\n"})
    world.engine.answers["look-A-1"] = look(finding(), notRead=["extra.py"])
    world.engine.answers["look-A-1-again"] = look(notRead=["extra.py"])
    out = world.run()
    assert (out["action"], "look-A-1-again" in world.engine.keys()) == ("fix", True), out
    git(world.root, "rm", "--quiet", "extra.py")
    out = world.fix(out, commits=[world.commit("a = 8\n")])
    assert (out["ending"], out["testsPassed"]) == ("reviewed", True), out


def test_a_base_that_only_moved_on_keeps_the_earlier_reading(tmp_path):
    # axis: which base the earlier review was read against; a base with newer commits taken for another one
    world = World(tmp_path)
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    git(world.root, "checkout", "--quiet", "main")
    world.commit("b = 1\n", "elsewhere.py")
    world.project.push("main")
    git(world.root, "checkout", "--quiet", "feature")
    out = world.run()
    assert (out["read"], out["ending"], world.engine.keys()) == ("none", "reviewed", []), out


def test_a_retarget_that_adds_to_a_changed_pull_request_reads_all_of_it(tmp_path):
    # axis: a new head after a retarget; only what is new since the last review read, not what the base exposed
    world = World(tmp_path)
    git(world.root, "branch", "release", world.head())
    world.project.push("release")
    world.project.pr.update(baseRefName="release", headRefOid=world.commit("flag = True\n", "flag.py"))
    pull = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(pull(ctx), baseRefName=world.project.pr["baseRefName"])
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.project.pr["baseRefName"] = "main"
    world.commit("flag = False\n", "flag.py")
    assert world.run()["read"] == "full"


@pytest.mark.parametrize("merged", [True, False])
def test_a_second_answer_never_reopens_what_the_first_one_dropped(tmp_path, merged):
    # axis: the retry of the findings check; a finding the first answer dropped with proof raised again by it, or an
    # entry merged with that one taken as an answer for the other
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding("first"), finding("second", severity="Minor"))
    rows = []

    def first(prompt):
        rows.extend(listed(prompt, "The findings:\n"))
        return {"findings": [], "dropped": [{"id": rows[0]["id"], "why": "users.py:1 checks it", "security": "no"}]}

    world.engine.answers["check-1"] = first
    world.engine.answers["check-1-again"] = lambda prompt: {
        "findings": [entry(rows[1], **{"from": [row["id"] for row in rows[0 if merged else 1:]]})], "dropped": []}
    out = world.run()
    if merged:
        assert [row["id"] for row in listed(out["prompt"], "The problems:\n")] == [rows[1]["id"]]
    else:
        assert out["ending"] == "reviewed"
        assert [f["outcome"] for f in world.record()["findings"]] == ["shown-wrong", "craft"]


def test_a_ruling_on_the_last_finding_with_no_commit_made_ends_the_review(tmp_path):
    # axis: a ruling that settles the last finding before any fix; the builder still asked for answers
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    assert "fixes-1" not in world.engine.keys()


def posted_then_killed(world, monkeypatch, verb="next"):
    """A review whose call died right after its record was posted."""
    class Killed(BaseException):
        pass

    write, before = world.seams["write_record"], world.records()

    def dying(*args, **kwargs):
        write(*args, **kwargs)
        raise Killed

    world.seams["write_record"] = dying
    with pytest.raises(Killed):
        world.run() if verb == "start" else world.drive(world.call(verb))
    world.seams["write_record"] = write
    assert world.records() == before + 1


def test_a_posted_pass_is_taken_back_when_the_pull_request_was_retargeted(tmp_path, monkeypatch):
    # axis: a record a dead call posted; reused as a pass for another base, or followed by one that repeats itself
    world = with_finding(tmp_path)
    world.answer(world.run())
    posted_then_killed(world, monkeypatch)
    pull = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(pull(ctx), baseRefName="release")
    out = world.drive(world.call("next"))
    assert (out["ending"], out["testsPassed"], world.records()) == ("not reviewed", False, 2), out
    record = world.record()
    assert record["status"] == "not-reviewed" and [f["outcome"] for f in record["findings"]] == ["fixed"]


@pytest.mark.parametrize("withdrawn", [True, False])
def test_a_posted_pass_is_taken_back_when_a_relisted_ruling_is_gone(tmp_path, monkeypatch, withdrawn):
    # axis: a ruling of an earlier review, which only the posted record lists; not asked for again after a dead call
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    next_session(world)
    world.commit("value = 1\n", "other.py")
    posted_then_killed(world, monkeypatch, "start")
    if withdrawn:
        world.comment = dict(world.comment, body="The ruling was withdrawn.")
    out = world.drive(world.call("next"))
    word, status, outcome = (("waiting for the owner", "awaits-owner", "left-for-owner") if withdrawn
                             else ("reviewed", "reviewed", "ruling"))
    assert (out["ending"], world.records()) == (word, 3 if withdrawn else 2), out
    record = world.record()
    assert (record["status"], [f["outcome"] for f in record["findings"]]) == (status, [outcome])


def returning(tmp_path, base, change, later):
    """A reviewed pull request that came back with `later` changed since."""
    world = World(tmp_path, base=base, change=change)
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.project.commit(later)
    return world


def test_text_that_took_the_place_of_a_binary_is_read_when_it_changes_again(tmp_path):
    # axis: which patch says a file is binary; the whole pull request's one, for a look that got the later change as text
    world = returning(tmp_path, {"data.txt": "a\0b\n"}, {"data.txt": "one\n"}, {"data.txt": "two\n"})
    for job in ("look-A-1", "look-A-1-again", "look-B-1", "look-B-1-again"):
        world.engine.answers[job] = look(notRead=["data.txt"])
    out = world.run()
    assert (out["read"], out["ending"]) == ("changed", "not reviewed") and "unread:data.txt" in out["why"][0], out


def test_a_binary_taken_out_again_has_no_known_size(tmp_path):
    # axis: a binary only the returning patch shows; one look, though nobody can tell how much went
    world = World(tmp_path, change={"users.py": "a = 2\n", "data.bin": "a\0b\n"})
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    git(world.root, "rm", "--quiet", "data.bin")
    git(world.root, "commit", "--quiet", "-m", "out")
    world.run()
    assert "look-B-1" in world.engine.keys()


@pytest.mark.parametrize("entry, left", [
    ("notes.md:10-19 and notes.md:30-39", False), ("notes.md:10-19, notes.md:30", False),
    ("notes.md lines 10-19; notes.md lines 30-39", False), ("notes.md:10-19 and notes.md:100", True),
    ("notes.md:100 and notes.md:10-19", True), ("notes.md:10-19 and all of notes.md", True)])
def test_every_range_of_a_file_named_twice_counts(entry, left):
    # axis: more than one range of one file; all of the file taken as skipped, or one range passed over
    out = answers.unread({"notRead": [entry], "tests": None}, ["notes.md"], touched={"notes.md": [100]}, final=True)
    assert out["files"] == (["notes.md"] if left else [])


@pytest.mark.parametrize("line, holds", [("0000000001", True), ("\u0660" * 9 + "\u0661", True), ("0" * 12, False),
                                         ("\u0660" * 12, False)])
def test_a_cited_line_is_read_whole(line, holds):
    # axis: a line number with many zeros before it; read as zero, or a run of zeros read as a line
    assert answers.cites("users.py:%s checks it" % line) is holds


def undone(tmp_path, *steps):
    """A returning review whose look skipped `extra.py`, new or changed since, before a fix ran the git `steps`."""
    world = World(tmp_path, base={"extra.py": "x = 0\n"}, change={"users.py": "a = 2\n", "extra.py": "x = 1\n"})
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.project.commit({"extra.py": "x = 0\n", "new.py": "n = 1\n", "users.py": "a = 7\n"})
    world.engine.answers["look-A-1"] = look(finding(), notRead=["extra.py", "new.py"])
    world.engine.answers["look-A-1-again"] = look(notRead=["extra.py", "new.py"])
    out = world.run()
    for step in steps:
        git(world.root, *step)
    return world, out


@pytest.mark.parametrize("literal", [None, "1"])
def test_a_skipped_revert_is_unread_however_git_reads_paths(tmp_path, monkeypatch, literal):
    # axis: the caller's own git setting; a revert no look read passed over because git found no such path
    if literal:
        monkeypatch.setenv("GIT_LITERAL_PATHSPECS", literal)
    world, out = undone(tmp_path)
    out = world.fix(out, commits=[world.commit("a = 8\n")])
    assert out["ending"] == "not reviewed" and any("unread:extra.py" in why for why in out["why"]), out


def test_a_folder_in_a_skipped_files_place_is_another_path(tmp_path):
    # axis: a path inside a folder that took the skipped file's name; the file that is gone still held as unread
    world, out = undone(tmp_path, ("rm", "--quiet", "new.py"))
    world.project.commit({"new.py/inner.py": "i = 1\n", "extra.py": "x = 1\n"})
    out = world.fix(out, commits=[world.commit("a = 8\n")])
    assert not any("unread:new.py " in why for why in out["why"]), out


def test_a_skipped_file_moved_back_to_its_first_name_is_unread(tmp_path):
    # axis: a rename undone since the last review; the look's skipped name lost with the rename
    lines = "".join("x%d = 1\n" % i for i in range(30))
    world = World(tmp_path, base={"old.py": lines}, change={"users.py": "a = 2\n"})
    git(world.root, "mv", "old.py", "moved.py")
    git(world.root, "commit", "--quiet", "-m", "move")
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    git(world.root, "mv", "moved.py", "old.py")
    git(world.root, "commit", "--quiet", "-m", "back")
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["moved.py"])
    out = world.run()
    assert out["ending"] == "not reviewed" and "unread:moved.py" in out["why"][0], out


@pytest.mark.parametrize("again, sent", [("settled", ["first"]), ("mixed", ["first", "second"]), ("new", ["first", "third"])])
def test_the_second_answer_of_the_check_adds_only_what_was_asked_or_is_new(tmp_path, again, sent):
    # axis: the retry of the findings check; an answered problem sent twice, or one problem's words under another's id
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding("first"), finding("second", line=2))
    rows = []

    def first(prompt):
        rows.extend(listed(prompt, "The findings:\n"))
        return {"findings": [entry(rows[0])], "dropped": []}

    drop = [{"id": "LA1-2", "why": "users.py:1 checks it", "security": "no"}]
    said = {"settled": lambda: {"findings": [entry(rows[0], **{"from": []})], "dropped": drop},
            "mixed": lambda: {"findings": [entry(rows[0], **{"from": [row["id"] for row in rows]})], "dropped": []},
            "new": lambda: {"findings": [entry(dict(rows[0], title="third", line=9), **{"from": []})], "dropped": drop}}
    world.engine.answers.update({"check-1": first, "check-1-again": lambda prompt: said[again]()})
    out = world.run()
    assert sorted(row["title"] for row in listed(out["prompt"], "The problems:\n")) == sent
