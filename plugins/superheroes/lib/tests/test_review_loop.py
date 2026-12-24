"""The program that runs a whole review (#2720): real throwaway repositories, a fake `gh`, a fake engine."""
import json
import os

import pytest

import model_registry
import review_loop_state as rls
import review_record as rr
import sanitized_view
from review_loop_fakes import (CALM, FAILS, LINK, WORDS, World, entry, finding, kept, listed, look, settled)
from test_review_loop_inputs import git, put
from test_review_loop_test_line import FakeCi, ci_run, pull_request

SIXTY = {"m%02d.py" % i: "x = 1\n" for i in range(60)}
SEARCHED = {"kind": "unchecked name", "search": "a name used before it is checked"}


def with_finding(tmp_path, row=None, **kwargs):
    """A project whose first look raises one finding."""
    world = World(tmp_path, **kwargs)
    world.engine.answers["look-A-1"] = look(row or finding())
    return world


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def state_of(world):
    return rls.load(world.session)


def untold(call):
    """Whether a job was given neither `asked.md` nor the line that names the issue."""
    return "asked.md" not in call["extra_files"] and "asked to do" not in call["prompt"]


def ruling(world, ident, **over):
    world.write("rulings.json", [dict({"id": ident, "ruling": "out-of-scope", "link": LINK, "by": "advisor",
                                       "note": WORDS}, **over)])


def go_ahead(key, **over):
    return dict({"goAhead": key, "kind": "owner-words", "words": WORDS, "where": LINK}, **over)


def left_open(world, out, **kwargs):
    """Both turns, with a fixes check that settles nothing."""
    for key in ("fixes-1", "fixes-2"):
        world.engine.answers[key] = settled(ok=False, **kwargs)
    return world.fix(world.fix(out))


def next_session(world, name="session2"):
    world.session = os.path.join(os.path.dirname(world.session), name)
    world.engine.answers = {}
    world.engine.calls = []


def test_a_whole_review_ends_reviewed(tmp_path):
    # axis: the `reviewed` ending; a fixed and settled problem, or a clean review, not reading it
    world = with_finding(tmp_path)
    out = world.run()
    assert (out["action"], out["step"]) == ("fix", "fix"), out
    out = world.fix(out)
    assert (out["action"], out["ending"], out["read"], out["why"]) == ("done", "reviewed", "full", []), out
    assert out["testsPassed"] and out["tests"].startswith("Tests: passed") and out["recordUrl"]
    assert world.records() == 1 and world.record()["status"] == "reviewed", world.record()["whatIsMissing"]
    assert [f["outcome"] for f in world.record()["findings"]] == ["fixed"]
    assert world.call("next") == out


def ruled_before(tmp_path):
    """A later session of a review whose one finding an advisor's ruling settled."""
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    next_session(world)
    world.commit("a = 9\n", "users.py")
    world.engine.answers["look-A-1"] = look(finding("the unchecked name again"))
    world.engine.answers["check-1"] = kept(repeats="E-LA1-1")
    return world


def test_an_inherited_ruling_keeps_its_citation_in_the_record(tmp_path):
    # axis: the earlier decision's reference; a repeat settled by a ruling nobody can look up
    world = ruled_before(tmp_path)
    assert world.run()["ending"] == "reviewed"
    row = next(f for f in world.record()["findings"] if f["id"] == "LA1-1")
    assert (row["outcome"], row["decidedBy"]["kind"], row["decidedBy"]["ref"]["url"]) == ("ruling", "scope-ruling", LINK)
    assert "decidedBy" not in world.engine.call("check-1")["prompt"]


def test_an_inherited_ruling_that_was_taken_back_settles_nothing(tmp_path):
    # axis: an earlier ruling not on record any more; before the check it goes to the builder, after it to the owner
    world = ruled_before(tmp_path / "before")
    kept_comment = world.comment
    world.comment = dict(kept_comment, body="taken back")
    assert world.run()["action"] == "fix"
    world = ruled_before(tmp_path / "after")
    assert world.start()["action"] == "run-tests"
    world.comment = dict(world.comment, body="taken back")
    out = world.drive(world.call("next"))
    assert out["ending"] == "waiting for the owner", out
    assert world.record()["ending"]["held"][0]["why"].startswith("its ruling is not on record any more")


def test_a_problem_left_open_ends_with_open_problems(tmp_path):
    # axis: the open ending; an unsettled Important reading `reviewed`
    world = with_finding(tmp_path)
    out = left_open(world, world.run())
    assert out["ending"] == "reviewed, with these open problems", out
    assert world.record()["ending"]["ending"] == out["ending"]


def test_a_product_choice_waits_for_the_owner(tmp_path):
    # axis: the waiting ending; a choice sent to the builder or read as reviewed
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = kept(choice=True)
    out = world.run()
    assert (out["action"], out["ending"]) == ("done", "waiting for the owner"), out
    assert out["why"] == ["held for the owner: LA1-1 name unchecked"]
    assert [x["id"] for x in world.record()["ending"]["held"]] == ["LA1-1"]


def test_an_abandoned_review_posts_a_reason_that_quotes_a_claim(tmp_path):
    # axis: the owner's own words; a record refused for a phrase the owner quoted
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    why = "The previous reviewer said no bugs, but this run timed out"
    out = world.call("abandon", "--why", why)
    assert (out["action"], out["ending"]) == ("done", "not reviewed"), out
    assert any(why in line for line in world.record()["ending"]["notRun"])


def test_a_failed_look_ends_not_reviewed_and_runs_no_tests(tmp_path):
    # axis: the not-reviewed ending; a look that did not run reading reviewed
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = FAILS
    out = world.run()
    assert (out["action"], out["ending"]) == ("done", "not reviewed"), out
    assert out["why"][0].startswith("look-A-1 did not run") and not world.tests_run
    assert out["tests"] == "Tests: not run, because the review stopped."
    assert world.record()["ending"]["codeRead"] is False


def test_an_empty_look_that_shows_no_reading_ends_not_reviewed(tmp_path):
    # axis: a look that found nothing and shows no sign it read anything; taken as a clean look
    world = World(tmp_path / "w")

    def unread(folder):
        world.engine.done[folder]["engagement"] = {"read": "unknown"}

    world.engine.after_open = unread
    path = str(tmp_path / "result.json")
    out = world.run("--result-file", path)
    assert (out["ending"], world.tests_run) == ("not reviewed", []), out
    assert json.loads(read(path))["action"] == "halt"


def test_the_second_look_is_dispatched_and_sees_nothing_of_the_first(tmp_path):
    # axis: independence of two looks; B not dispatched, or one look told what the other answered
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding("alpha-mistake"))
    world.engine.answers["look-B-1"] = look(finding("beta-mistake", line=2))
    world.run(replay="yes")
    assert world.engine.keys()[:2] == ["look-A-1", "look-B-1"]
    assert "beta-mistake" not in world.engine.call("look-A-1")["prompt"]
    assert "alpha-mistake" not in world.engine.call("look-B-1")["prompt"]


def test_every_group_is_read_by_both_looks_and_the_last_look_runs(tmp_path):
    # axis: a large change; a group left to one look, a file in no group, or no look across the groups
    world = World(tmp_path, change=SIXTY)
    assert world.run()["ending"] == "reviewed"
    keys = world.engine.keys()
    assert keys == ["look-A-1", "look-B-1", "look-A-2", "look-B-2", "look-groups"]
    for start in "AB":
        parts = [world.engine.call("look-%s-%d" % (start, k))["prompt"] for k in (1, 2)]
        assert all(any(name in part for part in parts) for name in ["users.py", *SIXTY])
    assert all(untold(world.engine.call(key)) for key in keys)


def test_an_unread_file_is_read_once_more_and_then_recorded(tmp_path):
    # axis: unread files; a file left unread not sent again, or left out of the record
    world = World(tmp_path)
    for key in ("look-A-1", "look-A-1-again"):
        world.engine.answers[key] = look(notRead=["users.py", "the generated table"])
    world.run()
    assert world.engine.keys() == ["look-A-1", "look-A-1-again"]
    assert "Your part (1 of 1) is users.py" in world.engine.call("look-A-1-again")["prompt"]
    assert untold(world.engine.call("look-A-1-again"))
    block = world.record()["ending"]
    assert "look-A-1: users.py was not read" in block["unread"] and block["codeRead"] is False
    assert "look-A-1: the generated table" in block["unread"]


def unread_twice(tmp_path, entry_, first=None, **kwargs):
    """A review whose one look names `entry_` as not read, and again when it is asked once more."""
    world = World(tmp_path, **kwargs)
    world.engine.answers["look-A-1"] = look(notRead=[first or entry_])
    world.engine.answers["look-A-1-again"] = look(notRead=[entry_])
    return world, world.run()


