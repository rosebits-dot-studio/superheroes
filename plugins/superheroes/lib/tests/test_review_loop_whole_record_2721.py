"""What a review keeps, says and takes in (#2721): its record's own fields, a merged finding's report, rulings handed to
`start`, and a record that ended as not reviewed."""
import json

import pytest

import engine_dispatch
import review_loop_answers as answers
import review_loop_looks as looks
import review_loop_state as rls
import review_record_session as rrs
from review_loop_fakes import LINK, WORDS, World, entry, finding, kept, listed, look, settled
from test_review_loop import SEARCHED, left_open, next_session, with_finding
from test_review_loop_inputs import Project
from test_review_loop_test_line import FakeCi, ci_run, pull_request, wait_ci
from test_session_cost_every_attempt_2381 import attempt, journal_run, stream


def cost(tokens, seconds, **over):
    return dict({"tokens": tokens, "wallSeconds": seconds}, **over)


# what the record keeps


def test_the_record_costs_every_run_of_a_reviewer_at_all_its_attempts(tmp_path):
    # axis: a run started again, a run of two attempts; either left out of what the review cost
    world = with_finding(tmp_path)
    out = world.run()
    for run in world.engine.runs.values():
        run["attemptsCost"] = cost(100, 60)
    state = rls.load(world.session)
    first = state["runs"]["look-A-1"]["tries"][0]["dir"]
    state["runs"]["look-A-1"]["tries"].insert(0, dict(state["runs"]["look-A-1"]["tries"][0], dir="run-earlier"))
    rls.save(world.session, state)
    earlier = next(path for path in world.engine.runs if path.endswith(first)).replace(first, "run-earlier")
    world.engine.runs[earlier] = dict(next(iter(world.engine.runs.values())), attemptsCost=cost(1000, 600))
    world.engine.after_open = lambda folder: world.engine.runs[folder].update(attemptsCost=cost(100, 60))
    assert world.fix(out)["ending"] == "reviewed"
    got = world.record()["sessionCost"]
    assert (got["bySeat"]["look-A-1"]["runs"], got["bySeat"]["look-A-1"]["tokens"]) == (2, 1100), got
    assert (got["tokens"], got["runs"], got["complete"]) == (1000 + 100 * (got["runs"] - 1), len(world.engine.runs), True)


def test_a_run_with_no_figure_or_part_of_one_is_never_a_whole_cost():
    # axis: a run nobody measured, or measured in part; read as a zero or as the whole
    figures = {"a": cost(5, 60), "b": None, "c": cost(7, 60, tokensUnmeasured=[1])}
    got = rrs.cost_of_folders({name: [name] for name in figures},
                              lambda folder: ({"attemptsCost": figures[folder]}, None))
    assert (got["tokens"], got["runs"], got["runsWithoutFigure"], got["runsPartial"], got["complete"]) == (
        12, 3, 1, 1, False)
    assert rrs.cost_of_folders({"a": ["x"]}, lambda folder: (None, "gone"))["runsWithoutFigure"] == 1


def test_a_folder_no_reviewer_was_launched_in_is_no_run(tmp_path):
    # axis: a launch refused before the engine opened; counted as a run without a figure, or a real run left out with it
    (tmp_path / "refused").mkdir()
    folders = {"a": [str(tmp_path / "refused"), "ran"], "b": ["timed out"], "c": [str(tmp_path / "gone")]}
    known = {"ran": ({"attemptsCost": cost(5, 60)}, None), "timed out": (None, "attempt-not-completed")}
    got = rrs.cost_of_folders(folders, lambda folder: known.get(folder) or engine_dispatch.run_execution_record(folder))
    assert {name: seat["runs"] for name, seat in got["bySeat"].items()} == {"a": 1, "b": 1, "c": 1}
    assert (got["runs"], got["runsWithoutFigure"], got["complete"]) == (3, 2, False)


def test_a_run_whose_journal_cannot_be_read_never_makes_a_part_cost_whole(tmp_path, monkeypatch):
    # axis: a journal that is there and cannot be read; its run dropped like a folder that opened none
    folder = journal_run(tmp_path, [attempt(stream(input_tokens=50, output_tokens=10), 30)])
    path = engine_dispatch._journal_path(folder)

    def cannot(name, *args, **kwargs):
        if name == path:
            raise OSError("cannot be read")
        return open(name, *args, **kwargs)

    monkeypatch.setattr(engine_dispatch, "open", cannot, raising=False)
    assert engine_dispatch.run_execution_record(folder) == (None, "run-not-opened")
    known = {"ran": ({"attemptsCost": cost(5, 60)}, None)}
    got = rrs.cost_of_folders({"a": ["ran"], "b": [folder]},
                              lambda one: known.get(one) or engine_dispatch.run_execution_record(one))
    assert (got["tokens"], got["runs"], got["runsWithoutFigure"], got["complete"]) == (5, 2, 1, False)


