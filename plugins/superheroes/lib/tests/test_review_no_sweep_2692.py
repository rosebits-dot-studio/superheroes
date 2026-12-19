"""The "no repository sweep" review setting, the record's settings line and the sweep-candidates read.

T1-T4 the driver's sweep trigger, T5 the outside list, T6-T7 the review record, T8 the session writer, T9 the
gardening read. A review session reads the setting from its own calibration pin only, never from the live core.md.
"""
import ast
import json
import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import calibration_pin  # noqa: E402
import review_record as rr  # noqa: E402
import review_record_session as rs  # noqa: E402
import round_driver as RD  # noqa: E402
import session_contract as SC  # noqa: E402
import test_round_driver as TRD  # noqa: E402
from test_c3_outside_findings import _drop  # noqa: E402
from test_c4_sweep import _description, _finding, _not_sweeping, _panel, _rows, _to_sweep, _verify, routed, world  # noqa: E402,F401
from test_c4_sweep_recovery import (  # noqa: E402
    INSIDE, OUTSIDE, REVIEWER_ENTRY, SEAT_1, _account, _hits, _stored,
)
from test_review_record import account as record_account, build as build_record  # noqa: E402
from test_review_record_session import Fake, extras, put_extras  # noqa: E402

OFF_BY_SETTING = "off-by-setting"
ONE_LINE = "unchecked retry: a retry with no cap"
HEADING = "Sweep not run (off by setting)"
_MISSING = object()  # a parameter value meaning "leave this key out"


def _engine_reads_a_pin(monkeypatch):
    """The `world` fixture seats the verifiers with a reader that takes no state; a session holding a pin calls it with
    one, so a test that sets a pin swaps in the same answer for the two-argument call."""
    for module in (RD, TRD.RD):
        monkeypatch.setattr(module, "_reviewer_engine_vendor",
                            lambda root, state=None: ("claude", RD.VENDOR_SOURCE_CONFIGURED))


def _set_pin(world, monkeypatch, pin):
    _engine_reads_a_pin(monkeypatch)
    world.state["calibrationPin"] = pin


def _pin(world, monkeypatch, **settings):
    """Put review settings into the world's calibration pin, merged into whatever pin it already has."""
    pin = world.state.get("calibrationPin")
    pin = dict(pin) if isinstance(pin, dict) else {}
    pin["reviewSettings"] = {**(pin.get("reviewSettings") or {}), **settings}
    _set_pin(world, monkeypatch, pin)


# ---- T1 default off: the control ------------------------------------------------------------------------------


def test_t1_default_off_the_same_world_reaches_the_sweep_step(world):
    # the control for T2: with no setting the confirmed Important finding is swept as it always was
    state = _to_sweep(world)
    (row,) = _rows(state)
    assert "notRun" not in row and "severity" not in row and "searchDescription" not in row
    assert state["_sweepPending"] and state["step"] == RD.P_SWEEP


@pytest.mark.parametrize("pin", [
    None, "garbage", [], {}, {"reviewSettings": None}, {"reviewSettings": "noSweep"}, {"reviewSettings": {}},
    {"reviewSettings": {"noSweep": False}}, {"reviewSettings": {"noSweep": "true"}}, {"reviewSettings": {"noSweep": 1}},
    {"reviewSettings": {"ciVerify": True}}, {"calibrationPin": {"noSweep": True}},
], ids=["none", "string", "list", "empty", "null-settings", "string-settings", "empty-settings", "false", "string-true",
        "number-one", "other-setting-only", "wrong-nesting"])
def test_t1_a_pin_that_is_absent_malformed_or_without_the_key_reads_off(world, monkeypatch, pin):
    # axis: only the JSON boolean true under reviewSettings.noSweep turns the sweep off; every other pin reads off — fail-closed edge E1
    _set_pin(world, monkeypatch, pin)
    state = _to_sweep(world)
    assert state["_sweepPending"] and state["step"] == RD.P_SWEEP


# ---- T2 on ----------------------------------------------------------------------------------------------------


def test_t2_on_every_qualifying_row_is_recorded_off_by_setting_and_no_sweep_is_staged(world, monkeypatch, routed):
    # axis: with the setting on no sweep is staged: the row is recorded off-by-setting with its severity and a one-line description
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding()])
    state = _verify(world)
    _not_sweeping(state, OFF_BY_SETTING)
    (row,) = _rows(state)
    assert row["severity"] == "Important" and row["searchDescription"] == ONE_LINE
    assert (row["sweepId"], row["title"], row["file"], row["line"]) == ("S-1", "Retry without a cap", "src/a.py", 2)
    assert row["findingKey"] == SC.finding_identity_key(_finding())
    assert "parts" not in row and "missing" not in row
    assert "_sweepPending" not in state and "_sweepParts" not in state and "_sweepSearcher" not in state
    assert [d["kind"] for d in state["decisions"] if d["kind"].startswith("sweep")] == ["sweep-not-run"]
    assert OFF_BY_SETTING in [d["detail"] for d in state["decisions"] if d["kind"] == "sweep-not-run"][0]
    assert routed == [(["Retry without a cap"], [])]  # the verified finding went on to synthesis, kept


def test_t2_a_critical_and_an_important_row_each_become_a_candidate_with_its_own_severity(world, monkeypatch):
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding("Alpha", severity="Critical"), _finding("Beta", line=3)])
    state = _verify(world)
    assert [(r["sweepId"], r["notRun"], r["severity"]) for r in _rows(state)] == [
        ("S-1", OFF_BY_SETTING, "Critical"), ("S-2", OFF_BY_SETTING, "Important")]
    assert state["step"] != RD.P_SWEEP and len(state["_swept"]) == 2


