# #2700 bite-proof — a light-lane review seats test-role when the change touches a test file

**Provenance:** implementer-typed (claude/sonnet-5.5), `plugins/superheroes/lib/seat_map.py`, detector `plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py`. Shape and ceilings: `plugins/superheroes/rubric/bite-proof.md`.

**Guarded-element set (declared in the order):** G1 the test-path branch in `light_lane_seats`; G2 the `--last-reviewed` union in `_light_changed_paths`; G3 the fail-closed seat on an unreadable change (`paths is None`); G4 `--ignore-submodules=none` in the read. Rework 1 (three findings from a test-role seat over the committed head) adds: G5 the delta read in `_light_changed_paths` (the third read, `[last_reviewed, head_sha]`); G6 `--head-sha` being the revision read, not the checkout; G7 the fixture's stripped `GIT_*` routing. G5 and G6 neutralize `seat_map.py` (a temporary probe, reverted); G7 neutralizes the detector module itself. The G5-G7 runs use the scoped command with the second module `test_light_lane_fixture_git_routing_2700.py` added (baseline `16 passed`: 14 + the delta test + the routing test).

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

## G5 — the delta read (`_light_changed_paths`, `[last_reviewed, head_sha]`)

- **axis:** on a returning round a test path that only the direct last-reviewed-to-head read lists (arriving through a merge of an advanced base) still seats `test-role`. The test measures first that `base...head` and `base...last_reviewed` list no test path.

**neutralization:** `reads.append(("%s %s" % (last_reviewed, head_sha), [last_reviewed, head_sha]))` → the same line prefixed `# ` (a probe of `seat_map.py`, outside the write scope, authorized for this probe only).

