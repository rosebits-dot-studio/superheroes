"""The full-review command runs only a full review, and an ordered finding always reaches its fix (#2725)."""
import json

import pytest

import review_loop_answers as answers
import review_loop_state as rls
import review_record as rr
from review_loop_fakes import LINK, WORDS, World, entry, finding, kept, listed, look, settled
from test_review_loop import left_open, next_session, ruling, with_finding
from test_review_loop_settling_2721 import LEAVE, OTHER, ended_open, marker, open_ids, order, problems_of, rows
from test_review_record import HEAD, Fake, account, put

GUARDED = "users.py:1 guards it"


# the lane


def passed_before(tmp_path):
    """A result file that an earlier review left as a pass."""
    world = World(tmp_path / "before")
    result = str(tmp_path / "result.json")
    assert world.run("--result-file", result)["ending"] == "reviewed"
    assert outcome(result) == "exit_clean"
    return result


def outcome(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)["action"]


@pytest.mark.parametrize("lane", ["light", "micro", "quick", "FULL", ""])
def test_a_lane_other_than_full_is_refused_before_anyone_reads(tmp_path, lane):
    # axis: the lane's value; a light review started here with one reviewer, or an earlier pass left standing
    result = passed_before(tmp_path)
    world = World(tmp_path / "now")
    out = world.start("--lane", lane, "--result-file", result)
    assert (out["action"], out["reason"]) == ("refused", "not-a-full-review"), out
    assert "skills/workhorse/SKILL.md" in out["detail"]
    assert (world.engine.calls, world.records(), outcome(result)) == ([], 0, "halt")
    assert rls.load(world.session) is None
    assert world.start("--lane", "full")["action"] == "run-tests"


@pytest.mark.parametrize("lane", [(), ("--lane", "full")])
def test_no_lane_and_the_full_lane_both_run(tmp_path, lane):
    # axis: the two calls that go on; one of them refused, or its record without the lane
    world = World(tmp_path)
    out = world.drive(world.call("start", "--repo-root", world.root, "--maker", "anthropic", "--replay", "no", *lane))
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    assert world.record()["lane"]["value"] == "full"


@pytest.mark.parametrize("where", ["issue", "pull request"])
@pytest.mark.parametrize("lane", ["light", "micro"])
def test_the_full_programs_record_reads_full_whatever_a_lane_line_says(tmp_path, where, lane):
    # axis: a lane line in the text; the program's own record reading the lane somebody wrote there
    line = "**Lane call:** %s. small and safe\n" % lane
    world = World(tmp_path)
    world.github.issue_bodies = {9: line if where == "issue" else "no call"}
    world.seams["readers"].update(
        world.github.readers(), engine_run=world.seams["readers"]["engine_run"], finding_risk=lambda *args: False,
        pr_meta=lambda pr, repo: {"head": world.head(), "body": line if where != "issue" else "", "issues": [9]})
    world.readers = lambda: world.seams["readers"]
    assert world.run()["ending"] == "reviewed"
    got = world.record()["lane"]
    assert (got["value"], got["reason"]) == ("full", None), got


def test_a_light_record_written_by_its_own_path_still_reads_light(tmp_path):
    # axis: every account the program did not write; a light or an old-loop record turned full by the same rule
    fake = Fake(meta={"head": HEAD, "body": "**Lane call:** light. small and safe\n", "issues": []})
    for lane in ("light", "full"):
        got = rr.build_record(account(lane=lane), fake.readers())["lane"]
        assert (got["value"], got["source"]) == ("light", "PR lane call"), got
    assert rr.write(put(tmp_path, account(lane="light")), str(tmp_path), fake.readers())["ok"]
    assert rr.read(7, readers=fake.readers())["lane"]["value"] == "light"


# the ordered finding


