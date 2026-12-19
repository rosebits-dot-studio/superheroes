# Bite-proof record: i2690_seeded_rereview

Detector: the carried-history exemption of the saved-session hand-back in `plugins/superheroes/lib/round_driver.py`
(`_carried_history_only`, `_session_changed_why`, their read in `_holds_change_without_kept_original` and in
`_break_it_target_facts`), the store census of `_holds_change_without_kept_original`, and the pre-dispatch hand-back that
`_cmd_next_locked` runs on a fresh state. Guarding tests: `plugins/superheroes/lib/tests/test_seeded_rereview_2690.py`.

Declared guarded-element set (from the order): B1 leg (iii), B2 leg (ii), B3 leg (i), B4 each added store (four
neutralizations), B5 the pre-dispatch call, B6 the I2 read in `_break_it_target_facts`, B7 the exemption as a whole. B6 reads
the helper twice in `_break_it_target_facts` (the `reviewer` choice and `why`), so it was proven as two neutralizations,
B6a and B6b. No equivalence class is used. Each element has its own neutralization and its own red.

How each run was made. Every neutralization is one targeted `Edit` of `round_driver.py` (a one-line change, quoted below);
the restore is the inverse `Edit`, and the restored lines are quoted back from a `grep` of the file after the last
restore. The detector tests were never edited between a red and its green. Command for every red:
`timeout 600 scripts/pinned-python -B -X pycache_prefix=/tmp/superheroes-pyc-2690 -m pytest plugins/superheroes/lib/tests/test_seeded_rereview_2690.py -k "<expr>" -q -p no:cacheprovider --basetemp=/tmp/superheroes-bt-2690-<n>`.
Disclosure: the reds select by a `-k` expression, not by exact node id (the rubric prefers node ids). Each red below names
the node(s) it ran, and every one failed, so none of the selections was empty. The greens are batched: after the last
restore the new file and its three sibling files ran once (run 13) and `test_round_driver.py -k "generation or
previous_release"` ran once (run 14). Those two runs are the raw green of every entry. The `UV_NATIVE_TLS` deprecation
warning line that opens each run is left out of every capture below. Nothing here is a secret, token, private URL or
personal detail; the only paths are pytest temp directories.

## B1 — leg (iii): a round record entry for the key, in any round, is this session's own change

- Guarded element and axis: `round_driver.py:9257` (the `if (isinstance(run, dict) and run.get("findingKey") == key ...`
  test inside `_carried_history_only`). Axis: a change reason recorded in this session (a `breakItRuns` entry for the key
  with a non-blank `changedWhy`, in any round) is never carried history, so the session is handed back as before.
- Neutralization: `if (isinstance(run, dict) and run.get("findingKey") == key` became
  `if (False and isinstance(run, dict) and run.get("findingKey") == key`.
- Guarding test: `test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions[1]` and `[2]`
  (`-k "test_t2_b_an_in_session_round_entry"`, run 2).
- Raw red:

```
FF                                                                       [100%]
=================================== FAILURES ===================================
_ test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions[1] _

round_key = '1'

    @pytest.mark.parametrize("round_key", ["1", "2"])
    def test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions(round_key):
        # axis: leg (iii) — a round record entry for the key with a changedWhy, in any round, is this session's own change
        rounds = {"1": {}, "2": {}}
        rounds[round_key] = {"breakItRuns": [{"findingKey": KEY, "changedWhy": "the draft missed an import"}]}
        state = _state(carried=[_writer_shaped(KEY)], rounds=rounds, findings=[_writer_shaped(KEY)])
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f9803d31d00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f9803d31d00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:141: AssertionError
_ test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions[2] _

round_key = '2'

    @pytest.mark.parametrize("round_key", ["1", "2"])
    def test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions(round_key):
        # axis: leg (iii) — a round record entry for the key with a changedWhy, in any round, is this session's own change
        rounds = {"1": {}, "2": {}}
        rounds[round_key] = {"breakItRuns": [{"findingKey": KEY, "changedWhy": "the draft missed an import"}]}
        state = _state(carried=[_writer_shaped(KEY)], rounds=rounds, findings=[_writer_shaped(KEY)])
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f9803d31d00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f9803d31d00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:141: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions[1]
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_b_an_in_session_round_entry_for_the_key_makes_the_change_reason_this_sessions[2]
2 failed, 18 deselected in 2.36s
```