def test_a_file_no_look_read_ends_not_reviewed_and_posts_what_was_found(tmp_path):
    # axis: a file no look read; the review stops before its findings are checked, or does not name the file
    world = with_finding(tmp_path, finding(severity="Minor"))
    world.engine.answers["look-A-1"]["notRead"] = ["users.py"]
    world.engine.answers["look-A-1-again"] = look(notRead=["users.py"])
    out = world.run()
    line = "unread:users.py was not read: no look read what changed in it"
    assert (out["ending"], out["why"], world.tests_run) == ("not reviewed", [line], [])
    record = world.record()
    assert world.engine.keys() == ["look-A-1", "look-A-1-again", "check-1"]
    assert (record["ending"]["notRun"], [f["outcome"] for f in record["findings"]]) == ([line], ["craft"])


def test_only_the_owners_word_lets_a_file_no_look_read_go_on(tmp_path):
    # axis: the go-ahead for an unread file; an advisor's word taken, the owner's not shown, or the next review clean
    world, _ = unread_twice(tmp_path, "users.py")
    world.write("rulings.json", [go_ahead("unread:users.py", by="advisor")])
    assert world.drive(world.call("next"))["ending"] == "not reviewed"
    world.write("rulings.json", [go_ahead("unread:users.py")])
    out = world.drive(world.call("next"))
    assert (out["ending"], out["testsPassed"], len(world.tests_run)) == ("reviewed", True, 1), out
    block = world.record()["ending"]
    assert "unread:users.py: the owner let the review go on (%s)" % LINK in block["unread"]
    assert block["codeRead"] is False
    next_session(world)
    assert world.run()["read"] == "full" and "look-A-1" in world.engine.keys()


@pytest.mark.parametrize("left", ["A", "B"])
def test_a_file_one_of_two_looks_read_counts_as_read(tmp_path, left):
    # axis: a file one look left and the other read holds the review
    world = World(tmp_path)
    for key in ("look-%s-1" % left, "look-%s-1-again" % left):
        world.engine.answers[key] = look(notRead=["users.py"])
    assert world.run(replay="yes")["ending"] == "reviewed"
    block = world.record()["ending"]
    assert block["codeRead"] is True and "look-%s-1: users.py was not read" % left in block["unread"]


LONG = "".join("x%d = 1\n" % i for i in range(1, 251))
AT_100 = LONG.replace("x100 = 1", "x100 = 2")


@pytest.mark.parametrize("entry_, asked, ending", [
    ("notes.md:70-87, 101-240 (unchanged release history)", False, "reviewed"),
    ("notes.md (unchanged portions)", False, "reviewed"),
    ("notes.md:70-100, 120-240 (long)", True, "not reviewed"),
    ("notes.md", True, "not reviewed"),
    ("notes.md:70-87, the rest", True, "not reviewed")])
def test_only_the_changed_part_of_a_file_can_be_unread(tmp_path, entry_, asked, ending):
    # axis: an unread part that did not change ends the review as not reviewed, or a changed part does not
    world, out = unread_twice(tmp_path, entry_, base={"notes.md": LONG}, change={"notes.md": AT_100})
    assert out["ending"] == ending, out
    assert ("look-A-1-again" in world.engine.keys()) is asked


def test_a_binary_file_is_listed_as_not_read_and_holds_nothing(tmp_path):
    # axis: a binary file; left out of the record's unread list, asked for again, or holding the review
    world, out = unread_twice(tmp_path, "logo.bin", change={"logo.bin": "a\x00b\n", "users.py": "a = 2\n"})
    assert out["ending"] == "reviewed", out
    assert "look-A-1-again" not in world.engine.keys()
    block = world.record()["ending"]
    assert "logo.bin was not read: git marks it as binary" in block["unread"] and block["codeRead"] is True


def test_the_record_lists_the_fix_commits_once_and_credits_the_checked_head(tmp_path):
    # axis: the commit a fix is credited to; one commit of several named for a finding it did not fix
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("another", line=1))
    out = world.run()
    first, second = world.commit("a = 7\n"), world.commit("a = 8\n")
    world.fix(out, commits=[first, second])
    record = world.record()
    assert record["ending"]["fixCommits"] == ["turn 1: %s, %s" % (first, second)]
    assert [f["reason"] for f in record["findings"]] == ["fixed, confirmed at %s" % second] * 2


def test_an_unrelated_file_beside_the_result_is_left_alone(tmp_path):
    # axis: the result's staging file; a file with a predictable name beside it overwritten
    put(str(tmp_path), "result.json.tmp", "my notes\n")
    World(tmp_path / "w").start("--result-file", str(tmp_path / "result.json"))
    assert read(str(tmp_path / "result.json.tmp")) == "my notes\n"
    assert json.loads(read(str(tmp_path / "result.json")))["action"] == "halt"
    assert sorted(os.listdir(tmp_path)) == ["result.json", "result.json.tmp", "w"]


def test_every_look_and_check_gets_the_note_and_the_hints(tmp_path):
    # axis: the focus note and calibration.md; a look or check of any sort given neither
    note = "watch the blank names"
    large = with_finding(tmp_path / "large", change=SIXTY)
    large.fix(large.run("--focus", note))
    back = World(tmp_path / "back")
    assert back.run("--focus", note)["ending"] == "reviewed"
    first = list(back.engine.calls)
    next_session(back)
    back.commit("b = 1\n", "app.py")
    back.engine.answers["look-A-1"] = look(finding(file="app.py"))
    out = back.run("--focus", note)
    assert out["action"] == "fix", out
    back.answer(out, commits=[back.commit("c = 1\n", "pay.py")])
    assert back.drive(back.call("next"))["ending"] == "reviewed"
    calls = large.engine.calls + first + back.engine.calls
    assert {"look-groups", "look-B-2", "check-1", "fixes-1"} <= set(large.engine.keys())
    assert {"look-A-1", "look-B-1", "check-1", "fixes-1"} <= set(back.engine.keys())
    assert "changed-since-review.patch" in back.engine.call("look-A-1")["extra_files"]
    for call in calls:
        assert note in call["prompt"] and "calibration.md" in call["prompt"], call["key"]
        assert read(call["extra_files"]["calibration.md"]).startswith("Copied from"), call["key"]


def test_no_look_gets_the_issue_and_no_job_gets_the_pull_requests_words(tmp_path):
    # axis: what reviewers are told; a look told the issue, the check not told it, or the pull request's words passed on
    world = with_finding(tmp_path)
    world.project.pr["body"] = "Closes #12\nBODY-SENTINEL"
    world.project.issues[12] = {"title": "names", "body": "## What\nWHAT-SENTINEL\n## DoD\nDOD-SENTINEL\n"}
    world.fix(world.run())
    for call in world.engine.calls:
        held = call["prompt"] + "".join(read(path) for path in call["extra_files"].values())
        assert "TITLE-SENTINEL" not in held and "BODY-SENTINEL" not in held, call["key"]
        if call["expected_result_kind"] == "look":
            assert untold(call) and "WHAT-SENTINEL" not in held and "DOD-SENTINEL" not in held, call["key"]
        if call["expected_result_kind"] == "findings-check":
            asked = read(call["extra_files"]["asked.md"])
            assert "WHAT-SENTINEL" in asked and "DOD-SENTINEL" in asked
    assert "asked.md" not in world.engine.call("fixes-1")["extra_files"]


def test_a_projects_own_file_of_a_made_files_name_stops_no_reviewer(tmp_path, monkeypatch):
    # axis: the names of the files made for a reviewer; one the project tracks used, in any letter case, or a prompt naming another
    world = with_finding(tmp_path)
    # the copy made here sweeps the folder it is made in, so it never gets the machine's own
    views = tmp_path / "views"
    views.mkdir()
    monkeypatch.setattr(sanitized_view.tempfile, "gettempdir", lambda: str(views))
    for name in ("Calibration.md", "asked.md", "review-asked.md", "changed-since-review.patch"):
        world.commit("theirs\n", name)
    left_open(world, world.run())
    calls = list(world.engine.calls)
    next_session(world)
    world.commit("b = 1\n", "app.py")
    world.run()
    calls += world.engine.calls
    used = set()
    for call in calls:
        made = set(call["extra_files"] or ()) - {"CLAUDE.md"}
        used |= made
        assert all(name in call["prompt"] for name in made), call["key"]
        if made:
            view = sanitized_view.build_sanitized_view(world.root, extra_files=call["extra_files"])
            try:
                assert os.path.dirname(view["path"]) == os.path.realpath(views)
                assert read(os.path.join(view["path"], "asked.md")) == "theirs\n"
            finally:
                sanitized_view.destroy_sanitized_view(view["path"])
    assert used == {"review-calibration.md", "review-review-asked.md", "review-changed-since-review.patch"}