def drops(prompt):
    """A findings check that calls every finding it is asked about wrong."""
    return {"findings": [], "dropped": [{"id": row["id"], "why": GUARDED, "security": "no"}
                                        for row in listed(prompt, "The findings:\n")]}


def ended_held(tmp_path):
    """A review that ended with its one finding held for the owner, now on a new session; its world and record."""
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = kept(choice=True)
    assert world.run()["ending"] == "waiting for the owner"
    record = world.record()
    next_session(world)
    return world, record


ENDED = {"open": ended_open, "held": ended_held}


def ordered(tmp_path, status="open", reads="nothing-new", *titles):
    """A world whose latest record leaves a finding `status`, with one fix ordered for it, and what the next review
    will find: `nothing-new` since that record, `changed` lines, or a record that cannot be built on (`everything`)."""
    world, record = ENDED[status](tmp_path, *titles)
    order(world, marker(record))
    if reads == "changed":
        world.commit("a = 9\n")
    if reads == "everything":
        read = world.seams["read_record"]
        world.seams["read_record"] = lambda pr, repo: dict(read(pr, repo), reviewBase=None)
    return world


@pytest.mark.parametrize("reads", ["nothing-new", "changed", "everything"])
@pytest.mark.parametrize("status", ["open", "held"])
def test_an_ordered_finding_reaches_its_fix_though_nobody_raises_it_again(tmp_path, status, reads):
    # axis: the ordered finding's way to the builder; one reader dropping it there, and the order used up
    world = ordered(tmp_path, status, reads)
    world.engine.answers["check-1"] = drops
    out = world.run("--one-fix")
    assert (out["action"], problems_of(out), out["held"]) == ("fix", ["E-LA1-1"], []), out
    state = rls.load(world.session)
    assert state["read"] == ("full" if reads == "everything" else "changed")
    assert [f["became"] for f in state["findings"]] == [status]
    out = world.fix(out)
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    assert rows(world.record())["E-LA1-1"]["outcome"] == "fixed"
    assert "check-1" not in world.engine.keys() and "fixes-1" in world.engine.keys()


@pytest.mark.parametrize("status, ending", [("open", "reviewed, with these open problems"),
                                            ("held", "waiting for the owner")])
def test_an_ordered_fix_that_did_not_settle_it_leaves_the_finding_as_it_was(tmp_path, status, ending):
    # axis: the check of the fix as the judge; a finding settled, or a held one no longer the owner's, without it
    world = ordered(tmp_path, status)
    world.engine.answers.update({"check-1": drops, "fixes-1": settled(ok=False)})
    out = world.fix(world.run("--one-fix"))
    assert (out["action"], out["ending"]) == ("done", ending), out
    assert [x["id"] for x in world.record()["ending"][status]] == ["E-LA1-1"]


def test_an_ordered_finding_the_builder_calls_wrong_is_judged_by_the_check_of_the_fix(tmp_path):
    # axis: the other answer a builder gives; a finding dropped on the builder's word, or never judged
    world = ordered(tmp_path)
    out = world.fix(world.run("--one-fix"), done="not a problem")
    assert out["ending"] == "reviewed" and "fixes-1" in world.engine.keys(), out
    assert rows(world.record())["E-LA1-1"]["outcome"] == "shown-wrong"


def says_again(prompt):
    """A reader that marks every finding it is asked about as the ordered one again."""
    return kept(repeats="E-LA1-1")(prompt)


def merges_it_in(prompt):
    """A reader that names the ordered finding among those it merges, and no repeat."""
    return {"findings": [entry(row, **{"from": [row["id"], "E-LA1-1"]}) for row in listed(prompt, "The findings:\n")],
            "dropped": []}


@pytest.mark.parametrize("ok", [True, False], ids=["fixed", "not-fixed"])
@pytest.mark.parametrize("title, reader", [
    ("the unchecked name again", says_again), ("the unchecked name again", merges_it_in),
    ("name unchecked", kept()), ("name unchecked", drops)],
    ids=["reader-says-repeat", "reader-merges", "same-name-kept", "same-name-dropped"])
