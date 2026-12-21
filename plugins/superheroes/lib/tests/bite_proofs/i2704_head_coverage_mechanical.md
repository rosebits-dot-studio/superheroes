# Issue 2704 bite-proof: the mechanical-resolution proof in the head-coverage check (`--mechanical`)

**Provenance:** typed and run by the work-order-B implementer on 2026-12-21 in the build worktree. The guards are in
`lib/head_coverage.py` (`check`, `_with_mechanical`, `_mechanical_proof`, `_mechanical_steps`, `_mechanical_replay`), proved by
`lib/tests/test_head_coverage_mechanical_2704.py` (the test file is never edited between a red and its green). Each red ran
with one targeted text edit in `head_coverage.py`, and each restore was the inverse edit. After the last restore a search of
`head_coverage.py` for `False and`, `True or` and `NEUTRALIZED` found nothing. Each red command was
`scripts/pinned-python -B -X pycache_prefix=/tmp/sh-pyc-2704b -m pytest plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py -q -p no:cacheprovider --tb=line -k <selection>`.
The captures below are the printed output with the pytest `warning: The UV_NATIVE_TLS ...` line dropped, the blank lines and
the `=== FAILURES ===` banner dropped, and the long dict reprs cut where they show `...` (that cut is pytest's own). Nothing
else is elided and nothing is redacted (the shas are those of throwaway test repositories). The red exits are the bite-proof red
halves, not failures of the order.

**One green for all.** The order's budget allowed one green after the last restore, so the single green below (the whole new
file, run after the last restore) is every element's green. It is quoted once and referred to from each section:

```
.............................................                            [100%]
45 passed in 31.93s
```

**Restore receipt for the whole file.** After the last restore, the guard lines read as follows (a search of
`head_coverage.py` with line numbers): `669:        if not mechanical:`, `912:        if len(parents) != 2:`,
`919:        if code != 0:` (followed by the `not-a-bring-current` return naming "not the base or its ancestor"),
`921:        if p1 != x and p1 not in new:`, `932:        if not planned["ok"]:`, `971:            if text.strip() != merge:`,
`982:            if written != wanted:`, `1001:    if read["reason"] is not None:` and
`1030:    if got["certified"] is None or any(_token_of(line) in _UNION_UNREAD_WHY for line in got["why"]):`; the seeding call
reads `seed_and_run(inside, worktree, step["paths"], entries, step["p2"], step["tree"],` (line 962). No `False and` remains.
(The line numbers are those of the final search, taken after the last restore; the search printed exactly these lines.)

The proof rests on this rule: with the flag, the check answers proven only when every new commit is a bring-current merge,
every changed and conflicting path is declared, and a replay in a throwaway worktree writes the merge's own tree; every other
case leaves the answer as it was. The guards below are the reasons it is refused. Several sit behind other guards, so one
neutralization turns only some of a guard's tests red; each section says which went red and which were held by another guard.

## E-m-absent (M1): without the flag the result is today's, key set included

**guarded element:** `check`, `if not mechanical: return got`. **Axis:** the proof path is never entered, and no `mechanical`
key or line appears, unless the caller asked.

**neutralization:** `if not mechanical:` became `if False and not mechanical:`.

**raw red** (`-k test_row_10`; the test patches `_with_mechanical` and `_mechanical_proof` to raise, so a path that enters the
proof without the flag reads `check-failed`):
```
F                                                                        [100%]
E   AssertionError: assert {'answer': 'n...2eac1f3', ...} == {'answer': 'j...2eac1f3', ...}
      Omitting 4 identical items, use -vv to show
      Differing items:
      {'certified': None} != {'certified': 'a696475661ad63d8e01b16137caa10e6b0a04602'}
      {'hunks': []} != {'hunks': [{'file': 'entries.ledger', 'merge': 'ed9c59e27b93bbdb66df34e844283dc1b2eac1f3', 'parents': ['a696475661ad63...b0a04602', '3d4da07d713024a3477e741e1b40a4e97a14c891'], 'mergeBase': 'e424b72fd7afdc8ec3d512a8f6ef554455aee7ba', ...}]}
      {'commits': []} != {'commits': [{'sha': 'ed9c59e27b93bbdb66df34e844283dc1b2eac1f3', 'author': 't@example.com'}]}
      {'files': []} != {'files': ['entries.ledger', 'values.gen']}...
      ...Full output truncated, use '-vv' to show
.../test_head_coverage_mechanical_2704.py:397: AssertionError: assert {'answer': 'n...2eac1f3', ...} == {'answer': 'j...2eac1f3', ...}
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_10_without_the_flag_the_result_has_no_mechanical_key_and_no_mechanical_line
1 failed, 44 deselected in 2.17s
```

