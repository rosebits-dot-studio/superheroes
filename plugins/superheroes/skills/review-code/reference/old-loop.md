# A review started on the old loop

The old loop (`lib/round_driver.py`) starts no new review. It only finishes a review already under way.

## How to tell

Look in the session folder.

- It holds `loop-state.json`: the review was started on the old loop. Follow this page.
- It holds `review-loop.json`: the review belongs to the new program (`lib/review_loop.py`). This page does not apply.
- It holds neither, but has a `loop-state.mirror.json`: the state file was lost. Go on with it as below, with no diff named: `next` puts that copy in its place when it can use it (the copy is whole and belongs to this session). If it refuses `new-review-on-old-loop`, the copy cannot be used (§ A folder with no saved state).
- It holds none of these, but has a `round-1` folder: the old loop may have been stopped while it saved its first state. Give `next` the checkout and the first diff as well, and it recovers what it had saved. If it refuses `new-review-on-old-loop`, nothing was saved (§ A folder with no saved state).

  ```bash
  python3 -B <plugin root>/lib/round_driver.py next --session-dir "<session dir>" --repo-root "<the build worktree>" --diff-path "<session dir>/round-1/diff.txt"
  ```

## Go on with it

Run every call as one plain line, with the resolved plugin root and the same session folder written out:

```bash
python3 -B <plugin root>/lib/round_driver.py next --session-dir "<session dir>" --repo-root "<the build worktree>"
```

A step already waiting is returned again. Before going on, read `meta.json`, `loop-state.json` and `driver-journal.jsonl` in that folder.

Do what `next` returns, until its action is `terminal`:

- the loop, `submit` or `record-result` and `advance`, `run-verify`, rulings and each action: [round-driver.md](round-driver.md);
- sending seats out, and applying the fixes yourself at `apply-fixes`: [auto-fix-loop.md](auto-fix-loop.md);
- the verifier seats: [verification-pass.md](verification-pass.md).

A hand fold echoes `phase`, `attempt` and `expectedStateHash` from `next`:

```bash
python3 -B <plugin root>/lib/round_driver.py submit --session-dir <session dir> --phase "<phase>" --attempt <attempt> --state-hash "<expectedStateHash>" --artifact "<session dir>/round-<N>/<phase>-artifact.json"
```

## The round diff

Make every round's diff against the base commit the session pinned, with exactly this block (`$SESSION_DIR` is the session folder). Do not use `gh pr diff`: it misses the local fix commits.

```bash
git diff --no-ext-diff --no-textconv --no-color -M -U3 --src-prefix=a/ --dst-prefix=b/ "$BASE_REF"...HEAD > "$SESSION_DIR/round-<round>/diff.txt.tmp" || { echo "review-code: git diff against $BASE_REF FAILED — refusing to review the artifact it left behind (#637)" >&2; exit 1; }
mv "$SESSION_DIR/round-<round>/diff.txt.tmp" "$SESSION_DIR/round-<round>/diff.txt" || { echo "review-code: git diff against $BASE_REF FAILED — refusing to review the artifact it left behind (#637)" >&2; exit 1; }
[ -s "$SESSION_DIR/round-<round>/diff.txt" ] || { echo "review-code: round diff against $BASE_REF is EMPTY — an empty review surface is never certifiable-clean; halt and investigate (#637)" >&2; exit 1; }
```

The flags are the review diff's fixed shape (`REVIEW_DIFF_ARGS` in `lib/review_diff_bytes.py`). A `.tmp` file a failed step leaves is never read, and no delete rides a compound command (the delete rule, `DELETE_RULE` in `lib/command_refusals.py`, and the stop-and-delete rule, `STOP_AND_DELETE_RULE`, same home, bind this recipe).

If `$BASE_REF` is not in your shell, restore the pin from the session record and never derive it again: `BASE_REF=$(jq -r '.baseRef // empty' "$SESSION_DIR/meta.json")`, then `BASE_REF=$(git rev-parse --verify --quiet "$BASE_REF^{commit}") || exit 1`.

## PR-body honesty check

For a pull request, at compile time, check the body against the issue: the `superheroes:dod-table` table has one row for each Definition-of-Done bullet, `done` with evidence or `deferred` with a filed issue and a reason. A missing or hollow table or row, a **missing** `<!-- superheroes:build-record -->` marker or a **missing** `<!-- superheroes:degradations -->` section (absent is not **None**) is an **Important** finding, `tradeoff: true`, resolved by the author. So is a gap in the **omission floor** under `## What we're accepting`, above the build-record marker: enumerate (1) each deferred DoD row, (2) each blocking or important dispositions-table finding not fixed (by severity, not disposition label), and (3) each costly disclosed degradation under `<!-- superheroes:degradations -->` (bullets, or **None** when empty), each with a matching consequence line. A bullet labelled [harmless] needs none; an unlabelled one reads costly (CONVENTIONS §10.7, `rubric/review-discipline.md`).

## Finish it

1. On `terminal`, read `payload.certification` and `round-receipt.json`.
2. If the review was asked for a result file, write it. The action is `exit_clean` for `converged` and `halt` for every other verdict:

   ```bash
   python3 -B <plugin root>/lib/review_result.py write --path <result file> --action <exit_clean or halt> --round <round> --reason <reason>
   ```

3. For a pull request whose verdict is `converged`, write the result to the pull request's body ([round-driver.md](round-driver.md) § PR-body findings). Any other verdict skips this:

   ```bash
   python3 -B <plugin root>/lib/pr_body_stage.py publish --session-dir <session dir> --pr <PR number>
   ```

4. For a pull request, on every verdict, write the review record: [review-record.md](review-record.md) § The full lane writes it from the session. Put the record's URL in your summary. A branch review writes none.
5. Report the verdict, rounds, commits, findings fixed by severity, the receipt's `certification` block, the seat map and `scriptRan`. Verifier verdicts are CONFIRMED, PLAUSIBLE or REFUTED: list the findings verification dropped (REFUTED), flag every `was_blocking_tagged` drop and every finding downgraded from blocking to non-blocking (`downgrades`, from → to), and list each PLAUSIBLE Critical kept as `advisory`, the `unmatched`, `unverified` and `ambiguous` ids, and what the fix steps listed `unfixed`. Push only when the user confirms.

## A folder with no saved state

`next` starts nothing there. It refuses `new-review-on-old-loop` and leaves the folder as it was. Start the review on the new program, in a new or empty folder:

```bash
python3 -B <plugin root>/lib/review_loop.py start --session-dir <session dir> --repo-root <the build worktree> --maker <value> --pr <N>
```

Here `<session dir>` is the new folder and `<the build worktree>` the checkout that holds the change. `<value>` is a model family that wrote it; give `--maker` once for each. `<N>` is the pull request number; without `--pr` the program finds the pull request of the checked-out branch, and it needs an open one. The review-code skill gives the rest.

## When the saved review cannot go on

This covers a state the old loop cannot read, a `session-from-earlier-version` answer, and any halt you cannot clear. Do not edit the session files or finish the steps by hand.

Abandon it. For a pull request, write its record with `--abandoned "<why>"` ([review-record.md](review-record.md), "An abandoned session"). Leave the old folder as it is, and start a new review with the command above. A `session-from-earlier-version` answer is restarted the same way, not on the old loop.