def test_t2_the_description_is_one_line_with_whitespace_collapsed_and_never_the_author_stamp(world, monkeypatch):
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding(searchDescription=_description(looksLike="a retry\n  with   no\tcap"))])
    state = _verify(world)
    (row,) = _rows(state)
    assert row["searchDescription"] == ONE_LINE and "\n" not in row["searchDescription"]
    assert "author" not in json.dumps(row)


def test_t2_the_one_line_description_is_just_the_kind_when_looks_like_is_empty():
    assert RD._one_line_search_description({"kind": "unchecked retry", "looksLike": "", "examples": []}) == "unchecked retry"
    assert RD._one_line_search_description({"kind": "k", "looksLike": " a\nb ", "examples": []}) == "k: a b"


def test_t2_a_returning_review_records_no_candidates_in_either_case(world, monkeypatch):
    # a returning review never reaches the sweep, so the setting adds nothing there
    _pin(world, monkeypatch, noSweep=True)
    world.state["rounds"].setdefault("1", {})["roundKind"] = RD.RETURNING_KIND
    _panel(world, code_reviewer=[_finding()])
    _not_sweeping(_verify(world), None, reached=False)


def test_t2_a_later_round_never_records_candidates(world, monkeypatch):
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, round_no=2, code_reviewer=[_finding()])
    state = _verify(world)
    assert state["round"] == 2 and not state["rounds"]["2"].get("sweeps")


# ---- T3 the description checks come first ---------------------------------------------------------------------


def test_t3_on_a_row_with_no_description_keeps_its_reason_and_carries_no_candidate_fields(world, monkeypatch):
    # axis: the existing description checks keep their reasons ahead of the setting
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding(searchDescription=None)])
    state = _verify(world)
    _not_sweeping(state, "no-search-description")
    (row,) = _rows(state)
    assert "severity" not in row and "searchDescription" not in row


def test_t3_on_an_author_family_that_became_a_maker_keeps_its_own_reason(world, monkeypatch):
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding()])
    world.state["formerFixerFamilies"] = ["openai"]
    state = _verify(world)
    _not_sweeping(state, "search-description-author-ineligible")
    assert "severity" not in _rows(state)[0] and "searchDescription" not in _rows(state)[0]


def test_t3_on_a_mix_of_rows_gives_each_its_own_reason(world, monkeypatch):
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding(searchDescription=None), _finding("Beta", line=3)])
    state = _verify(world)
    assert [(r["sweepId"], r["notRun"], "searchDescription" in r) for r in _rows(state)] == [
        ("S-1", "no-search-description", False), ("S-2", OFF_BY_SETTING, True)]


def test_t3_on_with_no_qualifying_row_there_is_nothing_to_record_and_no_sweep(world, monkeypatch):
    # fail-closed edge E2: the setting on and nothing qualifying
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding(severity="Minor")])
    _not_sweeping(_verify(world))


# ---- T4 nothing the sweep reads is read -----------------------------------------------------------------------


def test_t4_on_neither_the_searcher_cell_nor_the_file_list_is_read(world, monkeypatch):
    # axis: with the setting on no searcher cell is read and no `git ls-tree` runs
    def boom(*args, **kwargs):
        raise AssertionError("the sweep's searcher cell or file list was read with the no-sweep setting on")

    monkeypatch.setattr(RD, "_sweep_searcher", boom)
    monkeypatch.setattr(RD, "_sweep_file_parts", boom)
    _pin(world, monkeypatch, noSweep=True)
    _panel(world, code_reviewer=[_finding()])
    _not_sweeping(_verify(world), OFF_BY_SETTING)


def test_t4_off_the_same_patches_are_reached(world, monkeypatch):
    # the control for the test above: with the setting off the patched readers are called
    called = []
    monkeypatch.setattr(RD, "_sweep_searcher", lambda state: called.append("searcher"))
    _panel(world, code_reviewer=[_finding()])
    _verify(world)
    assert called == ["searcher"]


# ---- T5 the outside list --------------------------------------------------------------------------------------


def _outside_state(**pin):
    state = {"round": 1}
    if pin:
        state["calibrationPin"] = {"reviewSettings": pin}
    return state


def test_t5_record_outside_on_counts_and_lists_nothing():
    # axis: with the no-sweep setting on an outside-scope drop is taken out of the drops, counted, and never listed
    state = _outside_state(noSweep=True)
    other = {"reason": "no stated consequence", "title": "x"}
    rest = RD._record_outside(state, [_drop("a"), other, _drop("b", line=4)])
    assert rest == [other]
    assert "outsideThisPR" not in state and "_outsideRounds" not in state
    assert state["_outsideNotListed"] == 2
    RD._record_outside(state, [_drop("a")])
    assert state["_outsideNotListed"] == 3 and "outsideThisPR" not in state


def test_t5_a_malformed_count_is_replaced_never_trusted():
    state = dict(_outside_state(noSweep=True), _outsideNotListed="two")
    RD._record_outside(state, [_drop()])
    assert state["_outsideNotListed"] == 1


@pytest.mark.parametrize("pin", [{}, {"noSweep": False}, {"ciVerify": True}])
def test_t5_record_outside_off_is_unchanged(pin):
    state = _outside_state(**pin)
    other = {"reason": "no stated consequence", "title": "x"}
    rest = RD._record_outside(state, [_drop("a"), other, _drop("b", line=4)])
    assert rest == [other]
    assert [h["title"] for e in state["outsideThisPR"] for h in e["hits"]] == ["a", "b"]
    assert len(state["_outsideRounds"]) == 2 and "_outsideNotListed" not in state


def test_t5_record_outside_with_no_pin_at_all_is_unchanged():
    state = {"round": 1, "calibrationPin": None}
    RD._record_outside(state, [_drop()])
    assert len(state["outsideThisPR"][0]["hits"]) == 1 and "_outsideNotListed" not in state


# ---- T6 / T7 the review record --------------------------------------------------------------------------------

