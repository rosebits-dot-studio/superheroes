"""Edges of the new review program: what a fix, a later review or an odd name must not hide (#2720)."""
import hashlib
import importlib.util
import json
import os
import re
import subprocess
from types import SimpleNamespace

import pytest

import canon
import loop_plan_common
import loop_state
import review_findings_schema
import review_loop_answers as answers
import review_loop_flow as flow
import review_loop_inputs as inputs
import review_loop_looks as looks
import review_loop_record as rl
import review_loop_shapes as shapes
import review_loop_state as rls
import review_record as rr
import sanitized_view
from review_loop_fakes import World, entry, finding, kept, listed, look, settled
from test_returning_review_c1l11 import Repo
from test_review_loop import SEARCHED, check_that_says, next_session, ruling, with_finding
from test_review_loop_inputs import Project, git, in_repo, put
from test_review_loop_record import DOC, LINK, Fake, data, found, post, readers, record
from test_review_loop_test_line import FakeCi


def result_of(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


@pytest.mark.parametrize("name", ["notes.md", "my file.md", 'a "quoted" name.md', "caf\u00e9.md"])
def test_a_files_touched_lines_are_told_whatever_its_name_or_text(tmp_path, name):
    # axis: which lines a change touches; lost for a path git writes another way, or cut short by an added line
    repo = Repo(tmp_path)
    repo.write(name, "one\ntwo\nthree\nfour\n")
    base = repo.commit("before")
    repo.write(name, "one\n++ two\nthree\nfour\nfive\n")
    got = looks.change(repo.root, base, repo.commit("after"))
    assert got["touched"] == {name: [1, 2, 5]}
    hits = [{"file": name, "line": line, "what": "w"} for line in (4, 5)]
    hits.append({"file": "./" + name, "line": 5, "what": "the same place again"})
    out = answers.take_hits(dict(finding(), id="L1-1", kind="k"), {"hits": hits}, got["touched"], 1)
    assert [row["line"] for row in out["raised"]] == [5] and [h["line"] for h in out["outside"]["hits"]] == [4]


def test_a_link_whose_text_git_shows_is_no_file_of_unknown_size(tmp_path):
    # axis: the size of a link; one whose whole change git shows sent to a second look as uncountable
    repo = Repo(tmp_path)
    base = git(repo.root, "rev-parse", "HEAD")
    os.symlink("README.md", os.path.join(repo.root, "link.md"))
    assert looks.change(repo.root, base, repo.commit("link"))["unsized"] == []


@pytest.mark.parametrize("entry_, left", [
    ("notes.md:70-87 (old), 95-120", True), ("notes.md:70-87 (old; 95-120 too)", True),
    ("notes.md (lines 70-87)", False), ("notes.md:70-87 (old).", False),
    ("`notes.md` (lines `70-87`)", False), ("`notes.md`: `70-87`, `95-120`", True)])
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


def test_a_line_number_is_read_in_any_digits_but_never_as_zero():
    # axis: the line of a cited place; a real line in other digits refused, or line zero taken
    assert answers.cites("the guard is at users.py:\u0661") and answers.cites("users.py:010")
    assert answers.cites("users.py:0, and users.py:3 guards it")
    for zero in ("0 guards it", "00", "\u0660", "0\u0660-4"):
        assert not answers.cites("users.py:" + zero), zero


def test_a_result_that_cannot_be_written_leaves_no_earlier_pass(tmp_path, monkeypatch):
    # axis: an unwritten result; the pass of an earlier review left standing for this one
    path = str(tmp_path / "result.json")
    flow.write_result_file(path, "exit_clean", 1, "reviewed")

    def full(*args):
        raise OSError("no space")

    monkeypatch.setattr(flow.review_result, "write_result", full)
    flow.write_result_file(path, "halt", 0, "the review has not ended")
    assert not os.path.exists(path)


def test_a_result_with_a_long_name_is_written(tmp_path):
    # axis: the staging file's name; longer than the file system takes for a name that itself fits
    path = str(tmp_path / ("r" * 250 + ".json"))
    flow.write_result_file(path, "halt", 0, "the review has not ended")
    assert result_of(path)["reason"] == "the review has not ended"


def test_the_result_names_the_file_nobody_read(tmp_path):
    # axis: the result's reason; a stop that does not say what was left
    path = str(tmp_path / "result.json")
    world = World(tmp_path / "w")
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["users.py"])
    world.run("--result-file", path)
    assert "unread:users.py" in result_of(path)["reason"]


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


