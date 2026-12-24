"""The review loop's tests line: did the project's own test command, or the named CI workflow, succeed
on exactly the final commit?

A line is a JSON-safe dict the caller saves after every call; `step` never mutates the one given."""

import copy
import json
import os
import subprocess

import calibration_pin
import core_md
import gh_pages
import review_loop_inputs as inputs

_PR_QUERY = (
    "query($owner:String!,$name:String!,$number:Int!){repository(owner:$owner,name:$name){"
    "pullRequest(number:$number){state mergeable headRefOid baseRefName "
    "timelineItems(last:1,itemTypes:[BASE_REF_CHANGED_EVENT]){nodes{"
    "... on BaseRefChangedEvent{createdAt}}}}}}")

_HELD = ("queued", "waiting", "pending", "requested")  # a run CI's own queue has not started

_WORDS = {None:"not decided yet", "pass": "passed", "fail": "failed", "timeout": "timed out",
          "unknown": "gave no result", "stopped": "stopped"}


def new_line(via, head):
    """A line with nothing seen yet."""
    return {"via": via, "head": head, "tries": [], "result": None, "why": None, "spent": 0,
            "rerunOf": None}


def via_for(cal):
    """`ci` when the project's CI-verify setting is on and it names a workflow, else `local`."""
    pin = {calibration_pin.REVIEW_SETTINGS_KEY: cal.get("settings")}
    if cal.get("ciWorkflow") and calibration_pin.review_setting(pin, calibration_pin.CI_VERIFY):
        return "ci"
    return "local"


def step(ctx, cal, line, session_dir, may_run=False, max_wait=0, timeout=3600, seams=None):
    """Do as much as may be done; return `(line, want)`, want being None, "run", "push" or "wait"."""
    if line["result"] is not None:
        return line, None
    line, seams = copy.deepcopy(line), seams or {}
    if line["via"] == "ci":
        return _ci(ctx, cal, line, max_wait, timeout, seams)
    return _local(ctx, cal, line, session_dir, may_run, timeout, seams)


def text(line):
    """One plain sentence for the record and the owner."""
    tries, result = line["tries"], line["result"]
    if line["via"] != "ci":
        how = "the project's own command"
    else:
        how = tries[-1]["why"] if tries else "CI"
    words = _WORDS[result]
    if result == "fail" and [t["result"] for t in tries] == ["fail", "fail"]:
        words = "failed twice"
    said = "Tests: %s on %s (%s)" % (words, line["head"][:7], how)
    if result in ("timeout", "unknown", "stopped") and line["why"]:
        said += ": " + line["why"]
    return said + "."


def _other_base(ctx, pr):
    """Why a review stops when its pull request points at another base branch than the one it was read against."""
    return "the pull request now points at %s, but it was reviewed against %s" % (pr["baseRefName"], ctx["baseBranch"])


def other_base(ctx, line, read=None):
    """Why the review stops because its pull request points at another base branch now, or None."""
    if line and line.get("otherBase"):
        return line["why"]
    try:
        pr = (read or _read_pull_request)(ctx)
    except Exception:  # noqa: BLE001 - an unreadable pull request stops nothing here
        pr = None
    return _other_base(ctx, pr) if pr and pr["baseRefName"] != ctx["baseBranch"] else None


def _retargeted(ctx, line, pr):
    line["otherBase"] = True
    return _end(line, "stopped", _other_base(ctx, pr))


def _end(line, result, why=None):
    """Give the line its final result."""
    line["result"], line["why"] = result, why
    return line, None


def _save(seams, line):
    """Hand the caller the line as it is now, ahead of an act that must not be forgotten."""
    if seams.get("save"):
        seams["save"](copy.deepcopy(line))


def _local(ctx, cal, line, session_dir, may_run, timeout, seams):
    """The local run: at most one run a call, two tries a line."""
    import round_driver
    tries = line["tries"]
    if tries and tries[-1]["result"] is None:
        tries[-1].update(result="unknown", why="the run did not finish")
    if _settled(line):
        return line, None
    command = round_driver._verify_command(
        {"verifyCommand": cal.get("verifyCommand"), "baseRef": ctx.get("baseRef")})
    if not core_md.verify_command_configured(command):
        return _end(line, "unknown", "the project declares no test command")
    try:
        pr = (seams.get("pull_request") or _read_pull_request)(ctx)
    except Exception:  # noqa: BLE001 - a local run needs no pull request, so an unreadable one stops nothing
        pr = None
    if pr and pr["baseRefName"] != ctx["baseBranch"]:
        return _retargeted(ctx, line, pr)
    if not may_run:
        return line, "run"
    ci = seams.get("ci") or round_driver._VerifyCi()
    problem = _checkout(ci, ctx["repoRoot"], line["head"])
    if problem:
        return _end(line, "unknown", problem)
    _run_once(ctx["repoRoot"], command, line, session_dir, timeout, ci, seams)
    return line, None if _settled(line) else "run"