def faulted(world, out, **answers):
    world.answer(out, **answers)
    got = world.call("next")
    assert (got["action"], got["turn"]) == ("fix", 1), got
    return got["fault"]


def test_an_empty_commit_fixes_nothing(tmp_path):
    # axis: a fixed problem needs a commit that changes a file; an empty one accepted
    world = with_finding(tmp_path)
    out = world.run()
    git(world.root, "commit", "--quiet", "--allow-empty", "-m", "nothing")
    assert "changes no file" in faulted(world, out, commits=[world.head()])


def test_a_commit_from_outside_the_fix_fixes_nothing(tmp_path):
    # axis: the range of the fix; an unknown, older, short or other-branch commit accepted
    world = with_finding(tmp_path)
    out = world.run()
    base = git(world.root, "rev-parse", "main")
    git(world.root, "checkout", "--quiet", "-b", "side")
    other = world.commit("a = 9\n")
    git(world.root, "checkout", "--quiet", "feature")
    made = world.commit()
    for sha in (base, "f" * 40, other, made[:7], out["step"]):
        assert "is not the full sha of a commit made since" in faulted(world, out, commits=[sha])
    assert '"commits"' in out["prompt"] and "no commit is named" in faulted(world, out, commits=[])


def test_unusable_answers_cost_no_turn(tmp_path):
    # axis: the answers' own faults; wrong ids, bad text, moved HEAD or uncommitted work taken as a turn
    world = with_finding(tmp_path)
    out = world.run()
    world.write("answers.json", {"answers": [{"id": "XX-1", "done": "fixed", "how": "x"}]})
    assert world.call("next")["fault"] == "no usable answer for: LA1-1"
    put(world.session, "answers.json", "{")
    assert world.call("next")["fault"] == "answers.json is not JSON"
    made = world.commit()
    assert "HEAD has moved" in faulted(world, out, done="not a problem")
    put(world.root, "users.py", "a = 7\n")
    assert faulted(world, out, commits=[made]) == "there are uncommitted changes"
    git(world.root, "checkout", "--quiet", "users.py")
    git(world.root, "reset", "--quiet", "--hard", "HEAD~2")
    assert "no longer holds" in faulted(world, out, commits=[made])


def test_a_merge_commit_that_changes_a_file_counts(tmp_path):
    # axis: a merge commit is measured against its first parent, so one that brings the fix is a fix
    world = with_finding(tmp_path)
    out = world.run()
    git(world.root, "checkout", "--quiet", "-b", "side")
    world.commit("a = 9\n")
    git(world.root, "checkout", "--quiet", "feature")
    git(world.root, "merge", "--quiet", "--no-ff", "-m", "merge the fix", "side")
    assert world.fix(out, commits=[world.head()])["ending"] == "reviewed"


def test_there_is_no_third_turn(tmp_path):
    # axis: two turns; a third one asked for, or the open problem not named as it stands now
    world = with_finding(tmp_path)
    out = left_open(world, world.run(), severity="Critical")
    assert (out["action"], out["ending"]) == ("done", "reviewed, with these open problems"), out
    assert out["why"] == ["LA1-1 (Critical) name unchecked; tried: a guard; why: users.py:1 holds"]
    assert world.engine.keys().count("fixes-2") == 1


def test_not_a_problem_does_not_close_a_finding_by_itself(tmp_path):
    # axis: the builder's word; a finding closed without the fixes check agreeing
    world = with_finding(tmp_path)
    out = world.run()
    for key in ("fixes-1", "fixes-2"):
        world.engine.answers[key] = settled(ok=False)
    out = world.fix(out, done="not a problem")
    assert (out["action"], out["turn"]) == ("fix", 2), out
    assert world.fix(out, done="not a problem")["ending"] == "reviewed, with these open problems"


def test_answers_left_by_a_call_that_died_take_no_second_turn(tmp_path, monkeypatch):
    # axis: leftover answers; the file a dead call already took is read as the next turn's
    class Killed(BaseException):
        pass

    world = with_finding(tmp_path)
    world.engine.answers["fixes-1"] = settled(ok=False)
    world.answer(world.run(), done="not a problem")
    save = rls.save

    def save_then_die(folder, state):
        save(folder, state)
        if state["step"] == "fixes":
            raise Killed

    monkeypatch.setattr(rls, "save", save_then_die)
    with pytest.raises(Killed):
        world.call("next")
    monkeypatch.setattr(rls, "save", save)
    out = world.drive(world.call("next"))
    assert (out["action"], out.get("turn"), out.get("fault")) == ("fix", 2, None), out
    assert state_of(world)["turns"] == 1 and "fixes-2" not in world.engine.keys()
    assert os.path.exists(os.path.join(world.session, "answers-1.json"))
    assert not os.path.exists(os.path.join(world.session, "answers.json"))


def test_a_not_a_problem_the_check_agrees_with_is_dropped(tmp_path):
    # axis: an agreed "not a problem" is recorded as shown wrong, never as fixed or open
    world = with_finding(tmp_path)
    out = world.fix(world.run(), done="not a problem")
    assert out["ending"] == "reviewed", out
    assert [f["outcome"] for f in world.record()["findings"]] == ["shown-wrong"]


def test_a_new_risk_in_the_fixes_adds_the_second_look_once(tmp_path):
    # axis: the added look; not added, added again on the next turn, or what was read read again
    world = with_finding(tmp_path)
    world.engine.answers["fixes-1"] = settled(ok=False)
    out = world.run()
    for turn in (1, 2):
        world.answer(out, commits=[world.commit("p = %d\n" % turn, "pay.py")])
        out = world.drive(world.call("next"))
    assert out["ending"] == "reviewed", out
    keys = world.engine.keys()
    assert keys.count("look-B-1") == 1 and keys.count("look-A-1") == 1, keys
    assert untold(world.engine.call("look-B-1"))


def test_search_hits_in_the_change_are_checked_before_anyone_fixes_them(tmp_path):
    # axis: a search hit reaches the builder only through the check; hits outside are listed, not fixed
    world = with_finding(tmp_path, change={"app.py": "b = 1\n"})
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.engine.answers["search-1-1"] = {"hits": [{"file": "app.py", "line": 1, "what": "same"},
                                                   {"file": ".claude/superheroes/core.md", "line": 2,
                                                    "what": "same"}]}
    out = world.run()
    assert out["action"] == "fix", out
    assert [p["id"] for p in listed(out["prompt"], "The problems:\n")] == ["LA1-1", "S1-1"]
    assert "S1-1" in world.engine.call("check-2")["prompt"]
    assert world.fix(out)["ending"] == "reviewed"
    assert [h["file"] for x in world.record()["outsideThisPR"] for h in x["hits"]] == [
        ".claude/superheroes/core.md"]


def test_a_returning_change_reads_the_delta_and_checks_the_open_findings_again(tmp_path):
    # axis: a change that came back; the whole change read again, or an open finding forgotten
    world = with_finding(tmp_path)
    assert left_open(world, world.run())["ending"] == "reviewed, with these open problems"
    reviewed = world.head()
    next_session(world)
    world.commit("b = 1\n", "app.py")
    out = world.run()
    assert (out["action"], world.engine.keys()) == ("fix", ["look-A-1", "check-1"]), out
    assert world.engine.call("look-A-1")["named_commits"]["reviewed"] == reviewed
    assert "git show reviewed:<path>" in world.engine.call("look-A-1")["prompt"]
    delta = read(os.path.join(world.session, "changed-since-review.patch"))
    assert "app.py" in delta and "users.py" not in delta
    assert [p["id"] for p in listed(out["prompt"], "The problems:\n")] == ["E-LA1-1"]
    out = world.fix(out)
    assert (out["ending"], out["read"]) == ("reviewed", "changed"), out


def test_a_proven_clean_rebase_runs_only_the_tests(tmp_path):
    # axis: nothing to read; a look, a check or a second record for a change already reviewed
    world = World(tmp_path)
    first = world.run()
    git(world.root, "checkout", "--quiet", "main")
    world.commit("u = 1\n", "upstream.py")
    world.project.push("main")
    git(world.root, "checkout", "--quiet", "feature")
    git(world.root, "rebase", "--quiet", "main")
    next_session(world)
    out = world.run()
    assert (out["action"], out["read"], out["ending"]) == ("done", "none", "reviewed"), out
    assert out["recordUrl"] == first["recordUrl"] and world.records() == 1
    assert world.engine.calls == [] and len(world.tests_run) == 2 and out["testsPassed"]