CANDIDATES = [
    {"id": "F-9", "severity": "Important", "searchDescription": ONE_LINE, "title": "Retry without a cap",
     "file": "p.py", "line": 5, "round": 1, "sweepId": "S-1"},
    {"id": "F-10", "severity": "Critical", "searchDescription": "unchecked cast: a cast with no guard",
     "title": "Cast", "file": None, "line": None, "round": 1, "sweepId": "S-2"},
]


class _TickingClock(datetime):
    """A clock that moves one second at every read, so two record builds never share a writtenAt."""
    ticks = 0

    @classmethod
    def now(cls, tz=None):
        cls.ticks += 1
        return datetime(2026, 12, 5, 10, 0, 0, tzinfo=tz) + timedelta(seconds=cls.ticks)


def test_t6_a_record_from_an_account_with_neither_key_is_today_s_record(monkeypatch):
    # axis: with neither key the record carries no part, no line and no heading
    monkeypatch.setattr(rr, "datetime", _TickingClock)
    rec = build_record(record_account())
    assert "reviewSettings" not in rec and "sweepCandidates" not in rec
    body = rr.render(rec)
    assert HEADING not in body and "reviewSettings" not in body and "sweepCandidates" not in body
    # a second build renders the same body once its own writtenAt is set aside; the clock has moved between the
    # builds, so a comparison that kept each build's writtenAt would fail every time, never only at a second boundary
    again = build_record(record_account())
    assert again["writtenAt"] != rec["writtenAt"]
    assert rr.render(dict(again, writtenAt=rec["writtenAt"])) == body
    # an empty list renders nothing either, at every level
    for level in (0, 1, 2):
        assert rr._summary(dict(rec, sweepCandidates=[]), level) == rr._summary(rec, level)


def test_t7_record_on_carries_both_parts_and_renders_the_heading(tmp_path):
    # axis: a part shows in the record exactly when the account carries it, with a heading, its count and one bullet each
    acct = record_account(reviewSettings={"noRepositorySweep": True, "ciVerifyGate": True}, sweepCandidates=CANDIDATES)
    rr._validate(acct)
    rec = build_record(acct)
    assert rec["reviewSettings"] == {"noRepositorySweep": True, "ciVerifyGate": True}
    assert rec["sweepCandidates"] == CANDIDATES
    body = rr.render(rec)
    assert f"{HEADING} (2)" in body
    assert "- `S-1` · F-9 · Important · " + ONE_LINE in body
    assert "- `S-2` · F-10 · Critical · unchecked cast: a cast with no guard" in body
    assert rr.SWEEP_NOT_RUN_HEADING == HEADING


def test_t7_the_compact_levels_show_only_the_heading_line_with_its_count():
    rec = build_record(record_account(sweepCandidates=CANDIDATES))
    for level in (1, 2):
        text = rr._summary(rec, level)
        assert f"{HEADING} (2) {rr.LISTED}." in text
        assert "F-9" not in text and "`S-1`" not in text


def test_t7_an_empty_candidate_list_is_valid_and_shows_no_heading():
    acct = record_account(reviewSettings={"noRepositorySweep": True}, sweepCandidates=[])
    rr._validate(acct)
    rec = build_record(acct)
    assert rec["sweepCandidates"] == [] and HEADING not in rr.render(rec)


@pytest.mark.parametrize("settings", [
    {"somethingElse": True}, {"noRepositorySweep": False}, {"noRepositorySweep": "true"}, {"ciVerifyGate": 1}, [], "on",
], ids=["unknown-name", "false", "string", "number", "list", "string-value"])
def test_t7_malformed_review_settings_are_refused(settings):
    with pytest.raises(rr.Refusal) as caught:
        rr._validate(record_account(reviewSettings=settings))
    assert caught.value.reason == "review-account-invalid" and caught.value.detail.startswith("reviewSettings")


@pytest.mark.parametrize("field, value", [
    ("id", None), ("id", 3), ("severity", None), ("searchDescription", None), ("sweepId", 1), ("title", None),
    ("file", 3), ("line", "5"), ("line", True), ("round", None), ("round", "1"), ("round", False),
    ("findingKey", ""), ("findingKey", 3), ("findingKey", None),
    ("file", _MISSING), ("line", _MISSING),
], ids=lambda v: "missing" if v is _MISSING else None)
def test_t7_a_malformed_sweep_candidate_is_refused_naming_its_path(field, value):
    # axis: a nullable location key that is absent is refused like a wrong value, never read as null
    bad = [{k: v for k, v in dict(CANDIDATES[0], **{field: value}).items() if v is not _MISSING}]
    with pytest.raises(rr.Refusal) as caught:
        rr._validate(record_account(sweepCandidates=bad))
    assert caught.value.reason == "review-account-invalid" and caught.value.detail == f"sweepCandidates[0].{field}"


def test_t7_a_candidate_with_null_locations_and_a_finding_key_is_accepted():
    good = dict(CANDIDATES[1], findingKey="rk-abc")
    assert rr._sweep_candidate_fault(good) is None
    rr._validate(record_account(sweepCandidates=[good]))  # raises on a refusal


@pytest.mark.parametrize("value", [None, "S-1", {"id": "x"}, [None], ["S-1"]])
def test_t7_a_sweep_candidates_value_that_is_not_a_list_of_objects_is_refused(value):
    with pytest.raises(rr.Refusal) as caught:
        rr._validate(record_account(sweepCandidates=value))
    assert caught.value.detail.startswith("sweepCandidates")


# ---- T8 the session writer ------------------------------------------------------------------------------------

PARENT_FINDING = {"id": "F-9", "title": "Retry without a cap", "file": "p.py", "line": 5, "severity": "Important",
                  "consequence": "a defect stays in the change", "body": "b", "dimension": ["code-reviewer"]}
PARENT_KEY = SC.finding_identity_key(PARENT_FINDING)
ROW = {"sweepId": "S-1", "findingKey": PARENT_KEY, "title": "Retry without a cap", "file": "p.py", "line": 5,
       "notRun": OFF_BY_SETTING, "severity": "Important", "searchDescription": ONE_LINE}