def _settled(line):
    """Set the line's result once the last try passed or the one retry is used up."""
    tries = line["tries"]
    if tries and (tries[-1]["result"] == "pass" or len(tries) >= 2):
        _end(line, tries[-1]["result"], tries[-1]["why"])
        return True
    return False


def _checkout(ci, root, head):
    """None when HEAD is `head` and the tree is clean, else the reason."""
    try:
        seen = ci.head(root)
        if not seen or seen != head:
            return "HEAD is not at the final commit"
        if ci.tree_clean(root) is not True:
            return "the tree has changed or untracked files"
    except Exception:  # noqa: BLE001 - a checkout that cannot be read is never a clean one
        return "the checkout could not be read"
    return None


def _run_once(root, command, line, session_dir, timeout, ci, seams):
    """One run of the command in its own process group, its try saved before it starts."""
    import round_driver
    run = seams.get("run") or round_driver._run_in_process_group
    log = os.path.join(session_dir, "tests-%d.log" % (len(line["tries"]) + 1))
    entry = {"result": None, "exitCode": None, "log": log, "why": None}
    line["tries"].append(entry)
    _save(seams, line)
    try:
        with open(log, "wb") as fh:
            done = run(["bash", "-c", command], cwd=root, stdout=fh, stderr=subprocess.STDOUT,
                       timeout=timeout)
    except subprocess.TimeoutExpired:
        result, why = "timeout", "the command ran past %s seconds" % timeout
    except (OSError, ValueError) as exc:
        result, why = "unknown", "the command could not run: %s" % exc
    else:
        entry["exitCode"] = done.returncode
        result, why = ("pass", None) if done.returncode == 0 else (
            "fail", "the command exited %s" % done.returncode)
    problem = _checkout(ci, root, line["head"])
    if problem:
        result, why = "unknown", "after the run, " + problem
    entry.update(result=result, why=why)


def _ci(ctx, cal, line, max_wait, timeout, seams):
    """Read the pull request, then CI, until a decision or for `max_wait` seconds."""
    import round_driver
    ci = seams.get("ci") or round_driver._VerifyCi()
    read_pr = seams.get("pull_request") or _read_pull_request
    start = ci.clock()
    while True:
        entries = None
        try:
            pr = read_pr(ctx)
        except Exception:  # noqa: BLE001 - an unreadable pull request is read again
            pr = None
        if pr:
            if pr["state"] != "OPEN":
                return _end(line, "stopped", "no open pull request")
            if pr["baseRefName"] != ctx["baseBranch"]:
                return _retargeted(ctx, line, pr)
            # axis: GitHub's conflict answer is about the pushed commit, so the final one is asked for first
            if pr["headRefOid"] != line["head"]:
                line["countedAt"] = None
                return line, "push"
            if pr["mergeable"] == "CONFLICTING":
                return _end(line, "stopped", "the pull request conflicts with its base")
            if pr["mergeable"] == "MERGEABLE" and not pr.get("eventsUnread"):
                entries = _kept_runs(ctx, cal, line["head"], pr, ci)
        now = ci.clock()
        # A poll counts unless CI's own queue holds every unfinished kept run, at least one; so an
        # unreadable poll counts too. Time is added between two counting polls, of one call or of two.
        unfinished = [entry["status"] for entry in entries or [] if entry["status"] != "completed"]
        counts = not unfinished or any(status not in _HELD for status in unfinished)
        counted_at = line.get("countedAt")
        # a saved time later than now is from before the machine restarted, so it counts for nothing
        if counts and counted_at is not None and counted_at <= now:
            line["spent"] += now - counted_at
        line["countedAt"] = now if counts else None
        decided = round_driver._ci_decide(entries or [], line["rerunOf"])
        if decided:
            first_fail = decided == "fail" and line["rerunOf"] is None
            line["tries"].append({"result": decided, "runs": entries,
                                  "why": "CI workflow %s" % cal["ciWorkflow"]})
            if not first_fail:
                return _end(line, decided)
            _rerun(ctx, line, entries, ci, seams)
        elif line["spent"] >= timeout:
            if unfinished:
                return _end(line, "timeout", "CI workflow %s did not finish within %s seconds"
                            % (cal["ciWorkflow"], timeout))
            if entries is None:
                return _end(line, "unknown", "the pull request or its runs could not be read")
            return _end(line, "unknown", "the re-run did not start" if entries
                        else "no run of %s that the pull request started, against the base branch it has now, appeared"
                        % cal["ciWorkflow"])
        if now - start >= max_wait:
            return line, "wait"
        ci.sleep(min(round_driver.CI_VERIFY_POLL_SECONDS, max_wait - (now - start)))