def test_failed_tests_change_the_result_and_never_the_ending(tmp_path):
    # axis: the test line; tests skipped when nothing was fixed, or a failed run read as a clean result
    world = World(tmp_path)
    world.test_codes = [1, 1]
    result = str(tmp_path / "result.json")
    out = world.run("--result-file", result)
    assert (out["ending"], out["testsPassed"], len(world.tests_run)) == ("reviewed", False, 2), out
    got = json.loads(read(result))
    assert got["action"] == "halt" and "failed twice" in got["reason"]


def test_a_finding_ruled_out_of_scope_before_any_fix_uses_no_turn(tmp_path):
    # axis: a ruling before any fix; it costs a turn or leaves the finding open
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    ruling(world, "LA1-1")
    out = world.drive(world.call("next"))
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    assert state_of(world)["turns"] == 0 and world.record()["findings"][0]["outcome"] == "ruling"


def test_a_ruling_that_arrives_with_a_fix_commit_keeps_the_commit(tmp_path):
    # axis: a ruling during a turn; the commits already made read as HEAD moved
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding("one"), finding("two", line=2))
    out = world.run()
    made = world.commit()
    ruling(world, "LA1-2")
    out = world.call("next")
    assert (out["action"], out["turn"]) == ("fix", 1), out
    assert [p["id"] for p in listed(out["prompt"], "The problems:\n")] == ["LA1-1"]
    assert world.fix(out, commits=[made])["ending"] == "reviewed"


def test_a_ruling_not_on_record_is_refused_and_named(tmp_path):
    # axis: rulings; one that is not on record, or names a settled finding, acted on
    world = with_finding(tmp_path)
    out = world.run()
    ruling(world, "LA1-1", note="drop the whole feature")
    got = world.call("next")
    assert got["action"] == "fix" and "ruling on LA1-1 refused" in got["fault"], got
    world.write("rulings.json", {"id": "LA1-1"})
    assert world.call("next")["fault"] == "rulings.json is not a list"
    world.write("rulings.json", [])
    out = world.fix(out)
    state = state_of(world)
    assert state["findings"][0]["became"] == "fixed" and out["ending"] == "reviewed"
    next_world = with_finding(tmp_path / "settled")
    next_world.engine.answers["fixes-1"] = settled(findings=[dict(finding("late", line=2), security="no")])
    second = next_world.fix(next_world.run())
    ruling(next_world, "LA1-1")
    assert "already settled" in next_world.call("next")["fault"] and second["turn"] == 2


def killed_walk(world, monkeypatch):
    """Drive a review whose every call dies right after each new saved state and each newly opened run."""
    class Killed(BaseException):
        pass

    seen, save = set(), rls.save

    def dying(folder, state):
        save(folder, state)
        mark = json.dumps(state, sort_keys=True)
        # a test try saved before its command ran counts as a try, by design, so no call dies on it
        unfinished = any(t["result"] is None for t in (state.get("line") or {}).get("tries", []))
        if mark not in seen and not unfinished:
            seen.add(mark)
            raise Killed

    def die(folder):
        raise Killed

    monkeypatch.setattr(rls, "save", dying)
    world.engine.after_open = die
    out, kills = None, 0
    try:
        out = world.start()
    except Killed:
        kills += 1
    for _ in range(80):
        try:
            if out is None:
                out = world.call("next")
            elif out["action"] == "fix":
                world.answer(out)
                out = None
            elif out["action"] == "run-tests":
                out = None
                world.call("tests")
            elif out["action"] == "again":
                out = None
            else:
                break
        except Killed:
            out, kills = None, kills + 1
    return out, kills


def test_a_call_killed_after_any_step_goes_on_from_that_step(tmp_path, monkeypatch):
    # axis: restarts; a killed call losing its place, repeating an engine run or reaching another end
    world = with_finding(tmp_path, change={"app.py": "b = 1\n"})
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.engine.answers["search-1-1"] = {"hits": [{"file": "app.py", "line": 1, "what": "same"}]}
    out, kills = killed_walk(world, monkeypatch)
    assert out and (out["action"], out["ending"]) == ("done", "reviewed"), out
    keys = world.engine.keys()
    assert keys == ["look-A-1", "check-1", "search-1-1", "search-1-2", "search-1-3", "check-2", "fixes-1"]
    assert kills > 15 and world.records() == 1 and out["testsPassed"]


def test_a_changed_state_file_is_damaged_and_only_a_new_folder_reviews_again(tmp_path):
    # axis: a state changed by hand; it is believed, or a review starts over in the folder that holds it
    world = with_finding(tmp_path)
    out = world.run()
    world.answer(out, done="not a problem")
    path = os.path.join(world.session, rls.STATE_NAME)
    text = read(path).replace('"step":"fix"', '"step":"done"')
    assert text != read(path)
    put(world.session, rls.STATE_NAME, text)
    for got in (world.call("next"), world.start()):
        assert (got["action"], got.get("reason")) == ("refused", "state-damaged"), got
    assert world.engine.keys() == ["look-A-1", "check-1"] and read(path) == text
    next_session(world)
    world.engine.answers["look-A-1"] = look(finding())
    again = world.run()
    assert (again["action"], again.get("turn")) == ("fix", 1), again
    assert world.engine.keys() == ["look-A-1", "check-1"]


def test_a_changed_answer_file_stops_the_review_with_a_halt(tmp_path):
    # axis: a saved reviewer answer changed by hand; used, asked again, or a pass left beside the stopped review
    world = with_finding(tmp_path)
    result = str(tmp_path / "result.json")
    assert world.run("--result-file", result)["action"] == "fix"
    put(world.session, "answer-look-A-1.json", "{}")
    state = state_of(world)
    state.update(step="look")
    rls.save(world.session, state)
    put(str(tmp_path), "result.json", json.dumps({"action": "exit_clean", "round": 1, "reason": "old"}))
    got = world.call("next")
    assert (got["action"], got.get("reason")) == ("refused", "state-damaged"), got
    assert json.loads(read(result)) == {"action": "halt", "round": 0, "reason": got["detail"]}
    assert world.engine.keys() == ["look-A-1", "check-1"]


@pytest.mark.parametrize("state", ["{}", "{", None], ids=["changed", "not-json", "none"])
def test_no_call_goes_on_without_a_state_it_can_read(tmp_path, state):
    # axis: next, tests or abandon over a damaged or a missing state going on, or writing something in the folder
    world = World(tmp_path)
    os.makedirs(world.session)
    if state:
        put(world.session, rls.STATE_NAME, state)
    for verb, extra in (("next", []), ("tests", []), ("abandon", ["--why", "stopping"])):
        got = world.call(verb, *extra)
        assert (got["action"], got.get("reason")) == ("refused", "state-damaged"), (verb, got)
    assert os.listdir(world.session) == ([rls.STATE_NAME] if state else []) and not world.engine.calls


def stopped(tmp_path):
    """A review stopped by a failed look."""
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = FAILS
    assert world.run()["ending"] == "not reviewed"
    return world


def test_only_the_owners_word_lets_a_stopped_review_go_on(tmp_path):
    # axis: the go-ahead; an advisor's word or unrecorded words accepted, or the owner's left out of the record
    world = stopped(tmp_path)
    for entry_, why in ((go_ahead("look-A-1", by="advisor"), "only the owner's words"),
                        (go_ahead("look-A-1", words="ship it"), "does not hold the owner's words"),
                        (go_ahead("look-A-1", where=""), "needs a job")):
        world.write("rulings.json", [entry_])
        out = world.call("next")
        assert out["ending"] == "not reviewed" and why in out["why"][-1], out
    world.write("rulings.json", [go_ahead("look-A-1")])
    out = world.drive(world.call("next"))
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    record = world.record()
    assert [m["goAhead"]["where"] for m in record["missingReviews"]] == [LINK]
    assert record["ending"]["codeRead"] is False and world.records() == 2


def test_no_go_ahead_counts_once_head_has_moved(tmp_path):
    # axis: a go-ahead after HEAD moved would certify a commit nobody planned
    world = stopped(tmp_path)
    world.write("rulings.json", [go_ahead("look-A-1")])
    world.commit()
    out = world.call("next")
    assert out["ending"] == "not reviewed" and "HEAD has moved" in out["why"][-1], out


def test_one_failed_look_of_two_still_keeps_the_others_findings(tmp_path):
    # axis: a half-failed pass; the good look's finding lost from the record, or the pass read as reviewed
    world = with_finding(tmp_path)
    world.engine.answers["look-B-1"] = FAILS
    out = world.run(replay="yes")
    assert out["ending"] == "not reviewed" and "check-1" not in world.engine.keys(), out
    assert [(f["id"], f["outcome"]) for f in world.record()["findings"]] == [("LA1-1", None)]
    world.write("rulings.json", [go_ahead("look-B-1")])
    out = world.drive(world.call("next"))
    assert out["action"] == "fix", out


