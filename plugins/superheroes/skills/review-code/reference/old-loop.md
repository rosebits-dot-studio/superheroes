# A review started on the old loop

The old loop (`lib/round_driver.py`) starts no new review. It only finishes a review already under way.

## How to tell

Look in the session folder.

- It holds `loop-state.json`: the review was started on the old loop. Follow this page.
- It holds `review-loop.json`: the review belongs to the new program (`lib/review_loop.py`). This page does not apply.

## Go on with it

Run every call as one plain line, with the resolved plugin root and the same session folder written out:

```bash
python3 -B <plugin root>/lib/round_driver.py next --session-dir <session dir>
```

A step already waiting is returned again. Before going on, read `meta.json`, `loop-state.json` and `driver-journal.jsonl` in that folder.

Do what `next` returns, until its action is `terminal`:

- the loop, `submit` or `record-result` and `advance`, `run-verify`, rulings and each action: [round-driver.md](round-driver.md);
- sending seats out, and applying the fixes yourself at `apply-fixes`: [auto-fix-loop.md](auto-fix-loop.md);
- the verifier seats: [verification-pass.md](verification-pass.md).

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

## A folder with no saved state

`next` starts nothing there. It refuses `new-review-on-old-loop` and leaves the folder as it was. Start the review on the new program, in a new or empty folder:

```bash
python3 -B <plugin root>/lib/review_loop.py start --session-dir <session dir> --repo-root <the build worktree> --maker <value> --pr <N>
```

Here `<session dir>` is the new folder and `<the build worktree>` the checkout that holds the change. `<value>` is a model family that wrote it; give `--maker` once for each. `<N>` is the pull request number; leave out `--pr` for a branch review. The review-code skill gives the rest.

## When the saved review cannot go on

This covers a state the old loop cannot read, a `session-from-earlier-version` answer, and any halt you cannot clear. Do not edit the session files or finish the steps by hand.

Abandon it. For a pull request, write its record with `--abandoned "<why>"` ([review-record.md](review-record.md), "An abandoned session"). Leave the old folder as it is, and start a new review with the command above. A `session-from-earlier-version` answer is restarted the same way, not on the old loop.