def _rerun(ctx, line, entries, ci, seams):
    """The one retry: remember the failed attempt, save it, then ask CI to run the failed jobs again."""
    import round_driver
    line["rerunOf"] = [{key: entry[key] for key in ("id", "attempt", "conclusion")}
                       for entry in entries]
    _save(seams, line)
    log = []
    round_driver._ci_ask_reruns(ci, ctx["repoRoot"], line["rerunOf"], log)
    line["why"] = "; ".join(note for note in log if " refused: " in note) or None


def _kept_runs(ctx, cal, head, pr, ci):
    """The entries of the runs that count for this head and base, or None when they cannot be read."""
    import round_driver
    runs = round_driver._ci_read_runs(ci, ctx["repoRoot"], head,
                                      ci.clock() + round_driver.CI_VERIFY_STEP_SECONDS)
    if runs is None:
        return None
    entries = [round_driver._ci_run_entry(run) for run in runs if _counts(run, ctx, cal, head, pr)]
    return None if None in entries else sorted(entries, key=lambda entry: entry["id"])


def _counts(run, ctx, cal, head, pr):
    """True for a `pull_request` run of the named workflow on `head` against the base branch the pull request has now."""
    if not isinstance(run, dict):
        return False
    if run.get("name") != cal["ciWorkflow"] or run.get("head_sha") != head:
        return False
    if run.get("event") != "pull_request":
        return False
    changed, created = pr["baseChangedAt"], run.get("created_at")
    if changed and not (isinstance(created, str) and created > changed):
        return False
    return any(listed.get("number") == int(ctx["pr"]) and (listed.get("base") or {}).get("ref") == pr["baseRefName"]
               for listed in run.get("pull_requests") or [])


def _read_pull_request(ctx):
    """The pull request's five values, or None when `gh` answers an error."""
    return inputs.by_session(_read_graphql, _read_rest)(ctx)


def _read_rest(ctx):
    """The five values over REST, or None when the pull request or any page of its events cannot be read."""
    import round_driver
    ci = round_driver._VerifyCi()

    def fetch(endpoint):
        done = ci._run(["gh", "api", endpoint], ctx["repoRoot"])
        return done.stdout if done.returncode == 0 else None

    number = int(ctx["pr"])
    answer = fetch("repos/%s/pulls/%d" % (ctx["repo"], number))
    events = gh_pages.read(fetch, "repos/%s/issues/%d/events" % (ctx["repo"], number))
    if answer is None:
        return None
    pull = json.loads(answer)
    state = inputs.rest_state(pull)
    if state is None:
        return None
    changes = [event["created_at"] for event in events or [] if event.get("event") == "base_ref_changed"]
    # axis: with a page of its events unread, the pull request's base is still known, and no CI run counts
    return {"state": state, "mergeable": inputs.rest_mergeable(pull), "headRefOid": pull["head"]["sha"],
            "baseRefName": pull["base"]["ref"], "baseChangedAt": max(changes, default=None),
            **({"eventsUnread": True} if events is None else {})}


def _read_graphql(ctx):
    """The five values from one GraphQL read, or None when `gh` answers an error."""
    import round_driver
    owner, _, name = ctx["repo"].partition("/")
    done = round_driver._VerifyCi()._run(
        ["gh", "api", "graphql", "-f", "query=" + _PR_QUERY, "-f", "owner=" + owner,
         "-f", "name=" + name, "-F", "number=%d" % int(ctx["pr"])], ctx["repoRoot"])
    if done.returncode != 0:
        return None
    pr = json.loads(done.stdout)["data"]["repository"]["pullRequest"]
    changes = pr["timelineItems"]["nodes"]
    return {"state": pr["state"], "mergeable": pr["mergeable"], "headRefOid": pr["headRefOid"],
            "baseRefName": pr["baseRefName"],
            "baseChangedAt": changes[-1]["createdAt"] if changes else None}
