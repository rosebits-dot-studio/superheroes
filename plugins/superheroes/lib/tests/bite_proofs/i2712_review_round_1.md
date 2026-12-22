# Bite proofs: #2712, the review's round 1 fixes

Tests are in `lib/tests/test_served_model_check_2712.py` (`T`), `lib/tests/test_native_engine_1947.py` (`N`)
and `lib/tests/test_claude_label_refresh_2712.py` (`L`). Each element was neutralized alone in a throwaway
worktree, its nodes run red, the file restored to its committed bytes, and the same nodes run green:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest -q -p no:cacheprovider --tb=line <nodes>`.
Only the failure names and the count line of each run are kept here. Nothing was redacted.

`i2712_wo_b2_served_check.md` quotes the code as it stood before these fixes: G4, G12 and G17 there now
stand in `engine_dispatch._fold_served_model_check`, `engine_adapter.json_line_records` and the
`except OSError` branch of `native_engine._transcript_models`, which returns `models, False`.

| Element | Neutralization | Nodes | Red | Green |
|---|---|---|---|---|
| R1: bytes lost at the fold | `truncated or not readable or` deleted from the fold's loss test | `test_served_model_late_capture_2712.py`, `test_served_model_late_capture_review_2712.py` | `2 failed` | `2 passed` |
| R2: the readers' loss reaches the fold | `not readable or` deleted | `T::test_a_record_cut_off_before_a_matching_retry_is_incomplete` | `1 failed` | `1 passed` |
| R3: an unreadable line | the `else: complete = False` of `json_line_records` deleted | `T::test_a_line_that_cannot_be_read_is_never_a_match`, `N::test_close_over_an_unreadable_transcript_line_succeeds_and_never_matches` | `4 failed, 4 passed` (the passes are the cases beside a difference) | `8 passed` |
| R4: a blank line | the blank-line `continue` deleted | `T::test_a_blank_line_is_not_a_lost_record` | `1 failed` | `1 passed` |
| R5: an invalid byte in an id | `errors="replace"` became `"ignore"` | `T::test_an_invalid_byte_in_a_served_id_is_not_a_match` | `1 failed` | `1 passed` |
| R6: a capture gone although counted | the `stdoutBytes` test became `pass` | `T::test_missing_stdout_with_a_byte_count[bytes-counted]` | `1 failed` | `1 passed` |
| R7: a read error part way | the `capped is None` branch became `pass` | `T::test_a_read_error_part_way_is_incomplete` | `1 failed` | `1 passed` |
| R8: another tier's alias over an old run | the token comparison in `review_record._names_replaced_run` became `row_model != replacement` | `L::test_an_alias_row_never_names_another_tiers_run_under_an_old_label` | `2 failed` | `2 passed` |
| R9: the alias of the ordered tier | `open` read the `sonnet` alias for every tier | `N::test_open_records_the_alias_and_label_of_the_ordered_tier[opus]` | `1 failed` | `1 passed` |
| R10: an Opus order served by Sonnet | the tier comparison also admitted `sonnet` | `N::test_close_forfeits_an_opus_order_served_by_sonnet` | `1 failed` | `1 passed` |
| R11: an interrupted close over two versions | only the last journaled id was kept | `N::test_close_interrupted_reports_the_served_models_the_collection_journaled` | `1 failed` | `1 passed` |
| R12: an old run's own label | the check used the tier's current label | `N::test_close_collects_a_run_opened_by_0_54_0_on_a_newer_sonnet` | `1 failed` | `1 passed` |
| R13: the execution record copies the fold | the record read the capture again | `T::test_execution_record_carries_the_check` | `1 failed` | `1 passed` |
| R14: the pinned retirement pairs | `opus-5.5` mapped to `sonnet-5.6` | `L::test_the_registry_pairs_each_retired_label_with_its_replacement` | `1 failed` | `1 passed` |

R1 is one element with two signals. A capture cut at the fold starts with the cap's marker line, which does
not parse, so `not readable` also catches it: with only `truncated` deleted, both nodes stayed green
(`2 passed`). `truncated` is kept because it states the loss directly and does not lean on the marker's shape.
