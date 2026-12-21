# Issue 2704 bite-proof: calibration item 24 (mechanical files) and the conflict resolver

**Provenance:** typed and run by the work-order A implementer on 2026-12-21 in the build worktree, and revised by the layer-1 fix
order (L1-fix, the advisor's fix order items 1 to 3: the resolver works in a scratch worktree of its own, a recipe that leaves a
file as it was seeded refuses, a recipe process left running refuses). The guards are in `lib/project_config.py`
(`_validate_mechanical_files`) and `lib/mechanical_conflict.py` (`plan`, `resolve`, `_run_command`, `_group_survivors`,
`seed_and_run`), proved by `lib/tests/test_mechanical_conflict_2704.py` (the test file is never edited during a proof). Each
red ran with one targeted text edit in a production file, marked `# NEUTRALIZED`, and each restore was the inverse edit; the
restored line is quoted in each section. Each command was
`scripts/pinned-python -B -X pycache_prefix=/tmp/sh-pyc-2704 -m pytest plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -p no:cacheprovider --tb=line -k <selection>`.
The captures below are the printed output with the pytest `warning: The UV_NATIVE_TLS ...` line dropped, the blank lines and the
`=== FAILURES ===` banner dropped, and the `+  where` repr lines of the assertion rewrites (the `<function validate_item_value ...>`
dumps) dropped; where a section's capture repeats an identical pair of lines, or repeats a line whose long list repr pytest had
already cut with `...`, the repeat is condensed (marked in the block with a parenthesis or a `...`); the `FAILED` lines, the
progress line and the summary line of each run are verbatim. Nothing else is elided. Nothing is redacted (the shas are those of throwaway test repositories). The red exits
are the bite-proof red halves, not failures of the order.

**Green halves:** the command budget of the order allows one green run after the last restore, not one per element. So each
section's restore receipt is the restored line quoted back, and the one green is the whole file after the last restore
(section "After the last restore": `153 passed, 3 skipped`). A per-element green was not run; the restored line quoted is the receipt.