@pytest.mark.parametrize("key", ["check-1", "fixes-1"])
def test_a_failed_check_leaves_every_finding_open(tmp_path, key):
    # axis: a check that did not run; its findings read as settled, or the review as reviewed
    world = with_finding(tmp_path)
    world.engine.answers[key] = FAILS
    out = world.run()
    if key == "fixes-1":
        out = world.fix(out)
    assert out["ending"] == "not reviewed" and out["why"][0].startswith(key + " did not run"), out
    assert [x["id"] for x in world.record()["ending"]["open"]] == ["LA1-1"]
    world.write("rulings.json", [go_ahead(key)])
    out = world.drive(world.call("next"))
    assert (out["action"], out["turn"]) == ("fix", 1 if key == "check-1" else 2), out


def test_a_failed_search_blocks_nothing(tmp_path):
    # axis: a search that did not run is a line about what was not read, never a stop
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.engine.answers["search-1-1"] = FAILS
    assert world.fix(world.run())["ending"] == "reviewed"
    assert world.record()["ending"]["unread"][0].startswith("search-1-1 did not run")


def test_no_sweep_searches_nothing(tmp_path):
    # axis: --no-sweep; a search dispatched anyway
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.run("--no-sweep")
    assert not [key for key in world.engine.keys() if key.startswith("search")]


def test_no_job_is_given_to_a_makers_family(tmp_path):
    # axis: independence; a look, check or search helper seated from a family that wrote the change
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.fix(world.run("--maker", "openai"))
    assert {"look", "findings-check", "search", "fixes-check"} == {
        call["expected_result_kind"] for call in world.engine.calls}
    for call in world.engine.calls:
        family = model_registry.model_family(call["seat"]["vendor"], call["seat"]["model"])
        assert family not in ("anthropic", "openai"), call["key"]


def test_a_finding_the_check_skipped_twice_stays_open_and_is_named(tmp_path):
    # axis: a skipped finding; it vanishes, a Minor one is listed away unanswered, or a check is not told the issue
    world = with_finding(tmp_path, finding(severity="Minor"))
    for key in ("check-1", "check-1-again"):
        world.engine.answers[key] = {"findings": [], "dropped": []}
    out = world.run()
    assert out["action"] == "fix" and "LA1-1" in out["prompt"], out
    assert "You gave no answer for these findings: LA1-1" in world.engine.call("check-1-again")["prompt"]
    for call in (world.engine.call("check-1"), world.engine.call("check-1-again")):
        assert "asked.md" in call["extra_files"], call["key"]
        assert "- What the change was asked to do: asked.md." in call["prompt"], call["key"]
    out = left_open(world, out)
    assert out["ending"] == "reviewed, with these open problems" and out["why"][0].startswith("LA1-1"), out


def test_dropped_and_merged_findings_are_accounted_for(tmp_path):
    # axis: every raised finding in the record; a dropped or merged one left out
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding("one"), finding("two", line=2), finding("three", line=3),
                                            finding("no line", line=None))
    world.engine.answers["check-1"] = lambda prompt: {
        "findings": [entry(listed(prompt, "The findings:\n")[0], **{"from": ["LA1-1", "LA1-2"]})],
        "dropped": [{"id": "LA1-3", "why": "users.py:1 guards it", "security": "no"}]}
    assert world.fix(world.run())["ending"] == "reviewed"
    record = world.record()
    assert [(f["id"], f["outcome"]) for f in record["findings"]] == [
        ("LA1-1", "fixed"), ("LA1-2", "fixed"), ("LA1-3", "shown-wrong")]
    assert [r["title"] for r in record["refused"]] == ["no line"]


def test_the_result_file_is_clean_only_for_a_passed_review_and_never_overwrites(tmp_path):
    # axis: the result file; a file that is not a result written over, at the start or at the end
    result = str(tmp_path / "result.json")
    put(str(tmp_path), "result.json", "my notes\n")
    world = with_finding(tmp_path / "w")
    refused = world.start("--result-file", result)
    assert (refused["reason"], read(result)) == ("result-file-not-ours", "my notes\n")
    os.remove(result)
    out = world.run("--result-file", result)
    assert json.loads(read(result)) == {"action": "halt", "round": 0, "reason": "the review has not ended"}
    put(str(tmp_path), "result.json", "other notes\n")
    assert world.fix(out)["ending"] == "reviewed" and read(result) == "other notes\n"
    os.remove(result)
    world.call("next")
    assert json.loads(read(result))["action"] == "exit_clean" and json.loads(read(result))["round"] == 2


@pytest.mark.parametrize("named", [True, False])
def test_a_refused_start_halts_every_path_it_is_given(tmp_path, named):
    # axis: a second `start` on an ended review; a pass left at a path it was given, or `next` not writing it again
    result, other = str(tmp_path / "result.json"), str(tmp_path / "other.json")
    world = World(tmp_path / "w")
    assert world.run("--result-file", result)["ending"] == "reviewed"
    ended = read(result)
    put(str(tmp_path), "other.json", ended)
    again = ["--repo-root", world.root, *(["--maker", "anthropic"] if named else [])]
    os.symlink(tmp_path, tmp_path / "alias")
    assert json.loads(ended)["action"] == "exit_clean"
    for path in (result, other, str(tmp_path / "alias" / "result.json")):
        assert world.call("start", *again, "--result-file", path)["action"] == "refused"
        assert json.loads(read(path))["action"] == "halt", path
        assert world.call("next")["action"] == "done" and read(result) == ended


def test_a_busy_start_leaves_halt(tmp_path):
    # axis: a start that found another call at work; an earlier pass left for the caller to read as this one's
    result = str(tmp_path / "result.json")
    put(str(tmp_path), "result.json", json.dumps({"action": "exit_clean", "round": 1, "reason": "old"}))
    world = World(tmp_path / "w")
    os.makedirs(world.session)
    with rls.locked(world.session):
        out = world.start("--result-file", result)
        nowhere = world.start("--result-file", str(tmp_path / "gone" / "result.json"))
    assert (out["reason"], nowhere["reason"]) == ("busy", "busy") and not (tmp_path / "gone").exists()
    assert json.loads(read(result)) == {"action": "halt", "round": 0, "reason": out["detail"]}


@pytest.mark.parametrize("through", ["itself", "link", "below"])
def test_a_result_file_in_the_session_folder_is_refused(tmp_path, through):
    # axis: a result kept among the review's own files, by its path, through a link or deeper down
    world = World(tmp_path)
    os.makedirs(os.path.join(world.session, "below") if through == "below" else world.session)
    os.symlink(world.session, tmp_path / "alias")
    folder = {"itself": world.session, "link": str(tmp_path / "alias"),
              "below": os.path.join(world.session, "below")}[through]
    result = os.path.join(folder, "result.json")
    out = world.start("--result-file", result)
    assert (out["action"], out.get("reason")) == ("refused", "result-in-folder"), out
    assert "result file outside" in out["detail"] and not world.engine.calls
    assert json.loads(read(result))["action"] == "halt"
    assert world.start()["reason"] == "folder-in-use"


def test_the_session_folder_in_another_case_is_still_the_session_folder(tmp_path):
    # axis: a disk that takes two spellings of a name for one folder; the result file laid over the saved review
    world = World(tmp_path)
    os.makedirs(world.session)
    other = os.path.join(os.path.dirname(world.session), os.path.basename(world.session).swapcase())
    if not os.path.exists(other):
        pytest.skip("this disk tells the two spellings apart")
    out = world.start("--result-file", os.path.join(other, "review-loop.json"))
    assert (out["action"], out.get("reason")) == ("refused", "result-in-folder"), out


def test_a_record_posted_by_a_call_that_died_is_not_posted_twice(tmp_path):
    # axis: the record; a second post after a call died between posting and saving
    class Killed(BaseException):
        pass

    world = World(tmp_path)
    write = world.seams["write_record"]

    def post_then_die(*args, **kwargs):
        write(*args, **kwargs)
        raise Killed

    world.seams["write_record"] = post_then_die
    with pytest.raises(Killed):
        world.run()
    world.seams["write_record"] = write
    out = world.call("next")
    assert (out["action"], out["ending"], world.records()) == ("done", "reviewed", 1), out
    assert out["recordUrl"] == world.record()["url"]


def test_a_record_that_cannot_be_read_is_not_posted_over(tmp_path):
    # axis: the record; a read that failed is taken as no record, so a second one may be posted
    world = World(tmp_path)
    reader = world.seams["read_record"]
    assert world.start()["action"] == "run-tests"
    world.call("tests")
    world.seams["read_record"] = lambda pr, repo: {"ok": False, "reason": "gh-failed", "detail": "d"}
    out = world.call("next")
    assert (out["action"], out.get("reason"), out.get("detail"), out["step"], world.records()) == (
        "record-refused", "gh-failed", "d", "record", 0), out
    world.seams["read_record"] = reader
    assert world.call("next")["ending"] == "reviewed" and world.records() == 1


