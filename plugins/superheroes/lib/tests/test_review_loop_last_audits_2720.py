"""What the last audits of the review found: a skipped file lost, and a file, a finding or a ruling taken for another (#2720)."""
import os
import threading

import pytest

import review_loop_answers as answers
import review_loop_flow as flow
import review_loop_inputs as inputs
import review_loop_looks as looks
import review_loop_prompts as prompts
import review_loop_record as rl
from review_loop_fakes import World, entry, finding, listed, look
from test_ending_reopened_ruling_2720 import GONE, ruled
from test_engine_dispatch import _pin_temp_base_to_tmp_path  # noqa: F401  autouse: keeps views under tmp_path
from test_returning_review_c1l11 import Repo, _isolated_git  # noqa: F401
from test_review_loop import next_session, ruling, with_finding
from test_review_loop_inputs import git
from test_review_loop_reading import posted_then_killed, returning
from test_review_loop_record import build, data, found


def test_a_path_that_differs_by_a_backtick_is_another_file():
    # axis: a backtick inside a file's own name; the file without it taken for the one that was skipped
    got = answers.unread({"notRead": ["a`b.md"], "tests": None}, ["ab.md", "a`b.md"])
    assert got["files"] == ["a`b.md"]


def test_a_place_written_with_a_leading_dot_is_not_found_twice():
    # axis: the spelling of a place the problem already names; the same place raised again by the search
    problem = dict(finding(file="./users.py", line=1), id="L1-1", kind="k", places=["./users.py:2"])
    hits = {"hits": [{"file": "users.py", "line": n, "what": "same"} for n in (1, 2, 3)]}
    assert [row["line"] for row in answers.take_hits(problem, hits, {"users.py": [1, 2, 3]}, 1)["raised"]] == [3]


@pytest.mark.parametrize("extra, ids", [
    ({"title": "another fault"}, ["C1-1", "LA1-1", "LA1-2"]), ({"file": "./users.py"}, ["LA1-1", "LA1-2"]),
    ({"from": ["LA1-2", "X-9"], "title": "second"}, ["LA1-1", "LA1-2"])])
def test_a_second_answer_adds_what_is_new_and_repeats_nothing(tmp_path, extra, ids):
    # axis: a finding only the second answer holds; lost because another cites its line, or listed twice
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(title="first"), finding(title="second"))

    def one(prompt):
        rows = listed(prompt, "The findings:\n")
        return {"findings": [entry(rows[0])], "dropped": []}

    def two(prompt):
        rows = listed(prompt, "The findings:\n")
        own = entry(rows[0], **{"from": [], **extra})
        return {"findings": [own] + ([] if "LA1-2" in own["from"] else [entry(rows[1])]), "dropped": []}

    world.engine.answers.update({"check-1": one, "check-1-again": two})
    out = world.run()
    assert sorted(p["id"] for p in listed(out["prompt"], "The problems:\n")) == ids


def test_a_label_inside_what_never_ends_it():
    # axis: a line of a requirement that looks like a label; the rest of what was asked cut off
    body = "Anchor: x\n\nWhat: build it.\n\nCSV: keep headers\n\nDoD:\n- it works\n\nTests: both formats\n"
    assert inputs.what_and_dod(body) == body[body.index("What:"):].strip()


def test_a_file_that_cannot_be_read_has_no_known_size(tmp_path, monkeypatch):
    # axis: a changed file whose content the count could not read; taken for a small one because git shows a hunk
    repo = Repo(tmp_path)
    base = git(repo.root, "rev-parse", "HEAD")
    repo.write("users.py", "a = 1\n")
    head = repo.commit("one")
    row = {"file": "users.py", "reason": "content-unreadable"}
    monkeypatch.setattr(looks.countable_lines, "count", lambda *a, **k: {"countable": 1, "files": [], "unsettled": [row]})
    assert looks.change(repo.root, base, head)["unsized"] == ["users.py"]


def test_a_pipe_is_no_result_file(tmp_path):
    # axis: a named pipe given as the result file; the call waiting for ever for somebody to write to it
    path, got = str(tmp_path / "pipe"), []
    os.mkfifo(path)
    reader = threading.Thread(target=lambda: got.append(flow.is_result_file(path)), daemon=True)
    reader.start()
    reader.join(20)
    assert got == [False]


def test_a_submodule_put_back_is_still_unread(tmp_path):
    # axis: git told to hide submodules; a skipped move back to the base's commit cleared as no longer part of the change
    world = World(tmp_path)
    git(world.root, "update-index", "--add", "--cacheinfo", "160000,%s,vendored" % ("a" * 40))
    git(world.root, "commit", "--quiet", "-m", "gitlink")
    os.mkdir(os.path.join(world.root, "vendored"))
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    git(world.root, "config", "diff.ignoreSubmodules", "all")
    git(world.root, "rm", "--quiet", "--cached", "vendored")
    git(world.root, "commit", "--quiet", "-m", "back")
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["vendored"])
    out = world.run()
    assert out["ending"] == "not reviewed" and "vendored" in " ".join(out["why"]), out