def test_a_run_that_opened_and_never_started_its_reviewer_has_no_figure(tmp_path):
    # axis: a run with no attempt; read as nothing spent, so the cost looks whole
    got = rrs.cost_of_folders({"a": [journal_run(tmp_path, [])]}, engine_dispatch.run_execution_record)
    assert (got["runs"], got["runsWithoutFigure"], got["complete"]) == (1, 1, False)


def test_an_engine_that_gives_no_tokens_still_gives_its_minutes():
    # axis: a run with a time and no tokens; its minutes lost, or its tokens read as measured
    records = {"a": {"attemptsCost": cost(5, 60)}, "b": {"attemptsCost": None, "attemptsSeconds": 120}}
    got = rrs.cost_of_folders({name: [name] for name in records}, lambda folder: (records[folder], None))
    assert (got["minutes"], got["tokens"], got["runsWithoutFigure"], got["runsPartial"], got["complete"]) == (
        3.0, 5, 0, 1, False)


@pytest.mark.parametrize("seconds, total", [([60, 30.5], 90.5), ([60, None], None), ([60, True], None), ([], None)])
def test_a_runs_time_is_that_of_every_attempt(seconds, total):
    # axis: an attempt with no time; left out of the sum, so part of a run reads as all of it
    state = {"attempts": {n: {"ended": {"wallSeconds": one}} for n, one in enumerate(seconds, 1)}}
    assert engine_dispatch._attempts_seconds(state) == total
    assert engine_dispatch._attempts_seconds({"attempts": {1: {}}}) is None


def test_a_finding_no_check_answered_holds_the_change_beside_one_for_the_owner(tmp_path):
    # axis: an unanswered small finding under the waiting ending; its mark lost, so nothing holds for it
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("small", severity="Minor"))
    world.engine.answers["check-1"] = lambda prompt: {
        "findings": [entry(row, choice=True) for row in listed(prompt, "The findings:\n") if row["id"] == "LA1-1"],
        "dropped": []}
    world.engine.answers["check-1-again"] = {"findings": [], "dropped": []}
    assert left_open(world, world.run())["ending"] == "waiting for the owner"
    record = world.record()
    assert [(x["id"], x.get("unanswered")) for x in record["ending"]["open"]] == [("LA1-2", True)]
    assert "unanswered" not in record["ending"]["held"][0]
    assert [line for line in answers.unsettled(record) if "LA1-2" in line], answers.unsettled(record)


def test_the_record_names_the_copies_it_was_not_read_for(tmp_path):
    # axis: files left out as proven copies; a record that reads as if they had been reviewed
    import hashlib
    text = "value = 1\n"
    world = World(tmp_path / "w", base={"source.py": text}, change={"pay.py": text})
    proof = tmp_path / "proof.json"
    proof.write_text(json.dumps({"schema": "copy-proof/1", "copies": [
        {"file": "pay.py", "source": "source.py", "sha256": hashlib.sha256(text.encode()).hexdigest()}]}))
    assert world.run("--proof", str(proof))["ending"] == "reviewed"
    assert "pay.py" in json.dumps(world.record()["provenCopies"])
    plain = World(tmp_path / "plain")
    plain.run()
    assert "provenCopies" not in plain.record()


def test_a_search_the_project_turned_off_is_named_in_the_record(tmp_path):
    # axis: the project's setting; the search run anyway, or its subject lost for the gardening pass
    world = with_finding(tmp_path / "off", config={"reviewNoSweep": True})
    world.engine.answers["check-1"] = kept(**SEARCHED)
    assert world.fix(world.run())["ending"] == "reviewed"
    assert not [key for key in world.engine.keys() if key.startswith("search")]
    named = world.record()["sweepCandidates"]
    assert [(x["id"], x["searchDescription"]) for x in named] == [("LA1-1", SEARCHED["search"])]
    world = with_finding(tmp_path / "on")
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.fix(world.run())
    assert "sweepCandidates" not in world.record()