def test_a_refused_record_is_tried_again(tmp_path):
    # axis: a writer's refusal is shown and the step kept, never passed over
    world = World(tmp_path)
    write = world.seams["write_record"]
    world.seams["write_record"] = lambda *args, **kwargs: {"ok": False, "reason": "gh-failed", "detail": "d"}
    out = world.run()
    assert (out["action"], out["reason"], out["step"]) == ("record-refused", "gh-failed", "record"), out
    world.seams["write_record"] = write
    assert world.call("next")["ending"] == "reviewed" and world.records() == 1


def test_an_unreadable_earlier_record_means_a_full_review(tmp_path):
    # axis: a record that cannot be read counts as no record, so everything is read
    world = World(tmp_path)
    reader = world.seams["read_record"]
    world.seams["read_record"] = lambda pr, repo: {"ok": False, "reason": "review-record-unreadable"}
    out = world.start()
    world.seams["read_record"] = reader
    assert world.drive(out)["read"] == "full" and world.engine.keys() == ["look-A-1"]


def test_an_abandoned_review_posts_its_findings_and_is_not_reviewed(tmp_path):
    # axis: abandon; the findings lost, or an abandoned review reading reviewed
    world = with_finding(tmp_path)
    result = str(tmp_path / "result.json")
    world.run("--result-file", result)
    out = world.call("abandon", "--why", "the change is being replaced")
    assert (out["action"], out["ending"]) == ("done", "not reviewed"), out
    record = world.record()
    assert record["abandoned"] and [f["id"] for f in record["findings"]] == ["LA1-1"]
    assert record["status"] == "not-reviewed" and json.loads(read(result))["action"] == "halt"
    assert world.call("abandon", "--why", "again")["reason"] == "already-done"


def test_tests_is_refused_outside_its_step_and_takes_no_result(tmp_path):
    # axis: the caller cannot run tests out of turn or hand in a result
    world = with_finding(tmp_path)
    world.run()
    refused = world.call("tests")
    assert (refused["action"], refused["reason"]) == ("refused", "tests-not-asked"), refused
    assert not world.tests_run
    for extra in (["--result", "pass"], ["--command", "true"]):
        with pytest.raises(SystemExit) as stop:
            world.call("tests", *extra)
        assert stop.value.code == 2


def test_a_minor_security_problem_is_fixed_or_stays_a_problem(tmp_path):
    # axis: security; a Minor security problem listed away instead of fixed
    world = with_finding(tmp_path, finding(severity="Minor"))
    world.engine.answers["check-1"] = kept(security="yes")
    out = world.run()
    assert out["action"] == "fix", out
    assert left_open(world, out, severity="Minor")["ending"] == "reviewed, with these open problems"


def test_a_small_problem_is_listed_and_not_sent_to_the_builder(tmp_path):
    # axis: a Minor problem with no security mark is a leftover, never a turn or an open problem
    world = with_finding(tmp_path, finding(severity="Minor"))
    out = world.run()
    assert (out["ending"], state_of(world)["turns"]) == ("reviewed", 0), out
    assert world.record()["ending"]["leftovers"]


def test_head_moved_between_calls_is_said_in_every_waiting_step(tmp_path):
    # axis: HEAD moved; a step going on over a commit the review is not reading
    for step, key in (("look", "look-A-1"), ("check", "check-1"), ("fixes", "fixes-1")):
        world = with_finding(tmp_path / step)
        engine = world.seams["dispatch"]
        world.seams["dispatch"] = lambda key=key, engine=engine, **job: (
            {"ok": False, "terminal": False} if "-%s-" % key in job["order_id"] else engine(**job))
        out = world.start("--max-wait", "0")
        if step == "fixes":
            world.answer(out)
            out = world.call("next", "--max-wait", "0")
        assert (out["action"], out["step"]) == ("again", step), out
        world.commit("a = 8\n")
        assert world.call("next", "--max-wait", "0")["action"] == "moved", step
    world = World(tmp_path / "tests")
    out = world.start()
    assert (out["action"], out["step"]) == ("run-tests", "tests") and "tests --session-dir" in out["command"], out
    world.commit()
    assert world.call("tests")["action"] == "moved" and world.call("next")["action"] == "moved"
    assert not world.tests_run


def test_a_ci_project_is_asked_to_push_and_then_waits_for_its_run(tmp_path):
    # axis: the CI tests line; no push asked for, a CI project's command run here, or no answer read as passed
    world = World(tmp_path, config={"ciWorkflow": "ci.yml", "reviewCiVerify": True})
    seen, result = {"head": "0" * 40}, tmp_path / "result.json"
    world.seams["pull_request"] = lambda ctx: pull_request(headRefOid=seen["head"])
    assert world.run("--result-file", str(result))["action"] == "push"
    seen["head"] = world.head()
    # the workflow's run on that head is still going at the first look and has succeeded at the second
    row = {"head_sha": world.head(), "name": "ci.yml"}
    ci = world.seams["ci"] = FakeCi([ci_run(status="in_progress", conclusion=None, **row)], [ci_run(**row)])
    assert world.call("next", "--max-wait", "0")["action"] == "again"
    assert ci.reads == 1 and json.loads(read(result))["action"] == "halt"
    out = world.drive(world.call("next"))
    assert (out["action"], out["ending"], out["testsPassed"]) == ("done", "reviewed", True), out
    assert "passed" in out["tests"] and not world.tests_run and not ci.reruns
    assert json.loads(read(result))["action"] == "exit_clean"


def test_max_wait_returns_again(tmp_path):
    # axis: --max-wait; a call that waits on past its time
    world = World(tmp_path)
    now, waits = [0], []
    world.seams["clock"] = lambda: now[0]

    def dispatch(**job):
        waits.append(job["max_wait"])
        now[0] += job["max_wait"] or 1
        return {"ok": False, "terminal": False}

    world.seams["dispatch"] = dispatch
    assert world.start("--max-wait", "3")["action"] == "again"
    # axis: the waits handed to the reviewer runs add up to the time the caller gave, no more
    assert sum(waits) == 3, waits


def test_start_refusals(tmp_path):
    # axis: a review that may not start says why, writes `halt` and reviews nothing
    result = str(tmp_path / "result.json")
    world = World(tmp_path / "w")
    none = world.call("start", "--repo-root", world.root)
    assert (none["action"], none["reason"]) == ("refused", "makers-unknown"), none
    bad = world.start("--proof", str(tmp_path / "missing.json"), "--result-file", result)
    assert bad["reason"] == "proof-unreadable" and json.loads(read(result))["action"] == "halt", bad
    again = world.start()
    assert again["reason"] == "already-started" and "`next`" in again["detail"], again
    untested = World(tmp_path / "n", verify="none")
    assert untested.start()["reason"] == "no-tests" and not untested.engine.calls
    assert world.call("next")["reason"] == "proof-unreadable"


def test_a_second_live_call_is_busy(tmp_path):
    # axis: the lock; two calls working on one review
    world = World(tmp_path)
    os.makedirs(world.session)
    with rls.locked(world.session):
        assert world.call("next")["reason"] == "busy"


def test_a_proven_copy_is_left_out_of_the_reviewers_patch(tmp_path):
    # axis: the copy proof; a proven copy still in the patch the reviewers get
    world = World(tmp_path, change={"copy.py": "c = 1\n"})
    digest = __import__("hashlib").sha256(b"c = 1\n").hexdigest()
    put(str(tmp_path), "proof.json", json.dumps({"schema": "copy-proof/1", "copies": [
        {"file": "copy.py", "source": "elsewhere/copy.py", "sha256": digest}]}))
    world.run("--proof", str(tmp_path / "proof.json"))
    left = json.loads(read(world.engine.call("look-A-1")["leave_out_file"]))
    assert left == {"schema": "leave-out/1", "files": ["copy.py"]}


def family(job):
    return model_registry.model_family(job["seat"]["vendor"], job["seat"]["model"])


def running(world, *keys):
    """Leave the runs of `keys` unfinished."""
    engine = world.seams["dispatch"]
    world.seams["dispatch"] = lambda **job: (
        {"ok": False, "terminal": False} if job["order_id"].split("-", 2)[2].rsplit("-", 1)[0] in keys
        else engine(**job))


def test_a_ruling_gone_before_the_record_holds_the_finding_for_the_owner(tmp_path):
    # axis: a ruling is checked again before the record is written; a finding settled by a ruling taken back
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.call("next")["action"] == "run-tests"
    world.comment = dict(world.comment, body="taken back")
    out = world.drive(world.call("next"))
    assert (out["action"], out.get("ending")) == ("done", "waiting for the owner"), out
    held = world.record()["ending"]["held"]
    assert [x["id"] for x in held] == ["LA1-1"]
    assert held[0]["why"].startswith("its ruling is not on record any more: the ruling's comment")