**raw red** (exit 1):
```
....F...........                                                         [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_test_only_the_delta_read_lists_still_seats_the_test_reviewer_on_the_returning_round
1 failed, 15 passed in 0.78s
```
The failure head is `AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit. **restore receipt:** line 1634 reads `        reads.append(("%s %s" % (last_reviewed, head_sha), [last_reviewed, head_sha]))`; after all three restores `git status --porcelain plugins/superheroes/lib/seat_map.py` printed nothing (empty), `seat_map.py` being committed at head `78f22abd8e23999ddbd26c2139dffc16ca451ce3`.

**raw green** (exit 0): `16 passed in 1.12s`

## G6 — `--head-sha` is the revision read (`_light_changed_paths`)

- **axis:** the whole-PR read names the pinned `--head-sha`, so a checkout that has moved off that head (here, a later commit deletes the test) cannot change the answer.

**neutralization:** in `_light_changed_paths` only, `["%s...%s" % (base_ref, head_sha)]` → `["%s...HEAD" % base_ref]` on the `reads = [` line (the label kept; the same text in `_lane_basis` untouched).

**raw red** (exit 1):
```
F...............                                                         [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_change_touching_a_test_file_seats_the_test_reviewer
1 failed, 15 passed in 0.82s
```
The failure head is `AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit. **restore receipt:** line 1630 reads `    reads = [("%s...%s" % (base_ref, head_sha), ["%s...%s" % (base_ref, head_sha)])]`; `git status --porcelain plugins/superheroes/lib/seat_map.py` printed nothing (empty).

**raw green** (exit 0): `16 passed in 0.77s`

## G7 — the fixture's stripped `GIT_*` routing (`_GIT_ENV`)

- **axis:** a git index inherited when the module is loaded cannot redirect a light-lane fixture commit; the fixture's index stays inside the temporary repository.

**neutralization:** in `test_light_lane_test_seat_2700.py`, the stripped `_GIT_ENV` (two lines) → the old single line `_GIT_ENV = {**os.environ, "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}`. Run: the routing module alone.

**raw red** (exit 1):
```
F                                                                        [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_fixture_git_routing_2700.py::test_collection_time_index_routing_does_not_redirect_fixture_writes
1 failed in 0.24s
```
The failure head is `AssertionError: assert not True` on `inherited_index.exists()`. The tmp path in the failure line (`/tmp/claude-0/pytest-of-root/...`) is elided.

**restore:** the inverse edit. **restore receipt:** the restored lines read `_GIT_ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},` and `            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}`.

**raw green** (exit 0, both modules): `16 passed in 0.79s`

## G8 — an empty or option-shaped revision is refused (`_light_changed_paths` operand check)

- **axis:** an empty, blank or dash-leading `--base-ref`, `--head-sha` or `--last-reviewed` is refused before any git range is built, so an empty base cannot read as HEAD (seating the reviewer alone) and a dash-leading value never reaches git as an option.

**neutralization:** `if not isinstance(value, str) or not value.strip() or value.startswith("-"):` → `if False:`. Run: `test_light_lane_test_seat_2700.py -k revision`, at head `9ec3d0406aa776676ed68510d7592831d31876e7` with the probe uncommitted.

**raw red** (exit 1):
```
FFFFFFFFF                                                                [100%]
9 failed, 16 deselected in 0.58s
```
The empty-base cases fail `assert ['independent-reviewer'] == ['independent..., 'test-role']` (the empty base read as HEAD and seated the reviewer alone); the other empty cases fail on `"is not a revision"` against `git diff … exited 128`; the option-shaped `--base-ref` case fails `assert [] is None`, and the other two option-shaped cases fail on `"is not a revision"` against `git diff …--output=… exited 128`. Tmp paths are elided.

**restore:** the inverse edit.

## G9 — every commit of the PR is read (`_light_changed_paths` history read)

- **axis:** the `git log base..head` read (recorded here as first built with `--no-merges`; the round-2 fix reads merges too, with `--cc`, see G10) lists a test path that an earlier round touched and a later one restored, so the seat stays for every round after the restore, not only the next.

**neutralization:** `reads.append(("git log %s..%s" % (base_ref, head_sha),` → the same line prefixed `False and `. Run: `test_light_lane_test_seat_2700.py` and `test_light_lane_retains_test_seat_across_rounds_2700.py`.

**raw red** (exit 1):
```
...F.....................F                                               [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_fix_that_restores_the_test_to_base_still_seats_it_on_the_returning_round
FAILED plugins/superheroes/lib/tests/test_light_lane_retains_test_seat_across_rounds_2700.py::test_test_reviewer_stays_seated_on_the_second_return
2 failed, 24 passed in 1.67s
```
Both fail `assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit. **restore receipt:** after both restores `git status --porcelain` printed nothing (empty) at head `9ec3d0406aa776676ed68510d7592831d31876e7`.

**raw green** (exit 0, the three light-lane modules): `27 passed in 1.92s`

## G10 — a merge's own resolution is read (`_light_changed_paths` history read, `--cc`)

- **axis:** the history read lists a test path that only a merge's own conflict resolution changed, so a test edited by one merge resolution and restored by a later one keeps the seat on the next product-only round.

**neutralization:** `["log", "--cc", "--format=", *common,` → `["log", "--format=", *common,`. Run: `test_light_lane_test_seat_2700.py` and `test_light_lane_retains_test_seat_across_rounds_2700.py`, at head `e1c54818381beabdff6e7fe97d91c588a5dae1b4` with the probe uncommitted.

**raw red** (exit 1):
```
................F...........                                             [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_test_edited_and_restored_only_by_merge_resolutions_keeps_the_seat
1 failed, 27 passed in 11.49s
```
The failure head is `AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit.

## G4 and G6 again, after the history read was added

Round 2's review found that the history read could stand in for the whole-PR read, so the G4 and G6 neutralizations above no longer failed. The fixes: the diff and log reads now share one flag list (`common`), so the G4 neutralization reaches both reads, and the G6 fixture adds `tests/test_later` after the pinned head, which a read of the checkout lists and no read of the pinned head can. Both probes were run again at head `e1c54818381beabdff6e7fe97d91c588a5dae1b4`.

**G6 neutralization:** `[*flags, "%s...%s" % (base_ref, head_sha)]` → `[*flags, "%s...HEAD" % base_ref]` on the `reads = [` line. Run: `-k touching_a_test_file`. **raw red** (exit 1): `1 failed, 26 deselected in 3.53s`, the failure head `AssertionError: assert ['tests/test_...s/test_later'] == ['tests/test_app']`.

**G4 neutralization:** `common = ["--name-only", "-z", "--no-renames", "--ignore-submodules=none"]` → `common = ["--name-only", "-z", "--no-renames"]`. Run: `-k gitlink`. **raw red** (exit 1): `1 failed, 26 deselected in 0.78s`, the failure head `AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']`.

**restore:** the inverse edit for each. **restore receipt:** after G10, G6 and G4 were restored `git status --porcelain` printed nothing (empty).

**raw green** (exit 0, the three light-lane modules): `29 passed in 1.51s`

## G11 — the PR as it stood at every commit (`_light_changed_paths` per-commit read)

- **axis:** round 3's audit found that `--cc` (G10) misses a merge whose result equals one parent's version of the test, and an `-m` read would seat the test reviewer for a test a catch-up merge brings in from the base. The history read is now one `git diff base...<commit>` per commit in `git rev-list base..head`: the PR as it stood at each commit. G9 and G10 describe reads this replaced.

**neutralization:** `for commit in out.split():` → `for commit in out.split()[:0]:` (no per-commit read). Run: `test_light_lane_test_seat_2700.py` and `test_light_lane_retains_test_seat_across_rounds_2700.py`, at head `5fe23828dd24f82b335e5f744dd23608a57f97fd` with the probe uncommitted.

**raw red** (exit 1):
```
...F............FFF.........F                                            [100%]
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_fix_that_restores_the_test_to_base_still_seats_it_on_the_returning_round
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_test_edited_and_restored_only_by_merge_resolutions_keeps_the_seat
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_merges_that_take_a_parents_test_version_keep_the_seat
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_every_read_lists_gitlink_changes
FAILED plugins/superheroes/lib/tests/test_light_lane_retains_test_seat_across_rounds_2700.py::test_test_reviewer_stays_seated_on_the_second_return
5 failed, 24 passed in 11.38s
```
The seat failures read `AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']`; the read-count test reads `assert 3 == 4`.

**restore:** the inverse edit.

## G4 once more — each read asks for gitlink changes itself

- **axis:** round 3's audit found the gitlink fixture still passes when only the whole-PR read loses `--ignore-submodules=none`, because another read supplies the path. `test_every_read_lists_gitlink_changes` records every git call and checks each diff carries the flag.

**neutralization:** on the `reads = [` line, `[*flags, "%s...%s" % (base_ref, head_sha)]` → `[*flags[:-1], "%s...%s" % (base_ref, head_sha)]` (the whole-PR read alone drops the flag). Run: `-k gitlink`.

**raw red** (exit 1): `1 failed, 1 passed, 26 deselected in 0.87s`. The failing test is `test_every_read_lists_gitlink_changes`, head `assert '--ignore-submodules=none' in ['diff', '--name-only', '-z', '--no-renames', '<base>...<head>']`; the gitlink fixture passed, as the audit said it would.

**restore:** the inverse edit. **restore receipt:** after G11 and this probe were restored `git status --porcelain` printed nothing (empty).

**raw green** (exit 0, the three light-lane modules): `30 passed in 2.09s`

## Not run

The order's T1 asks that the detector "must fail on the base commit, where the verb does not exist." That run was not made (it sits outside the 14-invocation budget); on the base the `light-seats` verb is absent, so `SM.main` hits an argparse usage error (`SystemExit`), which the tests do not catch. That is a reading of the code, not a receipt.

(end of record)