def test_a_binary_file_a_fix_adds_is_listed_as_not_read(tmp_path):
    # axis: a binary file that came with a fix; left out of the record's unread list
    world = with_finding(tmp_path)
    world.fix(world.run(), commits=[world.project.commit({"users.py": "a = 3\n", "logo.bin": "a\x00b\n"})])
    assert "logo.bin was not read: git marks it as binary" in world.record()["ending"]["unread"]


def test_a_fix_is_credited_to_the_checked_head_not_the_last_commit_named(tmp_path):
    # axis: the head the check read; the last commit of the builder's list reported in its place
    world = with_finding(tmp_path)
    out = world.run()
    first, second = world.commit("a = 7\n"), world.commit("a = 8\n")
    world.fix(out, commits=[second, first])
    assert world.record()["findings"][0]["reason"] == "fixed, confirmed at %s" % second


@pytest.mark.parametrize("zero", ["0", "\u0660"])
def test_a_line_zero_proves_nothing_in_the_check_of_the_fixes_either(tmp_path, zero):
    # axis: proof of "not a problem" in the check of the fixes; a line no file has taken as proof
    world = with_finding(tmp_path)
    world.engine.answers["fixes-1"] = check_that_says("it is fine")
    out = world.fix(world.run(), done="not a problem", how="users.py:%s guards it" % zero)
    assert (out["action"], out.get("turn")) == ("fix", 2), out


def test_a_closing_line_after_a_closed_fence_links_its_issue(tmp_path):
    # axis: the text after a code example; its closing line lost with the example
    project = in_repo(tmp_path)
    project.pr["body"] = "```\nCloses #98\n```\n\nCloses #12.\n\n~~~\nCloses #97\n"
    assert project.start()["issues"] == [12]


def test_a_plain_folder_is_refused_as_no_repository(tmp_path):
    # axis: the first check; a folder outside git refused for its branch
    project = Project(tmp_path / "p")
    plain = tmp_path / "plain"
    plain.mkdir()
    project.root = str(plain)
    assert project.refusal(project.start).reason == "not-a-repository"


def test_a_long_ending_is_posted_however_its_text_grows(tmp_path):
    # axis: the head comment's size; rows that grow when their mentions are wrapped keep the record from being posted
    long = "`" * 40 + " " + " ".join(chr(64) + "a%d" % i for i in range(60))
    rows = [found("La-%d" % i, why=long, tried=long) for i in range(1, 101)]
    fake = Fake()
    out = post(tmp_path, fake, data(tmp_path, *rows, blk={"codeRead": False, "unread": [long] * 100}))
    assert out["ok"], out
    head = fake.marked()[-1]["body"]
    assert len(head) <= rr.MAX_BODY_CHARS and "Still open: 100 " in head and "Still unread: 100 " in head
    assert len(rr.read(7, readers=readers(fake))["ending"]["open"]) == 100


def test_a_stop_reason_formats_nothing_in_the_record(tmp_path):
    # axis: a pasted reason; its lines or its marks shaping the text that follows it
    reason = "look-A-1 did not run: <details>\n\n# boom\n<!--"
    rec = record(tmp_path, ending="not reviewed", blk={"notRun": [reason]})
    assert "Left: `look-A-1 did not run: <details> # boom <!--`." in rr.render(rec).split("\n")[1]
    assert rec["ending"]["notRun"] == [reason]


def test_a_retarget_after_the_tests_passed_ends_without_a_pass(tmp_path):
    # axis: the base branch when the record is posted; a pass for one base posted after the move to another
    path = str(tmp_path / "result.json")
    world = World(tmp_path / "w")
    out = world.start("--result-file", path)
    assert out["action"] == "run-tests"
    world.call("tests")
    read = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(read(ctx), baseRefName="release")
    out = world.drive(world.call("next"))
    assert out["testsPassed"] is False and "now points at release" in out["tests"], out
    assert out["ending"] == "not reviewed" and result_of(path)["action"] == "halt"