**Element sets:** the ten of the original order (the first ten sections below, E-cfg-keys to E-res-ledger-base) and the five the
L1-fix order declared: E-res-seed-unchanged, E-res-markers, E-res-straggler, E-res-scratch, E-res-scratch-left. Only the five
new sections were re-run in L1-fix. Every older section was recorded against the tree before L1-fix, on the test names and line
numbers of that tree; its axis still stands (where the section says "aborts" or "pristine", read: the scratch worktree is
discarded, and the caller's checkout is never read), and it was not re-run in this order, so the orchestrator's re-run on the
final head is the receipt for it. Retired by L1-fix, and so removed from this record with their code and tests: E-res-pristine,
E-res-operation, E-res-ignored, E-res-ignored-conflict, E-res-abort-clean, E-res-abort-scope, E-res-merge-start (a merge git
refused to start is no longer "never aborted": nothing is ever aborted, the scratch worktree is discarded) and the
kill-after-success element (a finished recipe's leftover members are no longer signalled after the fact: they refuse the
command).

## E-cfg-keys: an entry has exactly the keys pattern, rule and command

**guarded element:** `_validate_mechanical_files`, the `set(entry) != {"pattern", "rule", "command"}` clause. **Axis:** an
entry with a missing or an extra key is refused as `mechanical-files-entry-shape`.

**neutralization:** `or set(entry) != {"pattern", "rule", "command"}` became `or False and set(entry) != {"pattern", "rule", "command"}  # NEUTRALIZED`.

**raw red** (`-k test_row_1_an_entry_with_the_wrong_keys`):
```
.FFF.                                                                    [100%]
E   KeyError: 'command'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/project_config.py:483: KeyError: 'command'
E   AssertionError: assert None == 'mechanical-files-entry-shape'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:202: AssertionError: assert None == 'mechanical-files-entry-shape'
E   KeyError: 'command'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/project_config.py:483: KeyError: 'command'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_an_entry_with_the_wrong_keys_is_refused[bad1]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_an_entry_with_the_wrong_keys_is_refused[bad2]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_an_entry_with_the_wrong_keys_is_refused[bad3]
3 failed, 2 passed, 100 deselected in 1.39s
```
On the axis: the extra-key case (`bad2`) is red by assertion; the missing-key cases (`bad1`, `bad3`) are red by a `KeyError` (the
later checks read the missing key). The string entry and the `[]` entry stay green, held by the `not isinstance(entry, dict)` clause.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if any(not isinstance(entry, dict) or set(entry) != {"pattern", "rule", "command"}`.

## E-cfg-rule: only generator and ledger

**guarded element:** `_validate_mechanical_files`, `if any(entry["rule"] not in ("generator", "ledger") ...)`. **Axis:** any other rule
is refused as `mechanical-files-rule`.

**neutralization:** `if any(entry["rule"] not in ("generator", "ledger") for entry in value):` became
`if any(False and entry["rule"] not in ("generator", "ledger") for entry in value):  # NEUTRALIZED`.

**raw red** (`-k test_row_1_a_rule`):
```
FFFFF                                                                    [100%]
E   AssertionError: assert None == 'mechanical-files-rule'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:214: AssertionError: assert None == 'mechanical-files-rule'
(the same two lines for each of the five cases: 'Generator', 'script', '', None, 3)
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_rule_other_than_generator_or_ledger_is_refused[Generator]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_rule_other_than_generator_or_ledger_is_refused[script]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_rule_other_than_generator_or_ledger_is_refused[]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_rule_other_than_generator_or_ledger_is_refused[None]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_rule_other_than_generator_or_ledger_is_refused[3]
5 failed, 100 deselected in 1.60s
```

**restore:** the inverse edit. **restore receipt**, quoted back: `    if any(entry["rule"] not in ("generator", "ledger") for entry in value):`.

**Re-run after review finding v5 (PR 2708 round 1):** the literal tuple became `MECHANICAL_RULES`, the rules' one home in
`project_config.py`, which the resolver imports. Re-proved by the build session on 2026-12-21 with the same `-k`: the line
`if any(entry["rule"] not in MECHANICAL_RULES for entry in value):` became
`if any(False and entry["rule"] not in MECHANICAL_RULES for entry in value):  # NEUTRALIZED`, and the run printed
`FFFFF` then the five `FAILED ...test_row_1_a_rule_other_than_generator_or_ledger_is_refused[Generator|script||None|3]` lines and
`5 failed, 111 deselected in 1.52s` (each red `AssertionError: assert None == 'mechanical-files-rule'`). Restored by the inverse
edit; restore receipt: `    if any(entry["rule"] not in MECHANICAL_RULES for entry in value):`.

## E-cfg-pattern: no absolute or ./-led pattern

**guarded element:** `_validate_mechanical_files`, the `pattern.startswith(("/", "./"))` clause. **Axis:** `/x` and `./x` are
refused as `mechanical-files-pattern` (an absolute or dot-led pattern would never match a repo-relative path).

**neutralization:** `or pattern.startswith(("/", "./")) or "\\" in pattern):` became
`or False and pattern.startswith(("/", "./")) or "\\" in pattern):  # NEUTRALIZED`.

**raw red** (`-k test_row_1_a_pattern`):
```
...FF...                                                                 [100%]
E   AssertionError: assert None == 'mechanical-files-pattern'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:208: AssertionError: assert None == 'mechanical-files-pattern'
E   AssertionError: assert None == 'mechanical-files-pattern'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:208: AssertionError: assert None == 'mechanical-files-pattern'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_pattern_that_is_not_a_plain_relative_glob_is_refused[/gen.txt]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_pattern_that_is_not_a_plain_relative_glob_is_refused[./gen.txt]
2 failed, 6 passed, 97 deselected in 1.09s
```
On the axis: the `/gen.txt` and `./gen.txt` cases are red; the other six cases (empty, padded, backslash, non-string) are held by
their own clauses and are not proofs of this clause.

**restore:** the inverse edit. **restore receipt**, quoted back: `                or pattern.startswith(("/", "./")) or "\\" in pattern):`.

## E-cfg-command: a command that spans lines is refused

**guarded element:** `_validate_mechanical_files`, `if "\n" in command or "\r" in command:`. **Axis:** one entry is one
command; a multi-line command is refused as `mechanical-files-command`.

**neutralization:** that line became `if False and ("\n" in command or "\r" in command):  # NEUTRALIZED`.

**raw red** (`-k test_row_1_a_command`):
```
.....FF..                                                                [100%]
E   AssertionError: assert None == 'mechanical-files-command'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:223: AssertionError: assert None == 'mechanical-files-command'
E   AssertionError: assert None == 'mechanical-files-command'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:223: AssertionError: assert None == 'mechanical-files-command'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_command_that_is_not_one_plain_line_is_refused[echo a\necho b]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_1_a_command_that_is_not_one_plain_line_is_refused[echo a\recho b]
2 failed, 7 passed, 96 deselected in 0.54s
```
On the axis: the two multi-line cases are red; the other seven (empty, blank, non-string, unparseable, secret-shaped) are held by
their own clauses and are not proofs of this clause.

**restore:** the inverse edit. **restore receipt**, quoted back: `        if "\n" in command or "\r" in command:`.

## E-plan-all: one undeclared path refuses the whole plan

**guarded element:** `mechanical_conflict.plan`, `ok = not undeclared`. **Axis:** a set with one undeclared path among declared
ones is not ok.

**neutralization:** `ok = not undeclared` became `ok = bool(used)  # NEUTRALIZED` (ok when any path is declared).

**raw red** (`-k "test_row_3_a_mixed or test_row_6"`):
```
FF.                                                                      [100%]
E   assert (True is False)
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:327: assert (True is False)
E   AssertionError: [['rev-parse', 'HEAD'], ['status', '--porcelain', '--untracked-files=all'], ['merge-tree', '--write-tree', '--name-onl..., '--name-only', '--diff-filter=U', '-z'], ['cat-file', '-e', '6de90d0ee3a4441055cc784587130378943deeb6:gen.txt'], ...]
    assert not True
     +  where True = merge_started([...])
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:426: AssertionError: [['rev-parse', 'HEAD'], ...]
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_3_a_mixed_set_refuses_naming_exactly_the_undeclared_paths_sorted
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_6_a_mixed_conflict_refuses_before_any_merge_starts
2 failed, 1 passed, 102 deselected in 1.26s
```
On the axis: the unit test (row 3) and the resolver test (row 6) are red. The wholly-undeclared row-6 test stays green,
since no path is declared and `ok` is still false.

**restore:** the inverse edit. **restore receipt**, quoted back: `    ok = not undeclared`.

## E-res-before-merge: a mixed conflict refuses before any scratch worktree is made

**Recorded before L1-fix, not re-run in it** (the old test is now `test_row_6_a_mixed_conflict_refuses_before_any_scratch_worktree_or_merge`,
which also asserts that no `worktree` call was made and that `scratch` and `scratchRemoved` are None).

**guarded element:** `resolve` step 4, `if not planned["ok"]:`. **Axis:** the refusal comes before `git merge` is run, so nothing
needs discarding and nothing is touched (I2).

**neutralization:** `if not planned["ok"]:` became `if False and not planned["ok"]:  # NEUTRALIZED` (only the step-4 refusal is
disabled, `plan` itself is unchanged, so the merge starts).

**raw red** (`-k test_row_6`):
```
FF                                                                       [100%]
E   AssertionError: [['rev-parse', 'HEAD'], ['status', '--porcelain', '--untracked-files=all'], ['merge-tree', '--write-tree', '--name-onl..., '--name-only', '--diff-filter=U', '-z'], ['cat-file', '-e', '3237936ed2c977e03f1f28d2cbc4ec99294692ce:gen.txt'], ...]
    assert not True
     +  where True = merge_started([...])
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:426: AssertionError: [['rev-parse', 'HEAD'], ...]
E   AssertionError: assert ('git-failed' == 'undeclared-files'
      - undeclared-files
      + git-failed)
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:440: AssertionError: assert ('git-failed' == 'undeclared-files'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_6_a_mixed_conflict_refuses_before_any_merge_starts
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_6_a_conflict_that_is_wholly_undeclared_names_every_path
2 failed, 103 deselected in 1.18s
```
On the axis: the mixed-conflict test is red on its no-merge assertion (`merge_started` over the recorded git calls, the first
assertion of the test), as the order asked.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if not planned["ok"]:`.

## E-res-delta: the staged tree differs from git's automatic merge only in declared paths

**Recorded before L1-fix, not re-run in it** (the old test is now `test_row_9_a_command_that_also_writes_an_undeclared_file_refuses`).

**guarded element:** `resolve` step 7, `if stray:` (the undeclared-changes refusal). **Axis:** a command that also writes an
undeclared file refuses `undeclared-changes` and nothing is committed (I5).

**neutralization:** `if stray:` became `if False and stray:  # NEUTRALIZED`.

**raw red** (`-k test_row_9`):
```
F                                                                        [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert ('committed' == 'refused'
      - refused
      + committed)
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:506: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_9_a_command_that_also_writes_an_undeclared_file_refuses_and_aborts
1 failed, 104 deselected in 0.95s
```

**restore:** the inverse edit. **restore receipt**, quoted back: `    if stray:`.

## E-res-cmdfail: a command that exits non-zero refuses

**Recorded before L1-fix, not re-run in it** (the old test is now `test_row_10_a_command_that_exits_non_zero_refuses`).

**guarded element:** `_run_command`, `if proc.returncode != 0:`. **Axis:** a non-zero exit refuses `command-failed` and
nothing is committed.

**neutralization:** `if proc.returncode != 0:` became `if False and proc.returncode != 0:  # NEUTRALIZED`.

**raw red** (`-k test_row_10`):
```
F                                                                        [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert ('committed' == 'refused'
      - refused
      + committed)
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:517: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_10_a_command_that_exits_non_zero_refuses_and_aborts
1 failed, 104 deselected in 0.88s
```
With the guard off the failing command's merge was committed with the generator path still holding git's conflicted text.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if proc.returncode != 0:`.

## E-res-ledger-base: a ledger path is seeded with the base's version

**Recorded before L1-fix, not re-run in it.**

**guarded element:** `seed_and_run`, `source = base_side if entry["rule"] == RULE_LEDGER else conflicted_tree`. **Axis:** a ledger
path starts from the base's version (I4), so the committed file is the base's version plus the command's line.

**neutralization:** that line became `source = conflicted_tree  # NEUTRALIZED` (every path seeded from git's conflicted text).

**raw red** (`-k test_row_5_a_ledger_conflict`):
```
F                                                                        [100%]
E   AssertionError: assert 'l0\n<<<<<<< ...e2\npr-line\n' == 'l0\nmain-line\npr-line\n'
        l0
      + <<<<<<< 1f17a3e9d010a33569583e09f6eaeb228921f0d8
      + pr-line
      + =======
        main-line
      + >>>>>>> 8a4f0e97cb8122e59f1952c3e8906989cc7eb2e2
        pr-line
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:398: AssertionError: assert 'l0\n<<<<<<< ...e2\npr-line\n' == 'l0\nmain-line\npr-line\n'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_5_a_ledger_conflict_is_committed_as_the_bases_version_plus_the_commands_line
1 failed, 104 deselected in 0.76s
```

**restore:** the inverse edit. **restore receipt**, quoted back:
`        source = base_side if entry["rule"] == RULE_LEDGER else conflicted_tree`. (The line now reads
`source = base_side if SEED_FROM[entry["rule"]] == SEED_BASE else conflicted_tree`, with the same axis.)

## E-res-timeout-group and E-res-interrupt: the recipe runner waits for its output and stops its group (round 2)

**Recorded before L1-fix, not re-run in it.** Of the five elements of the original section two are retired by L1-fix and their
lines are dropped below: (E-res-operation, sequencer) with the `_OPERATION_MARKERS` code, and (finished-recipe kill) with the
kill-after-success; each dropped red is named in the next sentence. The progress line and the summary line are verbatim from
the run that carried all five (`5 failed, 5 passed`). **Provenance:** added by the build session on 2026-12-21 for review
findings v2, v8, v17 and v25 of PR 2708 round 2. Command: `scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest
plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -n auto --tb=line -p no:cacheprovider -k "in_progress or
worker or interrupted or platform"`.

**guarded elements and axes (live):**
- (E-res-timeout-group) `stop()` in `_run_command`'s timeout branch; a group still running at the deadline is killed, so its
  worker cannot write after the resolver returns.
- (output wait) `reader.join(<remaining budget>)` and `if reader.is_alive():`; a recipe is finished only when its output has
  closed, so a worker that writes the resolution after its launcher exits is waited for and its output is committed, and a
  worker still holding the output at the deadline refuses `command-failed` and is stopped.
- (E-res-interrupt) `stop()` in the `except BaseException:` branch; a Ctrl-C during the wait stops the group before the
  interruption goes on.

The test formerly named `test_the_recipe_wait_needs_no_platform_specific_wait_call` removed `os.waitid` and was green; since
L1-fix-2 it is `test_a_platform_with_no_non_reaping_wait_refuses_every_command_as_unable_to_tell` and expects the refusal "could
not tell whether it left a process running" (see E-res-own-listing).

**neutralizations:** the timeout branch's `stop()` and the interrupt branch's `stop()` each became `pass  # NEUTRALIZED stop()`;
`reader.join(max(deadline - time.monotonic(), 0))` became `reader.join(0)  # NEUTRALIZED` and `if reader.is_alive():` became
`if False and reader.is_alive():  # NEUTRALIZED`.

**raw red** (the `[gw…] linux` lines, the `+  where` repr lines and the banner dropped, the test-file path shortened to `...`, and
the sequencer error pair and `FAILED` line of the retired element dropped):
```
.FF..F.FF.                                                               [100%]
E   AssertionError: assert '<<<<<<< 1091...42ef0ce3727\n' == 'first=a-pr last=g-main\n'
.../test_mechanical_conflict_2704.py:692: AssertionError
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'command-failed')
.../test_mechanical_conflict_2704.py:700: AssertionError
E   AssertionError: assert not True
.../test_mechanical_conflict_2704.py:732: AssertionError
E   AssertionError: assert not True
.../test_mechanical_conflict_2704.py:672: AssertionError
FAILED ...::test_a_worker_that_holds_the_output_finishes_the_resolution_after_its_launcher_exits
FAILED ...::test_a_worker_still_holding_the_output_at_the_deadline_refuses_and_is_stopped
FAILED ...::test_an_interrupted_wait_stops_the_command_before_the_interruption_goes_on
FAILED ...::test_a_timed_out_command_leaves_no_worker_that_writes_after_the_resolver_returns
5 failed, 5 passed in 11.10s
```
With the output wait off, git's conflicted text was committed in place of the worker's resolution, and the worker still holding
the output did not refuse; with either `stop()` off, the worker wrote `late.txt` after the runner had returned or raised. (These
four tests keep their names; since L1-fix their late file is an absolute path outside the repository, because the scratch
worktree is gone before a late write could land in it.)

**restore:** the inverse edits. The original section's green after the restore: `10 passed in 8.64s`.

## E-res-submodules: the staged-tree check sees submodules

**Recorded before L1-fix, not re-run in it.** The original section (review findings v7, v28 and v1 of PR 2708 round 1) carried a
second element, E-res-operation, retired by L1-fix; its lines are dropped, the progress and summary lines are verbatim from the
run that carried both (`5 failed`). Command: `scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest
plugins/superheroes/lib/tests/test_preexisting_merge_2704.py plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -n auto
--tb=line -k "existing_merge or in_progress or submodule"`.

**guarded element:** the staged-tree `diff`'s `--ignore-submodules=none` (now in `resolve`, run in the scratch worktree);
**axis:** with `diff.ignoreSubmodules=all` a recipe's undeclared submodule pointer change still refuses `undeclared-changes`.

**neutralization:** the staged-tree diff's `"--ignore-submodules=none", ` argument was removed (marked `# NEUTRALIZED`).

**raw red** (the `[gw…] linux` lines and the banner dropped; the lines of the retired element dropped):
```
FFFFF                                                                    [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'undeclared-changes')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:610: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_an_undeclared_submodule_pointer_is_refused_even_when_local_config_hides_submodules
5 failed in 1.91s
```
With the submodule flag off, the undeclared pointer was committed.

**restore:** the inverse edit. **restore receipt**, quoted back:
`    code, text = run(["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none", tree, staged])` (it now reads
`inside([...])`, with the same arguments).

## E-res-rule-seed and the replay order: every rule has a replay decision; recipes run once in declaration order

**Recorded before L1-fix, not re-run in it.** **Provenance:** added by the build session on 2026-12-21 for the round-1
findings of PR 2708 that the round-2 audits read not discharged (the shared rule definitions, the replay-order fixture), on fix
commit `fix(superheroes): give every mechanical rule an explicit replay decision` in the layer-1 worktree. The E-res-ledger-base
section above quotes the seeding line as it stood before this commit; it now reads `source = base_side if
SEED_FROM[entry["rule"]] == SEED_BASE else conflicted_tree`, with the same axis. One run carried two neutralizations. Command:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py
-q -n auto --tb=line -p no:cacheprovider -k "seed_and_run_runs_each or no_replay_decision or every_accepted_rule"`.

**guarded elements and axes:**
- (E-res-rule-seed) `seed_and_run`'s first loop, `if entry is not None and entry["rule"] not in SEED_FROM:`; a matched rule with
  no replay decision refuses `declaration-malformed` before any git call. `test_every_accepted_rule_has_a_replay_decision`
  pins `SEED_FROM`'s keys to the rules validation accepts and has no neutralization of its own (it reads the table).
- (replay order) `for entry in plan(paths, entries)["entries"]:`; called directly, each matched recipe runs once, in declaration
  order, not once per path in path order.

**neutralizations:** the rule check became `if False and entry is not None and entry["rule"] not in SEED_FROM:  # NEUTRALIZED`;
the run loop became `for entry in [match(p, entries) for p in sorted(paths)]:  # NEUTRALIZED`.

**raw red** (the `[gw…] linux` lines and the banner dropped, and the test-file path shortened to `...`):
```
.FF                                                                      [100%]
E   KeyError: 'future-rule'
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/mechanical_conflict.py:264: KeyError: 'future-rule'
E   AssertionError: assert 'generator\nl...\ngenerator\n' == 'ledger\ngenerator\n'
      + generator
        ledger
        generator
.../test_mechanical_conflict_2704.py:1066: AssertionError: assert 'generator\nl...\ngenerator\n' == 'ledger\ngenerator\n'
FAILED ...::test_seed_and_run_refuses_a_rule_with_no_replay_decision_before_seeding
FAILED ...::test_seed_and_run_runs_each_matched_recipe_once_in_declaration_order
2 failed, 1 passed in 1.14s
```
With the rule check off, an unknown rule crashed the replay instead of refusing; with the per-path loop, the generator ran
first and twice.

**restore:** the inverse edits; `git status --porcelain` then printed nothing. Green after the restore, the same command:
`3 passed in 1.00s`.

## E-res-signal-order: the group signal is sent before the leader is reaped

**Recorded before L1-fix, not re-run in it.** Of the three elements of the original review-round-3 section, two
(E-res-abort-scope and E-res-ignored-conflict) are retired by L1-fix and their lines are dropped; the progress and summary lines
are verbatim from the run that carried all three. **Provenance:** added by the build session on 2026-12-21 for the bounded fix
of PR 2708 review round 3. Command: `scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest
plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -n auto --tb=line -p no:cacheprovider -k "signal_is_sent_before
or appears_after_the_abort or renamed_away"`.

**guarded element:** `_leader_exited` waits through `waitid(..., WNOWAIT)` (a kqueue exit event on macOS), so the leader stays
unreaped until `stop()` has sent the group signal; the group id cannot have passed to another process. The axis comment now
sits in `stop()`.

**neutralization:** the `waitid` branch became `if False and ...  # NEUTRALIZED` (so this Linux host fell back to
`Popen.wait`, which reaps).

**raw red** (the `[gw…] linux` lines and the `+  where` repr lines dropped; the lines of the two retired elements, and of the
finished-recipe case of the signal-order test whose parameter L1-fix deleted, dropped):
```
FFFF                                                                     [100%]
E   AssertionError: ['reap', 'signal', 'reap']
.../test_mechanical_conflict_2704.py:784: AssertionError: ['reap', 'signal', 'reap']
FAILED ...::test_the_last_group_signal_is_sent_before_the_leader_is_reaped[tools/sleep.py-1]
4 failed in 4.99s
```
With a reaping wait the timed-out recipe reaps before the signal. (The test is now
`test_the_group_signal_of_a_timed_out_command_is_sent_before_the_leader_is_reaped`.)

**restore:** the inverse edit; `git status --porcelain` then printed nothing. **raw green** after the restore, same selection:
`4 passed in 4.04s`.

**Not covered here:** the kqueue branch cannot run on this Linux host; it is unverified on macOS (disclosed in the PR body).

## E-res-seed-unchanged: a path a command left exactly as it was seeded refuses (L1-fix, items 1 and 2)

**Provenance:** typed and run by the L1-fix implementer on 2026-12-21 in the layer-1 worktree.

**guarded element:** `seed_and_run`, `if data == seeds[path]:` (the seed is the bytes read right after the seeding checkout, or
None when the seed removed the file; the comparison is after every matched command exited 0). **Axis:** a declared command that
leaves its file as it was seeded refuses `command-failed` naming the path, so git's conflict block (a generator) or the base's
side (a ledger, which drops the pull request's own line) is never committed; one check covers the resolver and the
head-coverage replay, which call the same function.

**neutralization:** `        if data == seeds[path]:` became `        if False and data == seeds[path]:  # NEUTRALIZED`.

**raw red** (`-k "fix_row_1_ or fix_row_2_ or fix_row_5_"`; the `warning: The UV_NATIVE_TLS` line and the `=== FAILURES ===` banner dropped):
```
FFFF                                                                     [100%]
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'command-failed', 'detail': 'gen.txt: holds a git conflict-marker line after the declared commands ran', ...}
    assert ('gen.txt' in 'gen.txt: holds a git conflict-marker line after the declared commands ran' and 'left it as it was seeded' in 'gen.txt: holds a git conflict-marker line after the declared commands ran')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:970: AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'command-failed', 'detail': 'gen.txt: holds a git conflict-marker line after the declared commands ran', ...}
E   AssertionError: assert ('left it as it was seeded' in 'gen.txt: holds a git conflict-marker line after the declared commands ran')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:983: AssertionError: assert ('left it as it was seeded' in 'gen.txt: holds a git conflict-marker line after the declared commands ran')
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'command-failed')
     +  where 'command-failed' = MC.REASON_COMMAND_FAILED
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1021: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'command-failed')
     +  where 'command-failed' = MC.REASON_COMMAND_FAILED
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1029: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_1_a_generator_whose_command_is_true_refuses_and_leaves_the_callers_checkout_alone
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_2_a_generator_that_skips_an_existing_file_refuses
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_5_a_ledger_command_that_does_nothing_refuses
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_5_a_ledger_the_base_removed_whose_command_does_nothing_refuses
4 failed, 150 deselected in 2.90s
```
On the axis: rows 1 and 2 (a generator that does nothing or skips the existing file) are red because, with the seed check off, the
conflict block is still caught, but by the marker refusal and with the marker detail, not the "left it as it was seeded" detail
the rows assert; rows 5 (a ledger whose command does nothing, and a ledger the base removed whose command does nothing) are red
because the base's side was committed (`committed`, not `command-failed`): the marker check cannot see a ledger's clean base
side or a still-absent file. The head-coverage call shape (`test_fix_row_4_the_head_coverage_call_shape...`) is not in this
selection and was not run red.

**restore:** the inverse edit. **restore receipt**, quoted back (`Grep` after the edit): `383:        if data == seeds[path]:`.

## E-res-markers: a path holding a git conflict-marker line after the commands ran refuses (L1-fix, item 1)

**guarded element:** `seed_and_run`, `if data is not None and _holds_marker(data):` (a line, trailing CR stripped, that starts
with `<<<<<<< `, `||||||| ` or `>>>>>>> `, or is exactly one of those three without the space; a line of `=======` alone is not
a marker, so a setext heading underline is not refused). **Axis:** a command that changes the file but leaves git's conflict
block in it (bytes differ from the seed) still refuses `command-failed` with the marker detail.

**neutralization:** `        if data is not None and _holds_marker(data):` became
`        if False and data is not None and _holds_marker(data):  # NEUTRALIZED`.

**raw red** (`-k "fix_row_3_"`; the `warning: The UV_NATIVE_TLS` line and the `=== FAILURES ===` banner dropped):
```
F                                                                        [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'command-failed')
     +  where 'command-failed' = MC.REASON_COMMAND_FAILED
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:990: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_3_a_command_that_appends_to_the_conflicted_file_refuses_with_the_marker_detail
1 failed, 153 deselected in 2.81s
```
With the marker check off, the file with the appended line and git's conflict block still in it was committed. The positive
control for the rule (a generated file whose correct output holds a line of exactly `=======` is committed) is
`test_fix_row_6_a_generated_file_with_a_line_of_equals_signs_is_committed`, with the rule's cases in
`test_the_marker_rule_reads_git_blocks_and_not_a_heading_underline`; neither was run red.

**restore:** the inverse edit. **restore receipt**, quoted back (`Grep` after the edit): `386:        if data is not None and _holds_marker(data):`.

**Review round 1 of the L1 fix (the width git used).** Run by the orchestrator on 2026-12-21. The rule now reads markers at the
width git used for the path as well as at the default 7: `_marker_width` reads the path's `conflict-marker-size` (unset or
unspecified is 7), and a path whose width cannot be read, or that has a `working-tree-encoding`, refuses `command-failed`
(`test_a_path_whose_marker_width_cannot_be_read_refuses`). The guarded line is now `if _holds_marker(data, width):`, and the
width reaches the check in `_holds_marker`. **neutralization:** `        for size in {_MARKER_WIDTH, width}:` became
`        for size in {_MARKER_WIDTH}:  # NEUTRALIZED`. **raw red** (`l1tests.sh -p no:cacheprovider --tb=line -k "width_git_used or
width_git_used_and_the_default"`, the five L1 test files; the `UV_NATIVE_TLS` line, the `bringing up nodes...` lines, the
`=== FAILURES ===` banner, the `[gw…] linux` lines and the `+    where <function _holds_marker ...>` lines dropped):
```
F...FFF                                                                  [100%]
E   AssertionError: assert False is True
     +  where False = <function _holds_marker at 0x7fe70956e980>(b'<<<<<<<<<<<< pr\n', 12)
.../test_mechanical_conflict_2704.py:1058: AssertionError: assert False is True
E   AssertionError: assert False is True
     +  where False = <function _holds_marker at 0x7f87435da980>(b'>>>>>>>>>>>>\n', 12)
.../test_mechanical_conflict_2704.py:1058: AssertionError: assert False is True
E   AssertionError: assert False is True
     +  where False = <function _holds_marker at 0x7f87435da980>(b'||| x\n', 3)
.../test_mechanical_conflict_2704.py:1058: AssertionError: assert False is True
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert None == 'command-failed'
.../test_2704_custom_markers.py:20: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
4 failed, 3 passed in 2.36s
```
With the attribute width dropped, a resolution under `conflict-marker-size=12` committed git's 12-wide conflict block (the
review's break-it test `test_2704_custom_markers.py`), and the unit cases at widths 12 and 3 were not read as markers. The three
passes are the default-width cases, which the neutralized code still reads. **restore:** the inverse edit; restored line
`436:        for size in {_MARKER_WIDTH, width}:`. The green is the run in "After the last restore".

## E-res-straggler: a recipe process still running after the leader exited refuses and is stopped (L1-fix, item 3b)

**guarded element:** `_run_command`, `if survivors:` (the survivors are `_group_survivors(pgid, leader)`: the pids other than the
leader whose group is the command's and whose state is not `Z`, read from `/proc/<pid>/stat` after the last `)`, else from
`ps -A -o pid= -o pgid= -o stat=`). **Axis:** a member of the command's group still running after the leader exited and its
output closed refuses `command-failed` ("exited but left a process running (pid N, ...)"), the group is stopped with the leader
still unreaped, and nothing is staged or committed; a clean finish sends no signal.

**neutralization:** `        if survivors:` became `        if False and survivors:  # NEUTRALIZED`.

**raw red** (`-k "fix_row_7_"`, with `-rs`; the `warning: The UV_NATIVE_TLS` line and the `=== FAILURES ===` banner dropped). The
red is the stubbed-survivor test, `test_fix_row_7_a_survivor_list_that_is_not_empty_refuses_and_stops_the_group`, which names
the survivors itself; the two real-process tests of row 7 skipped (see the disclosure below):
```
Fss                                                                      [100%]
E   AssertionError: None
    assert (None is not None)
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1069: AssertionError: None
SKIPPED [1] plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1083: claude write sandbox: /proc here lists another pid namespace than this process's own
SKIPPED [1] plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1080: claude write sandbox: ps cannot answer here
1 failed, 2 skipped, 151 deselected in 2.60s
```
(With the refusal off, `_run_command` returned None, a clean finish, for a command whose survivors were stubbed as `[4242, 4243]`.)

**Disclosure, Unrunnable here (the real-process half of this element):** the two real-process tests of row 7,
`test_fix_row_7_a_process_left_running_after_the_command_exits_refuses_and_is_stopped[proc]` and `[ps]`, and the unit test
`test_the_leftover_check_lists_a_live_member_of_the_group_and_not_the_leader_or_a_zombie`, skip in this sandbox with reasons
starting `claude write sandbox:` and so have no red here.
- *What blocked the run, quoted:* `ps -A -o pid= -o pgid= -o stat=` printed `fatal library error, lookup self` and exited 1.
  `/proc` lists another pid namespace than the one `os.getpid()` and `Popen.pid` use: a probe printed `my pid 4 ppid 2 pgid 4`,
  `/proc/self/stat: b'11 (python3) R 9 11 1 ...'`, `child pid 5 pgid 5`, `/proc/<child> exists: False`, `listing: [1, 2, 3, 4, 7, 8, 9, 11, 12]`
  (the child appears there as pid 12), and `_group_survivors(child.pid, child.pid + 1)` answered `[]` for a live child.
- *The command and environment that can run it:* the same pytest command with `-k "fix_row_7_"` (and the whole file) in a shell
  whose `/proc` is the shell's own pid namespace and whose `ps` works: the orchestrator's shell and CI.
- *Substitute evidence produced:* the stubbed-survivor test above (red with the refusal off, green restored), and the green run
  of the whole file below. It does not discriminate: that `_read_proc` and `_read_ps` parse the real listings, that a real child is
  found in the group, that the pid file's child is dead within 5 s after `resolve` returns, or that nothing is committed in the
  real-process case; those are asserted only by the skipped tests.
- *Outstanding receipt owned by:* the orchestrator (its re-run of this file's `fix_row_7_` selection and one red of the neutralization above,
  in a shell where the real-process tests run), and CI.
- *A finding, not a proof gap:* in a nested pid namespace like this sandbox's, the check cannot see the command's group and
  answers "no survivors" (`[]`), not "cannot tell" (`None`): a leftover process goes unseen there. Detecting that case (for
  example, `/proc/self/stat`'s pid differing from `os.getpid()`) and answering None is outside the order's contract and was not
  built; it is reported for the orchestrator to decide.

**restore:** the inverse edit. **restore receipt**, quoted back (`Grep` after the edit): `313:        if survivors:`.

## E-res-scratch: the resolver merges, runs and commits only in its own scratch worktree (L1-fix, item 3a)

**guarded element:** `resolve`, `inside = make_git(worktree)` (the runner for the merge, the seeding, `add -A`, `write-tree`, the
staged-delta `diff`, `commit` and the final `rev-parse`). **Axis:** the caller's checkout is never written: an untracked file and
an ignored file in the caller's checkout at paths the base brings in are byte-for-byte the same after a resolution that commits
(it used to refuse), and the caller's HEAD, branch, index and status are unchanged.

**neutralization:** `        inside = make_git(worktree)` became `        inside = make_git(repo)  # NEUTRALIZED` (the merge and every
later git step run in the caller's checkout).

**raw red** (`-k "fix_row_9_"`; the `warning: The UV_NATIVE_TLS` line and the `=== FAILURES ===` banner dropped):
```
F                                                                        [100%]
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 2', ...}
    assert 'refused' == 'committed'
      
      - committed
      + refused
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1135: AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 2', ...}
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_9_the_callers_checkout_is_never_touched_and_a_file_there_the_merge_writes_does_not_refuse
1 failed, 153 deselected in 1.00s
```
With the merge in the caller's checkout, git refused to overwrite the caller's untracked file (exit 2) and the resolution refused;
in the scratch worktree the same inputs commit.

**restore:** the inverse edit. **restore receipt**, quoted back (`Grep` after the edit): `464:        inside = make_git(worktree)`.

## E-res-scratch-left: a failed removal leaves the scratch where it is and says so (L1-fix, item 3a)

**guarded element:** `resolve`'s `finally`, `if code == 0:` around the only by-hand step (`os.rmdir` of the resolver's own empty
parent); with no `else`, a failed `worktree remove` leaves the worktree, its registration and its directory alone. **Axis:** a
failed removal gives `scratchRemoved: False`, the scratch path still exists, `git worktree list` from the caller still names it,
and nothing deletes or prunes it.

**neutralization:** after the `os.rmdir(scratch)` line, two lines were added: `        else:  # NEUTRALIZED` and
`            __import__("shutil").rmtree(scratch)  # NEUTRALIZED` (delete the scratch after a failed removal).

**raw red** (`-k "fix_row_10_"`; the `warning: The UV_NATIVE_TLS` line and the `=== FAILURES ===` banner dropped):
```
F                                                                        [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert False
     +  where False = <function isdir at 0x7f9dbd3bd4e0>('/tmp/claude-0/mechanical-conflict-7b5h1483/mechanical-conflict-7b5h1483')
     +    where <function isdir at 0x7f9dbd3bd4e0> = <module 'posixpath' (frozen)>.isdir
     +      where <module 'posixpath' (frozen)> = os.path

During handling of the above exception, another exception occurred:
E   FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/mechanical-conflict-7b5h1483'
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1172: FileNotFoundError: [Errno 2] No such file or directory: '/tmp/claude-0/mechanical-conflict-7b5h1483'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_fix_row_10_a_worktree_remove_that_fails_leaves_the_scratch_and_says_so
1 failed, 153 deselected in 0.92s
```
The red is the test's `os.path.isdir(got["scratch"])` (the scratch directory was deleted); the `FileNotFoundError` after it is
the test's own clean-up `os.rmdir` of the directory the neutralized code had already removed.

**restore:** the inverse edit (both added lines removed). **restore receipt**, quoted back (`Grep` after the edit, three lines of
context):
```
509-        # axis: E-res-scratch-left a failed removal leaves the scratch where it is and says so; nothing deletes it by hand — see bite-proof record i2704_mechanical_conflict
510-        if code == 0:
511-            with contextlib.suppress(OSError):
512:                os.rmdir(scratch)  # the now-empty parent this call made, and nothing else
513-
514-
515-def _emit(payload):
```

## E-res-own-listing: a process listing is trusted only when it holds the leader (L1-fix-2)

**guarded element:** `_group_survivors`, `if rows is not None and any(row[0] == leader for row in rows):` (the `# axis:
E-res-own-listing` line sits above it). **Axis:** a listing that does not hold the still-unreaped leader is not this process's own
(`/proc` of another pid namespace, answering `[]` for a live child); it is not trusted: `/proc` is tried, then `ps`, and when
neither holds the leader the answer is None ("could not tell whether it left a process running", the command refuses). The
leader is unreaped on the `waitid`/`WNOWAIT` and kqueue paths of `_leader_exited`; on its last fallback `Popen.wait` reaps it, so
no listing holds it and every command refuses (the advisor's ruling: a leftover check that cannot be made counts as a failure).

**neutralization:** `        if rows is not None and any(row[0] == leader for row in rows):` became
`        if rows is not None:  # NEUTRALIZED` (the leader-presence condition dropped).

**raw red** (`-k "foreign_proc or trusts_a_listing or non_reaping"`, `--tb=line`; the `warning: The UV_NATIVE_TLS` line, the
`bringing up nodes...` lines, the `=== FAILURES ===` banner and the `[gw…] linux` lines dropped; the test-file path shortened to
`...`):
```
FFFF.F                                                                   [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert None == 'command-failed'
.../test_mechanical_conflict_2704.py:1138: AssertionError
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert None == 'command-failed'
.../test_mechanical_conflict_2704.py:1146: AssertionError
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert None == 'command-failed'
.../test_mechanical_conflict_2704.py:678: AssertionError
E   assert [500, 501] is None
.../test_mechanical_conflict_2704.py:1175: assert [500, 501] is None
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert None == 'command-failed'
.../test_mechanical_conflict_2704.py:1165: AssertionError
FAILED ...::test_a_foreign_proc_listing_and_no_ps_refuses_could_not_tell
FAILED ...::test_a_foreign_proc_listing_and_a_foreign_ps_listing_refuses_could_not_tell
FAILED ...::test_a_platform_with_no_non_reaping_wait_refuses_every_command_as_unable_to_tell
FAILED ...::test_group_survivors_trusts_a_listing_only_when_it_holds_the_leader
FAILED ...::test_a_foreign_proc_listing_and_a_ps_listing_with_a_live_group_member_refuses_and_stops_the_group
5 failed, 1 passed in 3.84s
```
With the condition off, a foreign `/proc` listing answered "no survivors" and the resolution committed (tests 1, the foreign-ps
case, and the reaping-fallback test, which in this sandbox reads the real foreign `/proc`), and with a live group member in the
`ps` listing the foreign `/proc` answer won and the refusal "left a process running" did not happen (test 3); the unit test saw
`[500, 501]` for a listing that held no leader. The one pass is the case where `ps` holds the leader and no other member
(`test_a_foreign_proc_listing_falls_back_to_a_ps_listing_that_holds_the_leader`): a committed resolution is also what the
neutralized code does there, so that test does not discriminate this element; it guards the `ps` fallback going through.

**restore:** the inverse edit. **restore receipt**, quoted back (`Grep` after the edit, three lines before and two after):
```
256-    for read in (_read_proc, _read_ps):
257-        rows = read()
258-        # axis: E-res-own-listing a listing is trusted only when it holds the leader, so another pid namespace is not read as "no survivors" — see bite-proof record i2704_mechanical_conflict
259:        if rows is not None and any(row[0] == leader for row in rows):
260-            return sorted(pid for pid, state, pgrp in rows if pgrp == pgid and pid != leader and state != "Z")
261-    return None
```

**raw green** (same command, same dropped lines):
```
......                                                                   [100%]
6 passed in 4.17s
```

**Review round 1 of the L1 fix (a colliding pid).** Run by the orchestrator on 2026-12-21. A foreign listing can hold a process
whose pid equals the leader's number in another namespace; the rule now trusts a listing only when its leader row leads its own
group (`pgrp == leader`, which the leader of a `start_new_session` group always does). **neutralization:**
`        if rows is not None and any(row[0] == leader and row[2] == leader for row in rows):` became
`        if rows is not None and any(row[0] == leader for row in rows):  # NEUTRALIZED`. **raw red** (`l1tests.sh -p no:cacheprovider
--tb=line -k "colliding_pid or foreign_proc or trusts_a_listing or non_reaping"`; the same lines dropped as above):
```
......F                                                                  [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert None == 'command-failed'
.../test_2704_listing_identity.py:16: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
1 failed, 6 passed in 4.71s
```
With the group condition off, a foreign listing holding a colliding pid in another group answered "no survivors" and the
resolution committed (the review's break-it test; the test's `/proc` stand-in holds no leader row, so the colliding row came
through the `ps` fallback the test supplies). The six passes are the earlier element's cases, which the older condition
already decides. A foreign process that collides with the leader's pid and also leads its own group is still read as this
listing: that residue is a finding left for the owner, not guarded here. **restore:** the inverse edit; restored line
`263:        if rows is not None and any(row[0] == leader and row[2] == leader for row in rows):`.

## E-res-routing: a recipe runs with git's routing variables cleared (L1 fix, review round 1)

**guarded element:** `_run_command`, `env = {k: v for k, v in os.environ.items() if k not in git_routing.GIT_ROUTING_VARS}`,
passed to `Popen` (the `# axis: E-res-routing` line sits above it). **Axis:** a recipe run from a caller whose environment sets
`GIT_DIR`, `GIT_INDEX_FILE` or another of git's routing variables (a git hook, a nested git call) reaches the scratch worktree,
never the caller's repository: the variables are dropped from the recipe's environment, and every other variable (`PATH`) is
kept. Run by the orchestrator on 2026-12-21.

**neutralization:** the line became `        env = dict(os.environ)  # NEUTRALIZED`.

**raw red** (`l1tests.sh -p no:cacheprovider --tb=line -k "routing_variables_cleared"`; the same lines dropped as above, and the
environment dump pytest printed is cut to its first keys, with the values of the other keys redacted as `...`; it held no secret,
the cut is for length):
```
F                                                                        [100%]
E   AssertionError: [{'AI_AGENT': ..., 'ANGLE_FEATURE_OVERRIDES_ENABLED': ..., ...}]
    assert (1 == 1 and not ({'AI_AGENT', 'ANGLE_FEATURE_OVERRIDES_ENABLED', ...} & {'GIT_ALTERNATE_OBJECT_DIRECTORIES', 'GIT_COMMON_DIR', 'GIT_CONFIG', 'GIT_CONFIG_GLOBAL', 'GIT_CONFIG_SYSTEM', 'GIT_DIR', ...}))
.../test_mechanical_conflict_2704.py:1097: AssertionError: [{...}]
1 failed in 3.98s
```
With the environment passed through, the recipe saw `GIT_DIR` and `GIT_INDEX_FILE` (the test's spy recorded them). The test's
second assertion (the caller's index is unchanged after a recipe runs `git update-index --add`) is not reached on the red,
because the first assertion fails first. **restore:** the inverse edit; restored line
`281:        env = {k: v for k, v in os.environ.items() if k not in git_routing.GIT_ROUTING_VARS}`.

## Review round 2 of the L1 fix: the seeded width, a width git can parse, the path's encoding, a /proc of this namespace

Run by the orchestrator on 2026-12-21, all four neutralizations in place at once; each test below exercises one of them alone.

- **E-res-markers, seeded width.** `seed_and_run` reads each conflicted path's rule (`_marker_rule`: width and
  `working-tree-encoding`) after the seed is in place and before any command runs, and the post-check uses that width, so a recipe
  that sets the width back (an untracked `info/attributes`, which no undeclared-change check sees) cannot hide git's markers.
  **neutralization:** `        width, encoding, _ = rules[path]` became `        width, encoding, _ = _marker_rule(run, path)  # NEUTRALIZED`.
- **E-res-markers, width parse.** `if not (size.isascii() and size.isdigit()) or int(size) < 1:` became
  `if not (size.isdigit()) or int(size) < 1:  # NEUTRALIZED` (`'²'.isdigit()` is true and `int('²')` raises).
- **E-res-markers, encoding.** A path with a `working-tree-encoding` is no longer refused: its bytes are decoded from that encoding
  to UTF-8 before the marker check (`_as_text`), and bytes that do not decode refuse. **neutralization:** `    if encoding is None:`
  became `    if True or encoding is None:  # NEUTRALIZED`.
- **E-res-own-listing, namespace.** `_group_survivors` returns None (the command counts as failed) when `/proc` exists and
  `/proc/self` does not name this pid (`_proc_is_ours`); `ps` reads the same `/proc`. **neutralization:** `    if not _proc_is_ours():`
  became `    if False and not _proc_is_ours():  # NEUTRALIZED`.

**raw red** (`l1tests.sh -k "drops_the_marker_width or cannot_be_read or working_tree_encoding or not_this_namespaces"`; the
`UV_NATIVE_TLS` and `bringing up nodes...` lines and the `[gw…] linux` lines dropped, tracebacks cut to their last frame):
```
..FFFF                                                                   [100%]
mechanical_conflict.py:446: in _marker_rule
    if not (size.isdigit()) or int(size) < 1:  # NEUTRALIZED
E   ValueError: invalid literal for int() with base 10: '²'
test_mechanical_conflict_2704.py:1180: in test_a_proc_that_is_not_this_namespaces_own_is_not_trusted
E   assert [] is None
test_mechanical_conflict_2704.py:1092: in test_a_path_with_a_working_tree_encoding_is_read_in_it
E   AssertionError: assert (not False and False)
E    +  where False = <function _holds_marker ...>(b'\xff\xfe<\x00<\x00<\x00<\x00<\x00<\x00<\x00 \x00p\x00r\x00\n\x00')
4 failed, 2 passed in 2.69s
```
The fourth failure in that run was the seeded-width test failing on a different guard (the recipe then rewrote the tracked
`.gitattributes`, which the undeclared-change check refuses), so the test was moved to `info/attributes` and run red alone
(`-k "drops_the_marker_width"`):
```
F                                                                        [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
E   assert (None == 'command-failed')
1 failed in 4.31s
```
With the width read after the recipe, git's 12-wide block was committed. The two passes in the first run are the `wide` and `0`
cases, which the neutralized parse still refuses. **restore:** the four inverse edits; `Grep` of `mechanical_conflict.py` for
`NEUTRALIZED`: `No matches found`. **raw green** (`l1tests.sh`, no `-k`; the same lines dropped): `177 passed in 21.56s`.

## The bounded pass of the L1 fix review: the seeded and the final rule

Run by the orchestrator on 2026-12-21. The rule a path was seeded with (`seeded`, read before any command runs) and the rule
read after the commands (the one `git add -A` stages with) are both used: the output is decoded in each rule's encoding and read
at each rule's width, and either rule unreadable refuses. A rule is no longer refused before the commands run, so a recipe that
removes the path is not refused for its width (`test_a_recipe_that_removes_a_path_with_an_unreadable_width_is_not_refused_for_the_width`;
not run red). **neutralization:** `        rules = (seeded[path], _marker_rule(run, path))  # ...` became
`        rules = (seeded[path], seeded[path])  # NEUTRALIZED`. **raw red** (`l1tests.sh --tb=line -k "another_encoding or
drops_the_marker_width or unreadable_width"`; the `UV_NATIVE_TLS`, `bringing up nodes...` and `[gw…] linux` lines dropped):
```
..F                                                                      [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'command-failed')
.../test_mechanical_conflict_2704.py:1106: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
1 failed, 2 passed in 1.97s
```
A recipe that kept git's conflict block, wrote it in UTF-16 and set `working-tree-encoding=UTF-16` (in untracked attributes)
committed the block when only the seeded rule was read. **restore:** the inverse edit. **raw green** (`l1tests.sh`, no `-k`):
`179 passed in 22.85s`.

## After the last restore

`Grep` of `project_config.py` and `mechanical_conflict.py` for `NEUTRALIZED|False and|True or|shutil`: `No matches found`. The three
test files named by the order (`test_mechanical_conflict_2704.py`, `test_preexisting_merge_2704.py`,
`test_unreadable_declaration_2704.py`), run once after the last restore (`-q -p no:cacheprovider -n auto -rs`, no `-k`):
```
........................................................................ [ 46%]
.......................................ss...s........................... [ 92%]
............                                                             [100%]
SKIPPED [1] plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1083: claude write sandbox: /proc here lists another pid namespace than this process's own
SKIPPED [1] plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1080: claude write sandbox: ps cannot answer here
SKIPPED [1] plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:1116: claude write sandbox: /proc here lists another pid namespace than this process's own
153 passed, 3 skipped in 17.75s
```
After that run no production line was edited (the five neutralizations had all been restored before it, and the only later change is
this record).

**After the review round 1 restores** (the three red runs above): `Grep` of `mechanical_conflict.py` for
`NEUTRALIZED|False and|True or`: `No matches found`. The five L1 test files (`l1tests.sh -p no:cacheprovider`, no `-k`; the
`UV_NATIVE_TLS` and `bringing up nodes...` lines dropped), run once by the orchestrator on 2026-12-21:
```
........................................................................ [ 41%]
........................................................................ [ 83%]
............................                                             [100%]
172 passed in 16.95s
```
