"""Issue 2690: a seeded re-review keeps going when a carried finding's reviewer test changed.

A returning review seeded with the earlier review record copies each open record finding into the session as a
carried row. The record writer keeps a finding's `breakItRuns` but never its test block or its kept original, so a
carried row whose record shows a run with a `changedWhy` holds a change reason and no original. That reason is carried
history, not a saved older session, and must not hand the PR back.

Pins, each at the place the rule is enforced:

T1  the field shape (a writer-shaped carried finding) runs past its first step on both reads, to a real terminal;
T2  the census of what counts as carried history, on `_holds_change_without_kept_original` and
    `_finish_saved_previous_release`, and the stores that function reads; history is read per copy and by
    place, by whether the run carrying the copy's change reason sits in the copy's leading copy of the record's
    runs, so an appended run equal to a record run is still this session's;
T3  a test a reviewer attaches to a carried finding in this session is that finding's baseline;
T4  a session the driver would hand back is handed back at its first `next`, before any order goes out;
T5  the control: a session that is not handed back emits the order it always emitted;
T6  a 0.53.0-shaped record loads unchanged, and the carried row keeps its runs.

Bite-proof record: i2690_seeded_rereview
"""
import copy
import json
import os
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import session_contract as SC  # noqa: E402
import test_c1l10_audit_checks as C10  # noqa: E402
import test_c1l11b_carried_findings as CF  # noqa: E402
import test_c1l11b_returning_session as TS  # noqa: E402
import test_round_driver as TRD  # noqa: E402
from test_c1l11b_returning_session import _isolated_git  # noqa: E402,F401  (autouse: no global git config)

RD = TRD.RD
KEY = "rr1:" + "3" * 32
OTHER_KEY = "rr1:" + "4" * 32
WHY = "the build session renamed the fixture"
HAND_BACK = "previous-release-hand-back"


def _record_run(why=WHY):
    """A run as the record writer keeps it: display fields only, with the build session's reason."""
    return {"test": "tests/test_x.py", "commit": "h", "status": "ran", "exitCode": 1, "output": "", "reason": None,
            "changedWhy": why}


def _changed(key=None, **over):
    finding = TRD._changed_test_finding(kept=False)
    if key is not None:
        finding[SC.FINDING_KEY_FIELD] = key
    finding.update(over)
    return finding


def _writer_shaped(key):
    """A carried finding as the record writer leaves it: its run is kept, with no taxonomy, no test block and no
    `reviewerTest`."""
    finding = _changed(key)
    for field in ("taxonomy", "suggestion"):
        finding.pop(field)
    assert RD.REVIEWER_TEST_FIELD not in finding and RD.break_it.carried_block(finding)[0] is None
    return finding


def _state(carried=(), rounds=None, **stores):
    state = TRD._verify_fold_state()
    state.update(round=1, step=RD.P_APPLY_FIXES, pending=None, **stores)
    state["config"]["returningCarried"] = [copy.deepcopy(row) for row in carried]
    if rounds is not None:
        state["rounds"] = rounds
    return state


def _hands_back(state):
    """True when the session-saved-by-the-previous-release finisher hands this state back (run on a copy)."""
    copied = copy.deepcopy(state)
    handed = RD._finish_saved_previous_release(copied)
    if handed:
        assert copied["terminal"] == "handed-back" and copied["decisions"][-1]["kind"] == "fix-surface-unknown"
    return handed


def _journal_rows(session_dir, outcome):
    return [row for row in RD.read_journal(session_dir) if row.get("outcome") == outcome]


def _manifests(session_dir):
    return [os.path.join(root, name) for root, _dirs, names in os.walk(session_dir) for name in names
            if name.startswith("manifest.") and name.endswith(".json")]


# --- T1: the field shape runs past its first step ---------------------------------------------------------------------

@pytest.mark.parametrize("record,first_action", [(None, RD.P_SCOPED), (CF.ABANDONED, RD.P_PANEL)],
                         ids=["changed", "full"])