# what a merged finding said


def test_what_a_merged_finding_said_reaches_the_builder_and_the_check(tmp_path):
    # axis: the merged finding's own place; dropped from the fix list or from the check of the fixes
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("the other place", line=2, situation="a long name"))
    world.engine.answers["check-1"] = lambda prompt: {
        "findings": [entry(listed(prompt, "The findings:\n")[0], **{"from": ["LA1-1", "LA1-2"]})], "dropped": []}
    out = world.run()
    want = [("the other place", 2, "a long name")]
    reports = listed(out["prompt"], "The problems:\n")[0]["mergedReports"]
    assert [(x["title"], x["line"], x["situation"]) for x in reports] == want
    world.fix(out)
    pairs = listed(world.engine.call("fixes-1")["prompt"], "`git diff refs/heads/before HEAD`.\n\n")
    assert [x["problem"]["id"] for x in pairs] == ["LA1-1", "LA1-2"] and pairs[0]["answer"] == pairs[1]["answer"]
    assert [(x["title"], x["line"], x["situation"]) for x in [pairs[1]["problem"]]] == want


def verdict(ident, ok, severity=None, why="users.py:1 holds"):
    return {"id": ident, "settled": ok, "why": why, "severityNow": severity, "tried": None if ok else "a guard",
            "wouldFail": "none"}


@pytest.mark.parametrize("rows, severity, why", [
    ([verdict("A", True)], "Important", "the check gave no answer"),
    ([verdict("A", True), verdict("B", False, "Minor", "the other place")], "Minor", "the other place"),
    ([verdict("B", False, "Minor", "small"), verdict("A", False, "Critical", "worse")], "Critical", "worse"),
    ([verdict("B", False, "Minor", "small")], "Important", "the check gave no answer"),
    ([verdict("B", False, "Minor", "small"), verdict("A", True, why=" ")], "Important", "the check gave no answer"),
    ([verdict("A", False, "Minor", "small")], "Important", "the check gave no answer"),
    ([verdict("A", True), verdict("B", False, None, "not fixed")], "Important", "not fixed"),
    ([verdict("A", False, "Minor", "small"), verdict("A", False, "Critical", "worse"), verdict("B", True)],
     "Critical", "worse"),
])
@pytest.mark.parametrize("first", ["Minor", "Nit"])
def test_a_merged_finding_needs_its_own_answer(rows, severity, why, first):
    # axis: one verdict for several findings; a part nobody answered for, or one found not fixed, read as settled,
    # as small as the part that was answered, or as what it was first reported at, a word this review may not rank
    problem = {"id": "A", "severity": "Important", "mergedReports": [{"id": "B", "severity": first}]}
    payload = {"settled": rows, "findings": [], "unasked": []}
    out = answers.check_fixes([problem], payload, 1)
    assert out["settled"] == [] and [(x["severity"], x["why"]) for x in out["open"]] == [(severity, why)]
    payload["settled"] = [verdict("A", True), verdict("B", True)]
    assert len(answers.check_fixes([problem], payload, 1)["settled"]) == 1


@pytest.mark.parametrize("severity", ["Nit", "unknown", None])
@pytest.mark.parametrize("rows, why", [([], "the check gave no answer"), ([verdict("A", False, why="not fixed")], "not fixed")])
def test_a_finding_from_an_older_record_keeps_a_severity_no_reply_may_give(severity, rows, why):
    # axis: a saved severity outside the reply's list, with no answer or one that names none; the check of the fixes stops
    payload = {"settled": rows, "findings": [], "unasked": []}
    out = answers.check_fixes([{"id": "A", "severity": severity}], payload, 1)
    assert [(x["severity"], x["why"]) for x in out["open"]] == [(severity, why)] and out["settled"] == []


@pytest.mark.parametrize("severity", ["unknown", None, ["Minor"]])
@pytest.mark.parametrize("given, worst", [("Critical", "Critical"), ("Important", None), ("Minor", None)])
def test_a_severity_nobody_knows_ranks_right_after_critical(severity, given, worst):
    # axis: a group with a known and an unknown severity; the unknown one hides a Critical, or is hidden by less
    payload = {"settled": [verdict("B", False, given, "known")], "findings": [], "unasked": []}
    for order in ("A", "B"), ("B", "A"):
        problem = {"id": order[0], "severity": severity, "mergedReports": [{"id": order[1]}]}
        [left] = answers.check_fixes([problem], payload, 1)["open"]
        assert left["severity"] == (worst or severity), order
        [left] = answers.check_fixes([dict(problem, severity="Nit")], payload, 1)["open"]
        assert left["severity"] == given, order