ORPHAN = {"sweepId": "S-2", "findingKey": "zzz::orphan@L1", "title": "Orphan", "file": "q.py", "line": 1,
          "notRun": OFF_BY_SETTING, "severity": "Critical", "searchDescription": "k: l"}
OTHER_REASON = {"sweepId": "S-3", "findingKey": "yyy", "title": "Other", "file": None, "line": None,
                "notRun": "no-searcher-cell"}
ON = {"reviewSettings": {"noSweep": True}}


def _on_session(tmp_path, pin=ON, rows=(ROW,), **state):
    state = {"calibrationPin": pin, "rounds": {"1": {"sweeps": list(rows)}}, "findings": [dict(PARENT_FINDING)],
             "outsideThisPR": [REVIEWER_ENTRY], "_outsideNotListed": 2, **state}
    if pin is None:
        del state["calibrationPin"]
    return _stored(tmp_path, {SEAT_1: _hits(INSIDE, OUTSIDE)}, **state)


def test_t8_on_the_account_carries_candidates_and_settings_and_no_outside_list(tmp_path):
    # axis: with the no-sweep setting on the account has no "Outside this PR" list, even with recovered or swept hits stored
    session = _on_session(tmp_path, pin={"reviewSettings": {"noSweep": True, "ciVerify": True}}, rows=(ROW, ORPHAN, OTHER_REASON))
    account = _account(session)
    assert "outsideThisPR" not in account
    assert account["reviewSettings"] == {"noRepositorySweep": True, "ciVerifyGate": True}
    assert account["sweepCandidates"] == [
        {"id": "F-9", "findingKey": rr._key({"findingKey": PARENT_KEY}), "severity": "Important",
         "searchDescription": ONE_LINE, "title": "Retry without a cap", "file": "p.py", "line": 5, "round": 1,
         "sweepId": "S-1"},
        # no listed finding carries this row's key, so the key stands in for the id
        {"id": "zzz::orphan@L1", "findingKey": rr._key({"findingKey": "zzz::orphan@L1"}), "severity": "Critical",
         "searchDescription": "k: l", "title": "Orphan", "file": "q.py", "line": 1, "round": 1, "sweepId": "S-2"}]
    # the carried identity is the record-safe opaque key, never the raw finding key
    assert all(c["findingKey"].startswith(rr._OPAQUE_KEY) for c in account["sweepCandidates"])
    checked = account["checked"]
    # the driver counted 2; the stored sweep result held one more outside hit that never folded
    assert "Outside this PR not built (off by setting): 3 outside-scope finding(s) not listed" in checked
    assert ("Review settings on: no repository sweep; "
            "CI-verify setting on (stored, no effect)") in checked
    assert checked.index("Outside this PR not built (off by setting): 3 outside-scope finding(s) not listed") < checked.index(
        "Review settings on: no repository sweep; CI-verify setting on (stored, no effect)")
    # a setting is never read as a run: no line claims a verify command ran from the pin alone
    assert not any("verify command ran" in line for line in checked)


def test_t8_on_the_candidate_id_is_the_record_finding_id_of_the_finding_with_that_key(tmp_path):
    session = _on_session(tmp_path)
    (cand,) = _account(session)["sweepCandidates"]
    assert cand["id"] == "F-9" and cand["id"] != PARENT_KEY


def test_t8_on_with_nothing_qualifying_the_candidate_list_is_empty_not_absent(tmp_path):
    # fail-closed edge E2 at the writer
    account = _account(_stored(tmp_path, {}, calibrationPin=ON, rounds={"1": {"sweeps": []}}))
    assert account["sweepCandidates"] == [] and account["reviewSettings"] == {"noRepositorySweep": True}
    assert account["checked"].count("Review settings on: no repository sweep") == 1
    assert not any(c.startswith("Outside this PR not built") for c in account["checked"])


def test_t8_only_the_ci_setting_on_writes_the_settings_and_no_candidates(tmp_path):
    session = _on_session(tmp_path, pin={"reviewSettings": {"ciVerify": True}}, rows=(ROW,))
    account = _account(session)
    assert account["reviewSettings"] == {"ciVerifyGate": True}
    assert "sweepCandidates" not in account
    assert "Review settings on: CI-verify setting on (stored, no effect)" in account["checked"]
    assert not any("verify command ran" in line for line in account["checked"])
    assert not any(c.startswith("Outside this PR not built") for c in account["checked"])
    assert any(e["source"]["kind"] == "sweep" for e in account["outsideThisPR"])  # the list is built as ever


@pytest.mark.parametrize("pin", [None, {}, {"reviewSettings": {}}, {"reviewSettings": {"noSweep": False}},
                                 {"reviewSettings": {"noSweep": "true"}}, {"reviewSettings": "x"}],
                         ids=["no-pin", "empty", "empty-settings", "false", "string-true", "malformed"])
def test_t8_off_the_account_is_today_s(tmp_path, pin):
    # axis: with neither setting on the account has no new key and no new line — fail-closed edge E1 at the writer
    account = _account(_on_session(tmp_path, pin=pin, rows=(ROW,)))
    assert "reviewSettings" not in account and "sweepCandidates" not in account
    assert not any(c.startswith(("Review settings on", "Outside this PR not built")) for c in account["checked"])
    assert {e["source"]["kind"] for e in account["outsideThisPR"]} == {"reviewer", "sweep"}


def test_t8_on_the_state_s_own_outside_list_is_not_carried_either(tmp_path):
    session = _stored(tmp_path, {}, abandoned=False, calibrationPin=ON, outsideThisPR=[REVIEWER_ENTRY],
                      rounds={"1": {"sweeps": []}})
    account = _account(session, abandoned=None)
    assert "outsideThisPR" not in account and account["sweepCandidates"] == []


