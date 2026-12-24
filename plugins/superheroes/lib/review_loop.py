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
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import review_loop_flow as flow  # noqa: E402
import review_loop_state as rls  # noqa: E402

_SAVED = ("repoRoot", "maker", "pr", "replay", "focus", "noSweep", "proof", "lane", "resultFile")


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
    sub.choices["abandon"].add_argument("--why", required=True)
    return parser


def _refused(reason, detail):
    return {"action": "refused", "reason": reason, "detail": detail}


def _set_aside(session, state):
    """Move away answers and rulings left in the folder, so a new review never takes another's."""
    for name in (flow.ANSWERS, flow.RULINGS):
        path = os.path.join(session, name)
        if os.path.exists(path):
            kept = "%s-before-%s.json" % (os.path.splitext(name)[0], state["generation"])
            os.replace(path, os.path.join(session, kept))


def _fresh(session, args, why):
    # a result left by an earlier review must not read as this one's
    flow.write_result_file(args["resultFile"], "halt", 0, "the review has not ended")
    state = flow.new_state(args, why)
    _set_aside(session, state)
    rls.save(session, state)
    return state


def _saved_args(session):
    """The arguments an earlier `start` saved in the folder, or None when they cannot be read."""
    path = os.path.join(session, flow.START)
    if not os.path.isfile(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            args = json.load(fh)
    except (OSError, ValueError, RecursionError):
        return None
    if not (isinstance(args, dict) and set(args) == set(_SAVED) and isinstance(args["maker"], list)
            and isinstance(args["repoRoot"], str)):
        return None
    return args


def _again(session, why):
    """A new review from the saved arguments of a damaged one, or None when those cannot be read."""
    args = _saved_args(session)
    return args and _fresh(session, args, why)


def _foreign(session, state, *given):
    """A file in the folder that no earlier review left there and that is not one the caller `given`, or None."""
    # axis: excused by its own name; a link is never excused for what it points at
    home = os.path.realpath(session)
    given = {os.path.join(home, name) for name in (rls.LOCK_NAME, *given) if name}
    names = [name for name in os.listdir(session) if os.path.join(home, name) not in given]
    # axis: only a state or saved arguments that can be read show that a review made the folder
    return None if state is not None or _saved_args(session) is not None else min(names, default=None)


def _open(args, session):
    """`start`: (None, the new state), or (the refusal, the state that is already there)."""
    # axis: one spelling of the result's path, whatever link its folder was reached through
    folder, name = os.path.split(os.path.abspath(args.result_file or ""))
    result = args.result_file and os.path.join(os.path.realpath(folder), name)
    if result and not flow.is_result_file(result):
        return _refused("result-file-not-ours", "%s holds something that is not a review result." % result), {}
    why, state, out = None, None, None
    try:
        state = rls.load(session)
    except rls.Damaged as exc:
        why = str(exc)
    # axis: every file of the review has a fixed name, so a folder in use for something else is refused before a write
    foreign = _foreign(session, state, flow.ANSWERS, flow.RULINGS, result)
    if args.proof and os.path.realpath(args.proof).startswith(os.path.join(os.path.realpath(session), "")):
        # axis: also in a folder a review made, whose files are written again
        out = _refused("proof-in-folder", "Keep the copy proof outside %s; the review writes its files there." % session)
    elif foreign:
        out = _refused("folder-in-use", "%s holds %s and no review; give a new or an empty folder." % (session, foreign))
    elif not args.maker:
        out = _refused("makers-unknown", "Name the model family of every maker with --maker.")
    elif state is not None:
        out = _refused("already-started", "This folder holds a review already; go on with `next`.")
    if out:
        # axis: a refused start leaves the result of the review that ended in this folder, while HEAD is what it read
        ended = state and state["step"] == "done" and state["args"]["resultFile"]
        if not (ended and result and os.path.exists(ended) and os.path.exists(result) and os.path.samefile(ended, result)
                and rls._git_head(state["args"]["repoRoot"]) == state["head"]):
            flow.write_result_file(result, "halt", 0, out["detail"])
        return out, state or {}
    saved = dict(zip(_SAVED, (os.path.abspath(args.repo_root), args.maker, args.pr, args.replay, args.focus,
                              args.no_sweep, args.proof and os.path.abspath(args.proof), args.lane, result)))
    rls.write_file(session, flow.START, json.dumps(saved))
    return None, _fresh(session, saved, why)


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
    """One verb on the locked folder: (what to print, the state it left). A damaged review starts again."""
    state, verb = None, args.verb
    if verb == "start":
        refusal, state = _open(args, session)
        if refusal:
            return refusal, state
        verb = "next"
    for _ in range(2):
        try:
            if state is None:
                state = rls.load(session)
                if state is None:
                    raise rls.Damaged("there is no state file")
            return _verb(verb, args, state, session, seams), state
        except rls.Damaged as exc:
            state = _again(session, str(exc))
            if state is None:
                break
            verb = "next" if verb == "tests" else verb
    return _refused("state-damaged", "The saved review cannot be read; run `start` in a new folder."), {}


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
            flow.write_result_file(args.result_file, "halt", 0, out["detail"])
        else:
            out = _refused("state-damaged", "There is no such session folder; run `start`.")
    except rls.Busy:
        out = _refused("busy", "Another call is working on this review.")
    return dict(out, step=state.get("step"), session=session, startedAgain=state.get("startedAgain"))


def main(argv=None, seams=None):
    print(json.dumps(call(argv, seams)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
