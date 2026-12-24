"""Which changed files owe an account of tests (#2721): only a file whose own name marks it as a test."""
import pytest

import review_loop_looks as looks
import review_loop_state as rls
from review_loop_fakes import World, look
from test_review_loop import next_session

RULES = {"CLAUDE.md": "Tests that cannot fail are Review-Enforced.\n"}
HELPER, NAMED = "tests/helpers.py", "tests/test_users.py"
BODY = "def test_a():\n    assert 1\n"


def reviewed_with(tmp_path, change, **answer):
    world = World(tmp_path, base=RULES, change=change)
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(**answer)
    return world, world.run()


@pytest.mark.parametrize("path", ["tests/notes.md", "tests/data.json", "tests/fixtures/row.txt", HELPER,
                                  "tests/conftest.py"],
                         ids=["document", "data", "fixture", "helper", "conftest"])
def test_a_file_not_named_as_a_test_counts_as_read_without_an_account(tmp_path, path):
    # axis: the folder never counts, and `conftest.py` holds no test
    world, out = reviewed_with(tmp_path, {path: "value = 2\n"})
    assert out["ending"] == "reviewed", out
    assert world.record()["ending"]["codeRead"] is True


def test_a_named_test_with_no_account_counts_as_unread(tmp_path):
    # axis: a named test still owes an account
    world, out = reviewed_with(tmp_path, {NAMED: BODY})
    assert out["ending"] == "not reviewed" and "unread:%s" % NAMED in out["why"][0], out


def test_a_helper_the_look_did_not_read_counts_as_unread(tmp_path):
    # axis: every changed file still has to be read
    world, out = reviewed_with(tmp_path, {HELPER: "value = 2\n"}, notRead=[HELPER])
    assert out["ending"] == "not reviewed" and "unread:%s" % HELPER in out["why"][0], out


def test_a_returning_review_asks_the_same_files_for_an_account(tmp_path):
    # axis: the returning plan's list; a helper asked for tests it does not hold, or a named test not asked
    world = World(tmp_path, base=RULES)
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.project.commit({HELPER: "value = 2\n", NAMED: BODY})
    out = world.run()
    assert (out["read"], out["ending"]) == ("changed", "not reviewed"), out
    assert rls.load(world.session)["testFiles"] == [NAMED]
    assert [line.split(" ")[0] for line in out["why"]] == ["unread:%s" % NAMED], out


@pytest.mark.parametrize("path,owes", [
    ("test_a.py", True), ("a\\b\\test_a.py", True), ("src/a_test.go", True), ("web/a.spec.ts", True),
    ("web/a.test.js", True), ("tests/Test_a.py", False), ("test/a.py", False), ("tests/conftest.py", False),
    ("test_dir.py/readme.md", False)])
def test_the_name_alone_marks_a_test(path, owes):
    # axis: the name patterns, case and all
    assert looks.owes_test_account(path) is owes
