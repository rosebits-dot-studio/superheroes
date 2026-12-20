# Bite-proof record: i2692_no_sweep

The "no repository sweep" review setting: the sweep trigger, the outside list, the session writer, the record parts and
the sweep-candidates read. The detector is `plugins/superheroes/lib/tests/test_review_no_sweep_2692.py`, run unedited
for every entry. Every red and green below is the console output of one run of

    scripts/pinned-python -B -X pycache_prefix=/tmp/claude-0/s/973192219153/pyc-B -m pytest <exact node ids> -q -n 4 --tb=line --junitxml=<capture>

(G6 used `--tb=short`). The junit captures are in `/tmp/claude-0/s/973192219153/captures-B/` as `G<n>-red.xml` and
`G<n>-green.xml` (outside the repository; the decisive lines are quoted here). Nothing in these captures is a secret, token or
private URL; no redaction was applied. The `UV_NATIVE_TLS` deprecation warning line that `scripts/pinned-python` prints first,
and the `bringing up nodes...` lines, are left out below; nothing else is cut.

The guarded-element set is the one the order declared, G1 to G6. Each neutralization is one targeted edit made with the file
edit tool, and each restore is the inverse edit; the target string occurred exactly once each time (the edit tool refuses
otherwise).

Node ids below are `plugins/superheroes/lib/tests/test_review_no_sweep_2692.py::<name>`.

## G1. The `off` branch in `_begin_sweep` (`round_driver.py`)

- **Axis:** with the project's no-sweep setting on (read from the session's pin), the round-1 sweep stages nothing: no
  searcher cell and no file list is read, every qualifying row is recorded `off-by-setting` with its severity and one-line description.
- **Neutralization:** `    off = calibration_pin.review_setting(state.get("calibrationPin"), calibration_pin.NO_SWEEP)` became `    off = False`.
- **Red nodes:** `test_t2_on_every_qualifying_row_is_recorded_off_by_setting_and_no_sweep_is_staged`,
  `test_t4_on_neither_the_searcher_cell_nor_the_file_list_is_read`,
  `test_t3_on_a_mix_of_rows_gives_each_its_own_reason`,
  `test_t2_a_critical_and_an_important_row_each_become_a_candidate_with_its_own_severity`.
- **Raw red:**

```
FFFF                                                                     [100%]
E   AssertionError: the sweep's searcher cell or file list was read with the no-sweep setting on
test_review_no_sweep_2692.py:183: AssertionError: the sweep's searcher cell or file list was read with the no-sweep setting on
E   KeyError: 'notRun'
test_review_no_sweep_2692.py:106: KeyError: 'notRun'
E   KeyError: 'notRun'
test_review_no_sweep_2692.py:166: KeyError: 'notRun'
E   AssertionError: assert ('dispatch-sweep' != 'dispatch-sweep')
     +  where 'dispatch-sweep' = RD.P_SWEEP
test_c4_sweep.py:167: AssertionError: assert ('dispatch-sweep' != 'dispatch-sweep')
FAILED ...::test_t4_on_neither_the_searcher_cell_nor_the_file_list_is_read
FAILED ...::test_t2_a_critical_and_an_important_row_each_become_a_candidate_with_its_own_severity
FAILED ...::test_t3_on_a_mix_of_rows_gives_each_its_own_reason
FAILED ...::test_t2_on_every_qualifying_row_is_recorded_off_by_setting_and_no_sweep_is_staged
4 failed in 2.80s
```

  The red is on the claimed axis: the session reached `dispatch-sweep` and read the searcher cell with the setting on.
- **Restore:** the inverse edit (`    off = False` back to the `review_setting` call).
- **Restore receipt:** `grep` of `    off = ` in `round_driver.py` after the restore returns
  `5196:    off = calibration_pin.review_setting(state.get("calibrationPin"), calibration_pin.NO_SWEEP)`.
- **Raw green:**

```
....                                                                     [100%]
4 passed in 2.39s
```

## G2. The `_record_outside` skip (`round_driver.py`)

- **Axis:** with the no-sweep setting on, an outside-scope drop is taken out of the returned drops, is counted in
  `_outsideNotListed`, and is never added to `outsideThisPR` or `_outsideRounds`.