def test_an_ordered_finding_raised_again_is_in_the_record_once_when_it_is_settled(tmp_path, title, reader, ok):
    # axis: the join; a settled problem listed twice, or one still open whose second report the record does not hold
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers.update({"look-A-1": look(finding(title, proof="users.py:1 again")), "check-1": reader,
                                 "fixes-1": settled(ok=ok)})
    out = world.run("--one-fix")
    assert problems_of(out) == ["E-LA1-1"], out
    told = listed(out["prompt"], "The problems:\n")[0]["mergedReports"]
    assert [(x["title"], x["proof"]) for x in told] == [(title, "users.py:1 again")]
    out = world.fix(out)
    assert out["ending"] == ("reviewed" if ok else "reviewed, with these open problems"), out
    record = world.record()
    listed_as = {f["id"]: (f["outcome"], f["reason"] or f["why"]) for f in record["findings"] if f["title"] != "a guarded one"}
    if ok:
        assert (list(listed_as), listed_as["E-LA1-1"][0], open_ids(record)) == (["E-LA1-1"], "fixed", [])
    else:
        # as with every merged finding still open: its own row, under the one it was merged into
        assert sorted(listed_as) == sorted(open_ids(record)) == ["E-LA1-1", "LA1-1"]
        assert listed_as["LA1-1"] == (None, "(merged into E-LA1-1)")


def test_the_reader_is_shown_the_ordered_finding_to_name_as_repeated(tmp_path):
    # axis: what the reader can answer; a repeat it cannot mark, because the ordered finding is in no list it gets
    world = ordered(tmp_path, "held", "changed")
    world.engine.answers["look-A-1"] = look(finding(OTHER))
    world.run("--one-fix")
    prompt = world.engine.call("check-1")["prompt"]
    assert [row["id"] for row in listed(prompt, "The findings:\n")] == ["LA1-1"]
    earlier = listed(prompt, "rulings made on it (may be empty):\n")
    assert [(x["id"], x["became"], x["situation"]) for x in earlier] == [("E-LA1-1", "held", "a blank name")]


def test_a_worse_report_of_an_ordered_finding_makes_it_worse(tmp_path):
    # axis: the severity, the security mark, the places and the raisers; a Critical hidden under a milder finding
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers.update({
        "look-A-1": look(finding("anyone's page opens", severity="Critical")),
        "check-1": kept(repeats="E-LA1-1", security="yes", places=["users.py:4"]), "fixes-1": settled(ok=False)})
    out = world.run("--one-fix")
    told = listed(out["prompt"], "The problems:\n")[0]
    assert (told["severity"], told["places"]) == ("Critical", ["users.py:4"]), told
    world.fix(out)
    row = rows(world.record())["E-LA1-1"]
    assert (row["severity"], row["security"], row["raisedBy"]) == ("Critical", "yes", "look-A-1"), row


def test_every_report_that_joined_is_judged_by_the_check_of_the_fix(tmp_path):
    # axis: several reports in one entry; one that the check of the fix never answered read as fixed
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers["look-A-1"] = look(finding("first wording"), finding("second wording"))

    def both(prompt):
        found = listed(prompt, "The findings:\n")
        return {"findings": [entry(found[0], repeats="E-LA1-1", **{"from": [row["id"] for row in found]})], "dropped": []}

    def but_one(prompt):
        out = settled()(prompt)
        return dict(out, settled=[row for row in out["settled"] if row["id"] != "LA1-2"])

    world.engine.answers.update({"check-1": both, "fixes-1": but_one})
    out = world.fix(world.run("--one-fix"))
    assert out["ending"] == "reviewed, with these open problems", out
    assert sorted(open_ids(world.record())) == ["E-LA1-1", "LA1-1", "LA1-2"]


