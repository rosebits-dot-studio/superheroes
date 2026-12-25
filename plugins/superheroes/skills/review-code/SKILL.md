---
name: review-code
description: Use when reviewing code changes before merging, on an open pull request or on a branch you can open a draft for — including when you want the review's findings auto-fixed locally. Independent reviewers read the change, the session fixes what they find, and the record is posted on the pull request. Not a whole-repo debt sweep (that is guardian).
user-invocable: true
---

This skill speaks in host-neutral actions. Resolve them to your runtime's tools by reading the host tool map at `${CLAUDE_PLUGIN_ROOT}/hosts/<your-host>-tools.md` (the leading variable is this plugin's root directory) — `claude-tools.md` on Claude Code, `codex-tools.md` on Codex.

# Review Code

Reviews a change and has it fixed. The review program (`lib/review_loop.py`) seats independent reviewers, checks what they find, checks your fixes, runs the project's tests and posts the record on the pull request. You start it, fix what it gives you and call it again. It runs on this project's own open pull request (a draft is fine); with none open, open a draft first. It reviews no other project's pull request. You push the branch before `start` and where the program asks for a push, never otherwise, and you never merge.

## How to call it

- `/superheroes:review-code` reviews the pull request of the checked-out branch.
- `/superheroes:review-code pr <N>` reviews pull request `<N>`, from its branch.
- `--focus <notes>` tells the reviewers what to look at hardest.
- `--one-fix` runs the narrower fix the advisor ordered (§ Settling an open problem). Run it before the fix is committed.
- `--rulings <file>` hands in rulings already made (§ Rulings).
- `--result-file <path>`, outside the session folder, is for a program that called you. The review program writes it: `exit_clean` when the review ended `reviewed` with tests passed and record clear, `halt` in every other case and until the end. Never write or read it: act on the JSON line each command prints.

Any other flag: say in one plain line that it is not a flag, and run nothing.

Open no `AskUserQuestion` on any review-code path, for any purpose.

## Before `start`

1. Commit everything, and push the branch.
2. Know the model family (`anthropic`, `openai`, `xai`) of everyone who wrote the change.
3. Take the plan's answer to: "does this keep, show or replay something after the session, account or connection may have changed?" It is `--replay yes` or `--replay no`; with no answer, leave the flag out, which counts as yes.

## The call

One plain line with every path written out (no shell variables, no continuation lines), with a `timeout` of 600000 on the tool call. `<plugin root>` is the path the session prints as "Plugin root (absolute)". The session folder is a new or empty folder outside the repository.

```bash
python3 -B <plugin root>/lib/review_loop.py start --session-dir <session dir> --repo-root <the build worktree> --maker <value> --replay <value> --lane full --max-wait 540
```

`--lane` takes only `full`: any other value is refused (`not-a-full-review`), because a light or micro review is run as the workhorse skill's Review section says. Give `--maker` once per family; no reviewer is seated from a maker's family. Add `--pr <N>` for `pr <N>`, `--focus` with the notes, `--result-file` with the path, `--one-fix` when it was asked for, `--proof` with the file when your caller gave you a copy proof, and `--rulings` with the file when a ruling is already made (§ Rulings). Every later step:

```bash
python3 -B <plugin root>/lib/review_loop.py next --session-dir <session dir> --max-wait 540
```

## The loop

Each command's last line is JSON. Do what its `action` says, until `done`:

