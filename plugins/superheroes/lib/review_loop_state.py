#!/usr/bin/env python3
"""The new review program's saved state and its engine runs (#2720).

A review's state is exactly what the program last saved, or the review goes no further; a reviewer's
answer is used only when its own run finished on the commit and with the prompt it was asked with.

Stdlib only.
"""
import contextlib
import json
import os
import re
import secrets
import subprocess
import time

import dispatch_outcome
import file_lock
import git_routing
import review_loop_shapes
import round_commit
import session_contract

STATE_NAME = "review-loop.json"
SCHEMA = "review-loop/3"
LOCK_NAME = "review-loop.lock"
AT_ONCE = 6
LAUNCH_SLICE = 20
POLL_SLICE = 30
RUN_TIMEOUT = 1800
_KEY = re.compile(r"[A-Za-z0-9-]+")
_SEAT = ("vendor", "model", "effort", "role")


class Damaged(Exception):
    """The saved state or a saved answer is not what the program wrote."""


class Busy(Exception):
    """Another live call holds this review."""


class Moved(Exception):
    """HEAD is not the commit a new run was to read."""


def save(session_dir, state):
    """Replace the state file atomically, with the sum of the state beside it."""
    record = {"sha256": session_contract.payload_sha256(state), "state": state}
    write_file(session_dir, STATE_NAME, session_contract.canonical(record))