def test_t1_a_writer_shaped_carried_finding_with_a_recorded_change_reason_runs_to_a_real_terminal(
        tmp_path, monkeypatch, record, first_action):
    # axis: a carried finding whose record shows a run with a changedWhy is carried history, never a hand-back (B7 field fix)
    run = _record_run()
    finding = CF._finding(27, tradeoff=False, breakItRuns=[run])
    assert RD.REVIEWER_TEST_FIELD not in finding and "taxonomy" not in finding and "suggestion" not in finding
    key = finding[SC.FINDING_KEY_FIELD]
    s = CF._session(tmp_path, monkeypatch, [finding], record=record)
    n, seen = CF._run(s, CF._respond(audit="not-discharged", verdict="REFUTED"))
    assert seen[0] == (first_action, 1), seen
    assert n["action"] == RD.P_TERMINAL and n["payload"]["verdict"] != "handed-back", (n, seen)
    state = s.state()
    assert not _journal_rows(s.dir, HAND_BACK)
    assert not [d for d in state["decisions"] if d["kind"] == "fix-surface-unknown"], state["decisions"]
    row = CF._row(state, key)
    # the history is kept: the ledger entry still holds the record's run and its changedWhy
    assert row["breakItRuns"] == [run] and row["breakItRuns"][0]["changedWhy"] == WHY
    # the lost test still withholds certification: marked, and a session that ends it fixed parks
    assert row[RD.CARRIED_TEST_LOST_FIELD] is True
    assert RD._carried_test_lost_unresolved(CF._lost_test_state(dict(row, disposition="fixed"))) == [key]


# --- T2: the census of carried history --------------------------------------------------------------------------------

def test_t2_a_carried_key_with_no_block_and_no_in_session_entry_is_not_counted():
    # axis: leg (i)+(ii)+(iii) all hold, so the change reason is carried history and the session is not handed back
    state = _state(carried=[_writer_shaped(KEY)], findings=[_writer_shaped(KEY)])
    assert RD._changed_why(state["findings"][0]) == "the draft missed an import"
    assert RD._session_changed_why(state, state["findings"][0]) is None
    assert RD._holds_change_without_kept_original(state) is False
    assert _hands_back(state) is False


def test_t2_b_a_run_this_copy_holds_beyond_the_record_makes_the_change_reason_this_sessions():
    # axis: leg (iii) — a copy whose reason-bearing run is not one of the record's runs carries this session's change
    finding = _writer_shaped(KEY)
    finding[RD.break_it.RUNS_FIELD] = finding[RD.break_it.RUNS_FIELD] + [_record_run("changed in this session")]
    state = _state(carried=[_writer_shaped(KEY)], findings=[finding])
    assert RD._session_changed_why(state, finding) == "changed in this session"
    assert RD._holds_change_without_kept_original(state) is True
    assert _hands_back(state) is True


@pytest.mark.parametrize("entry", [{"findingKey": KEY, "changedWhy": "the draft missed an import"},
                                   {"findingKey": KEY, "changedWhy": "  "},
                                   {"findingKey": OTHER_KEY, "changedWhy": "another finding's change"}],
                         ids=["same-key", "blank", "other-key"])
@pytest.mark.parametrize("round_key", ["1", "2"])
def test_t2_b_a_round_entry_alone_leaves_a_copy_that_holds_only_the_records_runs_alone(entry, round_key):
    # axis: leg (iii) is per copy — a round entry for the key names a change made to other copies, never this one
    rounds = {"1": {}, "2": {}}
    rounds[round_key] = {"breakItRuns": [entry]}
    state = _state(carried=[_writer_shaped(KEY)], rounds=rounds, findings=[_writer_shaped(KEY)])
    state["round"] = 2
    assert RD._holds_change_without_kept_original(state) is False
    assert _hands_back(state) is False


def test_t2_b_a_rewritten_copy_with_its_original_kept_beside_a_staged_copy_holding_history_is_not_handed_back():
    # axis: leg (iii) per copy — the field case of a fix-step rewrite: the rewritten copy keeps the original, the
    # staged copy still holds only the record's runs, and neither hands the session back
    staged = _writer_shaped(KEY)
    rewritten = _writer_shaped(KEY)
    rewritten[RD.break_it.RUNS_FIELD] = rewritten[RD.break_it.RUNS_FIELD] + [_record_run("adjusted the assertion")]
    rewritten[RD.REVIEWER_TEST_FIELD] = "def test_x():\n    assert False\n"
    state = _state(carried=[_writer_shaped(KEY)], _toVerify=[staged], _fixBatch=[rewritten])
    assert RD._session_changed_why(state, staged) is None
    assert RD._session_changed_why(state, rewritten) == "adjusted the assertion"
    assert RD._holds_change_without_kept_original(state) is False
    assert _hands_back(state) is False