def test_t8_the_written_record_shows_the_heading_and_the_candidates_and_no_outside_list(tmp_path):
    # axis: the record carries both parts exactly when the account does
    session = _on_session(tmp_path)
    fake = Fake()
    out = rs.write_from_session(session, put_extras(tmp_path, extras()), str(tmp_path), fake.readers(), abandoned="stopped")
    assert out["ok"], out
    body = fake.marked()[-1]["body"]
    assert f"{HEADING} (1)" in body and "- `S-1` · F-9 · Important · " + ONE_LINE in body
    assert "Outside this PR (" not in body
    record = rr.read(7, readers=fake.readers())
    assert record["sweepCandidates"][0]["id"] == "F-9" and record["reviewSettings"] == {"noRepositorySweep": True}
    assert "outsideThisPR" not in record


# ---- T9 the gardening read ------------------------------------------------------------------------------------


def _cand(pr_id, desc="unchecked retry: a retry with no cap", **over):
    return dict(CANDIDATES[0], id=pr_id, searchDescription=desc, **over)


NOW = datetime(2026, 12, 10, 12, 30, 0, tzinfo=timezone.utc)
NEXT_SINCE = "2026-12-10T11:30:00Z"  # NOW less the one-hour margin


def _record(url, commit, candidates=None, written="2026-12-05T10:00:00Z"):
    out = {"url": url, "finalCommit": {"sha": commit, "source": "head"}, "writtenAt": written}
    if candidates is not None:
        out["sweepCandidates"] = candidates
    return out


class _World:
    """The injected readers: a paged issue search and a per-PR `read_all`."""

    def __init__(self, pages, histories):
        self.pages, self.histories, self.queries = pages, histories, []
        self.clock_reads_before_search = []  # how many searches had run at each clock read

    def readers(self):
        return {"search": self.search, "read_all": self.read_all, "now": self.now}

    def now(self):
        self.clock_reads_before_search.append(len(self.queries))
        return NOW

    def search(self, query, page):
        self.queries.append((query, page))
        got = self.pages[page - 1] if page - 1 < len(self.pages) else {"total_count": 0, "incomplete_results": False, "items": []}
        return got

    def read_all(self, pr, repo):
        return self.histories[pr]


def _page(*numbers, incomplete=False):
    return {"total_count": len(numbers), "incomplete_results": incomplete,
            "items": [{"number": n, "updated_at": "2026-11-23T04:30:54Z"} for n in numbers]}


def _ok(*records, unreadable=()):
    return {"ok": True, "pr": 0, "records": list(records), "unreadable": list(unreadable)}


def test_t9_every_record_of_a_pr_is_read_not_only_the_latest_and_a_duplicate_is_listed_once():
    # axis: every record on the PR is read, so a candidate an older record holds is not lost to a newer record that holds none
    c1, c2, c3 = _cand("F-1"), _cand("F-2", "k2: l2"), _cand("F-3", "k3: l3")
    world = _World([_page(5, 6)], {
        5: _ok(_record("u1", "a" * 40, [c1, c2]), _record("u2", "b" * 40, [dict(c1, title="same again")]), _record("u3", "c" * 40)),
        6: _ok(_record("u4", "d" * 40, [c3, dict(c1)]))})
    out = rr.sweep_candidates("o/r", "2026-12-01", world.readers())
    assert out["ok"] is True and out["repo"] == "o/r" and out["since"] == "2026-12-01" and out["prs"] == [5, 6]
    assert out["unreadable"] == []
    assert [(c["pr"], c["id"], c["recordCommit"]) for c in out["candidates"]] == [
        (5, "F-1", "a" * 40), (5, "F-2", "a" * 40), (6, "F-3", "d" * 40), (6, "F-1", "d" * 40)]  # F-1 of PR 6 is its own PR's
    assert set(out["candidates"][0]) == {"pr", "id", "findingKey", "severity", "searchDescription", "title", "file",
                                         "line", "sweepId", "recordCommit"}
    assert world.queries == [('repo:o/r is:pr "Sweep not run (off by setting)" in:comments updated:>=2026-12-01', 1)]


def test_t9_the_window_filters_each_record_by_its_own_written_date_not_the_pr_s_update():
    # axis: a record written before --since gives no candidates even when its PR matched the update-date search
    old, new = _cand("F-1"), _cand("F-2", "k2: l2")
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [old], written="2026-11-20T09:00:00Z"),
                                       _record("u2", "b" * 40, [new], written="2026-12-01T00:00:01Z"))})
    out = rr.sweep_candidates("o/r", "2026-12-01", world.readers())
    assert out["ok"] is True
    assert [(c["id"], c["recordCommit"]) for c in out["candidates"]] == [("F-2", "b" * 40)]
    # with no window every record counts
    assert [c["id"] for c in rr.sweep_candidates("o/r", None, world.readers())["candidates"]] == ["F-1", "F-2"]


def test_t9_an_older_record_s_duplicate_does_not_win_over_one_inside_the_window():
    same = _cand("F-1")
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [same], written="2026-11-20T09:00:00Z"),
                                       _record("u2", "b" * 40, [dict(same)], written="2026-12-02T00:00:00Z"))})
    out = rr.sweep_candidates("o/r", "2026-12-01", world.readers())
    assert [(c["id"], c["recordCommit"]) for c in out["candidates"]] == [("F-1", "b" * 40)]


@pytest.mark.parametrize("written", [_MISSING, None, "", "yesterday", 20261201, "2026-11-00T09:00:00Z",
                                     "2026-02-30T09:00:00Z", "2026-12-05T25:00:00Z", "2026-12-05", "2026-12-05T10:00:00"],
                         ids=["absent", "null", "blank", "word", "number", "day-zero", "feb-30", "hour-25", "date-only",
                              "no-zone"])
