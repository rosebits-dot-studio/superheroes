"""The review program's records in the review-loop measures (issue 2721).

A record with no `sessionCost` is measured from its `cost`; a missing or partial figure reads unmeasured, never zero.
`narrower-fix` is a cap choice, and a row written before it still renders.
"""
import copy

import pytest

import review_loop_record as rl
import review_measures as RM

from test_review_loop_record import build, data, found
from test_review_measures import FROM, UNTIL, _by, _cap, _caps, _f, _full, _rec, _sc, D
from test_review_record import CODEX, GOOD_RUN, HEAD, Fake, account, reviewer

U = RM.UNMEASURED
ROWS = ("look-A-1", "look-B-1")


def _run(**observation):
    return (dict(GOOD_RUN, observation=dict(observation, read="engaged")), None)


def _built(tmp_path, names=ROWS, runs=None):
    """A record built from the program's account: each row's run took 100 tokens and 2 minutes unless `runs` says."""
    seats = [{"name": name, "vendor": "codex", "model": CODEX, "runDir": "/run/" + name, "commit": HEAD, "ran": True}
             for name in names]
    fake = Fake(runs={"/run/" + name: got for name, got in (runs or {}).items()})
    rec = build(rl.account(data(tmp_path, found("La-1", "fixed", confirmedAt=HEAD), ending="reviewed", seats=seats)),
                fake=fake)
    rec["findings"][0]["raisedBy"] = names[0]
    return dict(rec, writtenAt="2026-10-03T10:00:00Z")


def _compute(*records):
    row = RM.compute(_full(records=list(records), ciRuns=[{"pr": r["pr"], "minutes": 1} for r in records],
                           mergedPrs=[]), FROM, UNTIL)
    assert RM.problems(row) == []
    return row


def _cost(row):
    return row["measures"]["reviewerCostPerPr"]


def test_a_record_with_no_sessionCost_is_measured_from_its_cost(tmp_path):
    rec = _built(tmp_path, names=("look-A-1", "look-A-2", "look-B-1"))
    assert "sessionCost" not in rec
    row = _compute(rec)
    assert _cost(row)["tokens"]["total"] == 300 and _cost(row)["minutes"]["total"] == 6.0
    seats = row["measures"]["seats"]
    assert (seats["look A"]["tokens"], seats["look A"]["minutes"]) == (200, 4.0)
    assert (seats["look B"]["tokens"], seats["look B"]["minutes"]) == (100, 2.0)
    assert seats["look A"]["outcomes"]["fixed"] == 1


def test_a_run_with_no_figure_reads_unmeasured_never_short_or_zero(tmp_path):
    rec = _built(tmp_path, runs={"look-B-1": _run()})
    assert (rec["cost"]["tokens"], rec["cost"]["minutes"]) == (100, 2.0)  # the record's own sums leave the run out
    row = _compute(rec)
    assert _cost(row)["tokens"] == U and _cost(row)["minutes"] == U
    seats = row["measures"]["seats"]
    assert seats["look B"]["tokens"] == U and seats["look B"]["minutes"] == U


def test_a_run_with_minutes_and_no_tokens_leaves_only_the_tokens_unmeasured(tmp_path):
    for runs in ({"look-B-1": _run(wallSeconds=60)}, {name: _run(wallSeconds=90) for name in ROWS}):
        row = _compute(_built(tmp_path, runs=runs))
        assert _cost(row)["tokens"] == U and _cost(row)["minutes"]["total"] == 3.0
        assert _cost(row)["prsLeftOut"]["tokens"]["partial"] == 1
        assert row["measures"]["seats"]["look B"]["tokens"] == U


def test_a_record_read_from_cost_is_never_hand_written(tmp_path):
    left = _cost(_compute(_built(tmp_path, runs={"look-B-1": _run()})))["prsLeftOut"]
    for k in ("tokens", "minutes"):
        assert (left[k]["count"], left[k]["handWritten"]["count"]) == (1, 0), k


def test_a_hand_written_record_with_no_measured_run_still_reads_hand_written():
    rec = build_hand_written()
    assert rec["cost"]["tokens"] is None and rec["cost"]["minutes"] == 0.0
    row = _compute(rec)
    assert _cost(row)["tokens"] == U and _cost(row)["minutes"] == U
    assert _cost(row)["prsLeftOut"]["minutes"]["handWritten"]["count"] == 1