def test_t2_b_an_appended_run_equal_to_a_record_run_is_still_this_sessions():
    # axis: leg (iii) by place, not value — a run a change appended after the record's runs is this session's even when
    # it equals a record run in every field (a repeated correction with the same reason on the same head)
    finding = _writer_shaped(KEY)
    runs = finding[RD.break_it.RUNS_FIELD]
    finding[RD.break_it.RUNS_FIELD] = runs + [copy.deepcopy(runs[-1])]
    assert finding[RD.break_it.RUNS_FIELD][-1] == runs[-1]
    state = _state(carried=[_writer_shaped(KEY)], findings=[finding])
    assert RD._session_changed_why(state, finding) == "the draft missed an import"
    assert RD._holds_change_without_kept_original(state) is True
    assert _hands_back(state) is True
    # with the original kept beside the change, the same copy is not handed back
    kept = dict(finding, **{RD.REVIEWER_TEST_FIELD: "def test_x():\n    assert False\n"})
    state = _state(carried=[_writer_shaped(KEY)], findings=[kept])
    assert RD._session_changed_why(state, kept) == "the draft missed an import"
    assert _hands_back(state) is False


def test_t2_b_a_copy_whose_leading_runs_are_not_the_records_carries_this_sessions_change():
    # axis: leg (iii) — the copy's leading runs must be the record's runs; a reason run in the record's place that is
    # not the record's run is this session's change
    finding = _writer_shaped(KEY)
    finding[RD.break_it.RUNS_FIELD] = [_record_run("changed in this session")]
    row = _writer_shaped(KEY)
    row[RD.break_it.RUNS_FIELD] = [_record_run("the earlier review's reason")]
    state = _state(carried=[row], findings=[finding])
    assert RD._session_changed_why(state, finding) == "changed in this session"
    assert _hands_back(state) is True


def test_t2_c_a_finding_no_carried_row_names_counts_as_before():
    # axis: leg (i) — a non-carried finding with a change reason and no original is handed back, as it always was
    state = _state(findings=[_writer_shaped(OTHER_KEY)])
    assert RD._holds_change_without_kept_original(state) is True
    assert _hands_back(state) is True


def test_t2_d_a_carried_row_under_another_key_does_not_exempt_the_finding():
    # axis: leg (i) — the finding's key must be the carried row's key
    state = _state(carried=[_writer_shaped(KEY)], findings=[_writer_shaped(OTHER_KEY)])
    assert RD._holds_change_without_kept_original(state) is True
    assert _hands_back(state) is True


def test_t2_e_a_carried_row_that_holds_a_test_block_is_not_carried_history():
    # axis: leg (ii) — a carried row with a test block, a change reason and no original is still handed back
    row = _changed(KEY)
    assert RD.break_it.carried_block(row)[0] is not None and RD.REVIEWER_TEST_FIELD not in row
    state = _state(carried=[row], findings=[copy.deepcopy(row)])
    assert RD._holds_change_without_kept_original(state) is True
    assert _hands_back(state) is True


@pytest.mark.parametrize("store", ["_fixBatch", "_fixQueue", "_carriedToVerify", "_carriedAudited"])
def test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own(store):
    # axis: I4 — every store a break-it-change reads or rewrites counts a non-carried change with no original
    finding = _writer_shaped(OTHER_KEY)
    held = {OTHER_KEY: finding} if store == "_carriedAudited" else [finding]
    assert RD._holds_change_without_kept_original(_state(carried=[_writer_shaped(KEY)])) is False
    state = _state(carried=[_writer_shaped(KEY)], **{store: held})
    assert RD._holds_change_without_kept_original(state) is True
    assert _hands_back(state) is True
    # the same row with its kept original is left alone
    kept = dict(finding, **{RD.REVIEWER_TEST_FIELD: "def test_x():\n    assert False\n"})
    kept_held = {OTHER_KEY: kept} if store == "_carriedAudited" else [kept]
    assert RD._holds_change_without_kept_original(_state(carried=[_writer_shaped(KEY)], **{store: kept_held})) is False


# --- T3: a test attached in this session is the baseline ---------------------------------------------------------------