def test_a_binary_of_the_change_is_listed_though_a_look_got_its_text(tmp_path):
    # axis: a file git marks as binary in the whole change and as text since the last review; left off the record's list
    world = returning(tmp_path, {"data.txt": "a\0b\n"}, {"data.txt": "one\n"}, {"data.txt": "two\n"})
    assert (world.run()["ending"], world.record()["ending"]["unread"][:1]) == (
        "reviewed", ["data.txt was not read: git marks it as binary"])


def test_a_skipped_link_in_place_of_a_binary_is_asked_for_again(tmp_path):
    # axis: a link in place of a binary, whose section shows both; a look that skipped the new text never asked again
    world = World(tmp_path, change={"logo": "a\0b\n"})
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    os.remove(os.path.join(world.root, "logo"))
    os.symlink("users.py", os.path.join(world.root, "logo"))
    git(world.root, "add", "logo")
    git(world.root, "commit", "--quiet", "-m", "link")
    world.engine.answers["look-A-1"] = look(notRead=["logo"])
    world.run()
    assert "look-A-1-again" in world.engine.keys()


def test_the_group_look_may_leave_out_what_its_text_does_not_ask(tmp_path):
    # axis: the last look over the groups; its answer refused for fields its own text never named
    world = World(tmp_path, change={"m%d.py" % n: "a = 1\n" * 40 for n in range(60)})
    world.run()
    said = {call["key"]: tuple(call.get("may_omit", ())) for call in world.engine.calls}
    assert said["look-groups"] == prompts.TEST_FIELDS


def test_a_reopened_ruling_with_no_title_waits_under_its_id(tmp_path):
    # axis: a ruled finding the account gives no title; the record lost for want of it
    account = rl.account(data(tmp_path, ruled(severity="Minor"), ending="reviewed"))
    account["findings"][0].update(findingKey="users.py::name")
    account["findings"][0].pop("title")
    assert build(account, doc=GONE)["ending"]["held"][0]["title"] == "La-1"


def test_the_owners_list_says_first_that_the_ruling_is_gone(tmp_path):
    # axis: a long reason on a ruling taken back; the list cut off before it says why the finding is open
    account = rl.account(data(tmp_path, ruled(), ending="reviewed"))
    account["findings"][0]["reason"] = "settled " * 80
    why = build(account, doc=GONE)["ending"]["held"][0]["why"]
    assert "is not on record" in why[:300] and "settled settled" not in why


def test_a_leftover_never_hides_another_finding_of_its_name(tmp_path):
    # axis: two findings under one id; the one whose ruling is gone left off the owner's list
    account = rl.account(data(tmp_path, ruled(), ending="reviewed"))
    account["findings"].append({"id": "La-1", "title": "a leftover", "file": "pay.py", "line": 3, "severity": "Minor",
                                "outcome": "left-for-owner", "reason": "small"})
    rec = build(account, doc=GONE)
    assert rec["ending"]["ending"] == "waiting for the owner" and len(rec["ending"]["held"]) == 1


def test_a_held_mark_excuses_no_other_outcome(tmp_path):
    # axis: the mark of a finding held for the owner, on a fixed one with no reason; a record with nothing missing
    account = rl.account(data(tmp_path, found("La-2", "fixed", confirmedAt="c" * 40), ending="reviewed"))
    account.pop("ending")
    account["findings"][0].update(heldForOwner=True, reason="")
    assert any("La-2" in line and "has no reason" in line for line in build(account)["whatIsMissing"])


def test_a_ruling_with_no_decision_cited_posts_no_second_record(tmp_path, monkeypatch):
    # axis: an earlier ruling that cites no decision to check; the same review posted again after a call that died
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    next_session(world)
    world.commit("value = 1\n", "other.py")
    posted_then_killed(world, monkeypatch, "start")
    got = world.seams["read_record"]

    def bare(pr, repo):
        record = got(pr, repo)
        return dict(record, findings=[{k: v for k, v in f.items() if k != "decidedBy"} for f in record["findings"]])

    world.seams["read_record"] = bare
    assert (world.drive(world.call("next"))["ending"], world.records()) == ("reviewed", 2)


def test_a_quoted_name_is_a_second_file_only_where_the_project_holds_it(tmp_path):
    # axis: a helper's quoted name costing one more look, or a file in a folder, known by its own name, passed over
    world = World(tmp_path, base={"tools/Makefile": "all:\n\ttrue\n"})
    world.engine.answers["look-A-1"] = look(notRead=["`users.py` (unchanged `parse` helper)"])
    assert world.run()["ending"] == "reviewed" and "look-A-1-again" not in world.engine.keys()

    held = World(tmp_path / "held", base={"tools/Makefile": "all:\n\ttrue\n"})
    held.engine.answers["look-A-1"] = look(notRead=["`users.py`, unchanged portions of `Makefile`"])
    assert held.run()["ending"] == "reviewed" and "look-A-1-again" in held.engine.keys()
