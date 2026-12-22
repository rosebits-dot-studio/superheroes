# Bite proofs: #2712 work order B1, the Claude label refresh

Tests are in `lib/tests/test_claude_label_refresh_2712.py` (G16: `test_native_engine_1947.py`).
Each run was `scripts/pinned-python -B -X pycache_prefix=/tmp/superheroes-pyc-2712b -m pytest <node ids> -q --tb=line`.
Each restore was the inverse edit of the neutralization. Red lines are the decisive line of each run;
the other failure lines and the pytest traceback context are elided. Nothing was redacted.

Node names used below, each in `test_claude_label_refresh_2712.py`:
`STORED` = `test_a_stored_project_pin_naming_a_retired_label_names_the_replacement`,
`PINS` = `test_a_pins_override_naming_a_retired_label_is_dropped_by_name`,
`CONT` = `test_a_current_seat_continuing_a_run_journaled_under_a_retired_label_names_it`,
`ADAPTER` = `test_the_adapter_refuses_a_retired_label_and_names_the_replacement`.

## G1: the `haiku-4.5` row of `_RETIRED_MODELS`
- Axis: the old label answers with its replacement (E1, E2, E4, E6).
- Neutralization: deleted `"haiku-4.5": "haiku-5.5",`. Nodes: `STORED`, `PINS`, `CONT`, `ADAPTER`, each `[haiku-4.5]`.
- Red: `+ run-dir-seat-mismatch` against `- run-dir-seat-mismatch: model-retired: haiku-4.5 is retired; use haiku-5.5`; `4 failed in 14.33s`
- Restored line: `"haiku-4.5": "haiku-5.5",`
- Green: `4 passed in 3.70s`

## G2: the `sonnet-5.5` row
- Axis: as G1. Neutralization: deleted `"sonnet-5.5": "sonnet-5.6",`. Nodes: the four `[sonnet-5.5]`.
- Red: `+ run-dir-seat-mismatch` against `- run-dir-seat-mismatch: model-retired: sonnet-5.5 is retired; use sonnet-5.6`; `4 failed in 0.35s`
- Restored line: `"sonnet-5.5": "sonnet-5.6",`
- Green: `4 passed in 0.24s`

## G3: the `opus-5.5` row
- Axis: as G1. Neutralization: deleted `"opus-5.5": "opus-5.6",`. Nodes: the four `[opus-5.5]`.
- Red: `+ run-dir-seat-mismatch` against `- run-dir-seat-mismatch: model-retired: opus-5.5 is retired; use opus-5.6`; `4 failed in 0.18s`
- Restored line: `"opus-5.5": "opus-5.6",`
- Green: `4 passed in 0.20s`

## G4: the `fable-5.1` row
- Axis: as G1. Neutralization: deleted `"fable-5.1": "fable-5.2",`. Nodes: the four `[fable-5.1]`.
- Red: `+ run-dir-seat-mismatch` against `- run-dir-seat-mismatch: model-retired: fable-5.1 is retired; use fable-5.2`; `4 failed in 0.19s`
- Restored line: `"fable-5.1": "fable-5.2",`
- Green: `4 passed in 0.19s`

## G5: the stored-pin check covers any vendor (`engine_pref.normalize_seat_pin_map`)
- Axis: E1 for a claude pin.
- Neutralization: `if "model" in cleaned:` became `if cleaned["vendor"] == "codex" and "model" in cleaned:`. Node: `STORED`.
- Red: `{'pins': {'code-reviewer': {'vendor': 'claude', 'model': 'haiku-4.5'}}} != {'pins': {}}`; `4 failed, 1 passed in 0.20s` (the passing case is the codex label)
- Restored line: `if "model" in cleaned:`
- Green: `5 passed in 0.19s`

## G6: the retirement check in `seat_map.normalize_pins`
- Axis: E2, the override drops a retired pin by name.
- Neutralization: deleted the four lines from `retired_reason = model_registry.retired_model_reason(pin.get("vendor"), pin.get("model"))` to `continue`. Node: `PINS`.
- Red: `At index 0 diff: {'code-reviewer': {'vendor': 'claude', 'model': 'haiku-4.5'}} != {}`; `5 failed in 0.25s`
- Restored lines:
  `retired_reason = model_registry.retired_model_reason(pin.get("vendor"), pin.get("model"))` /
  `if retired_reason is not None:` / `errors.append("pins-invalid:%s: %s" % (seat, retired_reason))` / `continue`
- Green: `5 passed in 0.21s`

## G7: the retirement check in `engine_adapter._resolve_engine_model_pin`
- Axis: E6, the adapter's detail is the retired reason.
- Neutralization: deleted the `retired_reason = ...` line and its `if` block at the top of the function. Node: `ADAPTER`.
- Red: `{'detail': "registered engine-model pins for vendor 'claude': haiku-5.5, sonnet-5.6, opus-5.6, fable-5.2"} != {'detail': 'model-retired: haiku-4.5 is retired; use haiku-5.5'}`; `5 failed in 0.33s`
- Restored lines:
  `retired_reason = model_registry.retired_model_reason(vendor, model_id)` / `if retired_reason is not None:` /
  `return (None, resolved_inputs_vocab.DECLARED_NONE, "unregistered-engine-model", retired_reason,)` (written one item per line)
- Green: `5 passed in 0.24s`