@pytest.mark.parametrize("status", ["not-reviewed", None])
def test_a_result_is_clean_only_when_the_record_clears(tmp_path, status):
    # axis: the record's status; a clean result beside a record that does not clear, or has no status
    world = World(tmp_path)
    write = world.seams["write_record"]
    world.seams["write_record"] = lambda *args, **kwargs: dict(write(*args, **kwargs), status=status)
    result = str(tmp_path / "result.json")
    out = world.run("--result-file", result)
    assert (out["ending"], out["testsPassed"]) == ("reviewed", True), out
    assert json.loads(read(result))["action"] == "halt"
    assert out["why"] == ["the record's status is %s" % (status or "missing")]


def test_a_new_review_replaces_an_earlier_clean_result_at_once(tmp_path):
    # axis: a stale result; an earlier review's clean result read while this one has not ended
    result = str(tmp_path / "result.json")
    put(str(tmp_path), "result.json", json.dumps({"action": "exit_clean", "round": 1, "reason": "old"}))
    world = World(tmp_path / "w")
    assert world.start("--result-file", result)["action"] == "run-tests"
    assert json.loads(read(result)) == {"action": "halt", "round": 0, "reason": "the review has not ended"}


def test_a_result_is_never_clean_while_head_is_not_the_reviewed_commit(tmp_path):
    # axis: the commit a clean result names; a later commit read as passed
    result = str(tmp_path / "result.json")
    world = World(tmp_path / "w")
    assert world.run("--result-file", result)["action"] == "done"
    assert json.loads(read(result))["action"] == "exit_clean"
    reviewed = world.head()
    world.commit()
    out = world.call("next")
    assert json.loads(read(result))["action"] == "halt", out
    assert out["action"] == "moved" and reviewed in out["detail"]
    git(world.root, "reset", "--quiet", "--hard", reviewed)
    assert world.call("next")["action"] == "done" and json.loads(read(result))["action"] == "exit_clean"


def test_fixes_made_on_another_branch_are_not_taken(tmp_path):
    # axis: the branch of the fixes; a commit on another branch, or on none, accepted as the fix
    world = with_finding(tmp_path)
    out = world.run()
    git(world.root, "checkout", "--quiet", "-b", "side")
    made = world.commit()
    world.answer(out, commits=[made])
    got = world.call("next")
    assert (got["action"], got.get("fault")) == (
        "fix", "the checked-out branch is side, but the review started on feature"), got
    git(world.root, "checkout", "--quiet", "--detach")
    assert "the checked-out branch is no branch" in faulted(world, out, commits=[made])
    assert state_of(world)["turns"] == 0


def test_a_fixed_answer_names_every_family_that_wrote_the_fix(tmp_path):
    # axis: the makers of a fix; a fix taken with no list of who wrote it, or with a family nobody knows
    world = with_finding(tmp_path)
    out = world.run()
    assert '"makers"' in out["answersShape"] and "helpers included" in out["answersShape"]
    made = world.commit()
    for makers in (None, [], "openai", [3], ["anthropic", None]):
        world.answer(out, commits=[made], makers=makers)
        got = world.call("next")
        assert got["action"] == "fix", (makers, got)
        assert "give makers" in got["fault"] and "helpers included" in got["fault"], makers
    fault = faulted(world, out, commits=[made], makers=["mystery"])
    assert fault.startswith("makers mystery cannot be used") and "abandon" not in fault, fault
    assert (state_of(world)["turns"], state_of(world)["args"]["maker"]) == (0, ["anthropic"])
    seats = state_of(world)["seats"]
    assert world.fix(out, commits=[made], makers=["anthropic", "anthropic"])["action"] == "done"
    assert (state_of(world)["args"]["maker"], state_of(world)["seats"]) == (["anthropic"], seats)


def test_a_helper_that_joins_during_the_fixes_gets_new_seats_before_anything_is_asked(tmp_path):
    # axis: independence of the fixes check; a seat of a helper's family checking the helper's fix
    world = with_finding(tmp_path)
    out = world.run()
    helper = family(world.engine.call("check-1"))
    world.fix(out, makers=["anthropic", helper])
    assert family(world.engine.call("fixes-1")) not in ("anthropic", helper)
    assert state_of(world)["args"]["maker"] == ["anthropic", helper]
    # axis: a maker who joined on a fix counts from that fix on, so the check that read before it still counts
    record = world.record()
    assert record["makers"] == [{"family": "anthropic"}, {"family": helper, "fromStep": 1}]
    assert {x["name"]: x["step"] for x in state_of(world)["rows"]} == {"look-A-1": 0, "check-1": 0, "fixes-1": 1}
    early = next(x for x in record["reviewers"] if x["name"] == "check-1")
    assert (early["family"], early["ran"]) == (helper, "engine-record"), early


def test_a_helper_that_leaves_no_reviewer_is_not_taken(tmp_path):
    # axis: no independent reviewer; the turn used or the maker added when nobody is left to check
    world = with_finding(tmp_path)
    out = world.run()
    every = sorted({model_registry.family_for(role, vendor) for role in model_registry.roles()
                    for vendor in model_registry.vendors()} - {None})
    fault = faulted(world, out, makers=every)
    assert "abandon the review if nobody else can write these fixes" in fault, fault
    assert (state_of(world)["turns"], state_of(world)["args"]["maker"]) == (0, ["anthropic"])
    assert "fixes-1" not in world.engine.keys()


NO_ISSUE = "No linked issue was read, so the check of the findings did not have an issue's What and DoD."
OLD_BASE = ("The newest copy of the base branch could not be fetched, so this review used the last copy fetched here, "
            "for the change and for the project's rules.")


@pytest.mark.parametrize("offline", [True, False])
def test_a_base_that_could_not_be_fetched_is_said_and_holds_nothing(tmp_path, offline):
    # axis: a failed fetch of the base; nobody told that the review read an older copy, or told so of a fresh one
    world = World(tmp_path)
    world.project.offline = offline
    out = world.run()
    assert (out["action"], out.get("ending")) == ("done", "reviewed"), out
    assert world.record()["ending"]["unread"] == [NO_ISSUE] + [OLD_BASE] * offline


@pytest.mark.parametrize("offline", [True, False])
def test_a_review_that_reuses_a_record_says_the_base_was_not_fetched(tmp_path, offline):
    # axis: a failed fetch when nothing new is read, so no record is posted; said nowhere, or said of a fresh base
    world = World(tmp_path / "project")
    world.run()
    next_session(world)
    world.project.offline = offline
    out = world.run()
    assert (out["read"], out["ending"], out["testsPassed"], world.records()) == ("none", "reviewed", True, 1), out
    assert out["why"] == [OLD_BASE] * offline


def test_a_body_issue_nobody_can_read_is_said_and_holds_nothing(tmp_path):
    # axis: an issue only the body links and nobody can read; left out of the record, or holding the review
    world = World(tmp_path)
    world.project.pr["body"] = "Closes #12"
    out = world.run()
    line = "Issue #12, named in the pull request's body, could not be read."
    assert (out["action"], out.get("ending")) == ("done", "reviewed"), out
    record = world.record()
    assert (record["status"], record["ending"]["unread"], record["ending"]["codeRead"]) == (
        "reviewed", [line, NO_ISSUE], True)
    assert read(os.path.join(world.session, "asked.md")).strip() == line


@pytest.mark.parametrize("body, said", [
    ("Closes #12", []), ("", [NO_ISSUE]), ("```\nan example\n```\n\nCloses #12\n", [NO_ISSUE])])
def test_a_review_that_read_no_linked_issue_says_so(tmp_path, body, said):
    # axis: no issue read at all, one below a code fence GitHub does not list too; nothing on the record says that the
    # check of the findings had no What and DoD, or a review that read one says it had none
    world = World(tmp_path)
    world.project.pr["body"] = body
    world.project.issues[12] = {"title": "Names", "body": "What: check the name\n\nDoD: checked"}
    assert (world.run()["ending"], world.record()["ending"]["unread"]) == ("reviewed", said)


def test_a_review_saved_before_the_left_out_issues_were_kept_goes_on(tmp_path):
    # axis: a review saved by the program before it kept that list; its record never written
    world = World(tmp_path)
    out = world.start()
    assert out["action"] == "run-tests", out
    state = state_of(world)
    del state["ctx"]["skipped"]
    rls.save(world.session, state)
    out = world.drive(out)
    assert (out["action"], out["ending"], world.records()) == ("done", "reviewed", 1), out