def test_t3_a_test_a_reviewer_attaches_to_a_carried_finding_here_is_its_baseline(tmp_path):
    # axis: I2 — the audit facts read the session's change reason, so a re-attached test is read against itself
    root, head = C10._repo_with(tmp_path, C10.ROLE_TEST)
    config = {"repoRoot": str(root)}
    finding = C10._finding(content=C10.ROLE_TEST, changed_why=C10.WHY)
    finding[SC.FINDING_KEY_FIELD] = KEY
    finding[RD.break_it.RUN_FIELD] = {"outcome": "failed", "reason": None, "exitCode": 1, "output": "",
                                      "path": C10.TEST_PATH, "head": head}
    assert RD.REVIEWER_TEST_FIELD not in finding and RD._changed_why(finding) == C10.WHY
    writer_row = {"title": finding["title"], "file": finding["file"], "line": finding["line"],
                  SC.FINDING_KEY_FIELD: KEY, RD.break_it.RUNS_FIELD: copy.deepcopy(finding[RD.break_it.RUNS_FIELD])}
    state = {"config": {"returningCarried": [writer_row]}, "rounds": {"1": {}}}
    facts = RD._break_it_target_facts(state, config, finding, head)
    assert facts["reviewerTest"] == C10.ROLE_TEST and facts["match"] == "same", facts
    assert facts["changedWhy"] is None, facts
    # with the change made in this session (its reason-bearing run is not one of the record's runs) the same
    # finding reads changed-unexplained
    record_row = dict(writer_row, **{RD.break_it.RUNS_FIELD: []})
    in_session = {"config": {"returningCarried": [record_row]}, "rounds": {"1": {}}}
    facts = RD._break_it_target_facts(in_session, config, finding, head)
    assert facts["match"] == "changed-unexplained" and facts["reviewerTest"] is None, facts
    assert facts["changedWhy"] == C10.WHY
    # and a finding no carried row names keeps today's reading
    facts = RD._break_it_target_facts({}, config, finding, head)
    assert facts["match"] == "changed-unexplained" and facts["reviewerTest"] is None, facts


def test_t3_a_repeated_correction_whose_run_equals_the_records_audits_as_changed_explained(tmp_path):
    # axis: I2 by place — a rewrite that kept the original and appended a run equal to the record's run still gives
    # the audit its reason, so the committed rewrite reads changed-explained, not changed-unexplained
    root, head = C10._repo_with(tmp_path, C10.FIXED_TEST)
    config = {"repoRoot": str(root)}
    record_run = {"test": C10.TEST_PATH, "changedWhy": C10.WHY}
    finding = C10._finding(content=C10.FIXED_TEST, reviewer_test=C10.ROLE_TEST)
    finding[SC.FINDING_KEY_FIELD] = KEY
    finding[RD.break_it.RUNS_FIELD] = [copy.deepcopy(record_run), copy.deepcopy(record_run)]
    writer_row = {"title": finding["title"], "file": finding["file"], "line": finding["line"],
                  SC.FINDING_KEY_FIELD: KEY, RD.break_it.RUNS_FIELD: [copy.deepcopy(record_run)]}
    state = {"config": {"returningCarried": [writer_row]}, "rounds": {"1": {}}}
    facts = RD._break_it_target_facts(state, config, finding, head)
    assert facts["match"] == "changed-explained" and facts["changedWhy"] == C10.WHY, facts
    assert facts["reviewerTest"] == C10.ROLE_TEST and facts["committedTest"] == C10.FIXED_TEST, facts


# --- T4: a session the driver would hand back is handed back before any order goes out -------------------------------

def test_t4_a_fresh_session_the_driver_would_hand_back_is_handed_back_at_its_first_next(tmp_path, monkeypatch):
    # axis: I3 — the pre-dispatch hand-back: no order, no manifest, one journal row, and the terminal re-emits
    finding = CF._finding(27, tradeoff=False, suggestion=CF.BREAK_IT_BLOCK, breakItRuns=[_record_run()])
    assert RD.break_it.carried_block(finding)[0] is not None and RD.REVIEWER_TEST_FIELD not in finding
    s = CF._session(tmp_path, monkeypatch, [finding])
    first = s.next()
    assert first["action"] == RD.P_TERMINAL and first["payload"]["verdict"] == "handed-back", first
    state = s.state()
    assert state["terminal"] == "handed-back" and state["decisions"][-1]["kind"] == "fix-surface-unknown"
    [row] = _journal_rows(s.dir, HAND_BACK)
    assert row["cmd"] == "next" and row["round"] == 1 and row["attempt"] == 0, row
    assert row["phase"] in (RD.P_AUDITS, RD.P_SCOPED, RD.P_PANEL), row
    assert not _journal_rows(s.dir, "orders-emitted")
    assert _manifests(s.dir) == []
    second = s.next(first=False)
    assert second["action"] == RD.P_TERMINAL and second["payload"]["verdict"] == "handed-back", second
    assert len(_journal_rows(s.dir, HAND_BACK)) == 1 and _manifests(s.dir) == []


