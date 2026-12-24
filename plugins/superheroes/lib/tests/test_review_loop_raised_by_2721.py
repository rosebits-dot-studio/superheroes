"""Who raised each finding (#2721): the account names the reviewer, so the learning tally can credit it."""
import json

import review_loop_record as rl
import review_loop_state as rls
import review_record as rr
from review_loop_fakes import World, entry, finding, kept, listed, look
from review_record_session import merged_into
from test_review_loop import SEARCHED, left_open, next_session, with_finding

OTHER = "the batch stops"


def raised(record):
    return {f["id"]: f.get("raisedBy") for f in record["findings"]}


def test_a_finding_a_look_raised_names_the_look(tmp_path):
    # axis: the raiser of a look's finding
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding())
    world.engine.answers["look-B-1"] = look(finding(OTHER))
    assert world.fix(world.run(replay="yes"))["ending"] == "reviewed"
    assert raised(world.record()) == {"LA1-1": "look-A-1", "LB1-1": "look-B-1"}


def test_a_problem_several_findings_were_merged_into_names_every_reviewer_once(tmp_path):
    # axis: the union for a merged problem, and the mark a merged finding's reason ends with
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding("a second wording"))
    world.engine.answers["look-B-1"] = look(finding(OTHER))

    def one(prompt):
        found = listed(prompt, "The findings:\n")
        return {"findings": [entry(found[0], **{"from": [row["id"] for row in found]})], "dropped": []}

    world.engine.answers["check-1"] = one
    assert world.run(replay="yes")["action"] == "fix"
    assert world.call("abandon", "--why", "stop")["action"] == "done"
    record = world.record()
    assert raised(record) == {"LA1-1": "look-A-1 + look-B-1", "LA1-2": "look-A-1", "LB1-1": "look-B-1"}
    merged = [f for f in record["findings"] if f["id"] != "LA1-1"]
    assert [merged_into(f["reason"]) for f in merged] == ["LA1-1", "LA1-1"]
    whys = [x["why"] for x in record["ending"]["open"] if x["id"] != "LA1-1"]
    assert [merged_into(why) for why in whys] == ["LA1-1", "LA1-1"]


def test_a_place_a_search_found_names_the_check_that_asked(tmp_path):
    # axis: the raiser of a search hit
    world = with_finding(tmp_path, change={"users.py": "a = 2\nb = 2\n"})
    world.engine.answers["check-1"] = kept(**SEARCHED)
    world.engine.answers["search-1-1"] = {"hits": [{"file": "users.py", "line": 2, "what": "same"}]}
    out = world.run()
    assert world.fix(out)["ending"] == "reviewed"
    assert raised(world.record()) == {"LA1-1": "look-A-1", "S1-1": "check-1"}


def test_a_problem_a_check_adds_itself_names_that_check(tmp_path):
    # axis: the raiser of a problem no raised finding holds, from the first answer or the second
    world = with_finding(tmp_path)

    def own(title):
        return entry(dict(finding(title), id="x"), **{"from": []})

    world.engine.answers["check-1"] = {"findings": [own("seen by the first")], "dropped": []}
    world.engine.answers["check-1-again"] = lambda prompt: {
        "findings": [*kept()(prompt)["findings"], own("seen by the second")], "dropped": []}
    assert world.fix(world.run())["ending"] == "reviewed"
    record = world.record()
    by_title = {f["title"]: f.get("raisedBy") for f in record["findings"]}
    assert by_title == {"name unchecked": "look-A-1", "seen by the first": "check-1",
                        "seen by the second": "check-1-again"}


def test_a_problem_the_check_of_the_fixes_found_names_that_check(tmp_path):
    # axis: the raiser of a new problem from the fixes check
    world = with_finding(tmp_path)
    out = world.run()
    world.engine.answers["fixes-1"] = lambda prompt: {
        "settled": [{"id": "LA1-1", "settled": True, "why": "users.py:1 holds", "severityNow": None,
                     "tried": None, "wouldFail": "none"}],
        "unasked": [], "findings": [finding("a new one", security="no")]}
    world.fix(world.fix(out))
    assert raised(world.record())["F1-1"] == "fixes-1"


def test_a_finding_raised_again_keeps_its_first_reviewer(tmp_path):
    # axis: kept across a returning review
    world = with_finding(tmp_path)
    assert left_open(world, world.run())["ending"] == "reviewed, with these open problems"
    next_session(world)
    assert world.run()["action"] == "fix"
    # the review's own state, since the record writer also fills a name in from the earlier record
    assert {f["id"]: f.get("raisedBy") for f in rls.load(world.session)["findings"]} == {"E-LA1-1": "look-A-1"}
    assert world.call("abandon", "--why", "stop")["action"] == "done"
    assert raised(world.record()) == {"E-LA1-1": "look-A-1"}


def test_a_finding_an_earlier_record_named_no_reviewer_for_gets_none(tmp_path):
    # axis: an earlier finding with no raiser; credited to the check that read it again
    world = with_finding(tmp_path)
    write = world.seams["write_record"]

    def unnamed(path, root, **kw):
        with open(path, encoding="utf-8") as fh:
            account = json.load(fh)
        for row in account["findings"]:
            row.pop("raisedBy", None)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(account, fh)
        return write(path, root, **kw)

    world.seams["write_record"] = unnamed
    left_open(world, world.run())
    assert raised(world.record()) == {"LA1-1": None}
    world.seams["write_record"] = write
    next_session(world)
    assert world.run()["action"] == "fix"
    assert world.call("abandon", "--why", "stop")["action"] == "done"
    assert raised(world.record()) == {"E-LA1-1": None}


def test_what_comes_back_keeps_the_raiser_it_was_given():
    # axis: from_record; the raiser lost, or one made up
    record = {"url": "u", "findings": [
        {"id": "a", "title": "one", "outcome": None, "findingKey": "rr1:1", "raisedBy": "look-A-1"},
        {"id": "b", "title": "two", "outcome": None, "findingKey": "rr1:2"}]}
    assert [x.get("raisedBy") for x in rl.from_record(record)["open"]] == ["look-A-1", None]
    assert rr._key(record["findings"][0]) == rl.from_record(record)["open"][0]["key"]
