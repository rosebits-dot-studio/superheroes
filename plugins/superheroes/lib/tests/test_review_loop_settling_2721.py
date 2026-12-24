"""Settling an open problem (#2721): left for the owner, one ordered fix, and a stopped review that is read again."""
import json

import pytest

import review_loop_looks as looks
import review_loop_state as rls
from review_loop_fakes import FAILS, LINK, WORDS, World, entry, finding, kept, listed, look, settled
from test_review_loop import left_open, next_session, ruling, with_finding

LEAVE = "leave-for-owner"
OTHER = "the batch stops"


def problems_of(out):
    """The ids a `fix` asks the builder about."""
    return [p["id"] for p in listed(out["prompt"], "The problems:\n")]


def rows(record):
    return {f["id"]: f for f in record["findings"]}


def open_ids(record):
    return [x["id"] for x in record["ending"]["open"]]


# left for the owner


def test_a_problem_left_for_the_owner_waits_for_the_owner(tmp_path):
    # axis: the new ruling; a problem the advisor left for the owner fixed, ruled or read as reviewed
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    ruling(world, "LA1-1", ruling=LEAVE)
    out = world.drive(world.call("next"))
    assert (out["action"], out["ending"]) == ("done", "waiting for the owner"), out
    record = world.record()
    row = rows(record)["LA1-1"]
    assert (row["outcome"], "decidedBy" in row) == ("left-for-owner", False), row
    assert WORDS in row["reason"] and LINK in row["reason"], row["reason"]
    assert [x["id"] for x in record["ending"]["held"]] == ["LA1-1"]


def merged_with_a_critical(tmp_path):
    """A review stopped at its first fix on an Important problem that a Critical finding was merged into."""
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding(OTHER, severity="Critical"))

    def one(prompt):
        found = listed(prompt, "The findings:\n")
        return {"findings": [entry(found[0], **{"from": [row["id"] for row in found]})], "dropped": []}

    world.engine.answers["check-1"] = one
    assert world.run()["action"] == "fix"
    return world


def refused_leave(world, ident="LA1-1", **over):
    ruling(world, ident, ruling=LEAVE, **over)
    out = world.drive(world.call("next"))
    assert out["action"] == "fix" and "ruling on %s refused" % ident in out["fault"], out
    return out["fault"]


def test_a_critical_is_never_left_for_the_owner(tmp_path):
    # axis: the Critical refusal; a Critical finding put on the owner's sheet instead of fixed
    world = with_finding(tmp_path, finding(severity="Critical"))
    assert world.run()["action"] == "fix"
    assert "never left for the owner" in refused_leave(world)


def test_a_problem_holding_a_critical_is_never_left_for_the_owner(tmp_path):
    # axis: the merged Critical refusal; a Critical left for the owner under another finding's name
    assert "never left for the owner" in refused_leave(merged_with_a_critical(tmp_path))


def test_only_the_advisor_leaves_a_problem_for_the_owner(tmp_path):
    # axis: who may leave a problem for the owner; an owner ruling taken for the advisor's
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    assert "only the advisor" in refused_leave(world, by="owner")


def test_a_problem_is_not_left_for_the_owner_without_the_words_on_record(tmp_path):
    # axis: the evidence; a ruling whose comment does not hold the words
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    world.comment = dict(world.comment, body="taken back")
    refused_leave(world)


def test_a_settled_finding_is_not_left_for_the_owner(tmp_path):
    # axis: a ruling on a settled finding; one reopened by a late ruling
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding(), finding(OTHER))

    def one_dropped(prompt):
        found = listed(prompt, "The findings:\n")
        return {"findings": [entry(found[0])],
                "dropped": [{"id": found[1]["id"], "why": "users.py:1 guards it", "security": "no"}]}

    world.engine.answers["check-1"] = one_dropped
    assert world.run()["action"] == "fix"
    assert "already settled" in refused_leave(world, "LA1-2")