@pytest.mark.parametrize("severity", ["Nit", None])
def test_a_review_that_starts_from_an_older_records_small_finding_posts_its_record(tmp_path, severity):
    # axis: an unsettled finding of a record with no ending block, which no check answers for; the review stops unposted
    world = with_finding(tmp_path)
    left_open(world, world.run())
    first, read = world.record()["url"], world.seams["read_record"]

    def older(pr, repo):
        got = read(pr, repo)
        if got["url"] != first:
            return got
        return dict({k: v for k, v in got.items() if k != "ending"},
                    findings=[dict(row, severity=severity) for row in got["findings"]])

    world.seams["read_record"] = older
    next_session(world)
    nothing = {"findings": [], "dropped": []}
    skipped = {"settled": [], "findings": [], "unasked": []}
    world.engine.answers.update({"check-1": nothing, "check-1-again": nothing, "fixes-1": skipped, "fixes-1-again": skipped,
                                 "fixes-2": skipped, "fixes-2-again": skipped})
    out = world.fix(world.fix(world.run()))
    assert (out["action"], out["ending"]) == ("done", "reviewed, with these open problems"), out
    [row] = world.record()["ending"]["open"]
    assert row["severity"] == (severity or "unknown") and world.record()["url"] != first


def test_a_second_check_that_skips_a_merged_finding_leaves_the_group_as_the_first_judged_it(tmp_path):
    # axis: two turns; a group since judged Critical back at what it was first reported as, in the second turn's
    # prompt or when nobody answers for it
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("the other place", line=2, severity="Minor"))
    world.engine.answers["check-1"] = lambda prompt: {
        "findings": [entry(listed(prompt, "The findings:\n")[0], **{"from": ["LA1-1", "LA1-2"]})], "dropped": []}
    skipped = {"settled": [verdict("LA1-1", True)], "findings": [], "unasked": []}
    judged = dict(skipped, settled=[verdict("LA1-1", True), verdict("LA1-2", False, "Critical")])
    world.engine.answers.update({"fixes-1": judged, "fixes-2": skipped, "fixes-2-again": skipped})
    second = world.fix(world.run())
    assert (second["action"], second["turn"]) == ("fix", 2), second
    assert [p["severity"] for p in listed(second["prompt"], "The problems:\n")] == ["Critical"]
    assert world.fix(second)["ending"] == "reviewed, with these open problems"
    row = next(x for x in rls.load(world.session)["findings"] if x["id"] == "LA1-1")
    assert (row["became"], row["severity"], row["why"]) == ("open", "Critical", "the check gave no answer")
    assert [x["severity"] for x in world.record()["ending"]["open"] if x["id"] == "LA1-1"] == ["Critical"]


@pytest.mark.parametrize("whys, how, outcome", [
    (["looked, and it is fine", "users.py:1 holds"], "it is fine", None),
    (["users.py:1 holds", "looked, and it is fine"], "it is fine", None),
    (["users.py:1 holds", "users.py:2 holds"], "it is fine", "shown-wrong"),
    (["looked, and it is fine", "looked, and it is fine"], "users.py:1 holds for both", "shown-wrong"),
])
def test_a_group_is_shown_wrong_only_when_each_finding_in_it_is(tmp_path, whys, how, outcome):
    # axis: a file and line about one finding of a group; the others dropped on it
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("the other place", line=2))
    world.engine.answers["check-1"] = lambda prompt: {
        "findings": [entry(listed(prompt, "The findings:\n")[0], **{"from": ["LA1-1", "LA1-2"]})], "dropped": []}
    world.engine.answers["fixes-1"] = {"settled": [verdict("LA1-1", True, why=whys[0]),
                                                   verdict("LA1-2", True, why=whys[1])], "findings": [], "unasked": []}
    out = world.fix(world.run(), done="not a problem", how=how)
    if outcome is None:
        assert [x["why"] for x in rls.load(world.session)["findings"] if x["id"] == "LA1-1"] == [
            "no file and line proves it wrong"], out
    else:
        assert {row["outcome"] for row in world.record()["findings"]} == {outcome}, out


