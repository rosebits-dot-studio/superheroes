"""What counts as read in the new review program (#2720): skipped files, ranges, binaries and test files."""
import json
import os

import pytest

import review_loop_answers as answers
import review_loop_flow as flow
from review_loop_fakes import World, look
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