def test_t9_under_a_window_a_record_whose_written_date_cannot_be_read_is_unreadable(written):
    rec = _record("u1", "a" * 40, [_cand("F-1")])
    if written is _MISSING:
        del rec["writtenAt"]
    else:
        rec["writtenAt"] = written
    world = _World([_page(5)], {5: _ok(rec)})
    out = rr.sweep_candidates("o/r", "2026-12-01", world.readers())
    assert out["ok"] is False and out["reason"] == "records-unreadable"
    assert [u["pr"] for u in out["unreadable"]] == [5] and out["candidates"] == []


def test_t9_a_reused_display_id_at_two_places_keeps_both_and_a_true_repeat_is_listed_once():
    # axis: candidates are told apart by their record-safe findingKey, never by a display id two reviews can both use
    a = _cand("code-reviewer-001", findingKey="rk-aaa", file="a.py", line=1)
    b = _cand("code-reviewer-001", findingKey="rk-bbb", file="b.py", line=9)
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [a]), _record("u2", "b" * 40, [b, dict(a)]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is True
    assert [(c["findingKey"], c["file"], c["recordCommit"]) for c in out["candidates"]] == [
        ("rk-aaa", "a.py", "a" * 40), ("rk-bbb", "b.py", "b" * 40)]


@pytest.mark.parametrize("order", ["keyless-first", "keyed-first"])
def test_t9_a_keyed_copy_of_a_keyless_candidate_is_listed_once(order):
    # axis: a keyed copy of a candidate an older keyless record held is the same candidate, listed once
    keyless = _cand("F-1", file="a.py", line=1)
    keyed = dict(keyless, findingKey="rk-aaa")
    first, second = (keyless, keyed) if order == "keyless-first" else (keyed, keyless)
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [first]), _record("u2", "b" * 40, [second]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is True and [(c["id"], c["recordCommit"]) for c in out["candidates"]] == [("F-1", "a" * 40)]


def test_t9_an_older_keyless_candidate_absorbs_one_keyed_copy_and_never_a_second_key():
    # axis: a keyless candidate stands for one finding, so it absorbs only the first keyed copy at its place; a second key there is listed
    keyless = _cand("F-1", file="a.py", line=1)
    k1, k2 = dict(keyless, findingKey="rk-aaa"), dict(keyless, findingKey="rk-bbb")
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [keyless]), _record("u2", "b" * 40, [k1, k2]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is True
    assert [(c["findingKey"], c["recordCommit"]) for c in out["candidates"]] == [(None, "a" * 40), ("rk-bbb", "b" * 40)]


def test_t9_a_keyed_copy_absorbed_by_a_keyless_candidate_still_counts_as_seen():
    # a third record with the absorbed key, under another display id, is the same finding and is not listed again
    keyless = _cand("F-1", file="a.py", line=1)
    keyed = dict(keyless, findingKey="rk-aaa")
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [keyless]), _record("u2", "b" * 40, [keyed]),
                                       _record("u3", "c" * 40, [dict(keyed, id="F-2")]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert [(c["id"], c["recordCommit"]) for c in out["candidates"]] == [("F-1", "a" * 40)]


def test_t9_a_keyless_candidate_with_another_title_absorbs_no_keyed_candidate():
    # the finding identity reads the title, so a keyed candidate whose title differs is another finding
    keyless = _cand("F-1", file="a.py", line=1, title="Retry without a cap")
    keyed = dict(keyless, findingKey="rk-aaa", title="Retry that swallows the error")
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [keyless]), _record("u2", "b" * 40, [keyed]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert [c["findingKey"] for c in out["candidates"]] == [None, "rk-aaa"]


def test_t9_two_keyed_candidates_at_one_place_with_different_keys_are_both_kept():
    a = _cand("F-1", findingKey="rk-aaa", file="a.py", line=1)
    b = dict(a, findingKey="rk-bbb")
    out = rr.sweep_candidates("o/r", None, _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [a, b]))}).readers())
    assert [c["findingKey"] for c in out["candidates"]] == ["rk-aaa", "rk-bbb"]


def test_t9_a_time_cutoff_takes_only_records_written_at_or_after_it_on_the_same_day():
    # axis: a time cutoff keeps a candidate the last read on the same day already brought out of the next read
    before, at, after = _cand("F-1"), _cand("F-2", "k2: l2"), _cand("F-3", "k3: l3")
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [before], written="2026-12-05T09:00:00Z"),
                                       _record("u2", "b" * 40, [at], written="2026-12-05T14:00:00Z"),
                                       _record("u3", "c" * 40, [after], written="2026-12-05T16:00:00Z"))})
    out = rr.sweep_candidates("o/r", "2026-12-05T14:00:00Z", world.readers())
    assert out["ok"] is True and [c["id"] for c in out["candidates"]] == ["F-2", "F-3"]
    # the search still filters PRs by the cutoff's date, which GitHub's search reads
    assert world.queries == [('repo:o/r is:pr "Sweep not run (off by setting)" in:comments updated:>=2026-12-05', 1)]
    # a date cutoff reads as that day's midnight, so the whole day counts
    assert [c["id"] for c in rr.sweep_candidates("o/r", "2026-12-05", world.readers())["candidates"]] == ["F-1", "F-2", "F-3"]


def test_t9_the_next_cutoff_is_an_hour_before_the_read_began_and_is_taken_before_the_search():
    # axis: the next read's cutoff is the read's start less the margin, read off the clock before any search
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [_cand("F-1")]))})
    out = rr.sweep_candidates("o/r", "2026-12-01", world.readers())
    assert out["nextSince"] == NEXT_SINCE and rr.SWEEP_CUTOFF_MARGIN == timedelta(hours=1)
    assert world.clock_reads_before_search == [0]
    # the next pass that passes it back reads a record written after it, and none written before it
    world.histories[5] = _ok(_record("u1", "a" * 40, [_cand("F-1")], written="2026-12-10T11:29:59Z"),
                             _record("u2", "b" * 40, [_cand("F-2", "k2: l2")], written=NEXT_SINCE))
    assert [c["id"] for c in rr.sweep_candidates("o/r", out["nextSince"], world.readers())["candidates"]] == ["F-2"]