- **Neutralization:** `    not_listed = calibration_pin.review_setting(state.get("calibrationPin"), calibration_pin.NO_SWEEP)` became `    not_listed = False`.
- **Red nodes:** `test_t5_record_outside_on_counts_and_lists_nothing`, `test_t5_a_malformed_count_is_replaced_never_trusted`.
- **Raw red:**

```
FF                                                                       [100%]
E   AssertionError: assert 'two' == 1
test_review_no_sweep_2692.py:226: AssertionError: assert 'two' == 1
E   AssertionError: assert ('outsideThisPR' not in {'round': 1, 'calibrationPin': {'reviewSettings': {'noSweep': True}}, 'outsideThisPR': [{'source': {'kind': 'reviewer'...ounds': [{'title': 'a', 'file': 'a.py', 'line': 3, 'round': 1}, {'title': 'b', 'file': 'a.py', 'line': 4, 'round': 1}]})
test_review_no_sweep_2692.py:217: AssertionError: ...
FAILED ...::test_t5_a_malformed_count_is_replaced_never_trusted
FAILED ...::test_t5_record_outside_on_counts_and_lists_nothing
2 failed in 1.09s
```

- **Restore:** the inverse edit (`    not_listed = False` back to the `review_setting` call).
- **Restore receipt:** the restored line reads `    not_listed = calibration_pin.review_setting(state.get("calibrationPin"), calibration_pin.NO_SWEEP)` (the edit tool echoed it back above `for drop in drops or []:`).
- **Raw green:**

```
..                                                                       [100%]
2 passed in 1.08s
```

## G3. The writer's outside-list skip (`review_record_session.py`)

- **Axis:** with the no-sweep setting on the account carries no `outsideThisPR`, neither the state's own list nor recovered or swept hits merged in.
  One switch (`outside_listed`) gates both places, so one neutralization covers the element.
- **Neutralization:** `    outside_listed = not no_sweep` became `    outside_listed = True`.
- **Red nodes:** `test_t8_on_the_account_carries_candidates_and_settings_and_no_outside_list`,
  `test_t8_on_the_state_s_own_outside_list_is_not_carried_either`,
  `test_t8_the_written_record_shows_the_heading_and_the_candidates_and_no_outside_list`.
- **Raw red:**

```
FFF                                                                      [100%]
E   AssertionError: assert ('outsideThisPR' not in {'schema': 'review-account/1', 'pr': 7, 'repo': None, 'lane': 'full', ...})
test_review_no_sweep_2692.py:404: AssertionError
E   AssertionError: assert 'outsideThisPR' not in {'schema': 'review-account/1', 'pr': 7, 'repo': None, 'lane': 'full', ...}
test_review_no_sweep_2692.py:349: AssertionError
E   AssertionError: assert 'Outside this PR (' not in '<!-- superh...\n</details>'
      'Outside this PR (' is contained here:
        nt · open
        Outside this PR (2)
        - O-1 z.py:1 · Z (from code-reviewer)
        - O-2 o.py:3 · outside copy (from sweep S-1 by searchers)
test_review_no_sweep_2692.py:415: AssertionError
FAILED ...::test_t8_on_the_state_s_own_outside_list_is_not_carried_either
FAILED ...::test_t8_on_the_account_carries_candidates_and_settings_and_no_outside_list
FAILED ...::test_t8_the_written_record_shows_the_heading_and_the_candidates_and_no_outside_list
3 failed in 0.82s
```

- **Restore:** the inverse edit (`    outside_listed = True` back to `    outside_listed = not no_sweep`).
- **Restore receipt:** the restored line `    outside_listed = not no_sweep` (the edit tool echoed the surrounding lines 1638 to 1644 unchanged).
- **Raw green:**

```
...                                                                      [100%]
3 passed in 0.86s
```

## G4. The omit-when-absent copy of the two keys (`review_record.py`, `_ROUND_PARTS`)

- **Axis:** a part shows in the record exactly when the account carries it; with the keys dropped from the copy the record carries neither part and renders no heading.
- **Neutralization:** `"provenCopies",\n                "reviewSettings", "sweepCandidates")` became `"provenCopies")`.
- **Red nodes:** `test_t7_record_on_carries_both_parts_and_renders_the_heading`,
  `test_t7_the_compact_levels_show_only_the_heading_line_with_its_count`,
  `test_t8_the_written_record_shows_the_heading_and_the_candidates_and_no_outside_list`.
