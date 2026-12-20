# I2691 bite-proof — a floor-only review basis keeps its area names

Per-element bite-proof for the floor-only basis that keeps `touchedNames` (`plugins/superheroes/lib/review_record.py`, `plugins/superheroes/lib/returning_review.py`). Each detector is a single test node, unedited throughout. Every run is `scripts/pinned-python -B -m pytest "<node>" -q -p no:cacheprovider` from the worktree root.

**Provenance:** produced by the dispatched implementer (claude). Not yet re-run by the orchestrator. Output below is the pytest output with the harness's `UV_NATIVE_TLS` deprecation warning line and the long test source echo trimmed to the decisive lines; nothing else is elided. No secrets, tokens or PII appear in any capture.

**Guarded-element set (declared by the orders):** G1, G2, G3, G4, G5 (reworked by WO-2), G6, G7, G8 (G8a, G8b). Each has its own neutralization and its own red; none is grouped. G1 to G4 are WO-1's and were not re-run by WO-2; G5 to G8 are WO-2's, run with `scripts/pinned-python -B -X pycache_prefix=/tmp/wo2-pyc -m pytest "<node>" -q -p no:cacheprovider` (a scratch bytecode folder outside the repository).

Restore receipt for the whole file set: after the last restore, `git diff -U0` over `review_record.py` and `returning_review.py` shows only the intended hunks (the new `_floor_names`, the `_basis_areas` change, the overlap rule in `_decide`, `touchedNames=` in `_shed_to_floor`, `_shed_floor_names`, the four-step `_SHED_STEPS` and the names-drop attempt in `render_plan`), and no neutralization is left in either file; WO-2's check that `returning_review.py` is byte-identical to `e3326039` is in G8.

## G1 — the reader accepts a well-formed floor-only name list