# rulings handed to `start`


def ruled(tmp_path, ident, name="rulings-in-hand.json"):
    path = tmp_path / name
    path.write_text(json.dumps([{"id": ident, "ruling": "out-of-scope", "link": LINK, "by": "advisor", "note": WORDS}]))
    return str(path)


@pytest.mark.parametrize("merged", [False, True])
def test_a_ruling_in_hand_settles_a_returning_finding_by_its_key(tmp_path, merged):
    # axis: a returning review that ends in one call; a ruling already made has no way in, or misses a merged finding
    world = with_finding(tmp_path)
    assert left_open(world, world.run())["ending"] == "reviewed, with these open problems"
    key = world.record()["findings"][0]["findingKey"]
    next_session(world)
    world.commit("b = 1\n", "app.py")
    if merged:
        world.engine.answers["look-A-1"] = look(finding("the same one"))

        def one(prompt):
            found = listed(prompt, "The findings:\n")
            first = next(row for row in found if not row["id"].startswith("E-"))
            return {"findings": [entry(first, **{"from": [first["id"]] + [
                row["id"] for row in found if row is not first]})], "dropped": []}

        world.engine.answers["check-1"] = one
    out = world.run("--rulings", ruled(tmp_path, key))
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    assert {row["outcome"] for row in world.record()["findings"]} == {"ruling"}


def test_a_ruling_in_hand_settles_the_finding_it_names_and_no_other(tmp_path):
    # axis: two findings of an earlier review, a ruling on the second; it settles the first, which is then never fixed
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("the other place", line=2))
    left_open(world, world.run())
    key = next(row["findingKey"] for row in world.record()["findings"] if row["id"] == "LA1-2")
    next_session(world)
    world.commit("b = 1\n", "app.py")
    out = world.run("--rulings", ruled(tmp_path, key))
    assert [row["id"] for row in listed(out["prompt"], "The problems:\n")] == ["E-LA1-1"], out
    assert world.fix(out)["ending"] == "reviewed"
    assert {row["id"]: row["outcome"] for row in world.record()["findings"]} == {"E-LA1-1": "fixed", "E-LA1-2": "ruling"}


def test_rulings_that_cannot_be_read_start_nothing(tmp_path):
    # axis: a named file that is not there; the review started without the ruling it was handed
    world = with_finding(tmp_path)
    out = world.start("--rulings", str(tmp_path / "missing.json"))
    assert (out["action"], out["reason"]) == ("refused", "rulings-unreadable"), out
    assert world.engine.calls == []


# what the review is about


def test_a_small_change_after_a_review_that_ended_as_not_reviewed_reads_everything(tmp_path):
    # axis: a changed head on top of a stopped review; only what changed since read, as if the rest had been
    world = World(tmp_path)
    assert world.run()["ending"] == "reviewed"
    first, record = rls.load(world.session), world.record()
    world.commit("b = 1\n", "app.py")
    ctx = dict(first["ctx"], head=world.head())
    stopped = dict(record, ending=dict(record["ending"], ending="not reviewed"))
    assert looks.coming_back(ctx, record, first["cal"]["riskAreas"])["read"] == "changed"
    got = looks.coming_back(ctx, stopped, first["cal"]["riskAreas"])
    assert (got["read"], got["why"][0].split(":")[0]) == ("full", "earlier-review-incomplete"), got


def test_a_branch_with_several_open_pull_requests_is_not_guessed(tmp_path):
    # axis: two open pull requests on one branch; the first listed one reviewed, with none named or with the other
    project = Project(tmp_path)
    project.listed = [{"number": 7}, {"number": 8}]
    project.others["8"] = dict(project.pr, number=8, url="https://github.example/owner/name/pull/8")
    refused = project.refusal()
    assert refused.reason == "several-pull-requests" and "--pr" in refused.detail
    assert [project.start(pr=number)["pr"] for number in (7, 8)] == [7, 8]


def test_no_ci_run_counts_while_the_base_changes_are_unread():
    # axis: a page of events not read; a run against an earlier base taken, or the known base not looked at
    unread = pull_request(eventsUnread=True)
    line, want = wait_ci(FakeCi([ci_run()]), pr=unread)
    assert (line["result"], want) == (None, "wait")
    line, _ = wait_ci(FakeCi([ci_run()]), pr=dict(unread, baseRefName="release"))
    assert line["result"] == "stopped"