def test_t9_without_a_finding_key_the_identity_is_the_id_and_its_place():
    a = _cand("F-1", file="a.py", line=1)
    b = _cand("F-1", file="b.py", line=2)
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [a, b, dict(a)]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert [(c["file"], c["findingKey"]) for c in out["candidates"]] == [("a.py", None), ("b.py", None)]


def test_t9_a_search_with_no_since_names_no_date_and_a_missing_commit_reads_null():
    world = _World([_page(5)], {5: _ok({"url": "u", "sweepCandidates": [_cand("F-1")]})})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] and out["since"] is None and out["candidates"][0]["recordCommit"] is None
    assert world.queries == [('repo:o/r is:pr "Sweep not run (off by setting)" in:comments', 1)]


def test_t9_an_incomplete_search_is_refused():
    # axis: a search GitHub calls incomplete is refused, never read as the whole list — fail-closed edge E3
    world = _World([_page(5, incomplete=True)], {5: _ok(_record("u", "a" * 40, [_cand("F-1")]))})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is False and out["reason"] == "search-incomplete" and "candidates" not in out


def test_t9_an_incomplete_later_page_is_refused_too():
    full = _page(*range(1, 101))
    world = _World([full, _page(200, incomplete=True)], {})
    assert rr.sweep_candidates("o/r", None, world.readers())["reason"] == "search-incomplete"


@pytest.mark.parametrize("pages", [[None], [{"items": "x"}], [[]], [{"incomplete_results": False}],
                                   [{"items": [{"number": "5"}]}], [{"items": [{"number": True}]}], [{"items": [3]}]],
                         ids=["failed", "items-not-list", "not-a-dict", "no-items", "string-number", "bool-number", "not-an-item"])
def test_t9_a_page_that_fails_or_is_malformed_is_refused_unreadable(pages):
    out = rr.sweep_candidates("o/r", None, _World(pages, {}).readers())
    assert out["ok"] is False and out["reason"] == "search-unreadable"


def test_t9_a_second_page_that_fails_refuses_and_lists_nothing():
    world = _World([_page(*range(1, 101)), None], {})
    world.pages[1] = None
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is False and out["reason"] == "search-unreadable" and "candidates" not in out


def test_t9_a_full_first_page_triggers_a_second_page_read_and_a_short_page_ends_it():
    first, second = _page(*range(1, 101)), _page(101, 102, 103)
    world = _World([first, second], {n: _ok() for n in range(1, 104)})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] and out["prs"] == list(range(1, 104))
    assert [p for _, p in world.queries] == [1, 2]


def test_t9_a_short_first_page_reads_no_second_page():
    world = _World([_page(*range(1, 100))], {n: _ok() for n in range(1, 100)})
    rr.sweep_candidates("o/r", None, world.readers())
    assert [p for _, p in world.queries] == [1]


def test_t9_a_search_that_reaches_the_thousand_result_ceiling_is_refused_truncated():
    world = _World([_page(*range(i * 100 + 1, i * 100 + 101)) for i in range(10)], {})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is False and out["reason"] == "search-truncated"
    assert [p for _, p in world.queries] == list(range(1, 11))


def test_t9_a_pr_whose_records_cannot_be_read_is_named_and_makes_the_result_not_ok():
    # fail-closed edge E4: never silently dropped
    world = _World([_page(5, 6, 7)], {
        5: _ok(_record("u1", "a" * 40, [_cand("F-1")])),
        6: {"ok": False, "reason": "review-record-gh-failed", "detail": "the PR comments could not be listed"},
        7: _ok(_record("u7", "b" * 40, [_cand("F-7")]), unreadable=[{"id": 9, "url": "http://c/9", "detail": "not a record"}])})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is False and out["reason"] == "records-unreadable"
    assert [(u["pr"]) for u in out["unreadable"]] == [6, 7]
    assert "review-record-gh-failed" in out["unreadable"][0]["detail"] and "not a record" in out["unreadable"][1]["detail"]
    assert [(c["pr"], c["id"]) for c in out["candidates"]] == [(5, "F-1"), (7, "F-7")]


@pytest.mark.parametrize("held", [[{"id": "F-1"}], None, "x", [None]], ids=["partial", "null-block", "string", "null-item"])
def test_t9_a_record_with_a_malformed_candidate_list_is_named_unreadable(held):
    # axis: only an absent key skips a record; a present null block is named like any other malformed one
    rec = _record("u1", "a" * 40)
    rec["sweepCandidates"] = held
    world = _World([_page(5)], {5: _ok(rec)})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is False and out["unreadable"][0]["pr"] == 5 and out["candidates"] == []


def test_t9_a_read_that_returns_nothing_usable_is_unreadable_not_empty():
    world = _World([_page(5)], {5: None})
    out = rr.sweep_candidates("o/r", None, world.readers())
    assert out["ok"] is False and out["unreadable"] == [{"pr": 5, "detail": "the records could not be read"}]


def test_t9_no_pr_found_is_an_ok_empty_list():
    out = rr.sweep_candidates("o/r", None, _World([_page()], {}).readers())
    assert out == {"ok": True, "repo": "o/r", "since": None, "prs": [], "candidates": [], "unreadable": [],
                   "nextSince": NEXT_SINCE}


@pytest.mark.parametrize("repo, since, reason", [
    ("o", None, "sweep-candidates-bad-repo"), (None, None, "sweep-candidates-bad-repo"), ("a b/c", None, "sweep-candidates-bad-repo"),
    ("o/r", "yesterday", "sweep-candidates-bad-since"), ("o/r", "2026-1-1", "sweep-candidates-bad-since"),
    ("o/r", '2026-01-01" OR', "sweep-candidates-bad-since"), ("o/r", "2026-02-30", "sweep-candidates-bad-since"),
    ("o/r", "2026-12-05T10:00:00", "sweep-candidates-bad-since"), ("o/r", "2026-12-05T24:00:00Z", "sweep-candidates-bad-since")])