def test_a_second_entry_for_one_ordered_finding_joins_it_too(tmp_path):
    # axis: more than one entry that repeats it; the later one listed beside it
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers.update({"look-A-1": look(finding("first wording"), finding("second wording")),
                                 "check-1": says_again})
    out = world.fix(world.run("--one-fix"))
    assert out["ending"] == "reviewed", out
    assert sorted(rows(world.record())) == ["E-LA1-1", "E-LA1-2"]  # beside it, the one the first review dropped


def test_an_unnamed_open_finding_is_still_checked_again(tmp_path):
    # axis: the order's edge; a finding nobody ordered kept open though the code no longer has it
    world = ordered(tmp_path, "open", "nothing-new", "name unchecked", OTHER)
    world.engine.answers["check-1"] = drops
    out = world.run("--one-fix")
    asked = listed(world.engine.call("check-1")["prompt"], "The findings:\n")
    assert ([row["id"] for row in asked], problems_of(out)) == (["E-LA1-2"], ["E-LA1-1"]), out
    assert world.fix(out)["ending"] == "reviewed"
    record = rows(world.record())
    assert (record["E-LA1-1"]["outcome"], record["E-LA1-2"]["outcome"]) == ("fixed", "shown-wrong")


def test_an_unnamed_finding_that_joins_the_ordered_one_keeps_its_row(tmp_path):
    # axis: a finding the earlier record lists; one lost from the record, or listed as still open beside the fix
    world = ordered(tmp_path, "open", "nothing-new", "name unchecked", OTHER)
    world.engine.answers["check-1"] = says_again
    assert world.fix(world.run("--one-fix"))["ending"] == "reviewed"
    record = rows(world.record())
    assert (record["E-LA1-1"]["outcome"], record["E-LA1-2"]["outcome"]) == ("fixed", "fixed")
    assert "E-LA1-1" in record["E-LA1-2"]["reason"]


@pytest.mark.parametrize("status", ["open", "held"])
def test_an_ordinary_returning_review_still_checks_every_finding_again(tmp_path, status):
    # axis: no order at all; a finding the code no longer has kept from the reader who would drop it
    world, _ = ENDED[status](tmp_path)
    world.engine.answers["check-1"] = drops
    assert world.run()["ending"] == "reviewed"
    assert rows(world.record())["E-LA1-1"]["outcome"] == "shown-wrong"


def test_a_held_finding_stays_held_when_the_review_stops_before_its_fix(tmp_path):
    # axis: the status through the turn; a review stopped there posting the owner's finding as merely open
    world = ordered(tmp_path, "held")
    assert world.run("--one-fix")["action"] == "fix"
    assert world.call("abandon", "--why", "stop")["action"] == "done"
    ending = world.record()["ending"]
    assert ([x["id"] for x in ending["held"]], ending["open"]) == (["E-LA1-1"], [])


def test_an_ordered_finding_left_for_the_owner_in_its_turn_leaves_the_turn(tmp_path):
    # axis: a ruling during the turn; the builder asked to fix what the advisor just left for the owner
    world, record = ended_open(tmp_path, "name unchecked", OTHER)
    order(world, marker(record), marker(record, "LA1-2"))
    assert problems_of(world.run("--one-fix")) == ["E-LA1-1", "E-LA1-2"]
    ruling(world, "E-LA1-1", ruling=LEAVE)
    out = world.drive(world.call("next"))
    assert (problems_of(out), [x["id"] for x in out["held"]]) == (["E-LA1-2"], ["E-LA1-1"]), out
    assert world.fix(out)["ending"] == "waiting for the owner"