def test_a_reading_for_one_base_is_not_built_on_for_another(tmp_path):
    # axis: the reading a retargeted pull request leaves behind; the next review reads nothing against the new base
    world = World(tmp_path)
    read = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(read(ctx), baseRefName="release")
    out = world.run()
    assert (out["ending"], out["read"]) == ("not reviewed", "full"), out
    assert world.record()["ending"]["codeRead"] is False
    world.seams["pull_request"] = read
    next_session(world)
    out = world.run()
    assert (out["ending"], out["read"]) == ("reviewed", "full"), out


def test_a_retarget_stops_a_review_with_nothing_new_to_read_too(tmp_path):
    # axis: a returning review that reads nothing; the earlier ending repeated for another base
    world = World(tmp_path)
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    read = world.seams["pull_request"]
    world.seams["pull_request"] = lambda ctx: dict(read(ctx), baseRefName="release")
    out = world.run()
    assert (out["ending"], out["read"], world.records()) == ("not reviewed", "none", 1), out


def test_an_advisors_bound_settles_a_repeat_once_the_rounds_it_names_have_run(tmp_path):
    # axis: the rounds of this review; a bound measured against none, so that it never holds
    ctx = data(tmp_path)["ctx"]
    words = "accept what is left after 2 rounds"
    doc = dict(DOC, body=canon.ruling_record("2026-10-18", "12:00", words, "finding La-1"))
    repeat = found(inherited={"id": "E-1", "outcome": "ruling", "link": LINK, "decidedBy": {
        "kind": "advisor-bound", "ref": {"url": LINK, "words": words}}})
    assert rl.inherited_fault(dict(ctx, rounds=2), repeat, readers=readers(doc=doc)) is None
    assert "fewer than" in rl.inherited_fault(dict(ctx, rounds=1), repeat, readers=readers(doc=doc))


def test_an_earlier_ruling_that_does_not_cover_a_merged_finding_settles_nothing(tmp_path):
    # axis: a finding merged into a repeat; settled by a ruling that does not hold for it
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    next_session(world)
    world.commit("a = 9\n")
    world.engine.answers["look-A-1"] = look(finding(), finding("the batch stops", severity="Critical"))

    def one(prompt):
        rows = listed(prompt, "The findings:\n")
        return {"findings": [entry(rows[0], repeats="E-LA1-1", **{"from": [row["id"] for row in rows]})],
                "dropped": []}

    world.engine.answers["check-1"] = one
    assert world.run()["action"] == "fix"


def test_the_record_writer_reads_the_words_and_the_severities_from_their_homes(tmp_path, monkeypatch):
    # axis: one home for each shared word; a second list of the same words beside it
    assert rr.ENDINGS is shapes.ENDINGS and rr.SECURITY_WORDS is shapes.SECURITY_WORDS
    assert answers.RULING_KINDS is shapes.RULING_KINDS
    acct = rl.account(data(tmp_path, found()))
    acct["ending"] = dict(acct["ending"], ending="reviewed", open=[])
    with pytest.raises(rr.Refusal):
        rr.build_record(acct, readers())
    monkeypatch.setattr(loop_plan_common, "BLOCKING", ("Critical",))
    assert rr.build_record(acct, readers())["ending"]["open"] == []


def test_the_answer_shapes_take_their_severities_from_the_findings_schema(monkeypatch):
    # axis: the severities a reviewer may answer; a list of its own that a new severity never reaches
    tier = review_findings_schema.FINDING_PROPERTY_SCHEMAS["severity"]
    assert [*shapes._SEVERITIES, "Nit"] == list(loop_state._ALL_SEVERITIES)
    monkeypatch.setitem(tier, "enum", [*tier["enum"], "Grave"])
    spec = importlib.util.spec_from_file_location("shapes_again", shapes.__file__)
    again = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(again)
    assert "Grave" in again.payload_schema("look")["properties"]["findings"]["items"]["properties"]["severity"]["enum"]