def test_a_review_saved_before_the_new_fields_goes_on(tmp_path):
    # axis: an older saved state; `next` failing on a field it does not hold
    world = with_finding(tmp_path)
    out = world.run()
    state = rls.load(world.session)
    del state["turnsAllowed"], state["oneFixKeys"], state["args"]["oneFix"]
    for row in state["findings"]:
        row.pop("raisedBy", None)
    rls.save(world.session, state)
    out = world.fix(out)
    assert (out["action"], out["ending"]) == ("done", "reviewed"), out
    assert world.record()["rounds"]["cap"] == 3


@pytest.mark.parametrize("severity, choice, became", [
    ("Important", False, "open"), ("Minor", False, "leftover"), ("Important", True, "held")])
def test_a_word_taken_back_before_the_record_leaves_nothing_with_the_owner(tmp_path, severity, choice, became):
    # axis: the advisor's word gone by the time the record is posted; the finding still posted as left for the owner
    world = with_finding(tmp_path, finding(severity=severity))
    world.engine.answers["check-1"] = kept(choice=choice)
    early = tmp_path / "early.json"
    early.write_text(json.dumps([{"id": "LA1-1", "ruling": LEAVE, "link": LINK, "by": "advisor", "note": WORDS}]))
    out = world.start("--rulings", str(early))
    assert out["action"] == "run-tests", out
    world.comment = dict(world.comment, body="taken back")
    out = world.drive(out)
    ending = world.record()["ending"]
    want = {"open": ("open", "reviewed, with these open problems"), "leftover": ("leftovers", "reviewed"),
            "held": ("held", "waiting for the owner")}[became]
    assert out["ending"] == want[1], out
    assert "LA1-1" in str(ending[want[0]]), ending
    assert "decidedBy" not in rows(world.record())["LA1-1"]
    # axis: a ruling left on the finding is found gone again by the next look at it, and the record is posted twice
    assert rls.load(world.session)["findings"][0]["ruling"] is None


def test_a_word_taken_back_while_the_record_is_written_is_seen_before_the_review_ends(tmp_path):
    # axis: the time the writer takes; a hold whose word went in it left standing in the last record
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    ruling(world, "LA1-1", ruling=LEAVE)
    write = world.seams["write_record"]

    def taken_back_then(*args, **kwargs):
        out = write(*args, **kwargs)
        world.comment = dict(world.comment, body="taken back")
        return out

    world.seams["write_record"] = taken_back_then
    out = world.drive(world.call("next"))
    assert out["ending"] == "reviewed, with these open problems", out
    assert (world.records(), open_ids(world.record()), world.record()["ending"]["held"]) == (2, ["LA1-1"], [])


# one fix


def ended_open(tmp_path, *titles):
    """A review that ended with each of `titles` open after both turns, beside one finding the check dropped;
    returns its world, now on a new session, and its record."""
    titles = titles or ("name unchecked",)
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(*[finding(title) for title in titles], finding("a guarded one"))

    def check(prompt):
        found = listed(prompt, "The findings:\n")
        return {"findings": [entry(row) for row in found if row["title"] != "a guarded one"],
                "dropped": [{"id": row["id"], "why": "users.py:1 guards it", "security": "no"}
                            for row in found if row["title"] == "a guarded one"]}

    world.engine.answers["check-1"] = check
    out = left_open(world, world.run())
    assert out["ending"] == "reviewed, with these open problems", out
    record = world.record()
    next_session(world)
    return world, record


def marker(record, ident="LA1-1", url=None, key=None, choice="narrower-fix"):
    return "<!-- superheroes:cap-choice choice=%s vet=1 record=%s key=%s -->" % (
        choice, url or record["url"], key or rows(record)[ident]["findingKey"])


def order(world, *lines, first="<!-- superheroes:vet-receipt -->", association="OWNER"):
    """Post a comment on the pull request that carries `lines`, the way a vet receipt does."""
    ident = len(world.github.comments) + 1
    world.github.comments.append({"id": ident, "author": "someone", "association": association,
                                  "url": "http://c/%d" % ident,
                                  "body": "\n".join([first, "What the vet ordered.", *lines])})