**restore:** the inverse edit. **restore receipt**, quoted back: `        if not mechanical:` then `            return got`. **raw green:** the
single green above.

## E-m-consulted (M2): a check that could not read its inputs does not consult the proof

**guarded element:** `_with_mechanical`, `if got["certified"] is None or any(_token_of(line) in _UNION_UNREAD_WHY ...): return
_mechanical_ignored(got, "not-consulted")`. **Axis:** an unusable record, an invalid base or head and an unreadable diff read
`not-consulted`, never an answer from the proof.

**neutralization:** the condition became `False and (got["certified"] is None or any(...))`.

**raw red** (`-k "row_11_an_unusable or row_11_invalid"`):
```
FF                                                                       [100%]
E   AssertionError: assert (False is False and 'git-failed' == 'not-consulted'
      - not-consulted
      + git-failed)
.../test_head_coverage_mechanical_2704.py:424: AssertionError: assert (False is False and 'git-failed' == 'not-consulted'
E   AssertionError: assert 'git-failed' == 'not-consulted'
      - not-consulted
      + git-failed)
.../test_head_coverage_mechanical_2704.py:433: AssertionError: assert 'git-failed' == 'not-consulted'
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_11_an_unusable_record_is_not_consulted
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_11_invalid_inputs_and_an_unreadable_diff_are_not_consulted
2 failed, 43 deselected in 3.11s
```
On the axis: both tests are red on the reason word, by two different paths (wording corrected in review round 2 of PR 2709).
At line 424 (an unusable record) the proof is entered with no certified commit, git cannot read `rev-list ... --not None`,
and `git-failed` holds the answer unchanged. At line 433 (an invalid head) `_check` has already built its result from the
record, so the certified commit is kept; the proof is entered with the invalid head, and git fails on that head instead.
In both, the *answer* is held by the git failure, and the guard's own claim (the reason, and that the proof is never
consulted) is what goes red. The red at line 433 stops that test before its unreadable-diff arm runs, so this run does not
show the unreadable-diff arm biting; the isolated unreadable-diff test recorded further down in this file does.

**restore:** the inverse edit. **restore receipt**, quoted back: `    if got["certified"] is None or any(_token_of(line) in _UNION_UNREAD_WHY for line in got["why"]):`
(line 1030). **raw green:** the single green above.

## E-m-topology-merge (M3): every new commit is a two-parent merge

**guarded element:** `_mechanical_steps`, `if len(parents) != 2: return ... "not-a-bring-current"`. **Axis:** a plain commit
that only regenerates a declared file is never covered.

**neutralization:** `if len(parents) != 2:` became `if False and len(parents) != 2:` (the parents are read as
`p1, p2 = parents[0], parents[-1]`, so a one-parent commit does not crash the unpack).