def test_a_search_hit_on_an_unchanged_line_of_an_oddly_named_file_is_never_given_to_the_builder(tmp_path):
    # axis: a whole review; an old problem in a changed file put in the builder's list, or a new one left out of it
    name = "caf\u00e9 notes.md"
    world = with_finding(tmp_path, base={name: "one\ntwo\nthree\n"}, change={name: "one\n++ two\nthree\nfour\n"})
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.engine.answers["search-1-1"] = {"hits": [{"file": name, "line": n, "what": "same"} for n in (3, 4)]}
    out = world.run()
    assert [p["id"] for p in listed(out["prompt"], "The problems:\n")] == ["LA1-1", "S1-1"]
    assert world.fix(out)["ending"] == "reviewed"
    assert [(h["file"], h["line"]) for x in world.record()["outsideThisPR"] for h in x["hits"]] == [(name, 3)]


def test_a_former_copy_the_second_look_read_and_no_fix_changed_again_holds_nothing(tmp_path):
    # axis: a former copy that was read as it is now; held as unread because a later fix changed another file
    world, out = with_copy(tmp_path)
    world.engine.answers["fixes-1"] = settled(ok=False)
    out = world.fix(out, commits=[world.project.commit({"users.py": "a = 3\n", "pay.py": "value = 2\n"})])
    out = world.fix(out, commits=[world.commit("a = 4\n")])
    assert (out["ending"], out["testsPassed"]) == ("reviewed", True), out
    assert world.record()["ending"]["codeRead"] is True


def test_a_failed_write_leaves_neither_its_own_file_nor_an_earlier_pass(tmp_path, monkeypatch):
    # axis: what a write that fails half way leaves in the folder; its staging file, or the earlier pass
    path = str(tmp_path / "result.json")
    flow.write_result_file(path, "exit_clean", 1, "reviewed")

    def refused(*args):
        raise OSError("not allowed")

    monkeypatch.setattr(flow.review_result.os, "replace", refused)
    flow.write_result_file(path, "halt", 0, "the review has not ended")
    assert os.listdir(tmp_path) == []


@pytest.mark.parametrize("body, linked", [
    ("~~~\nCloses #98\n~~~\nCloses #12.\n", [12]),
    ("```text\n~~~\nCloses #98\n```\nCloses #12.\n", [12]),
    ("````\n```\nCloses #98\n````\n```\nCloses #97\n```\nCloses #12.\n", [12]),
    ("```\nCloses #98\n", [])])
def test_only_what_stands_outside_every_fence_links_an_issue(tmp_path, body, linked):
    # axis: where a code example ends; an example's issue fetched, or a real closing line after it lost
    project = in_repo(tmp_path)
    project.pr["body"] = body
    assert project.start()["issues"] == linked


def test_a_file_both_tries_skipped_ends_every_later_word_of_the_review_as_not_reviewed(tmp_path):
    # axis: a file nobody read; missing from the ending, the record's status or what it says is left
    world = with_finding(tmp_path, change={"notes.md": "a\n", "users.py": "a = 2\n"})
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(finding(), notRead=["notes.md"])
    out = world.fix(world.run())
    record_ = world.record()
    assert (out["ending"], record_["status"], record_["ending"]["codeRead"]) == ("not reviewed", "not-reviewed", False)
    assert any("notes.md was not read" in line for line in record_["whatIsMissing"])


def test_an_advisors_ruling_on_a_finding_does_not_settle_a_critical_one_merged_into_it(tmp_path):
    # axis: a ruling made in this review; taken for a Critical finding merged into the one it names
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("the batch stops", severity="Critical"))

    def one(prompt):
        rows = listed(prompt, "The findings:\n")
        return {"findings": [entry(rows[0], **{"from": [row["id"] for row in rows]})], "dropped": []}

    world.engine.answers["check-1"] = one
    assert world.run()["action"] == "fix"
    ruling(world, "LA1-1")
    out = world.drive(world.call("next"))
    assert out["action"] == "fix" and "ruling on LA1-1 refused" in out["fault"], out