## G8: the retired text of `engine_dispatch._engine_config_detail`
- Axis: all three joins keep the adapter's retired detail.
- Neutralization: the retired branch returned `"engine-config:%s" % built["reason"]`.
  Nodes: `test_the_spawn_argv_join_names_the_replacement[sonnet-5.5]`,
  `test_the_review_open_join_names_the_replacement[sonnet-5.5]`,
  `test_the_write_open_join_names_the_replacement[sonnet-5.5]`.
- Red (each of the three): `+ engine-config:unregistered-engine-model` against `- engine-config:unregistered-engine-model: model-retired: sonnet-5.5 is retired; use sonnet-5.6`; `3 failed in 0.23s`
- Restored line: `return "engine-config:%s: %s" % (built["reason"], retired)`
- Green: `3 passed in 0.26s`
- Bound: through the public review and write opens, `seat_bundle.resolve_entry` refuses a retired label
  before the join is reached. The two open tests replace `resolve_entry` to hand the open a resolved
  seat naming one, so they prove the join's wiring, not a path a caller can take.

## G9: the retired text of `_continuation_seat_mismatch`
- Axis: E4, the detail says which label replaces the journaled one.
- Neutralization: the retired branch returned `SEAT_REFUSAL_RUN_DIR_MISMATCH`. Node: `CONT`.
- Red: `+ run-dir-seat-mismatch` against `- run-dir-seat-mismatch: model-retired: haiku-4.5 is retired; use haiku-5.5`; `5 failed in 0.26s`
- Restored line: `return "%s: %s" % (SEAT_REFUSAL_RUN_DIR_MISMATCH, retired)`
- Green: `5 passed in 0.23s`

## G10: no translation at continuation
- Axis: an old label never compares equal to its replacement.
- Neutralization: the comparison used the snapshot with its model replaced by
  `retired_model_replacement(...)`.
  Nodes: `test_continuation_never_compares_a_retired_label_equal_to_its_replacement`, `CONT`.
- Red: `assert None == ('run-dir-seat-mismatch: %s' % 'model-retired: haiku-4.5 is retired; use haiku-5.5')`; `8 failed, 2 passed in 0.29s` (the two passing cases are `CONT[haiku-4.5]` and `CONT[fable-5.1]`, which continue with sonnet, not the replacement)
- Restored line: `if _continuation_seat_tuple(snapshot) != _incoming_seat_tuple(seat):`
- Green: `10 passed in 0.27s`

## G11: the alias-row acceptance in the reviewer identity check (`review_record._reviewer`)
- Axis: a dispatch-token row still names a run recorded under an old label.
- Neutralization: removed `and not _names_replaced_run(...)` from the condition. Node: `test_an_alias_row_over_a_run_under_an_old_label_is_credited`.
- Red: `At index 0 diff: 'not-run' != 'engine-record'`; `4 failed in 0.19s`
- Restored lines:
  `or (_canonical_model(r["vendor"], credited.get("engineModel")) != _canonical_model(r["vendor"], r["model"])` /
  `and not _names_replaced_run(r["vendor"], credited.get("engineModel"), r["model"])):`
- Green: `4 passed in 0.19s`

## G12: the identity check stays exact for concrete labels
- Axis: a concrete label never names a run under the label it replaced.
- Neutralization: `_canonical_model` translated a retired label to its replacement. Node: `test_a_concrete_label_never_names_a_run_under_the_label_it_replaced`.
- Red: `assert 'engine-record' == 'not-run'` (claude and codex cases); `2 failed in 0.20s`
- Restore: deleted the three added lines; `_canonical_model` again returns a registered id, else parses the token.
- Green: `2 passed in 0.24s`

## G13: the retired answer of `model_family`
- Axis: an old label keeps its family.
- Neutralization: the lookup used `model_id` alone. Node: `test_an_old_label_keeps_its_model_family`.
- Red: `assert None == 'anthropic'`; `4 failed in 0.26s`
- Restored line: `rec = _MODELS.get(vendor, {}).get(retired_model_replacement(vendor, model_id) or model_id)`
- Green: `4 passed in 0.23s`

## G14: the retired answer of `host_family`
- Axis: an old label keeps its host family.
- Neutralization: `current = s`. Node: `test_an_old_label_keeps_its_host_family`.
- Red: `assert None == 'anthropic'`; `4 failed in 0.19s`
- Restored line: `current = retired_model_replacement(vendor, s) or s`
- Green: `4 passed in 0.24s`

## G15: the defaults table
- Axis: no role moved tier or effort.
- Neutralization: the implementer's claude cell became `("opus-5.6", "high")`. Node: `test_the_claude_defaults_kept_their_tier_and_effort`.
- Red: `{'implementer': ('opus', 'high')} != {'implementer': ('sonnet', 'high')}`; `1 failed in 0.22s`
- Restored line: `"claude": ("sonnet-5.6", "high"),`
- Green: `1 passed in 0.24s`

## G16: the transcript line split (`native_engine._transcript_models`)
- Axis: a raw U+2028, U+2029 or U+0085 never hides a record from the model check.
- Neutralization: `fh.read().split("\n")` became `fh.read().splitlines()`. Node: `test_native_engine_1947.py::test_close_checks_a_record_holding_a_raw_line_separator`.
- Red: `test_native_engine_1947.py:223: assert 0 == 1` (the close exited 0 instead of forfeiting), three cases; `3 failed in 0.81s`
- Restored line: `lines = fh.read().split("\n")`
- Green: `3 passed in 0.85s`