- Restore: inverse edit, `if (False and isinstance(run, dict) ...` back to `if (isinstance(run, dict) ...`.
- Restore receipt (the restored line, read back by `grep`, `round_driver.py:9257`):

```
            if (isinstance(run, dict) and run.get("findingKey") == key
```

- Raw green: runs 13 and 14 (below).

## B2 — leg (ii): a carried row that holds a test block is not the record writer's shape

- Guarded element and axis: `round_driver.py:9251` (`if break_it.carried_block(row)[0] is not None: return False`).
  Axis: a carried row that itself holds a test block, a change reason and no original is not carried history, so it keeps
  today's hand-back.
- Neutralization: `if break_it.carried_block(row)[0] is not None:` became
  `if False and break_it.carried_block(row)[0] is not None:`.
- Guarding test: `test_t2_e_a_carried_row_that_holds_a_test_block_is_not_carried_history` (`-k "test_t2_e_a_carried_row"`, run 3).
- Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
____ test_t2_e_a_carried_row_that_holds_a_test_block_is_not_carried_history ____

    def test_t2_e_a_carried_row_that_holds_a_test_block_is_not_carried_history():
        # axis: leg (ii) — a carried row with a test block, a change reason and no original is still handed back
        row = _changed(KEY)
        assert RD.break_it.carried_block(row)[0] is not None and RD.REVIEWER_TEST_FIELD not in row
        state = _state(carried=[row], findings=[copy.deepcopy(row)])
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f318f659d00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f318f659d00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:174: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_e_a_carried_row_that_holds_a_test_block_is_not_carried_history
1 failed, 19 deselected in 2.47s
```

- Restore: inverse edit, `if False and break_it.carried_block(row)[0] ...` back to `if break_it.carried_block(row)[0] ...`.
- Restore receipt (`round_driver.py:9251`):

```
    if break_it.carried_block(row)[0] is not None:
```

- Raw green: runs 13 and 14 (below).

## B3 — leg (i): the finding's key must be the key of a carried row

- Guarded element and axis: `round_driver.py:9248` (`if row is None: return False`, the row looked up by the finding's
  identity key in `config["returningCarried"]`). Axis: only a finding whose key a carried row holds can read its change
  reason as carried history; a finding no carried row names, or one a carried row of another key sits beside, is counted.
- Neutralization: `if row is None:` became `if False and row is None:` (so any finding counts as carried).
- Guarding tests: `test_t2_c_a_finding_no_carried_row_names_counts_as_before` and
  `test_t2_d_a_carried_row_under_another_key_does_not_exempt_the_finding`
  (`-k "test_t2_c_a_finding or test_t2_d_a_carried_row"`, run 4).
- Raw red:

```
FF                                                                       [100%]
=================================== FAILURES ===================================
__________ test_t2_c_a_finding_no_carried_row_names_counts_as_before ___________

    def test_t2_c_a_finding_no_carried_row_names_counts_as_before():
        # axis: leg (i) — a non-carried finding with a change reason and no original is handed back, as it always was
        state = _state(findings=[_writer_shaped(OTHER_KEY)])
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f2c7407dd00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f2c7407dd00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:158: AssertionError
____ test_t2_d_a_carried_row_under_another_key_does_not_exempt_the_finding _____

    def test_t2_d_a_carried_row_under_another_key_does_not_exempt_the_finding():
        # axis: leg (i) — the finding's key must be the carried row's key
        state = _state(carried=[_writer_shaped(KEY)], findings=[_writer_shaped(OTHER_KEY)])
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f2c7407dd00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f2c7407dd00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:165: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_c_a_finding_no_carried_row_names_counts_as_before
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_d_a_carried_row_under_another_key_does_not_exempt_the_finding
2 failed, 18 deselected in 2.28s
```

- Restore: inverse edit, `if False and row is None:` back to `if row is None:`.
- Restore receipt (`round_driver.py:9248`):

```
    if row is None:
```

- Raw green: runs 13 and 14 (below).

## B4 — the store census: each added store, separately

Guarded element and axis for all four: the `stores` list of `_holds_change_without_kept_original`
(`round_driver.py:10301-10304`). Axis: every list a later `break-it-change` reads or rewrites is read, so a test change
with no kept original held only in that store still hands the session back. The case for each store holds the
non-carried change shape of T2(c) in that store alone (the same state with no such row in the store reads False first).
Guarding test: `test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[<store>]`.

### B4a — `_fixBatch`

- Neutralization: `("findings", "fixBatch", "_fixBatch", "_fixQueue", "_auditTargets",` became
  `("findings", "fixBatch", "_fixQueue", "_auditTargets",`.
- Run 5: `-k "test_t2_f and _fixBatch"`. Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
__ test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_fixBatch] ___

store = '_fixBatch'

    @pytest.mark.parametrize("store", ["_fixBatch", "_fixQueue", "_carriedToVerify", "_carriedAudited"])
    def test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own(store):
        # axis: I4 — every store a break-it-change reads or rewrites counts a non-carried change with no original
        finding = _writer_shaped(OTHER_KEY)
        held = {OTHER_KEY: finding} if store == "_carriedAudited" else [finding]
        assert RD._holds_change_without_kept_original(_state(carried=[_writer_shaped(KEY)])) is False
        state = _state(carried=[_writer_shaped(KEY)], **{store: held})
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f5aec5c5d00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f5aec5c5d00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:185: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_fixBatch]
1 failed, 19 deselected in 2.42s
```

- Restore: inverse edit (the `"_fixBatch", ` put back).

### B4b — `_fixQueue`

- Neutralization: `("findings", "fixBatch", "_fixBatch", "_fixQueue", "_auditTargets",` became
  `("findings", "fixBatch", "_fixBatch", "_auditTargets",`.
- Run 6: `-k "test_t2_f and _fixQueue"`. Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
__ test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_fixQueue] ___

store = '_fixQueue'

    @pytest.mark.parametrize("store", ["_fixBatch", "_fixQueue", "_carriedToVerify", "_carriedAudited"])
    def test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own(store):
        # axis: I4 — every store a break-it-change reads or rewrites counts a non-carried change with no original
        finding = _writer_shaped(OTHER_KEY)
        held = {OTHER_KEY: finding} if store == "_carriedAudited" else [finding]
        assert RD._holds_change_without_kept_original(_state(carried=[_writer_shaped(KEY)])) is False
        state = _state(carried=[_writer_shaped(KEY)], **{store: held})
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f3f51671d00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f3f51671d00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:185: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_fixQueue]
1 failed, 19 deselected in 2.65s
```

- Restore: inverse edit (the `"_fixQueue", ` put back).

### B4c — `_carriedToVerify`

- Neutralization: `"_toVerify", "_carriedToVerify")]` became `"_toVerify")]`.
- Run 7: `-k "test_t2_f and _carriedToVerify"`. Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_carriedToVerify] _

store = '_carriedToVerify'

    @pytest.mark.parametrize("store", ["_fixBatch", "_fixQueue", "_carriedToVerify", "_carriedAudited"])
    def test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own(store):
        # axis: I4 — every store a break-it-change reads or rewrites counts a non-carried change with no original
        finding = _writer_shaped(OTHER_KEY)
        held = {OTHER_KEY: finding} if store == "_carriedAudited" else [finding]
        assert RD._holds_change_without_kept_original(_state(carried=[_writer_shaped(KEY)])) is False
        state = _state(carried=[_writer_shaped(KEY)], **{store: held})
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7f1049409d00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7f1049409d00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:185: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_carriedToVerify]
1 failed, 19 deselected in 2.75s
```

- Restore: inverse edit (the `, "_carriedToVerify"` put back).

### B4d — the values of `_carriedAudited`

- Neutralization: `stores.append(list(audited.values()) if isinstance(audited, dict) else None)` became `stores.append(None)`.
- Run 8: `-k "test_t2_f and _carriedAudited"`. Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_carriedAudited] _