def test_a_retarget_while_waiting_for_the_ci_run_stops_the_review(tmp_path):
    # axis: the base branch while CI is waited for; a run for one base taken for another
    world = World(tmp_path, config={"ciWorkflow": "ci.yml", "reviewCiVerify": True})
    seen = {"head": "0" * 40, "base": "main"}
    world.seams["ci"] = FakeCi([])
    world.seams["pull_request"] = lambda ctx: {"state": "OPEN", "mergeable": "UNKNOWN", "baseRefName": seen["base"],
                                               "headRefOid": seen["head"], "baseChangedAt": None}
    assert world.run()["action"] == "push"
    seen.update(head=world.head(), base="release")
    out = world.drive(world.call("next"))
    assert (out["ending"], out["testsPassed"]) == ("not reviewed", False), out
    assert "now points at release" in out["tests"] and world.record()["ending"]["codeRead"] is False


@pytest.mark.parametrize("body, linked", [
    ("```text\nexample\u2028```\nCloses #98\n\n```\n", []),
    ("Closes #12.\r\n\r\n```\r\nCloses #98\r\n```\r\n\r\nCloses #13.\r\n", [12, 13]),
    ("<!-- a -->\n\nCloses #12.\n", [12]),
    ("a note\n<!-- \n```\n-->\n\nCloses #12.\n\n```\nCloses #98\n```\n", [12]),
    ("<pre>\n\n```\n</pre>\n\nCloses #12.\n", [12]),
    ("some <b>words</b>\n```\n<div>\n```\n\nCloses #12.\n", [12])])
def test_no_block_opens_or_closes_another_kind_of_block(tmp_path, body, linked):
    # axis: where a fence, a comment and an HTML block end; an example's issue fetched, or a real one lost
    project = in_repo(tmp_path)
    project.pr["body"] = body
    assert project.start()["issues"] == linked


def test_each_list_of_the_ending_starts_a_block_of_its_own(tmp_path):
    # axis: the label after a list; read by GitHub as more text of the finding above it
    rec = record(tmp_path, found("La-1"), found("La-2", "held", tried=None, why=None), ending="waiting for the owner")
    lines = rr.render(rec).split("\n")
    for label in ("Still open:", "Waiting for your decision:"):
        assert lines[lines.index(label) - 1] == "", lines


def test_the_fixes_can_be_shown_in_a_project_with_a_file_named_before(tmp_path, monkeypatch):
    # axis: the commands a reviewer is given; one git refuses because the project has a file of the same name
    monkeypatch.setattr(sanitized_view.tempfile, "gettempdir", lambda: str(tmp_path))
    world = with_finding(tmp_path / "w", change={"users.py": "a = 2\n", "before": "b\n", "main": "m\n"})
    world.fix(world.run())
    call = world.engine.call("fixes-1")
    command = re.search(r"`(git diff [^`]*before HEAD)`", call["prompt"]).group(1)
    view = sanitized_view.build_sanitized_view(world.root, named_commits=call["named_commits"],
                                               diff_base=call["diff_base"])
    try:
        assert "+a = " in git(view["path"], *command.split()[1:])
        assert "`git diff NAME HEAD --`" in sanitized_view._CLEANED_COPY_NOTICE
        assert "+a = " in git(view["path"], "diff", "main", "HEAD", "--")
    finally:
        sanitized_view.destroy_sanitized_view(view["path"])


def test_a_head_git_cannot_read_stops_the_call_with_an_answer(tmp_path, monkeypatch):
    # axis: HEAD that git cannot name in time; an error in place of the answer the caller reads
    world = with_finding(tmp_path)
    world.run()
    ruling(world, "LA1-1")
    assert world.call("next")["action"] == "run-tests"

    def late(*args, **kwargs):
        raise subprocess.TimeoutExpired(["git"], 60)

    monkeypatch.setattr(flow.rls, "subprocess", SimpleNamespace(run=late, TimeoutExpired=subprocess.TimeoutExpired))
    assert world.call("next")["action"] == "moved"


