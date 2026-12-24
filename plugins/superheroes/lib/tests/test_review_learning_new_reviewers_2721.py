"""The review program's reviewers count in the learning loop's tally (issue 2721).

Each row name the program writes maps to one tally name; a search, a tests row or a near miss is no reviewer.
"""
import pytest

import review_learning as RL
import review_loop_record as rl
import review_seats

from test_review_loop_record import build, data, found
from test_review_record import CODEX, HEAD

from review_loop_fakes import kept
from test_review_loop import SEARCHED, SIXTY, with_finding

DAY = "2026-10-05"


@pytest.mark.parametrize("row, reviewer", [
    ("look-A-1", "look A"),
    ("look-B-2", "look B"),
    ("look-groups", "look over the groups"),
    ("check-1", "check of the findings"),
    ("fixes-1", "check of the fixes"),
])
def test_each_row_name_has_its_tally_name(row, reviewer):
    for name in (row, row + "-again", row.lower(), row.upper()):
        assert review_seats.loop_reviewer(name) == reviewer, name
        assert RL._seats(name) == [reviewer], name
    assert reviewer in review_seats.LOOP_REVIEWERS


def test_every_reviewer_a_whole_review_ran_has_its_tally_name(tmp_path):
    # axis: the names the program itself writes; a reviewer renamed there and dropped from the tally unseen
    world = with_finding(tmp_path, change=SIXTY)
    world.engine.answers.update({"check-1": {"findings": [], "dropped": []}, "check-1-again": kept(**SEARCHED),
                                 "search-1-1": {"hits": [{"file": "m00.py", "line": 1, "what": "same"}]}})
    assert world.fix(world.run())["ending"] == "reviewed"
    named = {call["key"]: review_seats.loop_reviewer(call["key"]) for call in world.engine.calls}
    searches = {call["key"] for call in world.engine.calls if call["expected_result_kind"] == "search"}
    assert searches and {key for key, name in named.items() if name is None} == searches
    assert set(named.values()) == {None, *review_seats.LOOP_REVIEWERS} and "check-1-again" in named
    record = world.record()
    # axis: the posted rows and the raiser of a fixed search hit; either written in a form the tally does not know
    assert {row["name"] for row in record["reviewers"]} == set(named) - searches
    [hit] = [f for f in record["findings"] if f["id"] == "S1-1"]
    assert hit["outcome"] == "fixed" and RL._seats(hit["raisedBy"]) == ["check of the findings"], hit
    assert set(RL.tally([record], [], "2020-01-01", until="2100-01-01")["seats"]) == set(review_seats.LOOP_REVIEWERS)


@pytest.mark.parametrize("name", [
    "look-C-1", "check", "fixes", "look-A", "look-B-", "search-1-2", "tests", "look-groups-1", "check-1-2",
    "xlook-A-1", "look-A-1x", "look-A-1-again-again", "look-A-1-agai", "fixes-one", "", None, 3,
])
def test_a_name_that_only_starts_like_a_reviewer_row_is_none(name):
    assert review_seats.loop_reviewer(name) is None
    assert RL._seats(name) == []


def test_a_merged_problem_names_every_row_that_raised_it():
    assert RL._seats("look-A-1 + look-B-2") == ["look A", "look B"]


def _record(tmp_path, *raisers):
    """A record built from the program's account, one fixed finding per raiser (None: the finding names none)."""
    rows = [{"name": name, "vendor": "codex", "model": CODEX, "runDir": "/run/" + name, "commit": HEAD, "ran": True}
            for name in ("look-A-1", "look-B-1", "look-B-2")]
    findings = [found("La-%d" % i, "fixed", confirmedAt=HEAD) for i in range(1, len(raisers) + 1)]
    rec = build(rl.account(data(tmp_path, *findings, ending="reviewed", seats=rows)))
    # `account` does not pass `raisedBy` on here, so it is set on the built record's finding
    for finding, raiser in zip(rec["findings"], raisers):
        if raiser is not None:
            finding["raisedBy"] = raiser
    return dict(rec, writtenAt=DAY + "T10:00:00Z")


def _tally(record):
    return RL.tally([record], [], DAY, until=DAY)


def test_a_catch_by_the_programs_reviewers_counts_for_each_that_raised_it(tmp_path):
    got = _tally(_record(tmp_path, "look-B-1", "look-A-1 + look-B-2"))
    assert got["seats"] == {"look A": {"reviews": 1, "caught": 1}, "look B": {"reviews": 1, "caught": 2}}
    assert got["unattributedCatches"] == 0 and got["raiserRunNotShown"] == 0


def test_a_finding_with_no_raisedBy_reads_not_recorded(tmp_path):
    got = _tally(_record(tmp_path, None))
    assert got["raiserNotRecorded"] == 1
    assert got["seats"] == {name: {"reviews": 1, "caught": RL.UNMEASURED} for name in ("look A", "look B")}