store = '_carriedAudited'

    @pytest.mark.parametrize("store", ["_fixBatch", "_fixQueue", "_carriedToVerify", "_carriedAudited"])
    def test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own(store):
        # axis: I4 — every store a break-it-change reads or rewrites counts a non-carried change with no original
        finding = _writer_shaped(OTHER_KEY)
        held = {OTHER_KEY: finding} if store == "_carriedAudited" else [finding]
        assert RD._holds_change_without_kept_original(_state(carried=[_writer_shaped(KEY)])) is False
        state = _state(carried=[_writer_shaped(KEY)], **{store: held})
>       assert RD._holds_change_without_kept_original(state) is True
E       AssertionError: assert False is True
E        +  where False = <function _holds_change_without_kept_original at 0x7fa4e002dd00>({'schemaVersion': 5, 'sessionGeneration': 7, 'config': {'leg': 'code', 'panel': False, 'code': True, 'vendors': ['claude', 'codex'], ...}, 'round': 1, ...})
E        +    where <function _holds_change_without_kept_original at 0x7fa4e002dd00> = RD._holds_change_without_kept_original

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:185: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t2_f_each_store_a_test_change_rewrites_is_read_on_its_own[_carriedAudited]
1 failed, 19 deselected in 2.44s
```

- Restore: inverse edit (the `list(audited.values()) if isinstance(audited, dict) else None` put back).

Restore receipt for B4a–B4d (the restored lines, read back by `grep`, `round_driver.py:10301-10304`):

```
    stores = [state.get(key) for key in ("findings", "fixBatch", "_fixBatch", "_fixQueue", "_auditTargets",
                                         "_toVerify", "_carriedToVerify")]
    audited = state.get("_carriedAudited")
    stores.append(list(audited.values()) if isinstance(audited, dict) else None)
```

Raw green for B4a–B4d: runs 13 and 14 (below).

## B5 — the pre-dispatch hand-back in `_cmd_next_locked`

- Guarded element and axis: `round_driver.py:13050` (`if _finish_saved_previous_release(state):` on the fresh-state path,
  before the pending / `_advance` code). Axis: a fresh session the driver would hand back is handed back at its first
  `next`, before any order goes out (no order, no manifest, one `previous-release-hand-back` journal row).
- Neutralization: `if _finish_saved_previous_release(state):` became `if False and _finish_saved_previous_release(state):`.
- Guarding test: `test_t4_a_fresh_session_the_driver_would_hand_back_is_handed_back_at_its_first_next`
  (`-k "test_t4"`, run 9). The red also shows the base behaviour: the first `next` emits `dispatch-audits`.
- Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_t4_a_fresh_session_the_driver_would_hand_back_is_handed_back_at_its_first_next _

tmp_path = PosixPath('/tmp/superheroes-bt-2690-9/test_t4_a_fresh_session_the_dr0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f35faede450>

    def test_t4_a_fresh_session_the_driver_would_hand_back_is_handed_back_at_its_first_next(tmp_path, monkeypatch):
        # axis: I3 — the pre-dispatch hand-back: no order, no manifest, one journal row, and the terminal re-emits
        finding = CF._finding(27, tradeoff=False, suggestion=CF.BREAK_IT_BLOCK, breakItRuns=[_record_run()])
        assert RD.break_it.carried_block(finding)[0] is not None and RD.REVIEWER_TEST_FIELD not in finding
        s = CF._session(tmp_path, monkeypatch, [finding])
        first = s.next()
>       assert first["action"] == RD.P_TERMINAL and first["payload"]["verdict"] == "handed-back", first
E       AssertionError: {'ok': True, 'action': 'dispatch-audits', 'round': 1, 'phase': 'dispatch-audits', ...}
E       assert ('dispatch-audits' == 'terminal'
E         
E         - terminal
E         + dispatch-audits)

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:229: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t4_a_fresh_session_the_driver_would_hand_back_is_handed_back_at_its_first_next
1 failed, 19 deselected in 2.54s
```

- Restore: inverse edit, `if False and _finish_saved_previous_release(state):` back to `if _finish_saved_previous_release(state):`.
- Restore receipt (`round_driver.py:13050`):

```
        if _finish_saved_previous_release(state):
```

- Raw green: runs 13 and 14 (below).

## B6a — I2 in `_break_it_target_facts`: the `reviewer` choice

