#!/usr/bin/env python3
"""The command line of the new review program (#2720): start a review, go on, run its tests, or abandon it.

The last line printed is exactly one JSON object. A refusal exits 0; only a usage error exits 2. The caller only
fixes, answers, pushes and calls again: no argument hands in a look, a check or a test result.

Stdlib and sibling lib modules only.
"""
import argparse
import contextlib
import json
import math
import os
import pathlib
import shutil
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import review_loop_flow as flow  # noqa: E402
import review_loop_state as rls  # noqa: E402


def _parser():
    parser = argparse.ArgumentParser(prog="review_loop")
    sub = parser.add_subparsers(dest="verb", required=True)
    for verb in ("start", "next", "tests", "abandon"):
        cmd = sub.add_parser(verb)
        cmd.add_argument("--session-dir", required=True)
        if verb in ("start", "next"):
            cmd.add_argument("--max-wait", type=int)
    start = sub.choices["start"]
    start.add_argument("--repo-root", required=True)
    start.add_argument("--maker", action="append", default=[])
    start.add_argument("--pr", type=int)
    start.add_argument("--replay", choices=("yes", "no"))
    start.add_argument("--focus")
    start.add_argument("--no-sweep", action="store_true")
    start.add_argument("--proof")
    start.add_argument("--lane")
    start.add_argument("--result-file")
    start.add_argument("--one-fix", action="store_true")
    start.add_argument("--rulings")
    sub.choices["abandon"].add_argument("--why", required=True)
    return parser


def _refused(reason, detail):
    return {"action": "refused", "reason": reason, "detail": detail}


def _damaged():
    return _refused("state-damaged", "The saved review cannot be read; run `start` in a new folder.")


def _open(args, session):
    """`start`: (None, the new state), or (the refusal, the state that is already there)."""
    # axis: one spelling of the result's path, whatever link its folder was reached through
    folder, name = os.path.split(os.path.abspath(args.result_file or ""))
    folder = os.path.realpath(folder)
    result = args.result_file and os.path.join(folder, name)
    # axis: a result kept among the review's own files could be written over one of them; the folder is known by
    # what it is, because some disks take two spellings of a name for one folder
    above = pathlib.Path(folder, name).parents
    if result and any(os.path.exists(up) and os.path.samefile(up, session) for up in above):
        return _refused("result-in-folder", "%s is in the session folder; give a new or an empty folder and a result "
                                            "file outside it." % result), {}
    if result and not flow.is_result_file(result):
        return _refused("result-file-not-ours", "%s holds something that is not a review result." % result), {}
    # axis: a review starts only in a new or an empty folder, so it never takes a file it did not write for its own
    held = sorted(set(os.listdir(session)) - {rls.LOCK_NAME})
    if held:
        try:
            state = rls.load(session)
        except rls.Damaged:
            return _damaged(), {}
        if state is None:
            return _refused("folder-in-use", "%s holds %s and no review; give a new or an empty folder."
                            % (session, held[0])), {}
        return _refused("already-started", "This folder holds a review already; go on with `next`."), state
    if not args.maker:
        return _refused("makers-unknown", "Name the model family of every maker with --maker."), {}
    # axis: this program runs the full review alone, so a call for another lane never ends in a record of one
    if args.lane not in (None, "full"):
        return _refused("not-a-full-review", "--lane %s: this command runs only the full review. Run a light or a micro "
                                             "review as skills/workhorse/SKILL.md, the section Review, says; for a full "
                                             "one, give --lane full or leave it out." % args.lane), {}
    state = flow.new_state({
        "repoRoot": os.path.abspath(args.repo_root), "maker": args.maker, "pr": args.pr, "replay": args.replay,
        "focus": args.focus, "noSweep": args.no_sweep, "proof": args.proof and os.path.abspath(args.proof),
        "resultFile": result, "oneFix": args.one_fix})
    if args.rulings:
        # axis: a caller hands rulings in by name, so one left in a folder is never taken for this review's
        try:
            shutil.copyfile(args.rulings, os.path.join(session, flow.RULINGS))
        except OSError as exc:
            return _refused("rulings-unreadable", "The rulings cannot be read: %s" % exc), {}
    # a result left by an earlier review must not read as this one's
    flow.write_result_file(result, "halt", 0, "the review has not ended")
    rls.save(session, state)
    return None, state


def _verb(verb, args, state, session, seams):
    if verb == "tests":
        return flow.run_tests(state, session, seams)
    if verb == "abandon":
        out = flow.abandon(state, session, args.why, seams)
        if out["action"] == "refused" and state["step"] == "plan":
            flow.write_result_file(state["args"]["resultFile"], "halt", 0, "the review was abandoned")
        return out
    clock = (seams or {}).get("clock") or time.monotonic
    wait = getattr(args, "max_wait", None)
    out = flow.advance(state, session, clock() + (math.inf if wait is None else wait), seams)
    if out["action"] == "refused":
        flow.write_result_file(state["args"]["resultFile"], "halt", 0, out["detail"])
    return out


def _held(args, session, seams):
    """One verb on the locked folder: (what to print, the state it left)."""
    state, verb = None, args.verb
    if verb == "start":
        refusal, state = _open(args, session)
        if refusal:
            return refusal, state
        verb = "next"
    try:
        state = state or rls.load(session)
        if state:
            return _verb(verb, args, state, session, seams), state
    except rls.Damaged:
        # axis: a review that was read and can go no further leaves `halt`, never an earlier pass
        if state:
            flow.write_result_file(state["args"]["resultFile"], "halt", 0, _damaged()["detail"])
    return _damaged(), {}


def call(argv=None, seams=None):
    """Run one command and return the object it prints."""
    args = _parser().parse_args(argv)
    session = os.path.abspath(args.session_dir)
    state = {}
    try:
        if args.verb == "start":
            with contextlib.suppress(OSError):
                os.makedirs(session, exist_ok=True)
        if os.path.isdir(session):
            with rls.locked(session):
                out, state = _held(args, session, seams)
        elif args.verb == "start":
            out = _refused("folder-unusable", "%s is no folder and cannot be made one." % session)
        else:
            out = _refused("state-damaged", "There is no such session folder; run `start`.")
    except rls.Busy:
        out = _refused("busy", "Another call is working on this review.")
    # axis: whatever refused a `start`, the result file it was given holds no pass afterwards
    if args.verb == "start" and out["action"] == "refused":
        flow.write_result_file(args.result_file, "halt", 0, out["detail"])
    out = dict(out, step=state.get("step"), session=session)
    # axis: a leftover setting of the earlier review is named in whatever the program prints
    leftover = (state.get("cal") or {}).get("leftover")
    return dict(out, leftoverSettings=leftover) if leftover else out


def main(argv=None, seams=None):
    print(json.dumps(call(argv, seams)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
