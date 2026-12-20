"""A fix-step test rewrite must leave a returning review able to resume."""

import test_break_it_change_fix_step_2460 as fix_step
from test_break_it_change_fix_step_2460 import _pinned_git  # noqa: F401 (autouse: isolate fixture git config)


RD = fix_step.RD


def test_fix_step_rewrite_keeps_a_carried_finding_in_review(tmp_path):
    # axis: writing a new test version cannot turn earlier-record runs on a verifier snapshot into local changes
    fixture = fix_step.A.Fixture(tmp_path)
    session_dir = str(fixture.session)
    fix_step._at_fix_step(fixture, RD.P_VERIFIERS)
    state = fix_step._state(session_dir)
    [staged] = state['_toVerify']
    key = RD._finding_identity_key(staged)
    key_field = RD.session_contract.FINDING_KEY_FIELD
    runs_field = RD.break_it.RUNS_FIELD
    historical_run = RD.break_it.record_run(
        dict(staged[RD.break_it.RUN_FIELD], head=fixture.base),
        changed_why='the earlier review changed its fixture',
    )
    carried = {field: staged[field] for field in ('title', 'file', 'line', key_field)}
    carried[runs_field] = [historical_run]
    state['config']['returningCarried'] = [carried]
    [ledger_row] = [row for row in state[RD.session_contract.DISPOSITION_LEDGER_KEY]
                    if RD._finding_identity_key(row) == key]
    for row in (staged, ledger_row):
        row[runs_field] = [historical_run, *row[runs_field]]
    RD.save_state(session_dir, state)

    first_fix = fix_step._at_fix_step(fixture)
    changed_file = tmp_path / 'changed_test.py'
    changed_file.write_text(fix_step.A._TEST_PASSING, encoding='utf-8')
    changed = RD.cmd_break_it_change(session_dir, key, str(changed_file), 'adjust the reattached assertion')
    assert changed['ok'], changed

    resumed = RD.cmd_next(session_dir)
    assert resumed['ok'] and resumed['action'] == RD.P_APPLY_FIXES, resumed
    assert resumed['attempt'] > first_fix['attempt'], resumed