- Guarded element and axis: `round_driver.py:9357` (`elif _session_changed_why(state, finding) is not None:`). Axis: a
  test a reviewer attaches in this session to a carried finding is that finding's baseline (`reviewer = current`); a change
  reason carried in from the record does not strip the baseline.
- Neutralization: `elif _session_changed_why(state, finding) is not None:` became `elif _changed_why(finding) is not None:`.
- Guarding test: `test_t3_a_test_a_reviewer_attaches_to_a_carried_finding_here_is_its_baseline`
  (`-k "test_t3 or test_t2_a"`, run 11; the second selected test, T2(a), passed and is unrelated to this site).
- Raw red:

```
.F                                                                       [100%]
=================================== FAILURES ===================================
_ test_t3_a_test_a_reviewer_attaches_to_a_carried_finding_here_is_its_baseline _

tmp_path = PosixPath('/tmp/superheroes-bt-2690-11/test_t3_a_test_a_reviewer_atta0')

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
>       assert facts["reviewerTest"] == C10.ROLE_TEST and facts["match"] == "same", facts
E       AssertionError: {'path': 'tests/test_charge.py', 'reviewerTest': None, 'committedTest': 'def test_charge():
E             assert charge(2) == 2
E         ', 'changedWhy': None, ...}
E       assert (None == 'def test_charge():\n    assert charge(2) == 2\n')
E        +  where 'def test_charge():\n    assert charge(2) == 2\n' = C10.ROLE_TEST

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:208: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t3_a_test_a_reviewer_attaches_to_a_carried_finding_here_is_its_baseline
1 failed, 1 passed, 18 deselected in 2.10s
```

- Restore: inverse edit, `elif _changed_why(finding) is not None:` back to `elif _session_changed_why(state, finding) is not None:`.
- Restore receipt (`round_driver.py:9357`):

```
    elif _session_changed_why(state, finding) is not None:
```

- Raw green: runs 13 and 14 (below).

## B6b — I2 in `_break_it_target_facts`: the `why` read

- Guarded element and axis: `round_driver.py:9371` (`why = _session_changed_why(state, finding)`). Axis: the facts report
  the session's own change reason only, so a reason carried in from the record is not shown to the auditor as the build
  session's explanation of this session's test.
- Neutralization: `why = _session_changed_why(state, finding)` became `why = _changed_why(finding)`.
- Guarding test: the same T3 test (`-k "test_t3"`, run 12), at its `facts["changedWhy"] is None` assertion.
- Raw red:

```
F                                                                        [100%]
=================================== FAILURES ===================================
_ test_t3_a_test_a_reviewer_attaches_to_a_carried_finding_here_is_its_baseline _

tmp_path = PosixPath('/tmp/superheroes-bt-2690-12/test_t3_a_test_a_reviewer_atta0')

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
>       assert facts["changedWhy"] is None, facts
E       AssertionError: {'path': 'tests/test_charge.py', 'reviewerTest': 'def test_charge():
E             assert charge(2) == 2
E         ', 'committedTest': 'def test_charge():
E             assert charge(2) == 2
E         ', 'changedWhy': 'the first draft was missing an import', ...}
E       assert 'the first draft was missing an import' is None

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:209: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t3_a_test_a_reviewer_attaches_to_a_carried_finding_here_is_its_baseline
1 failed, 19 deselected in 2.09s
```

- Restore: inverse edit, `why = _changed_why(finding)` back to `why = _session_changed_why(state, finding)`.
- Restore receipt (`round_driver.py:9371`):

```
    why = _session_changed_why(state, finding)
```

- Raw green: runs 13 and 14 (below).

## B7 — the exemption as a whole (the field fix)

