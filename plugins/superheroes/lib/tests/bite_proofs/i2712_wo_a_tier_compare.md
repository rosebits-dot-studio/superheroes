# Bite-proof: #2712 work order A, a native close compares tiers

Every run used `scripts/pinned-python -B -X pycache_prefix=/tmp/superheroes-pyc-2712a -m pytest <node ids> -q -n auto`.
Only production code was neutralized. Each restore was the inverse edit. Only decisive lines are quoted; tracebacks are elided.

Short names used below:

- `NE` is `plugins/superheroes/lib/native_engine.py`
- `MR` is `plugins/superheroes/lib/model_registry.py`
- `T` is `plugins/superheroes/lib/tests/test_native_engine_1947.py`
- `TM` is `plugins/superheroes/lib/tests/test_model_registry.py`
- `refuses[x]` is `T::test_close_forfeits_a_record_not_readably_of_the_ordered_tier[x]`

## G1: the tier comparison (`NE` `_served_tier_matches`; axis: another tier is refused)

- Neutralization: `if tier != ordered:` changed to `if tier is None:`.
- Red (`refuses[e1-other-tier]`, `refuses[e2-one-differing]`): `E       assert 0 == 1` in both; `2 failed in 1.37s`.
- Restored line: `        if tier != ordered:`
- Green: `2 passed in 3.25s`.

## G2: every record is checked (`NE` `_served_tier_matches`; axis: one differing record forfeits)

- Neutralization: `for model in models:` changed to `for model in models[:1]:`.
- Red (`refuses[e2-one-differing]`): `E       assert 0 == 1`; `1 failed in 3.92s`.
- Restored line: `    for model in models:`
- Green: `1 passed in 1.54s`.

## G3: an unreadable id is a mismatch (`NE` `_served_tier_matches`)

- Neutralization: `if tier != ordered:` changed to `if tier is not None and tier != ordered:`.
- Red (`refuses[...]` for `e3-other-vendor`, `e4-synthetic`, `e5-bare-tier`, `e5-prefixed`, `e5-latest`, `e5-preview`, `e5-bracket`, `e5-old-order`): `E       assert 0 == 1`; `8 failed in 1.63s`. The tool truncated the middle of this output; the summary lists all eight as `FAILED`.
- Restored line: `        if tier != ordered:`
- Green: `8 passed in 1.50s`.

## G4: full match in the reader (`MR` `claude_served_model`)

- Neutralization: `_CLAUDE_SERVED_ID.fullmatch(served_id)` changed to `_CLAUDE_SERVED_ID.match(served_id)`.
- Red (`refuses[...]` for `e5-preview`, `e5-bracket`, `e6-newline`, `e6-trailing-space`, `e6-leading-space`): the first four failed with `E       assert 0 == 1`; `4 failed, 1 passed in 1.59s`. The tool truncated the middle of this output; the summary lists those four as `FAILED`.
- The one pass is `e6-leading-space`: a prefix match still starts at the first character, so this neutralization cannot reach it.
- Restored line: `    match = _CLAUDE_SERVED_ID.fullmatch(served_id)`
- Green: `5 passed in 1.68s`.

## G5: the tier set comes from the registry (`MR` `claude_served_model`)

- Neutralization: `if tier not in {...}:` changed to `if False and tier not in {...}:`.
- Red (`TM::test_claude_served_model_refuses_anything_else[e7-unknown-tier]`): `E       AssertionError: assert ('nova', 'nova-5.6') is None`; `1 failed, 1 passed in 1.44s`.
- Unreachable through `close`: the pass is `refuses[e7-unknown-tier]`. The ordered tier must itself be a registry tier, so `nova` differs from it and still forfeits. The reader test above is the proof that bites.
- Restored line: `    if tier not in {rec["dispatch"] for rec in _MODELS["claude"].values()}:`
- Green: `2 passed in 1.46s`.

## G6: a record with no model is not skipped (`NE` `_transcript_models`)

- Neutralization: the unconditional append changed back to `if isinstance(model, str) and model: models.append(model)`.
- Red (`refuses[e8-no-model]`): `E       assert 0 == 1`; `1 failed in 1.33s`.
- Restored line: `        models.append(model if isinstance(model, str) and model else None)`
- Green: `1 passed in 1.20s`.

## G7: the ordered tier must be known (`NE` `_served_tier_matches`)

- Neutralization: removed `if model_registry.parse_dispatch_token("claude", ordered) is None:` and its `return False`.
- Red (`T::test_close_forfeits_a_run_whose_ordered_tier_is_unknown[...-e11-unreadable-id]` for `no-seat`, `seat-not-object`, `no-token`): `E       assert 0 == 1`; `3 failed in 1.49s`.
- Restored lines: `    if model_registry.parse_dispatch_token("claude", ordered) is None:` and `        return False`
- Green: `3 passed in 1.33s`.
- The `unknown-token` and `token-not-string` cases were not run here: a readable tier and `None` both differ from such a value, so the comparison alone refuses them.

## G8: the version never matters (`NE` `_Close.run`)

- Neutralization: added `or any(model != opened.get("expectedServedModel") for model in models)` to the mismatch condition.
- Red (`T::test_close_collects_a_sonnet_order_on_any_sonnet_version[older]`, `[newer]`, `T::test_close_lists_every_version_of_the_ordered_tier`): `E       assert 1 == 0`; `3 failed in 1.33s`.
- Restored line: `        if not _served_tier_matches(opened, models):`
- Green: `3 passed in 1.35s`.

## G9: `servedModels` lists every id (`NE` `_Close.run`)

- Neutralization: appended `[:1]` to the `self.served_models` list.
- Red (`T::test_close_lists_every_version_of_the_ordered_tier`): `E         Right contains one more item: 'claude-sonnet-5-5'`; `1 failed in 1.42s`.
- Restored line: `        self.served_models = list(dict.fromkeys(model for model in models if model))`
- Green: `1 passed in 1.50s`.

## G10: `servedModels` survives an interrupted collection (`NE` `_Close._collect`)

- Neutralization: removed `"servedModels": self.served_models, ` from the `native-collecting` record.
- Red (`T::test_close_interrupted_reports_the_served_models_the_collection_journaled`): `E       AssertionError: assert None == ['claude-sonnet-5-5']`; `1 failed in 1.58s`.
- Restored line: `                               "servedModels": self.served_models, "at": _stamp(_now())}):`
- Green: `1 passed in 1.30s`.

## G11: a date is never read as a minor (`MR` `_CLAUDE_SERVED_ID`)

- Neutralization: the minor group `([0-9]{1,3})` changed to `([0-9]{1,8})`.
- Red (`TM::test_claude_served_model_reads_an_accepted_shape[major-dated]`): `E         At index 1 diff: 'sonnet-5.20261222' != 'sonnet-5'`; `1 failed in 1.20s`.
- Restored line: `_CLAUDE_SERVED_ID = re.compile(r"claude-([a-z]+)-([0-9]{1,3})(?:-([0-9]{1,3}))?(?:-[0-9]{8})?")`
- Green: `1 passed in 1.20s`.
