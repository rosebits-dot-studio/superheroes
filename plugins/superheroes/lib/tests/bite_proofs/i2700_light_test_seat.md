# #2700 bite-proof — a light-lane review seats test-role when the change touches a test file

**Provenance:** implementer-typed (claude/sonnet-5.5), `plugins/superheroes/lib/seat_map.py`, detector `plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py`. Shape and ceilings: `plugins/superheroes/rubric/bite-proof.md`.

**Guarded-element set (declared in the order):** G1 the test-path branch in `light_lane_seats`; G2 the `--last-reviewed` union in `_light_changed_paths`; G3 the fail-closed seat on an unreadable change (`paths is None`); G4 `--ignore-submodules=none` in the read.

**Every run below** is the same command, run with one targeted, revertible edit applied (none for a green run). Each edit was undone by its inverse edit (an Edit-tool edit; no `git checkout`, `git restore`, `git reset` or `git stash`). The one stderr line every run prints (a `uv` deprecation warning about `UV_NATIVE_TLS`) is left out of each capture. The summary blocks and failure heads are verbatim; the repeated `Right contains one more item` / `Use -v to get more diff` lines under each failure are elided. Nothing in a capture needed redaction.

```
scripts/pinned-python -B -X pycache_prefix=/tmp/claude-0/s/645729450499/scratchpad/pyc -m pytest plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py -q --no-header -p no:cacheprovider --tb=short
```

**Baseline before any neutralization** (exit 0): `14 passed in 0.48s`.

**Restore receipt, every element:** the restored line is quoted back, and `git status --porcelain plugins/superheroes/lib/seat_map.py` after the G1 restore read ` M plugins/superheroes/lib/seat_map.py` (a modified file, as expected: the whole change is uncommitted in the worktree, so the status cannot read empty; the quoted line is the receipt).

## G1 — the test-path branch (`light_lane_seats`)

- **axis:** a light-lane change that touches any test path seats `test-role` beside the one reviewer.

**neutralization:** `if test_paths:` → `if False and test_paths:`

**raw red** (exit 1):
```
F.FF..FFF.....                                                           [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_change_touching_a_test_file_seats_the_test_reviewer
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_returning_round_keeps_the_test_seat_while_the_test_is_still_in_the_pr
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_fix_that_restores_the_test_to_base_still_seats_it_on_the_returning_round
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_the_pure_function_lists_sorted_unique_test_paths
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_gitlink_under_a_test_path_is_listed_even_when_the_repo_hides_submodule_changes
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_test_file_renamed_to_a_non_test_path_still_seats_the_test_reviewer
6 failed, 8 passed in 0.53s
```
The failure head is `AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit. **restore receipt:** line 1614 reads `    if test_paths:`.

**raw green** (exit 0): `14 passed in 0.51s`

## G2 — the `--last-reviewed` union (`_light_changed_paths`)

- **axis:** on a returning round the seats are read over the whole PR, what the earlier round reviewed, and the delta since, so a fix that restores a test to base keeps the seat, and a failed earlier-round read never falls back to the whole-PR read.

**neutralization:** `if last_reviewed:` → `if False and last_reviewed:` (the two extra diffs are skipped).

**raw red** (exit 1):
```
...F........F.                                                           [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_fix_that_restores_the_test_to_base_still_seats_it_on_the_returning_round
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_failed_earlier_round_read_never_falls_back_to_the_whole_pr_read
2 failed, 12 passed in 0.51s
```
The failure head is the same `assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit. **restore receipt:** line 1632 reads `    if last_reviewed:`.

**raw green** (exit 0): `14 passed in 0.59s`

## G3 — the fail-closed seat on an unreadable change (`light_lane_seats`, `paths is None`)

- **axis:** a change that could not be read (an unknown sha, git that cannot run, an exception in the verb) seats `test-role`.

**neutralization:** `return {"seats": [LIGHT_LANE_REVIEWER, LIGHT_LANE_TEST_SEAT], "testPaths": []}` → `return {"seats": [LIGHT_LANE_REVIEWER], "testPaths": []}`

**raw red** (exit 1):
```
....FF.....FFF                                                           [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_an_unknown_base_sha_seats_the_test_reviewer_and_names_why
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_the_pure_function_seats_the_test_reviewer_for_an_unreadable_change
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_git_that_cannot_run_seats_the_test_reviewer
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_failed_earlier_round_read_never_falls_back_to_the_whole_pr_read
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_an_exception_inside_the_verb_seats_the_test_reviewer_and_names_it
5 failed, 9 passed in 0.49s
```

**restore:** the inverse edit. **restore receipt:** line 1610 reads `        return {"seats": [LIGHT_LANE_REVIEWER, LIGHT_LANE_TEST_SEAT], "testPaths": []}`.

**raw green** (exit 0): `14 passed in 0.48s`

## G4 — `--ignore-submodules=none` in the read (`_light_changed_paths`)

- **axis:** a gitlink change under a test path is listed even where a repo-local `diff.ignoreSubmodules=all` would hide it, so `test-role` is seated.

**neutralization:** `flags = ["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none"]` → `flags = ["diff", "--name-only", "-z", "--no-renames"]`

**raw red** (exit 1):
```
.......F......                                                           [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_gitlink_under_a_test_path_is_listed_even_when_the_repo_hides_submodule_changes
1 failed, 13 passed in 0.50s
```

**restore:** the inverse edit. **restore receipt:** line 1629 reads `    flags = ["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none"]`.

**raw green** (exit 0): `14 passed in 0.52s`

## Not run

The order's T1 asks that the detector "must fail on the base commit, where the verb does not exist." That run was not made (it sits outside the 14-invocation budget); on the base the `light-seats` verb is absent, so `SM.main` hits an argparse usage error (`SystemExit`), which the tests do not catch. That is a reading of the code, not a receipt.

(end of record)
