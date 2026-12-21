# Issue 2704 bite-proof: calibration item 24 (mechanical files) and the conflict resolver

**Provenance:** typed and run by the work-order A implementer on 2026-12-21 in the build worktree. The guards are in
`lib/project_config.py` (`_validate_mechanical_files`) and `lib/mechanical_conflict.py` (`plan`, `resolve`, `_run_command`,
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
(section "After the last restore": `105 passed`). A per-element green was not run; the restored line quoted is the receipt.

**Element set:** exactly the ten the order declared. Each section names the axis and which tests went red; where a clause of
a guard has other clauses beside it, the section says which clause was neutralized.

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

## E-res-pristine: the resolver starts only from a pristine worktree (the status clause)

**guarded element:** `resolve`, the `git status --porcelain --untracked-files=all` must-be-empty refusal. **Axis:** an untracked or
modified file refuses `worktree-not-pristine` with nothing touched. The two other clauses of the same guard (HEAD equals `--head`;
`--head` and `--base` are full 40-hex shas) are neutralized by none of this section; they are covered by
`test_row_7_a_head_that_is_not_the_pull_request_head_refuses` and `test_row_7_a_sha_that_is_not_a_full_40_hex_refuses`, which
carry no recorded red here (the order's element set allots one neutralization to the element, and the command budget allowed no more).

**neutralization:** `if code != 0 or text != "":` became `if False and (code != 0 or text != ""):  # NEUTRALIZED`.

**raw red** (`-k "test_row_7_an_untracked or test_row_7_a_modified"`):
```
FF                                                                       [100%]
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'undeclared-changes', 'detail': 'changed outside the declared files: scratch.txt', ...}
    assert ('refused' == 'refused'
        refused and 'undeclared-changes' == 'worktree-not-pristine'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:452: AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'undeclared-changes', 'detail': 'changed outside the declared files: scratch.txt', ...}
E   AssertionError: assert 'undeclared-changes' == 'worktree-not-pristine'
/home/user/superheroes/.claude/worktrees/b2704/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:463: AssertionError: assert 'undeclared-changes' == 'worktree-not-pristine'
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_7_an_untracked_file_refuses_and_nothing_is_touched
FAILED plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_row_7_a_modified_tracked_file_refuses
2 failed, 103 deselected in 1.21s
```
The neutralized resolver went on into the merge and was stopped only by the later delta guard, so the person's own file was
swept into the replay: the clause is the one that keeps it out.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if code != 0 or text != "":`.

## E-res-before-merge: a mixed conflict refuses before the merge starts

**guarded element:** `resolve` step 4, `if not planned["ok"]:`. **Axis:** the refusal comes before `git merge` is run, so nothing
needs aborting and nothing is touched (I2).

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
assertion of the test), as the order asked. The merge-abort afterwards leaves the repository as it was, which is why the test
reads the recorded calls and not only the on-disk state.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if not planned["ok"]:`.

## E-res-delta: the staged tree differs from git's automatic merge only in declared paths

**guarded element:** `resolve` step 7, `if stray:` (the undeclared-changes refusal). **Axis:** a command that also writes an
undeclared file refuses `undeclared-changes`, aborts, and nothing is committed (I5).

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

**guarded element:** `_run_command`, `if proc.returncode != 0:`. **Axis:** a non-zero exit refuses `command-failed`, aborts, and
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
`        source = base_side if entry["rule"] == RULE_LEDGER else conflicted_tree`.

## E-res-timeout-group and E-res-interrupt: the recipe runner waits for its output and stops its group (round 2)

**Provenance:** added by the build session on 2026-12-21 for review findings v2, v8, v17 and v25 of PR 2708 round 2, on fix
commit `fix(superheroes): wait for a recipe's output and stop it on Ctrl-C` in the layer-1 worktree. It replaces the round-1
proof of this axis (finding v4), whose neutralized line, an unconditional group kill after an `os.waitid` loop, no longer
exists: that design killed a worker that was still writing the resolution and used a call macOS lacks. One run carried four
neutralizations, and each red is the test of one element; the fifth element was proved alone after. Command:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py
-q -n auto --tb=line -p no:cacheprovider -k "in_progress or worker or interrupted or platform"`.

**guarded elements and axes:**
- (E-res-operation, sequencer) `"sequencer"` in `_OPERATION_MARKERS`; a paused cherry-pick sequence with no `*_HEAD` file and
  an empty status refuses `worktree-not-pristine` before the merge.
- (E-res-timeout-group) `stop()` in `_run_command`'s `TimeoutExpired` branch; a group still running at the deadline is killed,
  so its worker cannot write after the resolver returns.
- (output wait) `reader.join(<remaining budget>)` and `if reader.is_alive():`; a recipe is finished only when its output has
  closed, so a worker that writes the resolution after its launcher exits is waited for and its output is committed, and a
  worker still holding the output at the deadline refuses `command-failed` and is stopped.
- (E-res-interrupt) `stop()` in the `except BaseException:` branch; a Ctrl-C during the wait stops the group before the
  interruption goes on.
- (finished-recipe kill) `_kill_group(proc.pid)` after a finished recipe; a member that let go of the output and kept running
  cannot write after the commit.

The test `test_the_recipe_wait_needs_no_platform_specific_wait_call` removes `os.waitid` and is green; it has no neutralization
of its own, since the runner no longer names that call.

**neutralizations:** `"sequencer", ` removed from the markers; the timeout branch's `stop()` and the interrupt branch's `stop()`
each became `pass  # NEUTRALIZED stop()`; `reader.join(max(deadline - time.monotonic(), 0))` became `reader.join(0)  #
NEUTRALIZED` and `if reader.is_alive():` became `if False and reader.is_alive():  # NEUTRALIZED`.

**raw red** (the `[gw…] linux` lines, the `+  where` repr lines and the banner dropped, and, unlike the sections above, the
test-file path shortened to `...` in the location and `FAILED` lines; this section's elements lie outside the ten the
preface counts):
```
.FF..F.FF.                                                               [100%]
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'worktree-not-pristine')
.../test_mechanical_conflict_2704.py:643: AssertionError
E   AssertionError: assert '<<<<<<< 1091...42ef0ce3727\n' == 'first=a-pr last=g-main\n'
.../test_mechanical_conflict_2704.py:692: AssertionError
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'command-failed')
.../test_mechanical_conflict_2704.py:700: AssertionError
E   AssertionError: assert not True
.../test_mechanical_conflict_2704.py:732: AssertionError
E   AssertionError: assert not True
.../test_mechanical_conflict_2704.py:672: AssertionError
FAILED ...::test_another_git_operation_in_progress_refuses_and_is_left_alone[sequencer]
FAILED ...::test_a_worker_that_holds_the_output_finishes_the_resolution_after_its_launcher_exits
FAILED ...::test_a_worker_still_holding_the_output_at_the_deadline_refuses_and_is_stopped
FAILED ...::test_an_interrupted_wait_stops_the_command_before_the_interruption_goes_on
FAILED ...::test_a_timed_out_command_leaves_no_worker_that_writes_after_the_resolver_returns
5 failed, 5 passed in 11.10s
```
With the sequencer marker off, the merge was committed over a paused cherry-pick sequence; with the output wait off, git's
conflicted text was committed in place of the worker's resolution, and the worker still holding the output did not refuse;
with either `stop()` off, the worker wrote `late.txt` after the runner had returned or raised.

The fifth element, alone, with `_kill_group(proc.pid)` after a finished recipe made `pass  # NEUTRALIZED _kill_group(proc.pid)`,
`-k "leaves_no_worker_that_writes_after_the_commit"`:
```
F                                                                        [100%]
E   AssertionError: assert not True
.../test_mechanical_conflict_2704.py:682: AssertionError
FAILED ...::test_a_command_that_exits_leaves_no_worker_that_writes_after_the_commit
1 failed in 7.34s
```
The worker that had let go of the output wrote `late.txt` after the commit.

**restore:** the inverse edits; `git status --porcelain` in the worktree then printed nothing (the restored file is byte-equal
to the committed fix). Green after the restore, the first command: `10 passed in 8.64s`.

## E-res-ignored: an ignored local file at a path the base brings in refuses before the merge

**Provenance:** added by the build session on 2026-12-21 for review finding v23 of PR 2708 round 1, on the fix's tree in the
layer-1 worktree. Command: `scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest
plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -n auto --tb=line -k "ignored"`.

**guarded element:** `resolve`, `if in_the_way:` after `_ignored_in_the_way`. **Axis:** an ignored local file at a path the base
side brings in (or a file where an incoming path needs a directory) refuses `worktree-not-pristine` before the merge, and the
local bytes survive; an ignored file the base does not touch does not block.

**neutralization:** `if in_the_way:` became `if False and in_the_way:  # NEUTRALIZED`.

**raw red** (the `[gw…] linux` lines kept, the banner dropped):
```
FF.                                                                      [100%]
[gw0] linux -- Python 3.12.13 /root/.cache/uv/builds-v0/.tmpSdtyeR/bin/python
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'worktree-not-pristine')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:572: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
[gw1] linux -- Python 3.12.13 /root/.cache/uv/builds-v0/.tmpSdtyeR/bin/python
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'worktree-not-pristine')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:584: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_an_ignored_local_file_at_a_path_the_base_brings_in_refuses_before_the_merge
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_an_ignored_file_where_an_incoming_path_needs_a_directory_refuses
2 failed, 1 passed in 2.14s
```
With the guard off, both merges were committed over the ignored local file. The third case (an ignored file the base does not
touch) stays green, as it should.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if in_the_way:`. Green after the restore, the same command:
`3 passed in 2.72s`.

## E-res-operation and E-res-submodules: an operation in progress refuses; the staged-tree check sees submodules

**Provenance:** added by the build session on 2026-12-21 for review findings v7, v28 and v1 of PR 2708 round 1 (second fix
batch), in the layer-1 worktree. One run carried both neutralizations, and each red set is the tests of one element. Command:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_preexisting_merge_2704.py
plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -n auto --tb=line -k "existing_merge or in_progress or submodule"`.

**guarded elements:** (E-res-operation) `resolve`, the `_OPERATION_MARKERS` loop's `if os.path.lexists(...)` refusal; **axis:** a
merge, cherry-pick, revert or rebase already in progress refuses `worktree-not-pristine` with `aborted` false and the operation
left in place. (E-res-submodules) the staged-tree `diff`'s `--ignore-submodules=none`; **axis:** with `diff.ignoreSubmodules=all`
a recipe's undeclared submodule pointer change still refuses `undeclared-changes`.

**neutralizations:** `if os.path.lexists(os.path.join(worktree, text.strip())):` became
`if False and os.path.lexists(os.path.join(worktree, text.strip())):  # NEUTRALIZED`; and the staged-tree diff's
`"--ignore-submodules=none", ` argument was removed (marked `# NEUTRALIZED`).

**raw red** (the `[gw…] linux` lines and the banner dropped):
```
FFFFF                                                                    [100%]
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 128', ...}
    assert False
     +  where False = merge_in_progress()
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_preexisting_merge_2704.py:15: AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 128', ...}
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 128 (merge --abort exited 128)', ...}
    assert ('git-failed' == 'worktree-not-pristine'
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:627: AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 128 (merge --abort exited 128)', ...}
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'undeclared-changes')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:610: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'worktree-not-pristine')
/home/user/superheroes/.claude/worktrees/b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py:627: AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
(the same two lines again for the third operation case)
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_preexisting_merge_2704.py::test_resolve_leaves_an_existing_merge_with_empty_status_alone
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_another_git_operation_in_progress_refuses_and_is_left_alone[CHERRY_PICK_HEAD]
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_an_undeclared_submodule_pointer_is_refused_even_when_local_config_hides_submodules
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_another_git_operation_in_progress_refuses_and_is_left_alone[REVERT_HEAD]
FAILED ../b2704-l1/plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py::test_another_git_operation_in_progress_refuses_and_is_left_alone[rebase-merge]
5 failed in 1.91s
```
With the operation check off, the owner's pending merge was aborted, and a cherry-pick or revert in progress was committed over;
with the submodule flag off, the undeclared pointer was committed.

**restore:** the inverse edits. **restore receipts**, quoted back:
`        if os.path.lexists(os.path.join(worktree, text.strip())):` and
`    code, text = run(["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none", tree, staged])`. Green after the
restore, the same command: `5 passed in 1.53s`.

## E-res-ignored (round 2), E-res-merge-start and E-res-abort-clean: the merge's own paths, no foreign abort, no leftovers

**Provenance:** added by the build session on 2026-12-21 for the round-1 findings of PR 2708 that the round-2 audits read
not discharged (the ignored-file preflight and the merge-start abort), on fix commit `fix(superheroes): read the merge's own
paths and never abort a foreign merge` in the layer-1 worktree. One run carried three neutralizations, and each red is the
test of one element. Command: `scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest
plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py -q -n auto --tb=line -p no:cacheprovider -k "directory_rename
or only_the_pull_request_deleted or another_session_started or no_new_file_after"`.

**guarded elements and axes:**
- (E-res-ignored) `_ignored_in_the_way(run, worktree, head, tree)`, the inventory read against git's own merge tree; an
  ignored local file at a path a directory rename carries a base file to refuses, and an ignored copy of a file only the pull
  request deleted does not block.
- (E-res-merge-start) the `if code != 1:` branch after the merge starts, which refuses without `abort`; a merge another
  session started after the preflight is left in place.
- (E-res-abort-clean) `run(["clean", "-fdq"])` after a successful `merge --abort`; a file a failed recipe created does not
  survive the abort.

**neutralizations:** `_ignored_in_the_way(run, worktree, head, tree)` became `_ignored_in_the_way(run, worktree, head, base)  #
NEUTRALIZED`; the merge-start refusal became `return abort(REASON_GIT_FAILED, "merge exited %s" % code)  # NEUTRALIZED`; and
`code, _ = run(["clean", "-fdq"])` became `code = 0  # NEUTRALIZED run(["clean", "-fdq"])`.

**raw red** (the `[gw…] linux` lines, the `+  where` repr lines and the banner dropped, and the test-file path shortened to
`...`):
```
FFFF                                                                     [100%]
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'worktree-not-pristine', 'detail': 'ignored local files the merge would overwrite: other.txt', ...}
    assert 'refused' == 'committed'
.../test_mechanical_conflict_2704.py:632: AssertionError
E   AssertionError: assert not True
.../test_mechanical_conflict_2704.py:642: AssertionError
E   AssertionError: {'ok': False, 'outcome': 'refused', 'reason': 'git-failed', 'detail': 'merge exited 128', ...}
    assert ('git-failed' == 'git-failed'
        git-failed and True is False)
.../test_mechanical_conflict_2704.py:865: AssertionError
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'worktree-not-pristine')
.../test_mechanical_conflict_2704.py:619: AssertionError
FAILED ...::test_an_ignored_copy_of_a_file_only_the_pull_request_deleted_does_not_block
FAILED ...::test_a_failed_recipe_leaves_no_new_file_after_the_abort
FAILED ...::test_a_merge_another_session_started_after_the_preflight_is_never_aborted
FAILED ...::test_an_ignored_file_where_a_directory_rename_carries_a_base_file_refuses
4 failed in 5.74s
```
Read against the base, the preflight missed the renamed destination (the merge was committed over the local file) and
blocked a deleted file the merge leaves alone; with the abort back, the other session's merge was aborted; with the clean
off, the failed recipe's `partial.txt` survived.

**restore:** the inverse edits; `git status --porcelain` then printed nothing. Green after the restore, the same command:
`4 passed in 5.74s`.

## E-res-rule-seed and the replay order: every rule has a replay decision; recipes run once in declaration order

**Provenance:** added by the build session on 2026-12-21 for the round-1 findings of PR 2708 that the round-2 audits read
not discharged (the shared rule definitions, the replay-order fixture), on fix commit `fix(superheroes): give every
mechanical rule an explicit replay decision` in the layer-1 worktree. The E-res-ledger-base section above quotes the seeding
line as it stood before this commit; it now reads `source = base_side if SEED_FROM[entry["rule"]] == SEED_BASE else
conflicted_tree`, with the same axis. One run carried two neutralizations. Command:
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


## Review round 3 (bounded pass) of PR 2708: E-res-signal-order, E-res-abort-scope and E-res-ignored-conflict

**Provenance:** added by the build session on 2026-12-21 for the bounded fix of PR 2708 review round 3, on fix commit
`fix(superheroes): signal the recipe group before reaping, scope the abort cleanup`. These three elements lie outside the ten
the preface names. One run carried three neutralizations; each red is the test of one element. Command:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py
-q -n auto --tb=line -p no:cacheprovider -k "signal_is_sent_before or appears_after_the_abort or renamed_away"`.

**guarded elements and axes:**
- (E-res-signal-order) `_leader_exited` waits through `waitid(..., WNOWAIT)` (a kqueue exit event on macOS), so the leader
  stays unreaped until `stop()` has sent the last group signal; the group id cannot have passed to another process.
- (E-res-abort-scope) the cleanup after an abort runs `clean -fdq -- <the untracked files listed just before the abort>`, so a
  file that appears after the abort begins (the owner's own) is kept.
- (E-res-ignored-conflict) `_ignored_in_the_way` checks every conflicted path as well as the merge result's paths, so an
  ignored local file at a name both sides renamed away (a conflicted path neither tree holds) refuses before the merge.

**neutralizations:** the `waitid` branch became `if False and ...` (so this Linux host fell back to `Popen.wait`, which
reaps); the cleanup became `clean -fdq` with no paths; and the conflicted paths were dropped from the checked set (`| set()`).
Each carried `# NEUTRALIZED`.

**raw red** (the `[gw…] linux` lines and the `+  where` repr lines dropped; temporary paths shortened to `<tmp>`):
```
FFFF                                                                     [100%]
E   AssertionError: ['reap', 'signal']
    assert ('signal' in ['reap', 'signal'] and 'reap' in ['reap', 'signal'] and 1 < 0)
.../test_mechanical_conflict_2704.py:784: AssertionError: ['reap', 'signal']
E   FileNotFoundError: [Errno 2] No such file or directory: '<tmp>/test_the_abort_cleanup_keeps_a0/repo/owner.txt'
.../test_mechanical_conflict_2704.py:120: FileNotFoundError
E   AssertionError: {'ok': True, 'outcome': 'committed', 'reason': None, 'detail': None, ...}
    assert (None == 'worktree-not-pristine')
.../test_mechanical_conflict_2704.py:820: AssertionError
E   AssertionError: ['reap', 'signal', 'reap']
.../test_mechanical_conflict_2704.py:784: AssertionError: ['reap', 'signal', 'reap']
FAILED ...::test_the_last_group_signal_is_sent_before_the_leader_is_reaped[tools/gen.py-30]
FAILED ...::test_the_abort_cleanup_keeps_a_file_that_appears_after_the_abort_begins
FAILED ...::test_an_ignored_file_at_a_name_both_sides_renamed_away_refuses_before_the_merge
FAILED ...::test_the_last_group_signal_is_sent_before_the_leader_is_reaped[tools/sleep.py-1]
4 failed in 4.99s
```
With a reaping wait both recipe shapes (a finished one and a timed-out one) reap before the signal; with a checkout-wide
clean the owner's file is removed; without the conflicted paths the resolver commits over the ignored file.

**restore:** the inverse edits; `git status --porcelain` then printed nothing. **raw green** after the restore, same
selection: `4 passed in 4.04s`.

**Not covered here:** the kqueue branch cannot run on this Linux host; it is unverified on macOS (disclosed in the PR body).
## After the last restore

`Grep` of `project_config.py` and `mechanical_conflict.py` for `NEUTRALIZED|False and|True or`: `No matches found`. The full new
test file, run once after the last restore (`-q -p no:cacheprovider`, no `-k`):
```
........................................................................ [ 68%]
.................................                                        [100%]
105 passed in 24.16s
```
After that run, only the `# axis:` comments in the two production files were edited (each now cites this record, and
`_run_command` gained the E-res-cmdfail comment); no code line changed. The new file and the three pinned test files together,
run once after those comment edits (`-q -p no:cacheprovider -n auto`): `247 passed in 36.03s`.