- **Raw red:**

```
FFF                                                                      [100%]
E   KeyError: 'reviewSettings'
test_review_no_sweep_2692.py:272: KeyError: 'reviewSettings'
E   AssertionError: assert 'Sweep not run (off by setting) (2) (listed in the full record).' in '**Review record: reviewed.** Checked: Reviewers that ran: 1 reviewer (listed in the full record). Left: nothing.\nNot...record); findings: reported by the session; calibration read: unmeasured\nTest lens: no test-role reviewer was listed.'
test_review_no_sweep_2692.py:285: AssertionError
E   assert ('Sweep not run (off by setting) (1)' in '<!-- superheroes:review-record -->\n**Review record: not reviewed.** Checked: Reviewers that ran: code-reviewer (roun... so this record cannot read reviewed"],...```\n</details>')
test_review_no_sweep_2692.py:414: assert (...)
FAILED ...::test_t7_record_on_carries_both_parts_and_renders_the_heading
FAILED ...::test_t7_the_compact_levels_show_only_the_heading_line_with_its_count
FAILED ...::test_t8_the_written_record_shows_the_heading_and_the_candidates_and_no_outside_list
3 failed in 0.75s
```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored lines (166 to 167 of `review_record.py`):
  `_ROUND_PARTS = ("rerunChecks", "synthesisRounds", "outsideThisPR", "unreadShare", "sliceRecoveries", "provenCopies",` /
  `                "reviewSettings", "sweepCandidates")`.
- **Raw green:**

```
...                                                                      [100%]
3 passed in 0.85s
```

## G5. The `incomplete_results` refusal (`review_record.py`, `_search_prs`)

- **Axis:** a search GitHub marks `incomplete_results: true` on any page is refused `search-incomplete`, never read as the whole list.
- **Neutralization:** `        if got.get("incomplete_results") is True:` became `        if False and got.get("incomplete_results") is True:`.
- **Red nodes:** `test_t9_an_incomplete_search_is_refused`, `test_t9_an_incomplete_later_page_is_refused_too`.
- **Raw red:**

```
FF                                                                       [100%]
E   AssertionError: assert 'review-record-internal-error' == 'search-incomplete'
      - search-incomplete
      + review-record-internal-error