- **Guarded element and axis:** `returning_review.py` `_basis_areas` calling `_floor_names` for a basis that carries `touchedCount`. The axis is that a floor-only basis with a whole name list is read, so a change in no risk area reads `changed`.
- **Detector:** `test_returning_review_c1l11.py::test_a_floor_only_basis_with_its_area_names_reads_changed_for_a_change_in_no_area` (T1).
- **Neutralization:** in `_basis_areas`, `return _floor_names(basis)` under `if "touchedCount" in basis:` became `return None` (the base commit's behaviour).
- **Raw red:**

  ```
  F                                                                        [100%]
  >       assert got["read"] == "changed" and tokens(got) == [R.WHY_CHANGED_ONLY] and got["countable"] == 1
  E       AssertionError: assert ('full' == 'changed'
  E         - changed
  E         + full)
  FAILED plugins/superheroes/lib/tests/test_returning_review_c1l11.py::test_a_floor_only_basis_with_its_area_names_reads_changed_for_a_change_in_no_area
  1 failed in 0.36s
  ```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored lines, quoted: `    if "touchedCount" in basis:` then `        return _floor_names(basis)`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 0.96s
  ```

## G2 — the floor-only overlap rule in `decide`

- **Guarded element and axis:** `returning_review.py`, the `return _full(... WHY_BASIS_UNUSABLE ...)` after the new-area check. The axis is that a later change in an area the floor-only basis names reads `full`, since the basis holds no paths to scope against.
- **Detector:** `test_returning_review_c1l11.py::test_a_later_change_in_an_area_a_floor_only_basis_names_reads_full` (T3).
- **Neutralization:** the rule's condition `... .get("basisShed") == "floor-only" and delta_areas & earlier_areas:` became `... == "floor-only" and False and delta_areas & earlier_areas:`, so the return never runs.
- **Raw red:**

  ```
  F                                                                        [100%]
  >       assert got["read"] == "full" and tokens(got)[-1] == R.WHY_BASIS_UNUSABLE and got["newAreas"] == []
  E       AssertionError: assert ('changed' == 'full'
  E         - full
  E         + changed)
  FAILED plugins/superheroes/lib/tests/test_returning_review_c1l11.py::test_a_later_change_in_an_area_a_floor_only_basis_names_reads_full
  1 failed in 0.66s
  ```

- **Restore:** the inverse edit, removing `and False`.
- **Restore receipt:** the restored line, quoted: `    if isinstance(earlier_basis, dict) and earlier_basis.get("basisShed") == "floor-only" and delta_areas & earlier_areas:`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 0.32s
  ```

## G3 — the name list must be as long as `touchedCount`

- **Guarded element and axis:** `returning_review.py` `_floor_names`, the `len(names) != count` condition. The axis is that an area list the writer's area cap cut (fewer names than `touchedCount`) is never read as complete.
- **Detector:** `test_returning_review_c1l11.py::test_a_floor_only_basis_whose_names_are_malformed_or_incomplete_reads_full[area-capped-count]` (T5, the `touchedCount` 60 case).
- **Neutralization:** `if len(set(names)) != len(names) or len(names) != count:` became `if len(set(names)) != len(names):`.
- **Raw red:**

  ```
  F                                                                        [100%]
  over = {'touchedCount': 60}
  >       assert got["read"] == "full" and tokens(got)[-1] == R.WHY_BASIS_UNUSABLE
  E       AssertionError: assert ('changed' == 'full'
  E         - full
  E         + changed)
  FAILED plugins/superheroes/lib/tests/test_returning_review_c1l11.py::test_a_floor_only_basis_whose_names_are_malformed_or_incomplete_reads_full[area-capped-count]
  1 failed in 0.43s
  ```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored line, quoted: `    if len(set(names)) != len(names) or len(names) != count:`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 0.38s
  ```

## G4 — the writer keeps the names

- **Guarded element and axis:** `review_record.py` `_shed_to_floor`, the `touchedNames=` key. The axis is that a record shed to the floor still carries the names of the areas it touched, at the size limit.
- **Detector:** `test_review_record.py::test_a_floor_only_basis_keeps_its_area_names_at_the_size_limit_and_drops_them_one_char_under` (T7); T6 in `test_returning_review_c1l11.py` also reads the key.
- **Neutralization:** the line `               touchedNames=[t["name"] for t in basis["touched"]],` was removed from `_shed_to_floor`.
- **Raw red:**

  ```
  F                                                                        [100%]
          kept = parsed(at_limit)
          assert kept["basisShed"] == "floor-only" and kept["touchedCount"] == 3
  >       assert kept["touchedNames"] == ["Area00", "Area01", "Area02"]
  E       KeyError: 'touchedNames'
  FAILED plugins/superheroes/lib/tests/test_review_record.py::test_a_floor_only_basis_keeps_its_area_names_at_the_size_limit_and_drops_them_one_char_under
  1 failed in 1.05s
  ```

- **Restore:** the inverse edit, putting the line back after `touchedCount=...`.
- **Restore receipt:** the restored line, quoted: `               touchedNames=[t["name"] for t in basis["touched"]],`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 1.08s
  ```

## G5 (reworked by WO-2) — the names-drop attempt

- **Guarded element and axis:** `review_record.py` `render_plan`, the names-drop attempt after the reviewer steps (`if isinstance(basis, dict) and returning_review.FLOOR_TOUCHED_NAMES in basis:` and the one-comment `_Plan` it returns). The axis is that a record that fits one comment only without its area names drops them, and posts as one comment with its basis floor-only and no `touchedNames`. This replaces WO-1's G5, whose neutralization (`_shed_floor_names` as the last `_SHED_STEPS` entry) is now the G6 probe.
- **Detector:** the second half of `test_review_record.py::test_a_floor_only_basis_keeps_its_area_names_at_the_size_limit_and_drops_them_one_char_under` (T10): at the cap equal to the nameless record after every reviewer step, the record must be one comment, floor-only, with no `touchedNames`.
- **Neutralization:** the condition `if isinstance(basis, dict) and returning_review.FLOOR_TOUCHED_NAMES in basis:` became `if False and isinstance(basis, dict) and returning_review.FLOOR_TOUCHED_NAMES in basis:` (the attempt never runs).
- **Raw red** (the record goes to part comments; decisive lines of the pytest output, the test's source echo elided):

  ```
  F                                                                        [100%]
      monkeypatch.setattr(rr, "MAX_BODY_CHARS", len(nameless_body))
      plan = rr.render_plan(rec)
  >       assert plan.parts == [] and len(plan.head()) == len(nameless_body)
  E       assert (['<!-- superh...1:49Z"}\n```'] == []
  E         Left contains one more item: '<!-- superheroes:review-record-part -->\n```json\n{"carriedRechecks":[],"checked":["Reviewers that ran: reviewer-00, ...listed":false},"unreadFiles":[],"whatIsMissing":[],"withheldFromReviewers":[],"writtenAt":"2026-12-19T18:01:49Z"}\n```'
  FAILED plugins/superheroes/lib/tests/test_review_record.py::test_a_floor_only_basis_keeps_its_area_names_at_the_size_limit_and_drops_them_one_char_under
  1 failed in 1.67s
  ```

  The first half (at the limit) and the names-kept half (one character under the floor body) passed before the red. This red ran with a one-space typo on the test's `step3 =` line (`step3=`), fixed afterwards with no change of meaning; the green below ran on the fixed line.
- **Restore:** the inverse edit, removing `False and `.
- **Restore receipt:** the restored line, quoted: `    if isinstance(basis, dict) and returning_review.FLOOR_TOUCHED_NAMES in basis:`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 1.64s
  ```

## G6 — the names survive until after the reviewer steps

- **Guarded element and axis:** `review_record.py` `_SHED_STEPS` holding only the four basis steps (`_shed_floor_names` is not one of them). The axis is that a record that reaches the floor and then fits once its engine telemetry is trimmed keeps its area names.
- **Detector:** `test_review_record.py::test_a_floor_only_record_over_the_limit_from_reviewer_telemetry_keeps_its_area_names` (T8). The cap is measured in the test: the size of the floor-only record with names, its observation shed and `reviewerShed` set; the test asserts the floor-only record with names and no reviewer step is over that cap.
- **Neutralization:** `_SHED_STEPS = (_shed_why_paths, _shed_matched, _shed_unmatchable, _shed_to_floor)` became `_SHED_STEPS = (_shed_why_paths, _shed_matched, _shed_unmatchable, _shed_to_floor, _shed_floor_names)` (WO-1's placement).
- **Raw red** (decisive lines; the test's source echo elided):

  ```
  F                                                                        [100%]
          assert basis[shared.BASIS_SHED_FIELD] == shared.FLOOR_ONLY_SHED and basis[shared.FLOOR_TOUCHED_COUNT] == 3
  >       assert basis[shared.FLOOR_TOUCHED_NAMES] == names
  E       KeyError: 'touchedNames'
  FAILED plugins/superheroes/lib/tests/test_review_record.py::test_a_floor_only_record_over_the_limit_from_reviewer_telemetry_keeps_its_area_names
  1 failed in 1.55s
  ```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored line, quoted: `_SHED_STEPS = (_shed_why_paths, _shed_matched, _shed_unmatchable, _shed_to_floor)`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 2.32s
  ```

## G7 — the part-comment path keeps the names

- **Guarded element and axis:** `review_record.py` `render_plan`, the part-comment path built from the record that carries its names. The axis is that a record posted in parts keeps `touchedNames`, since the size limit does not bind a record in parts.
- **Detector:** `test_review_record.py::test_a_floor_only_record_posted_in_parts_keeps_its_area_names` (T9), the findings alone overflowing the real cap.
- **Neutralization:** the line `    r = dict(r, laneBasis=_shed_floor_names(r["laneBasis"]))` was added before `r = _flag_redactions(r)  # the parts text and the head's summary carry the flag too` on the part-comment path.
- **Raw red** (decisive lines; the test's source echo elided):

  ```
  F                                                                        [100%]
          assert basis[shared.BASIS_SHED_FIELD] == shared.FLOOR_ONLY_SHED
  >       assert basis[shared.FLOOR_TOUCHED_NAMES] == ["Area00", "Area01", "Area02"]
  E       KeyError: 'touchedNames'
  FAILED plugins/superheroes/lib/tests/test_review_record.py::test_a_floor_only_record_posted_in_parts_keeps_its_area_names
  1 failed in 2.05s
  ```

- **Restore:** the inverse edit, removing the added line.
- **Restore receipt:** the restored line, quoted: `    r = _flag_redactions(r)  # the parts text and the head's summary carry the flag too`, directly after the comment `# Still over the cap after every step: the JSON text goes to part comments, never cut and never refused.`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 1.63s
  ```

## G8 — the two reader-test fixes bite

Two temporary probes to `returning_review.py`, each reverted by its inverse edit before the next step. After both, `git diff --quiet e3326039 -- plugins/superheroes/lib/returning_review.py` exited 0, so the file is byte-identical to `e3326039`.

### G8a — a name list longer than the count reads full

- **Guarded element and axis:** `returning_review.py` `_floor_names`, the `len(names) != count` condition (`!=`, not `<`). The axis is that a name list longer than `touchedCount` is never read as complete.
- **Detector:** `test_returning_review_c1l11.py::test_a_floor_only_basis_whose_names_are_malformed_or_incomplete_reads_full[names-over-count]`.
- **Neutralization:** `if len(set(names)) != len(names) or len(names) != count:` became `if len(set(names)) != len(names) or len(names) < count:`.
- **Raw red:**

  ```
  F                                                                        [100%]
  over = {'touchedNames': ['Payments', 'Customer data'], 'touchedCount': 1}
  >       assert got["read"] == "full" and tokens(got)[-1] == R.WHY_BASIS_UNUSABLE
  E       AssertionError: assert ('changed' == 'full'
  E         - full
  E         + changed)
  FAILED plugins/superheroes/lib/tests/test_returning_review_c1l11.py::test_a_floor_only_basis_whose_names_are_malformed_or_incomplete_reads_full[names-over-count]
  1 failed in 0.42s
  ```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored line, quoted: `    if len(set(names)) != len(names) or len(names) != count:`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 0.37s
  ```

### G8b — a name list that is a string reads full

- **Guarded element and axis:** `returning_review.py` `_floor_names`, the `isinstance(names, list)` check. The axis is that only a list is read as a name list; a one-character string with count 1 would pass every other check.
- **Detector:** `test_returning_review_c1l11.py::test_a_floor_only_basis_whose_names_are_malformed_or_incomplete_reads_full[names-not-a-list]`.
- **Neutralization:** `if not isinstance(names, list):` became `if not isinstance(names, (list, str)):`.
- **Raw red:**

  ```
  F                                                                        [100%]
  over = {'touchedNames': 'P', 'touchedCount': 1}
  >       assert got["read"] == "full" and tokens(got)[-1] == R.WHY_BASIS_UNUSABLE
  E       AssertionError: assert ('changed' == 'full'
  E         - full
  E         + changed)
  FAILED plugins/superheroes/lib/tests/test_returning_review_c1l11.py::test_a_floor_only_basis_whose_names_are_malformed_or_incomplete_reads_full[names-not-a-list]
  1 failed in 0.40s
  ```

- **Restore:** the inverse edit.
- **Restore receipt:** the restored line, quoted: `    if not isinstance(names, list):`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 0.39s
  ```
