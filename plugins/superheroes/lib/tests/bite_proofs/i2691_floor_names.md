# I2691 bite-proof — a floor-only review basis keeps its area names

Per-element bite-proof for the floor-only basis that keeps `touchedNames` (`plugins/superheroes/lib/review_record.py`, `plugins/superheroes/lib/returning_review.py`). Each detector is a single test node, unedited throughout. Every run is `scripts/pinned-python -B -m pytest "<node>" -q -p no:cacheprovider` from the worktree root.

**Provenance:** produced by the dispatched implementer (claude). Not yet re-run by the orchestrator. Output below is the pytest output with the harness's `UV_NATIVE_TLS` deprecation warning line and the long test source echo trimmed to the decisive lines; nothing else is elided. No secrets, tokens or PII appear in any capture.

**Guarded-element set (declared by the order):** G1, G2, G3, G4, G5. Each has its own neutralization and its own red; none is grouped.

Restore receipt for the whole file set: after the last restore, `git diff -U0` over `review_record.py` and `returning_review.py` shows only the intended hunks (the new `_floor_names`, the `_basis_areas` change, the overlap rule in `_decide`, `touchedNames=` in `_shed_to_floor`, `_shed_floor_names` and the five-step `_SHED_STEPS`), and no neutralization is left in either file.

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

## G5 — the names-drop step

- **Guarded element and axis:** `review_record.py` `_SHED_STEPS`, its last member `_shed_floor_names`. The axis is that a record whose names alone overflow the cap drops them (one character under the floor-only body) and still posts as one comment, with its basis floor-only and no `touchedNames`.
- **Detector:** the cap−1 half of `test_review_record.py::test_a_floor_only_basis_keeps_its_area_names_at_the_size_limit_and_drops_them_one_char_under` (T7).
- **Neutralization:** `_SHED_STEPS = (..., _shed_to_floor, _shed_floor_names)` became `_SHED_STEPS = (..., _shed_to_floor)`.
- **Raw red** (the body goes to part comments, so the posted head carries an index block and no `laneBasis`):

  ```
  F                                                                        [100%]
          assert len(under) <= len(floor_body) - 1
  >       dropped = parsed(under)
  E       KeyError: 'laneBasis'
  FAILED plugins/superheroes/lib/tests/test_review_record.py::test_a_floor_only_basis_keeps_its_area_names_at_the_size_limit_and_drops_them_one_char_under
  1 failed in 0.93s
  ```

  The first half (at the limit) passed before the red: the failure is on the cap−1 assertions.
- **Restore:** the inverse edit.
- **Restore receipt:** the restored line, quoted: `_SHED_STEPS = (_shed_why_paths, _shed_matched, _shed_unmatchable, _shed_to_floor, _shed_floor_names)`.
- **Raw green:**

  ```
  .                                                                        [100%]
  1 passed in 0.89s
  ```