def reviewers(world):
    return [(r["name"], r["ran"]) for r in world.record()["reviewers"]]


@pytest.mark.parametrize("other", ["running", FAILS])
def test_an_abandoned_review_keeps_what_its_finished_looks_raised(tmp_path, other):
    # axis: abandon during the looks; a finished look's findings, run and answer left out of the record
    world = with_finding(tmp_path)
    if other == FAILS:
        world.engine.answers.update({"look-A-1": look(finding(), notRead=["users.py"]), "look-B-1": FAILS})
    running(world, "look-A-1-again" if other == FAILS else "look-B-1")
    out = world.start("--max-wait", "0", replay="yes")
    assert (out["action"], out["step"]) == ("again", "look"), out
    answer = state_of(world)["runs"]["look-B-1"]["answer"]
    assert (answer and answer["ok"]) is (False if other == FAILS else None)
    out = world.call("abandon", "--why", "stopping")
    assert (out["action"], out["ending"]) == ("done", "not reviewed"), out
    record = world.record()
    assert [f["id"] for f in record["findings"]] == ["LA1-1"]
    late = [("look-A-1-again", "not-run")] if other == FAILS else []
    assert reviewers(world) == [("look-A-1", "engine-record"), ("look-B-1", "not-run"), *late]
    assert [x["file"] for x in record["rawOutputs"]] == ["answer-look-A-1.json"]


def test_a_small_finding_no_check_was_run_on_is_marked_unanswered(tmp_path):
    # axis: a Minor finding of a review abandoned before its check; its mark lost, so it reads as settled and small
    world = with_finding(tmp_path, finding(severity="Minor"))
    running(world, "look-B-1")
    assert world.start("--max-wait", "0", replay="yes")["step"] == "look"
    world.call("abandon", "--why", "stopping")
    assert [(x["id"], x.get("unanswered")) for x in world.record()["ending"]["open"]] == [("LA1-1", True)]


def test_an_abandoned_review_with_no_finished_look_still_ends(tmp_path):
    # axis: abandon with nothing finished; the abandoning stopped by runs that are still going
    world = with_finding(tmp_path)
    running(world, "look-A-1")
    assert world.start("--max-wait", "0")["step"] == "look"
    out = world.call("abandon", "--why", "stopping")
    assert (out["action"], out["ending"]) == ("done", "not reviewed"), out
    assert world.record()["findings"] == []


def test_abandoning_during_the_second_look_keeps_what_it_raised(tmp_path):
    # axis: abandon during the second look; its findings lost because the fixes check was still going
    world = with_finding(tmp_path)
    world.engine.answers["look-B-1"] = look(finding("late", file="pay.py"))
    running(world, "fixes-1")
    out = world.run()
    world.answer(out, commits=[world.commit("p = 1\n", "pay.py")])
    out = world.call("next", "--max-wait", "0")
    assert (out["action"], out["step"]) == ("again", "fixes"), out
    world.call("abandon", "--why", "stopping")
    assert [f["id"] for f in world.record()["findings"]] == ["LA1-1", "LB1-1"]
    assert ("look-B-1", "engine-record") in reviewers(world)
    commits = {r["name"]: r["commit"] for r in world.record()["reviewers"]}
    assert commits["look-B-1"] == world.head() != commits["look-A-1"]


def test_abandoning_takes_no_answer_given_for_another_commit(tmp_path):
    # axis: the commit of a finished look; an answer about another commit taken as this review's
    world = with_finding(tmp_path)
    running(world, "look-B-1")
    assert world.start("--max-wait", "0", replay="yes")["step"] == "look"
    state = state_of(world)
    state["head"] = world.commit()
    rls.save(world.session, state)
    world.call("abandon", "--why", "stopping")
    assert world.record()["findings"] == []
    assert reviewers(world) == [("look-A-1", "not-run"), ("look-B-1", "not-run")]


def test_abandoning_leaves_a_saved_finding_as_it_was(tmp_path):
    # axis: a finding already checked; taken again from its look's answer and saved as never checked
    world = with_finding(tmp_path)
    running(world, "fixes-1")
    world.answer(world.run(), done="not a problem")
    assert world.call("next", "--max-wait", "0")["step"] == "fixes"
    world.call("abandon", "--why", "stopping")
    assert [f["became"] for f in state_of(world)["findings"]] == ["open"]


def test_abandoning_over_a_changed_answer_posts_nothing(tmp_path):
    # axis: a saved answer changed on disk is never posted, at an abandoning either
    world = with_finding(tmp_path)
    running(world, "look-B-1")
    assert world.start("--max-wait", "0", replay="yes")["step"] == "look"
    put(world.session, "answer-look-A-1.json", "{}")
    out = world.call("abandon", "--why", "stopping")
    assert (out["action"], out.get("reason")) == ("refused", "state-damaged"), out
    assert world.records() == 0


def check_that_says(why):
    """A fixes check that settles everything with `why` as its reason."""
    def answer(prompt):
        got = settled()(prompt)
        for row in got["settled"]:
            row["why"] = why
        return got
    return answer


def test_not_a_problem_is_dropped_only_with_a_file_and_line(tmp_path):
    # axis: proof of "not a problem"; a finding dropped on words with no file and line
    world = with_finding(tmp_path)
    for key in ("fixes-1", "fixes-2"):
        world.engine.answers[key] = check_that_says("it is fine")
    out = world.fix(world.run(), done="not a problem", how="it cannot happen")
    assert (out["action"], out.get("turn")) == ("fix", 2), out
    assert state_of(world)["findings"][0]["why"] == "no file and line proves it wrong"
    assert world.fix(out, done="not a problem", how="users.py:1 guards it")["ending"] == "reviewed"
    dropped = world.record()["ending"]["dropped"]
    assert [x["why"] for x in dropped] == ["the check: it is fine; the builder: users.py:1 guards it"]


def test_the_checks_file_and_line_is_proof_enough(tmp_path):
    # axis: proof of "not a problem"; the check's own file and line not counted
    world = with_finding(tmp_path)
    assert world.fix(world.run(), done="not a problem", how="it cannot happen")["ending"] == "reviewed"
    assert [x["why"] for x in world.record()["ending"]["dropped"]] == [
        "the check: users.py:1 holds; the builder: it cannot happen"]


def test_what_the_last_look_missed_is_read_once_more_in_its_groups(tmp_path):
    # axis: the last look's unread files; kept as a line only, never sent again nor counted as unread
    world = World(tmp_path, change=SIXTY)
    world.engine.answers["look-groups"] = look(notRead=["users.py", "m59.py", "the table"])
    world.engine.answers["look-groups-again"] = look(notRead=["users.py", "another table"])
    world.run()
    assert world.engine.keys()[-2:] == ["look-groups", "look-groups-again"]
    prompt = world.engine.call("look-groups-again")["prompt"]
    assert "Group 1: m59.py, users.py" in prompt and "Group 2:" not in prompt and "m00.py" not in prompt
    state = state_of(world)
    # axis: what only the last look left counts as unread, though a look of its group read it
    assert state["unreadFiles"] == []
    assert state["unread"] == ["look-groups: users.py was not read", "look-groups: the table",
                               "look-groups: another table"]
    assert world.record()["ending"]["codeRead"] is True


def test_a_last_look_that_did_not_run_is_not_asked_about_what_it_missed(tmp_path):
    # axis: a failed last look reads as not reviewed and asks nothing further
    world = World(tmp_path, change=SIXTY)
    world.engine.answers["look-groups"] = FAILS
    assert world.run()["ending"] == "not reviewed"
    assert "look-groups-again" not in world.engine.keys()


def test_the_record_names_every_seat_and_raw_answer(tmp_path):
    # axis: the record; a planned look or check missing from its reviewers, or a raw answer not posted
    world = with_finding(tmp_path)
    world.fix(world.run())
    record = world.record()
    assert [(r["name"], r["ran"]) for r in record["reviewers"]] == [
        ("look-A-1", "engine-record"), ("check-1", "engine-record"), ("fixes-1", "engine-record")]
    assert [x["file"] for x in record["rawOutputs"]] == [
        "answer-look-A-1.json", "answer-check-1.json", "answer-fixes-1.json"]
    assert rr.cleared(record["status"]) and CALM["riskAreas"][0]["name"] not in str(record["ending"])


def test_a_pull_request_that_cannot_be_read_stops_no_returning_review(tmp_path):
    # axis: the look at the base after a saved pass; a read that fails taken for another base
    world = World(tmp_path / "project")
    world.run()
    next_session(world)
    world.start()
    world.call("tests")
    world.seams["pull_request"] = lambda ctx: None
    out = world.call("next")
    assert (out["read"], out["ending"], out["testsPassed"]) == ("none", "reviewed", True), out