# --- T5: the control — a session that is not handed back emits what it always emitted ---------------------------------

def test_t5_a_fresh_session_with_no_earlier_record_emits_the_panel(tmp_path, monkeypatch):
    # axis: I3 control — no earlier record, no hand-back row, the round-1 panel order
    s = TS.Session(tmp_path, monkeypatch, earlier=None)
    first = s.next()
    assert first["action"] == RD.P_PANEL and first["round"] == 1, first
    assert not _journal_rows(s.dir, HAND_BACK) and not s.state().get("terminal")
    assert _journal_rows(s.dir, "orders-emitted")


def test_t5_a_fresh_session_with_a_plain_carried_row_emits_the_carried_audit(tmp_path, monkeypatch):
    # axis: I3 control — a carried row with no runs is audited first, no hand-back row
    s = CF._session(tmp_path, monkeypatch, [CF._finding(27)])
    first = s.next()
    assert first["action"] == RD.P_AUDITS and first["round"] == 1, first
    assert not _journal_rows(s.dir, HAND_BACK) and not s.state().get("terminal")
    assert _journal_rows(s.dir, "orders-emitted")


# --- T6: a 0.53.0 record loads unchanged -------------------------------------------------------------------------------

def test_t6_a_0_53_0_record_with_a_recorded_change_reason_loads_unchanged_and_the_session_goes_on(tmp_path, monkeypatch):
    # axis: I5 — no record format change: the file is read byte-for-byte as before and the carried row keeps its runs
    s = TS.Session(tmp_path, monkeypatch, first=CF.FIRST, change=CF.FIXES_LINE_27, earlier=None)
    s.cfg["headSha"] = s.head
    run = _record_run()
    record = {"ok": True, "status": "reviewed",
              "finalCommit": {"sha": s.reviewed, "source": "GitHub PR"},
              "reviewers": s.record["reviewers"], "laneBasis": s.record["laneBasis"],
              "findings": [{"id": "F-1", "title": "the edited value is wrong", "severity": "Important",
                            "file": CF.SHARED, "line": 27, "consequence": TRD._CONSEQUENCE, "tradeoff": False,
                            SC.FINDING_KEY_FIELD: "rr1:" + "2" * 32, "breakItRuns": [run]}]}
    supplied = tmp_path / "supplied-record.json"
    supplied.write_bytes(json.dumps(record, sort_keys=True).encode("utf-8"))
    before = supplied.read_bytes()
    # the flag the CLI parser takes, and the overrides the CLI builds from it (`_dispatch` makes this very call)
    args = RD.build_parser().parse_args(["next", "--session-dir", s.dir, "--earlier-findings", str(supplied)])
    assert args.earlier_findings == str(supplied)
    overrides = RD._earlier_findings_overrides(args.session_dir, args.earlier_findings)
    answer = RD.cmd_next(s.dir, dict(s.cfg, **overrides))
    assert answer["ok"] is True and answer["action"] == RD.P_SCOPED, answer
    assert supplied.read_bytes() == before
    canonical = os.path.join(s.dir, "earlier-findings.json")
    _payload, supplied_entries, supplied_reason = RD.repeat_marks.read_file(str(supplied))
    _payload, canonical_entries, canonical_reason = RD.repeat_marks.read_file(canonical)
    assert supplied_reason is None and canonical_reason is None
    assert len(supplied_entries) == 1 and canonical_entries == supplied_entries
    state = s.state()
    [carried] = state["config"]["returningCarried"]
    assert carried[RD.break_it.RUNS_FIELD] == [run] and carried[RD.break_it.RUNS_FIELD][0]["changedWhy"] == WHY
    assert not _journal_rows(s.dir, HAND_BACK) and not state.get("terminal")