def test_t9_a_malformed_repo_or_date_is_refused_before_any_search(repo, since, reason):
    world = _World([_page(5)], {})
    out = rr.sweep_candidates(repo, since, world.readers())
    assert out["ok"] is False and out["reason"] == reason and world.queries == []


def test_t9_the_default_readers_name_the_search_and_history_seams():
    readers = rr._readers(None)
    assert callable(readers["search"]) and callable(readers["read_all"])
    assert rr._readers({"search": "x"})["search"] == "x"


def test_t9_the_verb_prints_one_json_object_and_exits_by_its_ok(monkeypatch, capsys):
    world = _World([_page(5)], {5: _ok(_record("u1", "a" * 40, [_cand("F-1")]))})
    monkeypatch.setattr(rr, "_search_issues", world.search)
    monkeypatch.setattr(rr, "read_all", lambda pr, repo, readers=None: world.read_all(pr, repo))
    assert rr.main(["sweep-candidates", "--repo", "o/r", "--since", "2026-12-01"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["ok"] is True and printed["candidates"][0]["id"] == "F-1"
    world.histories[5] = {"ok": False, "reason": "review-record-missing", "detail": "d"}
    assert rr.main(["sweep-candidates", "--repo", "o/r"]) == 1
    assert json.loads(capsys.readouterr().out)["unreadable"][0]["pr"] == 5


def test_t9_the_default_search_reader_calls_gh_with_one_get_and_the_page(monkeypatch):
    seen = []

    def fake_run(argv, cwd=None):
        seen.append(argv)
        return json.dumps({"total_count": 1, "incomplete_results": False, "items": []})

    monkeypatch.setattr(rr, "_run", fake_run)
    assert rr._search_issues("repo:o/r is:pr", 3)["items"] == []
    assert seen == [["gh", "api", "-X", "GET", "search/issues", "-f", "q=repo:o/r is:pr", "-f", "per_page=100", "-f", "page=3"]]
    monkeypatch.setattr(rr, "_run", lambda argv, cwd=None: None)
    assert rr._search_issues("q", 1) is None
    monkeypatch.setattr(rr, "_run", lambda argv, cwd=None: "not json")
    assert rr._search_issues("q", 1) is None


def test_the_pin_names_this_work_reads_are_the_pin_modules_own():
    assert calibration_pin.NO_SWEEP == "noSweep" and calibration_pin.CI_VERIFY == "ciVerify"
    assert rs._SETTING_NAMES[0][:2] == ("noRepositorySweep", calibration_pin.NO_SWEEP)
    assert rs._SETTING_NAMES[1][:2] == ("ciVerifyGate", calibration_pin.CI_VERIFY)
    assert tuple(n for n, _, _ in rs._SETTING_NAMES) == rr.REVIEW_SETTING_NAMES
    assert RD.SWEEP_NOT_RUN_OFF_BY_SETTING == rs.SWEEP_OFF_BY_SETTING == OFF_BY_SETTING
    assert os.path.exists(os.path.join(_LIB, "review_record.py"))


def test_every_module_reads_the_setting_names_from_their_one_home():
    # axis: the slugs, pin fields, record names and skip reason are spelled once, in review_settings, and read from there
    import project_config as PC
    import review_settings as RS
    assert (PC.REVIEW_NO_SWEEP_SLUG, PC.REVIEW_CI_VERIFY_SLUG) == (RS.NO_SWEEP_SLUG, RS.CI_VERIFY_SLUG)
    assert {i["slug"] for i in PC.ITEMS if i["number"] in (22, 23)} == {RS.NO_SWEEP_SLUG, RS.CI_VERIFY_SLUG}
    assert dict(calibration_pin._SETTING_SLUGS) == {RS.PIN_NO_SWEEP: RS.NO_SWEEP_SLUG, RS.PIN_CI_VERIFY: RS.CI_VERIFY_SLUG}
    assert rr.REVIEW_SETTING_NAMES is RS.RECORD_SETTING_NAMES
    assert RD.SWEEP_NOT_RUN_OFF_BY_SETTING is RS.SWEEP_OFF_BY_SETTING and rs.SWEEP_OFF_BY_SETTING is RS.SWEEP_OFF_BY_SETTING
    # every string constant in each reading module, however it is quoted or built (an f-string's literal parts too):
    # none may spell a name review_settings holds, so a copy cannot slip back in under another quote style
    names = {RS.NO_SWEEP_SLUG, RS.CI_VERIFY_SLUG, RS.PIN_NO_SWEEP, RS.PIN_CI_VERIFY, *RS.RECORD_SETTING_NAMES,
             RS.SWEEP_OFF_BY_SETTING}
    for path in ("project_config.py", "calibration_pin.py", "review_record.py", "review_record_session.py",
                 "round_driver.py"):
        assert _string_constants(path) & names == set(), path


def _string_constants(path):
    with open(os.path.join(_LIB, path), encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), path)
    return {n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)}


@pytest.mark.parametrize("copy", ["'reviewNoSweep'", '"reviewNoSweep"', "f'reviewNoSweep'", '"""reviewNoSweep"""'])
def test_the_one_home_scan_finds_a_copy_in_any_quote_style(tmp_path, monkeypatch, copy):
    # the scan reads parsed constants, so the quote style a copy is written in does not hide it
    (tmp_path / "m.py").write_text(f"ITEMS = [{{'slug': {copy}}}]\n", encoding="utf-8")
    monkeypatch.setattr(sys.modules[__name__], "_LIB", str(tmp_path))
    assert "reviewNoSweep" in _string_constants("m.py")