- Guarded element and axis: `round_driver.py:10309`, the read of the change reason in `_holds_change_without_kept_original`.
  Axis: a carried finding whose record shows a run with a `changedWhy` and no kept original (the record writer's shape) is
  carried history, so the session runs past its first step instead of being handed back.
- Neutralization: `if (isinstance(finding, dict) and _session_changed_why(state, finding) is not None` became
  `if (isinstance(finding, dict) and _changed_why(finding) is not None` (the exemption ignored).
- Guarding test: `test_t1_a_writer_shaped_carried_finding_with_a_recorded_change_reason_runs_to_a_real_terminal[changed]`
  and `[full]` (`-k "test_t1"`, run 10). With the exemption ignored, the pre-dispatch check (B5's call) now hands the
  session back at the first `next`, so the first answer is the terminal and the test's first-step assertion fails.
- Raw red:

```
FF                                                                       [100%]
=================================== FAILURES ===================================
_ test_t1_a_writer_shaped_carried_finding_with_a_recorded_change_reason_runs_to_a_real_terminal[changed] _

tmp_path = PosixPath('/tmp/superheroes-bt-2690-10/test_t1_a_writer_shaped_carrie0')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f7f1d4cacf0>
record = None, first_action = 'dispatch-scoped-finder'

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
>       assert seen[0] == (first_action, 1), seen
E       AssertionError: [('terminal', 1)]
E       assert ('terminal', 1) == ('dispatch-scoped-finder', 1)
E         
E         At index 0 diff: 'terminal' != 'dispatch-scoped-finder'
E         Use -v to get more diff

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:111: AssertionError
_ test_t1_a_writer_shaped_carried_finding_with_a_recorded_change_reason_runs_to_a_real_terminal[full] _

tmp_path = PosixPath('/tmp/superheroes-bt-2690-10/test_t1_a_writer_shaped_carrie1')
monkeypatch = <_pytest.monkeypatch.MonkeyPatch object at 0x7f7f1d4c8f50>
record = {'abandoned': {'reason': 'the loop was closed before it ended'}}
first_action = 'dispatch-panel'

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
>       assert seen[0] == (first_action, 1), seen
E       AssertionError: [('terminal', 1)]
E       assert ('terminal', 1) == ('dispatch-panel', 1)
E         
E         At index 0 diff: 'terminal' != 'dispatch-panel'
E         Use -v to get more diff

/home/user/superheroes/.claude/worktrees/b2690/plugins/superheroes/lib/tests/test_seeded_rereview_2690.py:111: AssertionError
=========================== short test summary info ============================
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t1_a_writer_shaped_carried_finding_with_a_recorded_change_reason_runs_to_a_real_terminal[changed]
FAILED plugins/superheroes/lib/tests/test_seeded_rereview_2690.py::test_t1_a_writer_shaped_carried_finding_with_a_recorded_change_reason_runs_to_a_real_terminal[full]
2 failed, 18 deselected in 2.44s
```

- Restore: inverse edit, `_changed_why(finding) is not None` back to `_session_changed_why(state, finding) is not None`.
- Restore receipt (`round_driver.py:10309`):

```
            if (isinstance(finding, dict) and _session_changed_why(state, finding) is not None
```

- Raw green: runs 13 and 14 (below).

## Raw green (batched, after the last restore, on the final tree)

After the last restore, a `grep` of `round_driver.py` for `False and `, `stores.append(None)` and `_changed_why(finding)`
found no neutralization left (the only `_changed_why(finding)` is the helper's own `else` arm at line 9266).
`git status --porcelain` over the touched path after the restores printed ` M plugins/superheroes/lib/round_driver.py`
(the diff of the change itself) and the new test file as untracked.

Run 13 (the new file and its three sibling files):

```
........................................................................ [ 61%]
..............................................                           [100%]
118 passed in 27.07s
```

Run 14 (`test_round_driver.py -k "generation or previous_release"`):

```
...............                                                          [100%]
15 passed, 417 deselected in 3.10s
```

## Not covered by a dedicated neutralization

- The `isinstance(carried, list)` and `key` guards of the row lookup in `_carried_history_only`, and the
  `isinstance(rounds, dict)` / `isinstance(record, dict)` / `isinstance(run, dict)` shape guards: no dedicated red run.
  They fail closed (a malformed shape reads "not history", which hands back as before); the nearest guards are T2(c) and
  T2(d).
- The blank-`changedWhy` and other-key controls of T2(b) (`test_t2_b_an_entry_with_no_reason_or_for_another_key_leaves_the_history_alone`)
  guard the `.strip()` and the key equality in leg (iii); they have no dedicated red run here.
- T5 and T6 are controls (the unchanged first order, the unchanged record read); they have no neutralization and are not
  claimed as detectors of the change.