def test_a_one_fix_review_fixes_the_named_problem_and_ends_reviewed(tmp_path):
    # axis: the ordered fix; the named problem not fixed, or the review not ending reviewed
    world, record = ended_open(tmp_path)
    order(world, marker(record))
    out = world.run("--one-fix")
    assert (out["action"], problems_of(out)) == ("fix", ["E-LA1-1"]), out
    out = world.fix(out)
    assert (out["action"], out["ending"], out["testsPassed"]) == ("done", "reviewed", True), out
    after = world.record()
    assert (after["rounds"]["count"], after["rounds"]["cap"]) == (2, 2)
    assert rows(after)["E-LA1-1"]["outcome"] == "fixed"


def test_a_one_fix_that_fails_gets_no_second_turn(tmp_path):
    # axis: the turn limit of one; a second fix turn bought by the same order
    world, record = ended_open(tmp_path)
    order(world, marker(record))
    out = world.run("--one-fix")
    world.engine.answers["fixes-1"] = settled(ok=False)
    out = world.fix(out)
    assert (out["action"], out["ending"]) == ("done", "reviewed, with these open problems"), out
    assert open_ids(world.record()) == ["E-LA1-1"]


def test_a_one_fix_review_fixes_the_named_problem_and_leaves_the_other_open(tmp_path):
    # axis: only named findings get the turn; an unnamed problem given to the builder or settled
    world, record = ended_open(tmp_path, "name unchecked", OTHER)
    order(world, marker(record))
    out = world.run("--one-fix")
    assert problems_of(out) == ["E-LA1-1"], out
    world.engine.answers["fixes-1"] = settled(findings=[finding("a new one", security="no")])
    out = world.fix(out)
    assert (out["action"], out["ending"]) == ("done", "reviewed, with these open problems"), out
    after = world.record()
    assert open_ids(after) == ["E-LA1-2", "F1-1"]
    assert all(rows(after)[ident]["reason"] for ident in ("E-LA1-2", "F1-1"))


def test_a_one_fix_review_that_reads_everything_keeps_its_order(tmp_path):
    # axis: a record unusable for a returning read; the order or its one turn lost with it
    world, record = ended_open(tmp_path, "name unchecked", OTHER)
    order(world, marker(record))
    read = world.seams["read_record"]
    world.seams["read_record"] = lambda pr, repo: dict(read(pr, repo), reviewBase=None)
    out = world.run("--one-fix")
    assert (out["action"], problems_of(out)) == ("fix", ["E-LA1-1"]), out
    assert rls.load(world.session)["read"] == "full"


def test_an_order_beside_an_older_one_is_taken(tmp_path):
    # axis: a receipt that keeps the order for an earlier record; the present one refused for standing beside it
    world, record = ended_open(tmp_path)
    order(world, marker(record, url="http://c/999", key="rr1:old"), marker(record))
    assert problems_of(world.run("--one-fix")) == ["E-LA1-1"]


def test_an_ordered_choice_held_for_the_owner_goes_to_the_builder(tmp_path):
    # axis: an order for a held finding; the turn it buys never given, because the finding is a choice
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = kept(choice=True)
    assert world.run()["ending"] == "waiting for the owner"
    record = world.record()
    next_session(world)
    world.engine.answers["check-1"] = kept(choice=True)
    order(world, marker(record))
    out = world.run("--one-fix")
    assert (out["action"], problems_of(out)) == ("fix", ["E-LA1-1"]), out
    world.engine.answers["fixes-1"] = settled()
    assert world.fix(out)["ending"] == "reviewed"