test_review_no_sweep_2692.py:495: AssertionError: ...
E   assert (True is False)
test_review_no_sweep_2692.py:489: assert (True is False)
FAILED ...::test_t9_an_incomplete_later_page_is_refused_too
FAILED ...::test_t9_an_incomplete_search_is_refused
2 failed in 0.79s
```

  The first node's red is on the claimed axis (`ok` came back True for an incomplete search). The second node's red is a wrong
  refusal token (the neutralized read went on to a page with no history reader), which the rubric counts as red.
- **Restore:** the inverse edit.
- **Restore receipt:** the restored line `        if got.get("incomplete_results") is True:` (echoed by the edit tool at 4208 to 4210).
- **Raw green:**

```
..                                                                       [100%]
2 passed in 0.77s
```

## G6. The history read takes every record of a PR, not the latest (`review_record.py`, `sweep_candidates`)

- **Axis:** a candidate an older record holds is still listed when a newer record of the same PR holds none.
- **Neutralization:** `            for rec in got["records"]:` became `            for rec in got["records"][-1:]:`.
- **Red node:** `test_t9_every_record_of_a_pr_is_read_not_only_the_latest_and_a_duplicate_is_listed_once`.
- **Raw red:**

```
F                                                                        [100%]
test_review_no_sweep_2692.py:471: in test_t9_every_record_of_a_pr_is_read_not_only_the_latest_and_a_duplicate_is_listed_once
    assert [(c["pr"], c["id"], c["recordCommit"]) for c in out["candidates"]] == [
E   AssertionError: assert [(6, 'F-3', '...ddddddddddd')] == [(5, 'F-1', '...ddddddddddd')]
E     At index 0 diff: (6, 'F-3', 'dddddddddddddddddddddddddddddddddddddddd') != (5, 'F-1', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa')
E     Right contains 2 more items, first extra item: (6, 'F-3', 'dddddddddddddddddddddddddddddddddddddddd')
FAILED ...::test_t9_every_record_of_a_pr_is_read_not_only_the_latest_and_a_duplicate_is_listed_once
1 failed in 0.76s
```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored line `            for rec in got["records"]:` (echoed by the edit tool at 4242 to 4244).
- **Raw green:**

```
.                                                                        [100%]
1 passed in 0.78s
```

## After the last restore

`git status --porcelain` over the three neutralized files shows each as ` M` (modified by this order's real change, with no
neutralization left): `plugins/superheroes/lib/review_record.py`, `plugins/superheroes/lib/review_record_session.py`,
`plugins/superheroes/lib/round_driver.py`. The final multi-file run after all six restores: `859 passed in 13.74s`.

## G7. Review round 1 fixes: candidate shape, gardening window and identity, one home for the setting names

Applied by the build session at the review loop's round-1 fix step. The guards: `_sweep_candidate_fault` requires the
`file` and `line` keys (null still allowed) and refuses a blank or non-string `findingKey`; `sweep_candidates` skips a
record only when its `sweepCandidates` key is absent (a present null block is unreadable), filters records by their own
`writtenAt` under `--since` (an unreadable `writtenAt` is unreadable), and deduplicates on the record-safe `findingKey`
(else id, file and line); and `review_settings.py` is the one home of the slugs, pin fields, record names and skip reason.

- **Red:** the fixed tests (the two break-it tests the test role attached, `test_i2692_candidate_locations.py` and
  `test_sweep_candidate_nullable_2692.py`, and this change's `test_review_no_sweep_2692.py`) copied alone into a clean
  detached worktree at the unfixed head `062de932`, the code left as it was there:

```
23 failed, 100 passed in 4.28s
```

  The failing nodes cover every guard above: the two break-it tests (5 nodes), `test_t7_a_malformed_sweep_candidate_is_refused_naming_its_path`
  (`file-missing`, `line-missing`, three `findingKey` values), the four window and identity tests of T9, the null-block case
  of `test_t9_a_record_with_a_malformed_candidate_list_is_named_unreadable`, the written-date cases, the T8 account test
  (the carried `findingKey`), and `test_every_module_reads_the_setting_names_from_their_one_home`.
- **Restore:** the probe tree was put back with git (`checkout --` and `clean` of the copied files), status clean.
- **Green:** the same tests with the fix, in the build worktree, inside the scoped run: `1425 passed in 52.74s`.

## G8. Review round 1 fixes: the CI-verify label claims no run

The guard: the `checked` line for the CI-verify setting reads `CI-verify setting on (stored, no effect)` and never says a
verify command ran, which only a round's own verify result and `checked` lines say.

- **Red:** the test role's two break-it tests (`test_i2692_verify_disclosure.py`, `test_review_verify_claim_2692.py`) and
  this change's `test_review_no_sweep_2692.py`, copied alone into a clean detached worktree at `e6f942e5` (before this
  fix): `5 failed, 116 passed in 4.10s`; the failing nodes are the three break-it nodes and the two T8 settings-line tests.
- **Restore:** the probe tree was put back with git, status clean.
- **Green:** the same tests with the fix, inside the scoped run: `1428 passed in 52.51s`.
- **Layer 2 (issue 2696).** With the CI-verify setting's behaviour built, the label reads `CI stands in for the verify
  gate` again (order D reverted); the guard is unchanged: the label names the setting and never says a verify command
  ran, and the same three tests assert it with the new label.

## G9. Review round 2 fixes: a time cutoff, a real writtenAt, one identity across record formats, tests that bite

Applied by the build session at the review loop's round-2 fix step. The guards: `sweep_candidates` takes `--since` as a
date or a `YYYY-MM-DDTHH:MM:SSZ` time and compares each record's `writtenAt` as a parsed time, so a record written
earlier on the cutoff day is left out and a `writtenAt` that is not a real time (day zero, 30 February, hour 25, a date
alone, no zone) is unreadable; it returns `nextSince`, read off the clock before the search, an hour before the read
began; a keyed candidate whose id, file and line an older keyless record held is listed once, whichever record comes
first. Two test-only guards: the one-home check reads every parsed string constant of the five modules, whatever its
quote style, and the default-record test builds twice under a clock that moves at every read, so a comparison that kept
each build's own `writtenAt` fails every time.

- **Red (code guards):** this change's `test_review_no_sweep_2692.py` copied alone into a clean detached worktree at the
  unfixed head `900335f2`, the code left as it was there: `11 failed, 124 passed in 57.52s`. The failing nodes: five
  written-date cases (`day-zero`, `feb-30`, `hour-25`, `date-only`, `no-zone`), both orders of
  `test_t9_a_keyed_copy_of_a_keyless_candidate_is_listed_once`, the same-day time-cutoff test, the next-cutoff test, the
  `2026-02-30` bad-since case, and `test_t9_no_pr_found_is_an_ok_empty_list` (the `nextSince` key).
- **Red (test guards, by mutation in the same probe tree):** the default-record test with its comparison put back to
  `rr.render(again) == body`: `1 failed`; `project_config.py` item 22's slug written as the single-quoted literal
  `'reviewNoSweep'`: `test_every_module_reads_the_setting_names_from_their_one_home` `1 failed`.
- **Restore:** the probe tree was put back with git (`checkout --` of the two mutated files), status clean.
- **Green:** the same tests with the fix, in the build worktree, inside the scoped run: `1445 passed in 50.75s`.

## G10. Review bounded pass: a keyless candidate absorbs one keyed copy only

Applied at the review loop's bounded fix step. The guard: in `sweep_candidates` a keyless candidate stands for one
finding, so it absorbs only the first keyed candidate with its id, file, line and title; a second key at that place is
listed, the absorbed key still counts as seen (a later copy under another display id is not listed again), and a keyed
candidate whose title differs is another finding.

- **Red:** this change's `test_review_no_sweep_2692.py` copied alone into a clean detached worktree at the unfixed head
  `6d3e493c`: `3 failed, 135 passed in 60.67s`; the failing nodes are the three new T9 tests
  (`..._absorbs_one_keyed_copy_and_never_a_second_key`, `..._still_counts_as_seen`, `..._with_another_title_absorbs_no_keyed_candidate`).
- **Restore:** the probe tree was put back with git (`checkout --` of the copied file), status clean.
- **Green:** the same tests with the fix, in the build worktree, inside the scoped run: `1448 passed in 50.48s`.

## Guards with tests but no bite-proof (outside the declared set G1 to G6)

The order declared G1 to G6 and a 12-run bite-proof budget, so these guards this change also adds carry a test that targets
them but no recorded red/green. Each is listed as unproven rather than claimed.

- The validator's `reviewSettings` shape check (`_review_settings_fault`), tests `test_t7_malformed_review_settings_are_refused`.
- The validator's `sweepCandidates` shape check (`_sweep_candidate_fault`), tests `test_t7_a_malformed_sweep_candidate_is_refused_naming_its_path`, `test_t7_a_sweep_candidates_value_that_is_not_a_list_of_objects_is_refused`.
- The writer's candidate selection (`notRun == "off-by-setting"` only), the record-finding-id lookup with its fallback to the key, and the two `checked` lines (`_sweep_candidates`, `_review_settings_checked`), test `test_t8_on_the_account_carries_candidates_and_settings_and_no_outside_list` and its siblings.
- The pagination and truncation legs of `_search_prs` (second page read, 1000-result ceiling, a failed or malformed page), tests `test_t9_a_full_first_page_triggers_a_second_page_read_and_a_short_page_ends_it`, `test_t9_a_search_that_reaches_the_thousand_result_ceiling_is_refused_truncated`, `test_t9_a_page_that_fails_or_is_malformed_is_refused_unreadable`.
- The unreadable-PR accounting (E4) and the repo/date argument refusals, tests `test_t9_a_pr_whose_records_cannot_be_read_is_named_and_makes_the_result_not_ok`, `test_t9_a_malformed_repo_or_date_is_refused_before_any_search`.
- The off-by-setting branch's precedence after the description checks (`no-search-description`, `search-description-author-ineligible` before `off-by-setting`), tests `test_t3_on_a_row_with_no_description_keeps_its_reason_and_carries_no_candidate_fields`, `test_t3_on_an_author_family_that_became_a_maker_keeps_its_own_reason`.