**raw red** (`-k row_5`):
```
.F.                                                                      [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': '492fa361e516acaeb7dd4218ea5ec6393a807b43', 'head': 'f499ac90854a10651cfb432a9f002a87555a88e9', ...}
    assert (True is False)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: {'answer': 'proven', 'why': [...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_5_a_plain_commit_on_a_base_that_holds_the_reviewed_commit_is_refused_by_the_merge_rule_alone
1 failed, 2 passed, 42 deselected in 0.88s
```
**Disclosure (another guard holds one test).** The red is the test built for this guard alone (the base is the reviewed commit,
so a one-parent commit's only parent is an ancestor of the base). The other plain-commit test
(`test_row_5_a_plain_commit_that_only_regenerates_a_declared_file_reads_not_a_bring_current`) stays green with this guard off,
because its one-parent commit then reads its parent X as the second parent, and X is not an ancestor of the moved base:
E-m-topology-base refuses it. It is not a proof of this guard. The third test (no new commit) is unrelated and stays green.

**restore:** the inverse edit. **restore receipt**, quoted back: `        if len(parents) != 2:` (line 912). **raw green:** the single green above.

## E-m-topology-base (M3): the second parent is the base or an ancestor of it

**guarded element:** `_mechanical_steps`, `if code != 0: return ... "not-a-bring-current"` after `merge-base --is-ancestor p2 base`.
**Axis:** a merge of a side branch is never read as the base brought in.

**neutralization:** `if code != 0:` became `if False and code != 0:` (the earlier `code not in (0, 1)` git-failure check stays).

**raw red** (`-k row_6`):
```
F.                                                                       [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': 'ad33db201ead3d47c0f50cd9348b10790521483f', 'head': '2b3694abb2f92cd397c86026e52594e04652872f', ...}
    assert (True is False)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: {'answer': 'proven', 'why': [...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_6_a_merge_whose_second_parent_is_not_the_base_or_an_ancestor_reads_not_a_bring_current
1 failed, 1 passed, 43 deselected in 1.21s
```
**Disclosure.** The test for a merge built on an older commit stays green with this guard off: its first parent is neither X
nor a new commit, so the first-parent guard (below) refuses it. The red test builds a merge of X and the pull request's own
first leg, a commit reachable from X and not an ancestor of the base, so no other guard applies.

**restore:** the inverse edit. **restore receipt**, quoted back: `        if code != 0:` then
`            return None, _mechanical_state("not-a-bring-current", "%s merges a commit that is not the base or its ancestor" % merge[:8])`
(lines 919-920). **raw green:** the single green above.

## E-m-declared (M4): the delta and the conflicts are all declared

**guarded element:** `_mechanical_steps`, `if not planned["ok"]: return ... "undeclared"`. **Axis:** an extra changed file
outside the declared list, and an undeclared conflicting path a hand resolution settled, are never covered.

**neutralization:** `if not planned["ok"]:` became `if False and not planned["ok"]:`.

**raw red** (`-k "row_2 or row_7"`):
```
FF                                                                       [100%]
E   AssertionError: {'answer': 'needs-review', 'why': ['behaviour-change: not only prose or comment lines: entries.ledger, settings.cfg, v...ed'], 'certified': '802064e859d68ea1b920d7b89f043eefeca43b7c', 'head': 'fda7067855e5bd89e1dbe2aa9f9533b3836ab993', ...}
    assert (False is False and 'git-failed' == 'undeclared'
      - undeclared
      + git-failed)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: ...
E   AssertionError: {'answer': 'judgement', 'why': ['conflict-fix: every new commit is a merge by the builder that brings the base in; the...ed'], 'certified': '6c5275abd0003e565e26ec27e6bfac25607a21a7', 'head': '470594e36dabe2a6f80d7c309e32b1072886fb38', ...}
    assert (False is False and 'git-failed' == 'undeclared'
      - undeclared
      + git-failed)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: ...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_2_an_extra_changed_file_outside_the_declared_list_reads_undeclared
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_7_an_undeclared_conflicting_path_that_a_hand_resolution_settled_reads_undeclared
2 failed, 43 deselected in 1.44s
```
**Disclosure (another guard holds the answer; its module is outside this order's surface).** With this guard off the answer
is still not proven: `mechanical_conflict.seed_and_run` (order A's module, which this order may not change) refuses any path
with no declared entry and reads `git-failed`. Both tests are red on the reason word (`git-failed` for `undeclared`) and on
`mechanical.undeclared`, which this guard alone fills. The red with that second guard also off was not produced: it lies in
`mechanical_conflict.py`, outside the surface. So this guard's protection of the *answer* is held by order A's guard; this
guard's own claim is the reason and the listed paths.

**restore:** the inverse edit. **restore receipt**, quoted back: `        if not planned["ok"]:` (line 932). **raw green:** the single green above.

## E-m-seed (M5): the replay seeds each path from its side before the command runs

**guarded element:** `_mechanical_replay`, the call `seed_and_run(inside, worktree, step["paths"], entries, step["p2"], step["tree"], ...)`.
**Axis:** a generator that skips an existing output file cannot pass on the committed bytes.

**neutralization:** the call's `step["p2"], step["tree"]` became `merge, merge`, so every path is seeded from the merge's own
committed version and the committed bytes stay (the commands still run).

**raw red** (`-k row_4`):
```
F                                                                        [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': 'c8e34d167cedfadb3156ae0fb96ca64049833586', 'head': 'b7fd496647b96e31caa41ef1077c19f8524624e2', ...}
    assert (True is False)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: {'answer': 'proven', 'why': [...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_4_a_generator_that_skips_an_existing_file_reads_not_reproduced_because_the_replay_seeds_gits_text
1 failed, 44 deselected in 0.89s
```

**restore:** the inverse edit. **restore receipt**, quoted back: `            seeded = mechanical_conflict.seed_and_run(inside, worktree, step["paths"], entries, step["p2"], step["tree"],`
(line 962). **raw green:** the single green above (it holds the same test: a skipping generator reads `not-reproduced`, and
the same scene with the real generator reads proven).

## E-m-head (M5): HEAD is unmoved after the commands

**guarded element:** `_mechanical_replay`, `if text.strip() != merge: return ... "head-moved"`. **Axis:** a declared command
that moves HEAD is refused, so the tree written is the merge's own replay.

**neutralization:** `if text.strip() != merge:` became `if False and text.strip() != merge:`.

**raw red** (`-k row_9_a_command_that_moves`):
```
FF                                                                       [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': '70321b6f01b380011380930c3b81068f5a87253e', 'head': '833f70b87b2fbf6275eb0b5484a6a36c3ab30aeb', ...}
    assert (True is False)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: {'answer': 'proven', 'why': [...
E   AssertionError: {'answer': 'judgement', 'why': ['conflict-fix: every new commit is a merge by the builder that brings the base in; the...ed'], 'certified': '70321b6f01b380011380930c3b81068f5a87253e', 'head': '783d7e7eb5ae86d6f692e86b08fefe55b11fdb28', ...}
    assert (False is False and 'not-reproduced' == 'head-moved'
      - head-moved
      + not-reproduced)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: ...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_9_a_command_that_moves_head_reads_head_moved[tools/move_soft.py]
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_9_a_command_that_moves_head_reads_head_moved[tools/move_checkout.py]
2 failed, 43 deselected in 1.54s
```
**Disclosure.** The `git reset --soft HEAD~1` variant is the one that isolates this guard: the index and files are untouched,
so with the guard off the replay writes the merge's tree and reads proven. The `git checkout -f --detach HEAD~1` variant
changes the files, so with the guard off the tree guard (E-m-tree) still refuses it and the red is the reason word
(`not-reproduced` for `head-moved`); it is held by E-m-tree and is not a proof of this guard.

**restore:** the inverse edit. **restore receipt**, quoted back: `            if text.strip() != merge:` (line 971). **raw green:** the single green above.

## E-m-tree (M5): the tree written equals the merge's tree

**guarded element:** `_mechanical_replay`, `if written != wanted: return ... "not-reproduced"`. **Axis:** a declared file whose
committed content is not what its command makes is never covered.

**neutralization:** `if written != wanted:` became `if False and written != wanted:`.

**raw red** (`-k row_3`):
```
F.                                                                       [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': 'eba31945c5de558c871c18fa3b22d258593fba94', 'head': '08098f729c662d2fd75229ae570ec922892fd55f', ...}
    assert (True is False)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: {'answer': 'proven', 'why': [...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_3_a_declared_file_that_is_not_its_generators_output_reads_not_reproduced
1 failed, 1 passed, 43 deselected in 1.43s
```
The second test (the same scene with the generator's own output) is the control and stays green.

**restore:** the inverse edit. **restore receipt**, quoted back: `            if written != wanted:` (line 982). **raw green:** the single green above.

## E-m-source (M6): a declaration reason stops the proof

**guarded element:** `_mechanical_proof`, `if read["reason"] is not None: return _mechanical_state(read["reason"], ...)`.
**Axis:** nothing declared, a malformed declaration and an unreadable one read their own reason, and nothing is replayed.

**neutralization:** `if read["reason"] is not None:` became `if False and read["reason"] is not None:`.

**raw red** (`-k row_8`):
```
FFF                                                                      [100%]
E   AssertionError: {'answer': 'judgement', 'why': ['conflict-fix: every new commit is a merge by the builder that brings the base in; the...ed'], 'certified': '198418952be2e8f353a80e05a7527384c2367f7b', 'head': '1b86898e0814b46d8835f21cd181fc36b455f3ec', ...}
    assert (False is False and 'undeclared' == 'none-declared'
      - none-declared
      ?  ----
      + undeclared
      ? +)
E   AssertionError: ...
    assert (False is False and 'undeclared' == 'declaration-malformed'
      - declaration-malformed
      + undeclared)
E   AssertionError: ...
    assert (False is False and 'undeclared' == 'declaration-unreadable'
      - declaration-unreadable
      + undeclared)
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_8_nothing_declared_reads_none_declared_and_the_answer_is_unchanged
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_8_a_malformed_declaration_reads_declaration_malformed
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_8_an_unreadable_declaration_reads_declaration_unreadable
3 failed, 42 deselected in 1.75s
```
**Disclosure.** The reds are on the reason word. With the guard off, the declared entries are empty, so the `undeclared`
guard (E-m-declared) still refuses and holds the *answer*; this guard's own claim is that the declaration's reason is
the reason, and that no git work happens before it is read. The red with E-m-declared also off was not produced (it would
read `proven` only through an empty declaration, which E-m-declared exists to refuse).

**restore:** the inverse edit. **restore receipt**, quoted back: `    if read["reason"] is not None:` (line 1001). **raw green:** the single green above.

## Beyond the declared nine: E-m-first (M3), the first parent is X or another new commit

**guarded element:** `_mechanical_steps`, `if p1 != x and p1 not in new: return ... "not-a-bring-current"`. Not in the order's
declared set; run with a spare invocation because a merge that drops the reviewed commit's change has an empty path list, which
the proof would otherwise read as proven.

**neutralization:** `if p1 != x and p1 not in new:` became `if False and p1 != x and p1 not in new:`.

**raw red** (`-k row_6`):
```
.F                                                                       [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': 'da5fed3654275dd47936124f050e535b88ca3edc', 'head': '36556bd20ade01fa251fbd7d75f400736b807549', ...}
    assert (True is False)
.../test_head_coverage_mechanical_2704.py:181: AssertionError: {'answer': 'proven', 'why': [...
FAILED plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py::test_row_6_a_merge_built_on_an_older_commit_reads_not_a_bring_current
1 failed, 1 passed, 43 deselected in 2.01s
```

**restore:** the inverse edit. **restore receipt**, quoted back: `        if p1 != x and p1 not in new:` (line 921). **raw green:** the single green above (run after this restore, the last).

## Review round 1 of PR 2709: E-m-submodules, E-m-clean and E-m-cleanup-scope

**Provenance:** typed and run by the build session on 2026-12-21 in the layer-2 worktree, at the review's first fix step,
after the fix commit. The three guards were neutralized together by three targeted text edits in `head_coverage.py`, one red run
covered all three tests, and each restore was the inverse edit; `git status --porcelain` was empty after the restore. The red
and green command was
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py -q -p no:cacheprovider -k "gitlink or ignored_cache or never_prunes" -o addopts=""`.
The captures drop the `warning: The UV_NATIVE_TLS ...` line and keep only each failure's assertion lines and the summary; the
dict reprs are cut where pytest prints `...`. Nothing is redacted (the shas and paths are those of throwaway test repositories).

### E-m-submodules: the path diff counts gitlinks whatever diff.ignoreSubmodules says

**guarded element:** `_mechanical_steps`, the merge's path diff carries `--ignore-submodules=none`. **Axis:** an undeclared
submodule pointer changed in the merge is never covered.

**neutralization:** `"--no-renames", "--ignore-submodules=none", merged["tree"], merge]` became
`"--no-renames", merged["tree"], merge]`.

**raw red** (`test_an_undeclared_gitlink_hidden_by_ignore_submodules_reads_undeclared`):
```
>       assert got["answer"] != "proven", got
E       AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': '1369c83b304c82d213ff20bbc37a70afccc0b958', 'head': '4bdc6a8395cc1b11a2d726d5d53ba22e0bf37cac', ...}
E       assert 'proven' != 'proven'
```

### E-m-clean: the clean removes ignored files too

**guarded element:** `_mechanical_replay`, `inside(["clean", "-fdxq"])` before each replay. **Axis:** a cache one replay wrote
never feeds the next.

**neutralization:** `["clean", "-fdxq"]` became `["clean", "-fdq"]`.

**raw red** (`test_an_ignored_cache_one_replay_wrote_never_feeds_the_next`):
```
>       assert got["answer"] == "proven" and tokens(got) == [HC.WHY_PROVEN_MECHANICAL], got
E       AssertionError: {'answer': 'judgement', 'why': ['conflict-fix: every new commit is a merge by the builder that brings the base in; the...ed'], 'certified': 'ea79cb8f906bd7a6a7ee333ee9af41cc204de2d5', 'head': '7367321190d2325f1b467bfb1a7b6c13d899cdf3', ...}
E       assert ('judgement' == 'proven'
```
The second replay reused the first replay's ignored cache, wrote the first merge's output and was refused `not-reproduced`, so
the answer stayed the check's own `judgement`.

### E-m-cleanup-scope: a failed removal deletes only the throwaway worktree's own registration

**guarded element:** `_mechanical_replay`'s `finally`, `shutil.rmtree(admin, ignore_errors=True)` on a failed removal, where
`admin` is the registration directory read from the throwaway worktree's `.git` file. **Axis:** never a repository-wide prune
that could take another worktree's registration.

**neutralization:** `shutil.rmtree(admin, ignore_errors=True)` became `run(["worktree", "prune"])` (the code before the fix).

**raw red** (`test_a_failed_removal_never_prunes_another_worktrees_registration`):
```
>       assert any(line.endswith("other-worktree") for line in s.worktrees()), s.worktrees()
E       AssertionError: ['worktree /tmp/pytest-of-root/pytest-46/test_a_failed_removal_never_pr0/repo']
```

**One red summary:** `3 failed, 46 deselected in 3.99s`.

**restore:** the three inverse edits. **restore receipt:** `git status --porcelain` printed nothing, so `head_coverage.py`
matched the fix commit byte for byte.

**raw green** (the same command, after the restore):
```
...                                                                      [100%]
3 passed, 46 deselected in 21.91s
```

## Review round 1 of PR 2709, second fix step: the tests now isolate E-m-consulted, E-m-declared and the replay loop

**Provenance:** typed and run by the build session on 2026-12-21 in the layer-2 worktree, after the test-fix commit. Three
guards were neutralized together by targeted text edits in `head_coverage.py`, one red run covered the three new tests, and
each restore was the inverse edit; `git status --porcelain` was empty after the restore. The red and green command was
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py -q -p no:cacheprovider --tb=line -k "unreadable_diff_is_not_consulted or gits_own_conflicted_text or wrong_first_merge" -o addopts=""`.
The capture drops the `warning: The UV_NATIVE_TLS ...` line and the failures banner, and cuts the dict reprs where pytest prints
`...`; nothing is redacted.

**Correction to E-m-consulted.** Its red above came only from the unusable-record and invalid-input assertions; the
unreadable-diff case passed the `git=` test seam, which on its own answers `not-consulted`, so that case never reached the
guard. The case is now its own test (`test_row_11_an_unreadable_diff_is_not_consulted_even_though_the_proof_could_run`): it
breaks only the check's own review diff through the production runner, with no seam, on a merge the proof would otherwise
prove. **Neutralization:** the guard's `in _UNION_UNREAD_WHY` became
`in tuple(t for t in _UNION_UNREAD_WHY if t != WHY_DIFF_UNREADABLE)`.

**Correction to E-m-declared.** Row 7 above puts `other.cfg` in both the tree diff and the conflict list, so it never showed
the conflict list is read. The new case
(`test_row_7_an_undeclared_conflict_committed_as_gits_own_conflicted_text_reads_undeclared`) commits git's own conflicted text
for `other.cfg`, so the tree diff is empty for it and only the conflict list carries it. **Neutralization:** the path set
`{*merged["conflicts"], *(name ...)}` became `{*(name ...)}`.

**The replay loop visits every merge.** The two-merge case above reports the planned merges, which a replay of only the last
merge would also report. The new case (`test_row_1_a_wrong_first_merge_is_not_reproduced_even_when_the_second_reproduces`)
hand-makes a wrong first merge and resolves the second correctly. **Neutralization:** `for step in steps:` became
`for step in steps[-1:]:`.

**raw red** (all three neutralizations in place):
```
FFF                                                                      [100%]
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': 'ea3a030c417d1aaf413b762a858efed5cb15d79f', 'head': 'd4ca22623af87963516857932dc334f0e983e613', ...}
    assert (True is False)
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': '2e06d5fa88c694a240744b6de4a345929f9244db', 'head': '3d26754559056fe5bb739797da29a118e55fca74', ...}
    assert (True is False)
E   AssertionError: {'answer': 'proven', 'why': ["proven-mechanical: every commit after the certified commit is a merge of the base whose ...s)"], 'certified': '7ffba109a5c90d7477af716577a70859478342f8', 'head': '482c70892e7a74ae73b43f65af983cd1de849261', ...}
    assert ['proven-mechanical'] == ['diff-unread...ical-ignored']
FAILED .../test_head_coverage_mechanical_2704.py::test_row_1_a_wrong_first_merge_is_not_reproduced_even_when_the_second_reproduces
FAILED .../test_head_coverage_mechanical_2704.py::test_row_7_an_undeclared_conflict_committed_as_gits_own_conflicted_text_reads_undeclared
FAILED .../test_head_coverage_mechanical_2704.py::test_row_11_an_unreadable_diff_is_not_consulted_even_though_the_proof_could_run
3 failed, 49 deselected in 15.43s
```

**restore:** the three inverse edits. **restore receipt:** `git status --porcelain` printed nothing.

**raw green** (the same command, after the restore):
```
...                                                                      [100%]
3 passed, 49 deselected in 7.57s
```

## Review round 2 of PR 2709: E-m-clean (nested repositories), E-m-cleanup-scope (ownership) and the shared git-failed token

**Provenance:** added by the build session on 2026-12-21 for review findings v1, v4 (with v0) and v3 of PR 2709 round 2, on
fix commit `fix(superheroes): harden the mechanical replay's cleanup and reason tokens` in the layer-2 worktree. One run
carried three neutralizations, and each red is the test of one element. Command:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py
-q -n auto --tb=line -p no:cacheprovider -k "nested_repository or took_over or resolvers_own_reason"`.

**guarded elements and axes:**
- (E-m-clean) `inside(["clean", "-ffdxq"])`; the second force removes an ignored nested repository, so a generator's cache kept
  in its own checkout never feeds the next replay and a correct second merge reads proven.
- (E-m-cleanup-scope) `owned = ... and _registration_owned_by(admin, worktree)`; after a failed removal, a registration another
  checkout has taken over is left in place.
- (shared token) the clean failure's `_mechanical_state(mechanical_conflict.REASON_GIT_FAILED, ...)`; a direct git failure
  reports the resolver's own token, so a renamed token stays in the advertised set. The same replacement covers the other
  ten direct git failures and the exception path; the test exercises the clean one.

The tests `test_a_registration_is_deleted_only_while_it_still_names_the_replay_checkout` and
`test_the_registration_lookup_reads_a_path_that_is_not_utf8` read the two helpers directly and are green; the first is the
helper behind the second element, and the second has no single line to neutralize (the whole read changed from text to bytes).

**neutralizations:** `-ffdxq` became `-fdxq  # NEUTRALIZED`; `and _registration_owned_by(admin, worktree)` was dropped
(`# NEUTRALIZED`); and the clean failure's token became the literal `"git-failed"` (`# NEUTRALIZED`).

**raw red** (the `[gw…] linux` lines, the `+  where` repr lines and the banner dropped; long dict reprs as pytest cut them):
```
FFF                                                                      [100%]
E   AssertionError: {'answer': 'judgement', 'why': ['conflict-fix: every new commit is a merge by the builder that brings the base in; the...ed'], ...}
    assert 'git-failed' == 'git-failed-renamed'
.../test_head_coverage_mechanical_2704.py:776: AssertionError
E   AssertionError: ['/tmp/pytest-of-root/pytest-73/popen-gw1/test_a_failed_removal_leaves_a0/repo/.git/worktrees/head-coverage-mechanical-0ovv49xc']
    assert (1 == 1 and False)
.../test_head_coverage_mechanical_2704.py:752: AssertionError
E   AssertionError: {'answer': 'judgement', 'why': ['conflict-fix: every new commit is a merge by the builder that brings the base in; the...ed'], ...}
    assert ('judgement' == 'proven'
.../test_head_coverage_mechanical_2704.py:714: AssertionError
FAILED ...::test_direct_git_failures_report_the_resolvers_own_reason_token
FAILED ...::test_a_failed_removal_leaves_a_registration_another_checkout_took_over
FAILED ...::test_an_ignored_nested_repository_cache_never_feeds_the_next_replay
3 failed in 1.72s
```
With a single force the nested cache fed the second replay (not reproduced); without the ownership check the taken-over
registration was deleted; with the literal the renamed token was not reported. The red also shows the registration's name is
the scratch directory's own (`head-coverage-mechanical-…`), not `worktree`.

**restore:** the inverse edits; `git status --porcelain` then printed nothing. Green after the restore, the same selection
plus the two helper tests (`-k "nested_repository or took_over or resolvers_own_reason or not_utf8 or still_names"`):
`5 passed in 7.54s`.

## Review round 3 (bounded pass) of PR 2709: E-m-cleanup-retry, E-m-cleanup-recheck and E-m-token-literals

**Provenance:** added by the build session on 2026-12-21 for the bounded fix of PR 2709 review round 3, on fix commit
`fix(superheroes): re-check the replay registration before deleting it` in the layer-2 worktree. One run carried three
neutralizations; each red is the test of one element. Command:
`scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py
-q -n auto --tb=line -p no:cacheprovider -k "after_the_checkout_is_deleted or fails_once_is_tried_again or spells_no_resolver_reason"`.

**guarded elements and axes:**
- (E-m-cleanup-retry) `for _attempt in range(2)` around `worktree remove --force <the checkout>`: git's own removal, by the
  exact path, is tried twice while the checkout exists, so one transient failure leaves no registration behind.
- (E-m-cleanup-recheck) `if owned and _registration_owned_by(admin, worktree)`: the registration's owner is read again after
  the checkout is deleted, so one git freed and another checkout took over in that moment is left in place.
- (E-m-token-literals) `MECHANICAL_REASONS` reads `mechanical_conflict.REASON_GIT_FAILED`; the test reads the proof's source and
  fails on any string literal equal to a resolver reason token, so a same-valued copy cannot pass.

**neutralizations:** `range(2)` became `range(1)`; the second ownership read was dropped (`if owned:`); and the advertised
git-failed token became the literal `"git-failed"`. Each carried `# NEUTRALIZED`.

**raw red** (the `[gw…] linux` lines and most `+  where` repr lines dropped; long reprs as pytest cut them):
```
FFF                                                                      [100%]
E   AssertionError: ['git-failed']
    assert not ({'', '\x00', '\n', '\n\\ No newline at end of file\n', '\r', '\r\n', ...} & {'command-failed', 'conflicts-differ', 'declaration-malformed', 'declaration-unreadable', 'git-failed', 'no-conflict', ...})
.../test_head_coverage_mechanical_2704.py:817: AssertionError: ['git-failed']
E   AssertionError: ['/tmp/head-coverage-mechanical-m77l24xn/head-coverage-mechanical-m77l24xn']
    assert (1 == 2)
.../test_head_coverage_mechanical_2704.py:807: AssertionError
E   AssertionError: {'admin': '<tmp>/repo/.git/worktrees/head-coverage-mechanical-rk_bpa_r', 'scratch': '/tmp/head-coverage-mechanical-rk_bpa_r'}
    assert False
.../test_head_coverage_mechanical_2704.py:785: AssertionError
FAILED ...::test_the_proof_spells_no_resolver_reason_token_itself
FAILED ...::test_a_removal_that_fails_once_is_tried_again_by_git
FAILED ...::test_a_registration_taken_over_after_the_checkout_is_deleted_is_left_in_place
3 failed in 2.21s
```

**restore:** the inverse edits; `git status --porcelain` then printed nothing. **raw green** after the restore, same
selection: `3 passed in 4.43s`.

**Not covered here:** a takeover between the second ownership read and the deletion itself remains possible in principle;
the window is now one system call wide (disclosed in the PR body).