def test_an_ordered_finding_with_no_severity_must_be_fixed(tmp_path):
    # axis: an earlier record that gives none; the finding read as small, and left, after a fix that failed
    world = ordered(tmp_path)
    read = world.seams["read_record"]

    def ungraded(pr, repo):
        record = read(pr, repo)
        block = dict(record["ending"], open=[dict(x, severity="unknown") for x in record["ending"]["open"]])
        return dict(record, ending=block)

    world.seams["read_record"] = ungraded
    world.engine.answers["fixes-1"] = settled(ok=False)
    out = world.fix(world.run("--one-fix"))
    assert out["ending"] == "reviewed, with these open problems", out


def test_a_problem_a_later_look_finds_after_its_fix_was_confirmed_is_not_taken_for_settled(tmp_path):
    # axis: the join's end; a repeat of a finding already fixed hidden under it
    world = ordered(tmp_path)
    out = world.run("--one-fix")
    world.engine.answers["look-B-1"] = look(finding())
    # a fix in a risk area the review had not met gets the second look, beside the check of the fix
    out = world.fix(out, commits=[world.commit("x = 1\n", "pay.py")])
    assert "look-B-1" in world.engine.keys()
    assert out["ending"] == "reviewed, with these open problems", out
    record = world.record()
    assert (rows(record)["E-LA1-1"]["outcome"], open_ids(record)) == ("fixed", ["LB1-1"])


def test_a_review_saved_in_its_turn_before_the_turn_was_kept_goes_on(tmp_path):
    # axis: an older saved state; the builder asked about nothing, or `next` failing
    world, record = ended_open(tmp_path, "name unchecked", OTHER)
    order(world, marker(record))
    out = world.run("--one-fix")
    state = rls.load(world.session)
    del state["asked"]
    rls.save(world.session, state)
    assert problems_of(world.call("next")) == ["E-LA1-1"]
    assert rows(world.fix(out) and world.record())["E-LA1-1"]["outcome"] == "fixed"


def test_what_the_findings_check_corrected_in_a_repeat_reaches_the_builder_and_the_check_of_the_fix(tmp_path):
    # axis: the checked words of a report that joined; the case the reader verified lost behind the first wording
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers.update({
        "look-A-1": look(finding("the unchecked name again")),
        "check-1": kept(repeats="E-LA1-1", line=7, situation="a name of spaces", proof="users.py:7 strips nothing")})
    out = world.run("--one-fix")
    told = listed(out["prompt"], "The problems:\n")[0]["mergedReports"]
    world.fix(out)
    judged = listed(world.engine.call("fixes-1")["prompt"], "`git diff refs/heads/before HEAD`.\n\n")[1:]
    for one in (told, [pair["problem"] for pair in judged]):
        assert [(x["id"], x["line"], x["situation"], x["proof"]) for x in one] == [
            ("LA1-1", 7, "a name of spaces", "users.py:7 strips nothing")], one


@pytest.mark.parametrize("title, line, reader", [("the unchecked name again", 5, says_again), ("name unchecked", 1, drops)],
                         ids=["reader-says-repeat", "same-name-and-place"])
def test_a_joined_report_whose_fix_failed_is_read_again_by_the_next_review(tmp_path, title, line, reader):
    # axis: the record between two reviews; the first place seen fixed and the finding cleared with the second one broken
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers.update({
        "look-A-1": look(finding(title, line=line, situation="a name of spaces", proof="it strips nothing")),
        "check-1": reader,
        "fixes-1": lambda prompt: dict(settled()(prompt), settled=[
            dict(row, settled=row["id"] == "E-LA1-1", tried="a guard") for row in settled()(prompt)["settled"]])})
    assert world.fix(world.run("--one-fix"))["ending"] == "reviewed, with these open problems"
    next_session(world, "session3")
    world.run()
    asked = listed(world.engine.call("check-1")["prompt"], "The findings:\n")
    assert sorted((x["line"], x["situation"], x["proof"]) for x in asked) == sorted(
        [(1, "a blank name", "users.py:1"), (line, "a name of spaces", "it strips nothing")]), asked