def test_a_key_that_names_nothing_stops_no_other_order(tmp_path):
    # axis: a mistyped key in another receipt; a valid order refused for it, or the mistyped one not said
    world, record = ended_open(tmp_path)
    order(world, marker(record, key="rr1:mistyped"))
    order(world, marker(record))
    out = world.run("--one-fix")
    assert problems_of(out) == ["E-LA1-1"] and "rr1:mistyped" in out["fault"], out


def refused(world):
    out = world.run("--one-fix")
    assert (out["action"], out.get("reason")) == ("refused", "one-fix-not-ordered"), out
    return out


def received(*lines, first="<!-- superheroes:vet-receipt -->", association="OWNER", **named):
    def arrange(world, record):
        order(world, *(lines or [marker(record, **named)]), first=first, association=association)
    return arrange


def nothing(world, record):
    """No order at all."""


def unread(world, record):
    order(world, marker(record))
    world.seams["readers"]["list_comments"] = lambda pr, repo: None


def taken_back(world, record):
    order(world, marker(record))
    order(world, marker(record, choice="rethink"))


def with_words_beside_it(world, record):
    order(world, marker(record) + " please proceed")


NOT_ORDERED = {
    "nothing": nothing,
    "words-beside-it": with_words_beside_it,
    "older-record": received(url="http://c/999"),
    "settled-key": received(ident="LA1-2"),
    "missing-key": received(key="rr1:nothing"),
    "rethink-only": received(choice="rethink"),
    "taken-back": taken_back,
    "no-receipt": received(first="A note."),
    "an-outsiders": received(association="NONE"),
    "no-standing-given": received(association=None),
    "comments-unread": unread,
}


@pytest.mark.parametrize("case", list(NOT_ORDERED))
def test_an_order_that_does_not_hold_is_refused(tmp_path, case):
    # axis: each leg of the order; a fix turn bought by a comment, a receipt or a key that does not hold
    world, record = ended_open(tmp_path)
    NOT_ORDERED[case](world, record)
    refused(world)
    assert world.engine.calls == []


def test_an_order_needs_an_earlier_record(tmp_path):
    # axis: no earlier record at all; an order taken with nothing to check it against
    world = World(tmp_path)
    order(world, "<!-- superheroes:cap-choice choice=narrower-fix vet=1 record=http://c/1 key=rr1:x -->")
    refused(world)


def test_an_order_does_not_buy_a_second_fix(tmp_path):
    # axis: the same order again; a second turn after its review posted a record
    world, record = ended_open(tmp_path)
    order(world, marker(record))
    world.engine.answers["fixes-1"] = settled(ok=False)
    assert world.fix(world.run("--one-fix"))["action"] == "done"
    next_session(world, "session3")
    refused(world)


# a review that was stopped


def test_a_review_that_ended_as_not_reviewed_is_read_again(tmp_path):
    # axis: a stopped review with its code read and nothing open; skipped over as if it had ended well
    world = World(tmp_path)
    assert world.run()["ending"] == "reviewed"
    first = rls.load(world.session)
    record = world.record()
    stopped = dict(record, ending=dict(record["ending"], ending="not reviewed"))
    got = looks.coming_back(first["ctx"], stopped, first["cal"]["riskAreas"])
    assert (got["read"], got["why"][0].split(":")[0]) == ("full", "earlier-review-incomplete"), got
    assert looks.coming_back(first["ctx"], record, first["cal"]["riskAreas"])["read"] == "none"
    next_session(world)
    world.seams["read_record"] = lambda pr, repo: stopped
    assert world.start()["action"] != "refused"
    assert rls.load(world.session)["read"] == "full"


def test_a_review_whose_check_failed_is_read_again_with_its_findings(tmp_path):
    # axis: a finding left open by a check that did not run; the head read as covered, with only the finding looked at
    world = with_finding(tmp_path)
    world.engine.answers["check-1"] = FAILS
    assert world.run()["ending"] == "not reviewed"
    next_session(world)
    out = world.run()
    assert rls.load(world.session)["read"] == "full"
    assert problems_of(out) == ["E-LA1-1"]