def load(session_dir):
    """The saved state, None when there is none; Damaged when it is not as saved."""
    try:
        with open(os.path.join(session_dir, STATE_NAME), "rb") as fh:
            record = json.loads(fh.read().decode("utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, ValueError, RecursionError) as exc:
        raise Damaged("the state file cannot be read: %s" % exc) from None
    state = record.get("state") if isinstance(record, dict) else None
    if not isinstance(state, dict) or record.get("sha256") != session_contract.payload_sha256(state):
        raise Damaged("the state file is not as it was saved")
    if state.get("schema") != SCHEMA:
        raise Damaged("the state file is of another schema")
    return state


def new(fields):
    """A fresh state holding `fields`."""
    return {"schema": SCHEMA, "generation": secrets.token_hex(6), "runs": {}, **fields}


@contextlib.contextmanager
def locked(session_dir):
    """Hold the review for one call; Busy when another live call holds it."""
    path = os.path.join(session_dir, LOCK_NAME)
    try:
        file_lock.acquire(path, reclaim_dead_holder=True)
    except file_lock.LockHeld as exc:
        raise Busy(str(exc)) from None
    try:
        yield
    finally:
        file_lock.release(path)


def write_file(session_dir, name, text):
    """Atomically write one text file of the session folder and return its path."""
    if name in ("", ".", "..") or os.path.basename(name) != name:
        raise ValueError("not a plain file name: %r" % name)
    return round_commit.atomic_write_bytes(os.path.join(session_dir, name), text.encode("utf-8"))


def _dispatch_review(**kwargs):
    """The one way this module starts a reviewer."""
    import engine_dispatch
    return engine_dispatch.dispatch_review(**kwargs)


def _git_head(repo_root):
    """The repository's HEAD sha, or "" when git cannot say."""
    env = {k: v for k, v in os.environ.items() if k not in git_routing.GIT_ROUTING_VARS}
    try:
        done = subprocess.run(["git", "-C", repo_root, "rev-parse", "HEAD"],
                              capture_output=True, text=True, env=env, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        return ""
    return done.stdout.strip() if done.returncode == 0 else ""


def _asked(job):
    """The sum of everything a reviewer is asked."""
    asked = {name: job[name] for name in ("kind", "prompt", "commit", "diffBase", "named", "extra")}
    asked["seat"] = {name: job["seat"][name] for name in _SEAT}
    if job.get("leaveOut"):
        asked["leaveOut"] = job["leaveOut"]
    return session_contract.payload_sha256(asked)


def _run(state, key):
    return state["runs"].setdefault(key, {"tries": [], "refused": 0, "answer": None})


def _open_dir(session_dir, run, asked):
    """The folder of the job's open run, or None when its next dispatch is a folder's first."""
    if not run["tries"] or run["tries"][-1]["asked"] != asked:
        return None
    path = os.path.join(session_dir, run["tries"][-1]["dir"])
    return path if os.path.isdir(path) and os.listdir(path) else None


def _send(session_dir, state, job, wait, dispatch, head, fresh=False):
    """Dispatch the job's latest folder, or a new one; returns (folder, result)."""
    key, asked = job["key"], _asked(job)
    run = _run(state, key)
    add = fresh or not run["tries"] or run["tries"][-1]["asked"] != asked
    name = ("run-%s-%s-%d" % (state["generation"], key, len(run["tries"]) + 1)
            if add else run["tries"][-1]["dir"])
    run_dir = os.path.join(session_dir, name)
    prompt_path = os.path.join(session_dir, "prompt-%s.md" % key)
    if add or _open_dir(session_dir, run, asked) is None:
        actual = head(job["repoRoot"])
        if actual != job["commit"]:
            raise Moved("HEAD is %s, not the commit %s" % (actual or "unreadable", job["commit"]))
        write_file(session_dir, "prompt-%s.md" % key, job["prompt"])
        if add:
            if run["tries"] and run["tries"][-1]["asked"] != asked:
                run["refused"] = 0
            run["tries"].append({"dir": name, "asked": asked})
        save(session_dir, state)
    return run_dir, dispatch(
        seat={n: job["seat"][n] for n in _SEAT}, prompt_path=prompt_path,
        repo_root=job["repoRoot"], run_dir=run_dir, max_wait=wait, order_id=name,
        diff_base=job["diffBase"], expected_result_kind=job["kind"],
        named_commits=job["named"], extra_files=job["extra"],
        timeout=RUN_TIMEOUT, retry_timeout=RUN_TIMEOUT,
        **({"leave_out_file": job["leaveOut"]} if job.get("leaveOut") else {}),
        **({"may_omit": job["mayOmit"]} if job.get("mayOmit") else {}))


def _inner(result, outer, name):
    value = result.get(outer)
    return value.get(name) if isinstance(value, dict) else None


def _why_not(job, result):
    """Why a terminal result is no answer to the job, or None when it is one."""
    kind = job["kind"]
    if result.get("ok") is not True:
        return "The reviewer run failed with reason %s and detail %s." % (
            result.get("reason"), result.get("detail"))
    payload = result.get(kind)
    if result.get("resultKind") != kind or not isinstance(payload, dict):
        return "The reviewer did not return a %s answer." % kind
    if (_inner(result, "engagement", "read") != "engaged"
            and not review_loop_shapes.has_items(kind, payload)):
        return "The reviewer returned an empty answer with no sign of having read anything."
    if _inner(result, "sanitizedView", "headSha") != job["commit"]:
        return "The reviewer did not read the commit it was asked about."
    return None


def _step(session_dir, state, job, left, dispatch, head):
    """Look at one unfinished job once, each try for `left()` seconds, and save its answer when the run has ended."""
    key = job["key"]
    run = _run(state, key)
    run_dir, result = _send(session_dir, state, job, left(), dispatch, head)
    if result.get("detail") == dispatch_outcome.DETAIL_RUN_DIR_NOT_EMPTY_UNOPENED:
        run_dir, result = _send(session_dir, state, job, left(), dispatch, head, fresh=True)
    if (result.get("terminal") is True and not result.get("ok") and not result.get("attempts")
            and not run["refused"]):
        run["refused"] = 1
        run_dir, result = _send(session_dir, state, job, left(), dispatch, head, fresh=True)
    if result.get("terminal") is not True:
        return
    why = _why_not(job, result)
    answer = {"ok": why is None, "why": why, "runDir": run_dir, "raw": None, "rawSha256": None,
              "asked": _asked(job)}
    if why is None:
        text = session_contract.canonical({
            "key": key, "kind": job["kind"], "commit": job["commit"],
            "seat": {n: job["seat"][n] for n in _SEAT[:3]}, "payload": result[job["kind"]]})
        answer["raw"] = write_file(session_dir, "answer-%s.json" % key, text)
        answer["rawSha256"] = session_contract.sha256_text(text)
    run["answer"] = answer
    save(session_dir, state)


def _saved_answer(saved):
    """A finished job's answer, from the saved record and its raw file."""
    if not saved["ok"]:
        return {"ok": False, "why": saved["why"], "runDir": saved["runDir"]}
    try:
        with open(saved["raw"], encoding="utf-8") as fh:
            text = fh.read()
    except (OSError, UnicodeError) as exc:
        raise Damaged("a saved answer cannot be read: %s" % exc) from None
    if session_contract.sha256_text(text) != saved["rawSha256"]:
        raise Damaged("a saved answer is not as it was saved: %s" % saved["raw"])
    return {"ok": True, "payload": json.loads(text)["payload"], "runDir": saved["runDir"],
            "raw": saved["raw"]}


def ask_all(session_dir, state, jobs, max_wait=0, dispatch=None, head=None, clock=time.monotonic):
    """{key: answer} once every job has finished, else None; waits at most `max_wait` seconds."""
    for job in jobs:
        if not _KEY.fullmatch(job["key"]):
            raise ValueError("not a job key: %r" % job["key"])
    session_dir = os.path.abspath(session_dir)
    dispatch, head = dispatch or _dispatch_review, head or _git_head
    end = clock() + max_wait
    first = True
    while True:
        records = [(job, _run(state, job["key"])["answer"]) for job in jobs]
        answers = {job["key"]: _saved_answer(saved) for job, saved in records
                   if saved and saved.get("asked") == _asked(job)}
        window = [job for job in jobs if job["key"] not in answers][:AT_ONCE]
        if not window:
            return answers
        if not first and end - clock() < 1:
            return None
        first = False
        launching = [job for job in window
                     if _open_dir(session_dir, _run(state, job["key"]), _asked(job)) is None]
        for job in launching + [job for job in window if job not in launching]:
            cap = LAUNCH_SLICE if job in launching else POLL_SLICE
            _step(session_dir, state, job, lambda cap=cap: int(max(0, min(cap, end - clock()))), dispatch, head)