def build_hand_written():
    """A record whose only reviewer the account reports, with no engine run folder."""
    rec = build(account(reviewers=[reviewer(runDir=None, commit=HEAD)]))
    assert [r["ran"] for r in rec["reviewers"]] == ["reported-by-session"]
    return dict(rec, writtenAt="2026-10-03T10:00:00Z")


def test_sessionCost_wins_over_cost(tmp_path):
    rec = dict(_built(tmp_path), sessionCost=_sc(7, 0.3, by_seat={"look-A-1": _by(7, 0.3)}))
    got = _cost(_compute(rec))
    assert got["tokens"]["total"] == 7 and got["minutes"]["total"] == 0.3


@pytest.mark.parametrize("cost", [
    None, "x", [], 5, {},
    {"source": "engine records", "tokens": "x", "minutes": 4.0},
    {"source": "engine records", "tokens": 200, "minutes": "x"},
    {"source": "engine records", "tokens": 200, "minutes": None},
    {"source": "engine records", "tokens": True, "minutes": 4.0},
])
def test_a_cost_that_cannot_be_read_is_unmeasured_never_zero(tmp_path, cost):
    row = _compute(dict(_built(tmp_path), cost=cost))
    assert _cost(row)["tokens"] == U and _cost(row)["minutes"] == U


@pytest.mark.parametrize("figures", [None, "x", {"tokens": "x", "minutes": "x"}, {}])
def test_a_row_cost_that_cannot_be_read_is_a_run_without_a_figure(tmp_path, figures):
    rec = copy.deepcopy(_built(tmp_path))
    rec["reviewers"][1]["cost"] = figures
    row = _compute(rec)
    assert _cost(row)["tokens"] == U and _cost(row)["minutes"] == U


# --- the narrower fix -------------------------------------------------------------------------------------------------

LATER = "2026-10-05T10:00:00Z"
LAST = "2026-10-06T10:00:00Z"


def test_a_narrower_fix_is_counted():
    cap = RM.compute(_full(vetReceipts=[{"pr": 1, "at": "2026-10-04T00:00:00Z", "sentBack": False,
                                         "body": _cap("narrower-fix")}]), FROM, UNTIL)["measures"]["capChoices"]
    assert cap != U and cap["narrower-fix"]["count"] == 1


@pytest.mark.parametrize("later, want", [
    ([], "pending"),
    ([("a", LATER, [_f("k1")])], "pending"),  # the session had written before the vet
    ([("b", LATER, [_f("k1", None)]), ("b", LAST, [_f("k1")])], "settled"),  # the new session, at its latest
    ([("b", LATER, [_f("k1", None)])], "not-settled"),
    ([("b", LATER, [_f("other")])], "not-settled"),
    ([("b", LATER, [_f("k1"), _f("k2", None)])], "settled"),  # its own finding only
])
def test_what_happened_after_a_narrower_fix(later, want):
    recs = [_rec(1, "a", findings=[_f("k1", None)])]
    recs += [_rec(1, session, at, findings=findings) for session, at, findings in later]
    assert _caps("narrower-fix", recs) == {want: 1}


def test_a_row_written_before_the_choice_still_renders_beside_a_new_one():
    new = RM.compute(_full(), FROM, UNTIL)
    earlier = _full(records=[_rec(1, at="2026-09-22T10:00:00Z")])
    old = copy.deepcopy(RM.compute(earlier, D("2026-09-20"), D("2026-09-27")))
    del old["measures"]["capChoices"]["narrower-fix"]
    assert RM.problems(old) == []
    text = RM.render([old, new])
    assert "2026-09-20  " in text and "2026-10-01  " in text
    assert "capChoices.narrower-fix.count" in text
    assert "capChoices.narrower-fix" not in RM.render([old]) and "capChoices.rethink.count" in RM.render([old])


@pytest.mark.parametrize("key", ["rethink", "leftover", "extra-audit-round"])
def test_only_the_new_choice_may_be_missing_from_a_row(key):
    row = RM.compute(_full(), FROM, UNTIL)
    del row["measures"]["capChoices"][key]
    assert RM.problems(row)
