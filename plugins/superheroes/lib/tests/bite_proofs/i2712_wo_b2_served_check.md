# Bite proofs: #2712 work order B3, the served-model check

Tests are in `lib/tests/test_served_model_check_2712.py` (`T`) and `lib/tests/test_native_engine_1947.py` (`N`).
Each red run was `scripts/pinned-python -B -X pycache_prefix=/tmp/superheroes-pyc-2712d -m pytest <node ids> -q --tb=line`.
Each restore was the inverse edit of the neutralization. Red lines are the decisive line of each run;
the other failure lines and the pytest traceback context are elided. Nothing was redacted.

**Green, shared by every element.** To fit the order's command budget, the green half is one run made
after the last restore, over every detector node below, not one run after each restore:
`33 passed in 3.47s`. Each element's restored lines are quoted.

**Paired reds, for the same reason.** G12 with G18, and G14 with G17, were neutralized together and run
in one command. In each pair the two mutations are on code paths the other's detector never reaches,
and each detector failed with its own element's symptom.

## G1: `differs` on another version (`model_registry.served_model_check`)
- Axis: E3. Neutralization: `r[1] != label` became `r[0] != label.split("-")[0]`. Node: `T::test_status_table[e3-other-version]`.
- Red: `AssertionError: assert 'match' == 'differs'`; `1 failed`
- Restored line: `if any(r is None or (label is not None and r[1] != label) for r in readings):`

## G2: `differs` on an unreadable id
- Axis: E5. Neutralization: `r is None or (...)` became `r is not None and (...)`. Node: `T::test_status_table[e5-unreadable-id]`.
- Red: `AssertionError: assert 'match' == 'differs'`; `1 failed`
- Restored line: the G1 restored line.

## G3: `not-reported`
- Axis: E1. Neutralization: `status = "not-reported"` became `status = "match"`. Node: `T::test_stream_without_an_assistant_event_is_not_reported`.
- Red: `{'status': 'match'} != {'status': 'not-reported'}`; `1 failed`
- Restored line: `status = "not-reported"`

## G4: `incomplete` on a lost capture (`engine_dispatch._fold_served_model_check`)
- Axis: E9. Neutralization: deleted the `_calibration_capture_truncated` `if` and its body.
  Nodes: `T::test_capture_stamped_over_the_cap_is_incomplete`, `T::test_capture_over_the_cap_at_fold_is_incomplete`.
- Red: `{'status': 'match'} != {'status': 'incomplete'}` (matching) and `{'status': 'not-reported'} != {'status': 'incomplete'}` (none); `4 failed, 2 passed` (the two passing cases are `differing`)
- Restored lines: `if _calibration_capture_truncated(slot.get("ended") or {}, stdout):` / `complete = False`

## G5: `differs` before `incomplete`
- Axis: E9, differing. Neutralization: the `differs` branch moved below the `incomplete` branch.
  Nodes: the two `[differing]` cases of G4.
- Red: `{'status': 'incomplete'} != {'status': 'differs'}`; `2 failed`
- Restored lines: `if any(r is None ...): status = "differs"` first, then `not-reported`, `incomplete`, `match`.

## G6: the record without a model
- Axis: E2. Neutralization: `named = [model for model in models if _is_str(model) and model]`. Node: `T::test_event_without_a_model_is_incomplete`.
- Red: `{'status': 'match'} != {'status': 'incomplete'}`; `1 failed`
- Restored line: `named = [model if _is_str(model) and model else None for model in models]`

## G7: the helper's event (`engine_adapter.claude_served_models`)
- Axis: E7. Neutralization: deleted the `parent_tool_use_id` `if` and its `continue`. Node: `T::test_helper_event_is_skipped`.
- Red: `{'status': 'differs'} != {'status': 'match'}`; `1 failed`
- Restored lines: `if obj.get("parent_tool_use_id") is not None:` / `continue`

## G8: the synthetic event
- Axis: E8. Neutralization: `if model != "<synthetic>":` became `if True:`. Node: `T::test_synthetic_event_is_skipped`.
- Red: `{'status': 'differs'} != {'status': 'match'}` and `{'status': 'differs'} != {'status': 'not-reported'}`; `2 failed`
- Restored line: `if model != "<synthetic>":`