def test_every_report_of_one_entry_that_joined_is_read_again_by_the_next_review(tmp_path):
    # axis: two reports in one entry; the one whose fix nobody judged missing from the next review, or blanked with
    # another because the record withholds a text that looks like it holds a credential
    world = ordered(tmp_path, "open", "changed")
    world.engine.answers["look-A-1"] = look(
        finding("first wording", line=5, proof="tokenizer" + ".py:23: it is not checked there"),
        finding("second wording", line=8, proof="users.py:8 fails"))

    def both(prompt):
        found = listed(prompt, "The findings:\n")
        return {"findings": [entry(found[0], repeats="E-LA1-1", **{"from": [x["id"] for x in found]})],
                "dropped": []}

    world.engine.answers.update({"check-1": both, "fixes-1": lambda prompt: dict(settled()(prompt), settled=[
        row for row in settled()(prompt)["settled"] if row["id"] != "LA1-2"])})
    assert world.fix(world.run("--one-fix"))["ending"] == "reviewed, with these open problems"
    next_session(world, "session3")
    world.run()
    asked = listed(world.engine.call("check-1")["prompt"], "The findings:\n")
    assert sorted((x["line"], x["proof"]) for x in asked) == [
        (1, "users.py:1"), (5, "[REDACTED FIELD]"), (8, "users.py:8 fails")], asked


@pytest.mark.parametrize("title, check", [("the unchecked name again", "says"), ("name unchecked", "keeps")])
def test_a_problem_found_after_a_held_findings_fix_failed_is_open_on_its_own(tmp_path, title, check):
    # axis: the join's end when the fix failed; a new problem held for the owner by an answer given before it was found
    world = ordered(tmp_path, "held")
    out = world.run("--one-fix")
    world.engine.answers.update({"look-B-1": look(finding(title)), "fixes-1": settled(ok=False),
                                 "check-1": says_again if check == "says" else kept()})
    world.fix(out, commits=[world.commit("x = 1\n", "pay.py")])
    record = world.record()
    assert ([x["id"] for x in record["ending"]["held"]], open_ids(record)) == (["E-LA1-1"], ["LB1-1"])
    assert any("LB1-1" in line for line in answers.unsettled(record))


@pytest.mark.parametrize("in_the_turn", [True, False], ids=["ruled-in-the-turn", "ruled-after"])
def test_a_ruling_on_the_only_ordered_finding_is_settled_by_a_new_ordinary_review(tmp_path, in_the_turn):
    # axis: the order taken back in the fix turn; a review that cannot end, or a ruling that never reaches the record
    world = ordered(tmp_path)
    assert problems_of(world.run("--one-fix")) == ["E-LA1-1"]
    before = world.records()
    if in_the_turn:
        ruling(world, "E-LA1-1")
        out = world.drive(world.call("next"))
        assert (out["action"], out["reason"], world.records()) == ("record-refused", "review-account-invalid", before), out
    out = world.call("abandon", "--why", "the advisor ruled on it")
    assert (out["action"], out["ending"]) == ("done", "not reviewed"), out
    record = world.record()
    assert record["abandoned"] and answers.unsettled(record)
    # a ruling the abandoned review took is in its record already; one given only afterwards is not
    assert rows(record)["E-LA1-1"]["outcome"] == ("ruling" if in_the_turn else None)
    assert open_ids(record) == ([] if in_the_turn else ["E-LA1-1"])
    next_session(world, "session3")
    given = tmp_path / "rulings.json"
    given.write_text(json.dumps([{"id": rows(record)["E-LA1-1"]["findingKey"], "ruling": "out-of-scope", "by": "advisor",
                                  "link": LINK, "note": WORDS}]), encoding="utf-8")
    out = world.run("--rulings", str(given))
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    record = world.record()
    settled_as = {f["outcome"] for f in record["findings"] if f["title"] == "name unchecked"}
    assert (settled_as, open_ids(record), answers.unsettled(record)) == ({"ruling"}, [], []), record["findings"]
