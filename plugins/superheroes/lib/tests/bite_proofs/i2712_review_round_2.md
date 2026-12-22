# Bite proofs: #2712, the review's round 2 fixes

Same method, commands and short names (`T`, `N`) as `i2712_review_round_1.md`. Nothing was redacted.

These fixes moved code that `i2712_review_round_1.md` quotes, so R1 to R14 were run again on the new code.
All fourteen went red and then green. Three have a new neutralization, and one a new count:

- R3: the last line of `engine_adapter.json_line_records` yields `(None, True)` for an unreadable line. Red `4 failed, 4 passed`, green `8 passed`.
- R5: `errors="replace"` now stands in `json_line_records`. Red `1 failed`, green `1 passed`.
- R7: the same `capped is None` branch, whose next line changed. Red `1 failed`, green `1 passed`.
- R11: its node now has three cases. Red `1 failed, 2 passed`, green `3 passed`.

| Element | Neutralization | Nodes | Red | Green |
|---|---|---|---|---|
| R15: the lost line is journaled | `transcriptComplete` deleted from the `native-collecting` record | `N::test_close_interrupted_reports_the_served_models_the_collection_journaled` | `1 failed, 2 passed` (`unreadable-line` failed) | `3 passed` |
| R16: recovery reads it back | the restore became `self.complete = True` | the same node | `1 failed, 2 passed` (`unreadable-line` failed) | `3 passed` |
| R17: a line whose bad byte was replaced | its `whole` flag became `True` | `N::test_close_over_an_invalid_byte_in_the_transcript_never_matches`, `T::test_an_invalid_byte_that_hides_an_event_is_incomplete` | `2 failed` | `2 passed` |
| R18: a transcript read that fails part way | the `except OSError` branch returned the models read so far | `N::test_close_over_a_transcript_whose_read_fails_part_way_collects_nothing` | `1 failed` | `1 passed` |
| R19: a collecting record with no flag | the restore required the flag to be `True` | `N::test_close_interrupted_reports_null_for_a_0_54_0_collecting_record` | `1 failed` | `1 passed` |

R18's test first stayed green under its neutralization, because it read only the transcript's first line, which
is not an assistant record. The test now reads every line before the failure, and the row shows that form.