## G9: every attempt
- Axis: E10. Neutralization: the loop read `sorted(...)[-1:]`. Nodes: `T::test_every_attempt_is_read[first-differs]`, `[first-silent]`.
- Red: `{'status': 'match'} != {'status': 'differs'}` and `{'status': 'match'} != {'status': 'incomplete'}`; `2 failed`
- Restored line: `for att, slot in sorted((state.get("attempts") or {}).items()):`

## G10: the silent attempt
- Axis: E10, third case. Neutralization: deleted `if any(named) and not all(named): complete = False`. Node: `T::test_every_attempt_is_read[first-silent]`.
- Red: `{'status': 'match'} != {'status': 'incomplete'}`; `1 failed`
- Restored lines: `if any(named) and not all(named):` / `complete = False`

## G11: the run's own label
- Axis: E12. Neutralization: after reading `label`, replaced it with the registry's current label for its tier.
  Node: `T::test_run_opened_under_an_old_label`.
- Red: `{'label': 'sonnet-5.6'} != {'label': 'sonnet-5.5'}` with `{'status': 'match'} != {'status': 'differs'}`; `2 failed`
- Restore: deleted the two added lines; `label = inputs.get("engineModel") if isinstance(inputs, dict) else None`

## G12: the line split
- Axis: E15. Neutralization: `stdout.split("\n")` became `stdout.splitlines()`. Node: `T::test_raw_line_separator_does_not_hide_a_differing_event`.
- Red: `{'status': 'match'} != {'status': 'differs'}`; `2 failed` (with G18)
- Restored line: `for line in stdout.split("\n"):`

## G13: the fold attachment (`engine_dispatch._fold_run`)
- Axis: a write and a review fold carry the key. Neutralization: deleted the five `served_check` lines.
  Nodes: `T::test_write_fold_carries_the_check_and_changes_no_outcome`, `T::test_review_fold_carries_the_check_and_changes_no_outcome`.
- Red (each): `KeyError: 'servedModelCheck'`; `2 failed`
- Restored lines: `served_check = _fold_served_model_check(run_dir_real, state)` / `if served_check is not None:` /
  `result = dict(result)` / `result["servedModelCheck"] = served_check`

## G14: the execution record (`engine_dispatch.run_execution_record`)
- Axis: the record copies the folded check. Neutralization: deleted the copy `if` and its body. Node: `T::test_execution_record_carries_the_check`.
- Red: `KeyError: 'servedModelCheck'`; `2 failed` (with G17)
- Restored lines: `if isinstance(folded, dict) and isinstance(folded.get("servedModelCheck"), dict):` /
  `record["servedModelCheck"] = folded["servedModelCheck"]`

## G15: the native close (`native_engine._Close._result`)
- Axis: every new close carries the key. Neutralization: deleted the `"servedModelCheck"` entry.
  Nodes: the six `N::test_close_*` tests of the check.
- Red: `KeyError: 'servedModelCheck'` (five) and `assert (0 == 0 and 'servedModelCheck' in {...})` (the replay); `6 failed`
- Restored lines: `"servedModelCheck": model_registry.served_model_check(` /
  `seat.get("model_id") if isinstance(seat, dict) else None,` /
  `(self.served_models or []) if self.records is None else self.records,` / `self.complete)}`

## G16: the unreadable stdout file
- Axis: E11, second case. Neutralization: the `(OSError, MemoryError)` branch became `pass`. Node: `T::test_missing_and_unreadable_stdout[unreadable]`.
- Red: `{'status': 'not-reported'} != {'status': 'incomplete'}`; `1 failed`
- Restored lines: `except (OSError, MemoryError):` / `complete = False`

## G17: the unreadable native transcript (`native_engine._transcript_models`)
- Axis: E16. Neutralization: the `except OSError:` branch returned `models`. Node: `N::test_close_with_an_unreadable_transcript_is_incomplete`.
- Red: `{'status': 'not-reported'} != {'status': 'incomplete'}`; `2 failed` (with G14)
- Restored lines: `except OSError:` / `return None`

## G18: the review open failure
- Axis: the fold that skips `_fold_run` carries the key. Neutralization: deleted the three `served_check` lines there.
  Node: `T::test_review_open_failure_fold_carries_the_check`.
- Red: `KeyError: 'servedModelCheck'`; `2 failed` (with G12)
- Restored lines: `served_check = _fold_served_model_check(run_dir_real, unopened)` / `if served_check is not None:` /
  `err = dict(err, servedModelCheck=served_check)`