def test_a_session_path_that_is_a_file_is_refused_and_leaves_no_pass(tmp_path):
    # axis: a session folder that cannot be made; no answer the caller can read, or an earlier pass left standing
    world = World(tmp_path / "w")
    path = str(tmp_path / "result.json")
    flow.write_result_file(path, "exit_clean", 1, "reviewed")
    world.session = str(tmp_path / "taken")
    put(str(tmp_path), "taken", "mine\n")
    out = world.start("--result-file", path)
    assert (out["action"], out["reason"], result_of(path)["action"]) == ("refused", "folder-unusable", "halt"), out
    assert (tmp_path / "taken").read_text() == "mine\n"


@pytest.mark.parametrize("name", ["meta.json", "pr.json", "start.json"])
def test_a_folder_in_use_for_something_else_is_left_as_it_is(tmp_path, name):
    # axis: a folder with a file of the review's own names; overwritten before the review knows the folder is its own
    world = World(tmp_path)
    put(world.session, name, '{"mine": 1}')
    out = world.start()
    assert (out["action"], out["reason"]) == ("refused", "folder-in-use"), out
    with open(os.path.join(world.session, name), encoding="utf-8") as fh:
        assert fh.read() == '{"mine": 1}'


def test_a_damaged_file_of_the_reviews_name_does_not_make_the_folder_its_own(tmp_path):
    # axis: whose folder it is; a state file nobody can read taken as proof, and the files beside it overwritten
    world = World(tmp_path)
    put(world.session, rls.STATE_NAME, "{}")
    put(world.session, "meta.json", "mine\n")
    assert world.start()["reason"] == "folder-in-use"
    with open(os.path.join(world.session, "meta.json"), encoding="utf-8") as fh:
        assert fh.read() == "mine\n"


def test_a_result_file_elsewhere_excuses_no_file_of_its_name_in_the_folder(tmp_path):
    # axis: which file the caller named; one of the same name in the session folder overwritten
    world = World(tmp_path / "w")
    put(world.session, "meta.json", "mine\n")
    assert world.start("--result-file", str(tmp_path / "meta.json"))["reason"] == "folder-in-use"


def test_a_copy_proof_kept_in_the_folder_is_never_written_over(tmp_path):
    # axis: a caller's own file under a name the review writes; excused as given, then replaced
    world = World(tmp_path / "w")
    put(world.session, "pr.json", "mine\n")
    for proof in (os.path.join(world.session, "pr.json"), str(tmp_path / "pr.json")):
        assert world.start("--proof", proof)["reason"] == "folder-in-use"
    with open(os.path.join(world.session, "pr.json"), encoding="utf-8") as fh:
        assert fh.read() == "mine\n"


def test_a_pipe_named_like_the_saved_start_is_refused(tmp_path):
    # axis: a saved file that is no file; the call waiting for ever on it with the folder locked
    world = World(tmp_path)
    os.makedirs(world.session, exist_ok=True)
    os.mkfifo(os.path.join(world.session, flow.START))
    assert world.start()["reason"] == "folder-in-use"


@pytest.mark.parametrize("body, linked", [
    ("Closes #12.\n\n<kbd>Ctrl</kbd> opens settings.\n```\n\nCloses #98\n\n```\n", [12]),
    ("<b>Note</b>\n```\n\nCloses #98\n\n```\n\nCloses #12.\n", [12]),
    ("<pre>Example</pre>\n```\n\nCloses #98\n```\n\nCloses #12.\n", [12]),
    ("Closes #12.\n\nOverview\n<div>\n```\n</div>\n\n```\nCloses #98\n\n```\n", [12]),
    ("Closes #12.\n\n<kbd>\n```\n</kbd>\n\n```\nCloses #98\n\n```\n", [12])])
def test_a_tag_opens_a_block_only_where_github_says_so(tmp_path, body, linked):
    # axis: which tag starts an HTML block and where it ends; an example's issue fetched, or a real one lost
    project = in_repo(tmp_path)
    project.pr["body"] = body
    assert project.start()["issues"] == linked


def test_no_other_character_ends_a_line_of_an_issue(tmp_path):
    # axis: where a line ends; a heading made of the text behind a line separator, cutting a requirement out
    body = "## What\n\nmake it\u2028## Not a heading\n\nand this\n\n## DoD\n\nit works\n\n## Later\n\nno\n"
    got = inputs.what_and_dod(body)
    assert "and this" in got and "it works" in got and "no" not in got.split()