| `action` | What to do |
| --- | --- |
| `again` | Call `next`. |
| `fix` | Fix the problems in `prompt` (§ Fixing), then call `next`. |
| `run-tests` | Run the `command` it gives, which is the `tests` verb, as printed, and do what its own answer says: call `next` only on `again`; `moved` and `refused` have their rows below. A long run may go in the harness's background, and you wait for it inside the turn. |
| `push` | Push the branch (from a branch with another name: `git push origin HEAD:<the pull request's branch>`), then call `next`. CI runs the tests. |
| `done` | Read `ending`, `why`, `tests`, `testsPassed` and `recordUrl` (§ How a review ends). |
| `moved` | HEAD is not the commit under review. Go back to it and call `next`, or `start` in a new folder. |
| `record-refused` | Fix what `reason` and `detail` name (`${CLAUDE_PLUGIN_ROOT}/skills/review-code/reference/review-record.md` § When it refuses), then call `next`. |
| `refused` | Read `reason` and `detail`, fix what they name and call `next` (`not-this-branch`: check out the pull request's branch; `no-pull-request`: open a draft). On `state-damaged` or `tests-command-changed`, or when your arguments were wrong, `start` in a new folder. |

To stop a review for good, run the same line with `abandon` for `next`, without `--max-wait`, adding `--why` and your reason: the findings so far are posted as `not reviewed`.

## Fixing

Work through each problem at its cause, and check it against the code first. When the reviewer is wrong, answer `not a problem` with a file and line that show it. Commit with the project's own git identity, leave the tree clean, then write `answersFile` in the shape `answersShape` gives: one answer for every listed problem, the full sha of each commit made this turn, and in `makers` every model family that wrote them. Call `next`. A `fault` says why the last answers or a ruling were not taken. `held` findings wait for a ruling: fix none of them. The program gives at most two turns (one under `--one-fix`).

## Rulings

A ruling is a decision made on the record; you record it and make none yourself. Write `rulings.json` in the session folder, a list, before the review ends. `id` is the finding's id as this review shows it, `link` a comment holding the words (`reference/review-record.md` has the forms). A refused entry comes back in `fault` or `why`. A returning review can end in one call, so give it a ruling you already hold at the start: write the same list in a file outside the session folder, with the finding's `findingKey` from the latest record as `id`, and pass it with `--rulings`.

```json
[
  {"id": "<id>", "ruling": "out-of-scope", "by": "advisor", "note": "<the reason>", "link": "<comment link>"},
  {"id": "<id>", "ruling": "guidance", "by": "owner", "note": "<what was chosen>", "link": "<comment link>"},
  {"id": "<id>", "ruling": "leave-for-owner", "by": "advisor", "note": "<why the owner decides>", "link": "<comment link>"},
  {"goAhead": "<what did not run>", "kind": "owner-words", "words": "<the owner's words>", "where": "<comment link>"}
]
```

`leave-for-owner` is only the advisor's, never for a Critical. The last entry is the owner's go-ahead for a run that did not happen: `goAhead` is the name that starts the line in `why` saying a run did not happen or a file was not read (`look-A-1`, `unread:<path>`), with one entry for each such name. Write them, then call `next`.

## How a review ends

`ending` is one of four words. Tests are a separate line.

| `ending` | What you do |
| --- | --- |
| `reviewed` | With `testsPassed`, go to handback. |
| `reviewed, with these open problems` | A finding that must be fixed (Critical, Important, security, or one no check answered) is open: the pull request stays a draft. Tell the advisor in a comment on the PR that names the record's link and the findings' keys (each `findingKey` in the record), and in a message (in the cloud, a builder note: `${CLAUDE_PLUGIN_ROOT}/skills/workhorse/reference/cloud.md`). Then § Settling an open problem. A smaller open finding holds nothing back. |
| `waiting for the owner` | Read the record's `ending.open` first. A finding there that must be fixed, or a held Critical, holds the pull request back: handle it as an open problem. With neither, go to handback and the owner's sheet. |
| `not reviewed` | `why` says what did not run. Fix that and `start` again in a new folder, or report it. The owner may let it go on without a named run or file (§ Rulings), but an abandoned review, or one whose pull request changed its base branch, starts again. |

Failed tests are fixed before handback: the program has already run them again, and `tests-<n>.log` in the session folder holds the output (on CI, the run's log does). Commit the fix and give it a returning review. A reviewer account that is signed out or refused is a `not reviewed` case: say which account needs signing in; in a cloud session, follow `cloud.md` § Review.

## Settling an open problem

You never settle one alone, and never start another review just to get more turns. Finish or abandon a review folder before you start another. When the advisor takes the order back, or rules on the only ordered finding instead of having it fixed, abandon this review and give the ruling to a new ordinary review with `--rulings`. When abandoning posts a record, a new narrower fix needs a new order that names that record. The advisor chooses, and the result reaches the record through a returning review:

- **One narrower fix.** The advisor's vet receipt carries one line per finding: `<!-- superheroes:cap-choice choice=narrower-fix vet=ORDINAL record=LINK key=KEY -->`, with the latest record's link and the finding's key. Before the fix is committed, `start` in a new folder with `--one-fix`: the program finds the order in the pull request's comments. A named finding goes to your turn as the record left it, open or held; no reviewer checks it again first, and one who finds it again adds to it. The named findings share one turn, then a fix check judges them. The order never buys a second fix. The other open findings are checked again and get no turn.
- **A rethink:** the change is made another way and gets a new review.
- **Never for a Critical:** an `out-of-scope` ruling with a reason (out of scope, or a decision about code quality only), listed for the owner's veto; or `leave-for-owner`, which makes a card. A real consequence for the owner makes a card.

## Returning, leftover settings and interruptions

- **A returning pull request:** run this skill again with a new folder. The program reads what changed since the last record, or all of it when it cannot build on that record, and checks open findings again.
- **A stacked pull request:** `start` pins the base commit, so a move of the lower layer never stops the review. The layer catches up at handback, and that catch-up gets a returning review (`${CLAUDE_PLUGIN_ROOT}/rubric/native-stacks.md` § How a stack stays current).
- **`leftoverSettings`** in any answer names settings this review does not read. Say what they are and pass on the command it gives to remove them. The review still runs.
- **Fix commits** stay local unless the program asked for a push. Handback pushes them.
- **An interrupted session:** call `next` on the same folder. A folder that holds `loop-state.json`, or a `round-1` folder and no `review-loop.json`, is a review started on the old loop.

## A review started on the old loop

Go on with it as `${CLAUDE_PLUGIN_ROOT}/skills/review-code/reference/old-loop.md` says. No new review starts there.

## A record written by hand

An owner-directed review and the light and micro lanes write their record as `${CLAUDE_PLUGIN_ROOT}/skills/review-code/reference/review-record.md` says.
