"""The review loop's tests line: what may and may not be called a pass."""

import inspect
import json
import shlex
import subprocess

import pytest

import review_loop_tests as loop_tests

HEAD = "a" * 40
IDENTITY = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
CTX = {"repoRoot": "/path/to/repo", "repo": "owner/name", "pr": 7, "baseRef": "b" * 40,
       "baseBranch": "main"}
CAL = {"verifyCommand": "true", "ciWorkflow": "CI", "settings": {"ciVerify": True}}


def git(root, *args):
    return subprocess.run(["git", *IDENTITY, *args], cwd=root, check=True, capture_output=True,
                          text=True).stdout.strip()


@pytest.fixture
def repo(tmp_path):
    root, session = tmp_path / "repo", tmp_path / "session"
    root.mkdir()
    session.mkdir()
    git(root, "init", "-q")
    (root / "users.py").write_text("USERS = []\n")
    git(root, "add", "users.py")
    git(root, "commit", "-q", "-m", "one")
    return root, str(session), git(root, "rev-parse", "HEAD")


def local(repo, command, line=None, may_run=True, seams=None):
    root, session, head = repo
    ctx = dict(CTX, repoRoot=str(root))
    return loop_tests.step(ctx, {"verifyCommand": command},
                           line or loop_tests.new_line("local", head), session, may_run=may_run,
                           seams={"pull_request": lambda ctx: pull_request(), **(seams or {})})


class FakeCi:
    """One answer per poll, the last repeating, and a clock that only `sleep` moves."""

    def __init__(self, *polls):
        self.polls, self.reads, self.now, self.reruns, self.pushes = polls, 0, 0.0, [], []

    def list_runs(self, cwd, sha, page):
        rows = self.polls[min(self.reads, len(self.polls) - 1)]
        self.reads += 1
        return {"workflow_runs": rows}

    def rerun_failed(self, cwd, run_id):
        self.reruns.append(run_id)

    def push(self, *args):
        self.pushes.append(args)

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now


def ci_run(attempt=1, status="completed", conclusion="success", **over):
    row = {"id": 1, "run_attempt": attempt, "status": status, "conclusion": conclusion, "name": "CI",
           "head_sha": HEAD, "event": "pull_request", "created_at": "2026-01-02T00:00:00Z",
           "html_url": "run-url", "pull_requests": [{"number": 7, "base": {"ref": "main"}}]}
    row.update(over)
    return row


def running(status="in_progress"):
    return ci_run(status=status, conclusion=None)


def pull_request(**over):
    values = {"state": "OPEN", "mergeable": "MERGEABLE", "headRefOid": HEAD, "baseRefName": "main",
              "baseChangedAt": None}
    values.update(over)
    return values


def wait_ci(ci, line=None, pr=None, max_wait=0, timeout=3600, **seams):
    return loop_tests.step(CTX, CAL, line or loop_tests.new_line("ci", HEAD), "/path/to/session",
                           max_wait=max_wait, timeout=timeout,
                           seams={"ci": ci, "pull_request": lambda ctx: pr or pull_request(), **seams})


# axis: a command that exits 0 but leaves the tree changed is not a pass
def test_a_tree_changed_by_the_command_is_not_a_pass(repo):
    line, want = local(repo, "echo more >> users.py")
    assert (line["tries"][0]["result"], line["result"], want) == ("unknown", None, "run")


# axis: a command that exits 0 but moves HEAD is not a pass
def test_a_moved_head_is_not_a_pass(repo):
    line, want = local(repo, "git %s commit -q --allow-empty -m moved" % " ".join(IDENTITY))
    assert (line["tries"][0]["result"], line["result"], want) == ("unknown", None, "run")


# axis: no command starts on a dirty tree, or when there is no command at all
def test_a_refused_start_runs_nothing(repo, tmp_path):
    marker = tmp_path / "ran"
    (repo[0] / "stray.txt").write_text("x\n")
    line, want = local(repo, "touch %s" % shlex.quote(str(marker)))
    assert (line["result"], line["tries"], want, marker.exists()) == ("unknown", [], None, False)
    (repo[0] / "stray.txt").rename(tmp_path / "stray.txt")
    for command in (None, "", "none"):
        line, want = local(repo, command)
        assert (line["result"], line["tries"], want) == ("unknown", [], None)


# axis: one retry and then the line ends, for the local command and for CI
def test_one_retry_then_it_stops(repo, tmp_path):
    (tmp_path / "a folder").mkdir()
    count = tmp_path / "a folder" / "count"
    command = "echo run >> %s; false" % shlex.quote(str(count))
    line, want = local(repo, command)
    assert (line["result"], want) == (None, "run")
    line, want = local(repo, command, line)
    assert (line["result"], want) == ("fail", None)
    assert local(repo, command, line) == (line, None)
    assert count.read_text().count("run") == 2
    ci = FakeCi(*[[ci_run(attempt, conclusion="failure")] for attempt in (1, 2, 3)])
    line, want = wait_ci(ci, max_wait=90)
    assert (line["result"], want, ci.reruns, len(line["tries"])) == ("fail", None, [1], 2)


# axis: a run that was started and never recorded is a used try, not a pass and not forgotten
def test_a_run_that_never_finished_counts_as_a_try(repo):
    saved = []

    def dies(argv, **kwargs):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        local(repo, "true", seams={"run": dies, "save": saved.append})
    line = json.loads(json.dumps(saved[-1]))
    line, want = local(repo, "false", line, may_run=False)
    assert (want, line["result"]) == ("run", None)
    assert (line["tries"][0]["result"], line["tries"][0]["why"]) == ("unknown",
                                                                   "the run did not finish")
    line, want = local(repo, "false", line)
    assert (line["result"], len(line["tries"])) == ("fail", 2)


# axis: a closed or merged pull request stops at once, saying why
def test_no_open_pull_request_stops_at_once():
    for state in ("CLOSED", "MERGED"):
        ci = FakeCi([ci_run()])
        line, want = wait_ci(ci, pr=pull_request(state=state), max_wait=600)
        assert (line["result"], line["why"], want, ci.now) == (
            "stopped", "no open pull request", None, 0)


# axis: a conflicting pull request stops at once, saying why
def test_a_conflicting_pull_request_stops_at_once():
    ci = FakeCi([ci_run()])
    line, want = wait_ci(ci, pr=pull_request(mergeable="CONFLICTING"), max_wait=600)
    assert (line["result"], line["why"], want, ci.now) == (
        "stopped", "the pull request conflicts with its base", None, 0)


# axis: a green run against an earlier base, by its age or its listed base, does not count
def test_a_green_run_from_before_a_base_change_does_not_count():
    line, want = wait_ci(FakeCi([ci_run()]), pr=pull_request(baseChangedAt="2026-01-03T00:00:00Z"))
    assert (line["result"], want) == (None, "wait")
    line, want = wait_ci(FakeCi([ci_run(pull_requests=[{"number": 7, "base": {"ref": "release"}}])]))
    assert (line["result"], want) == (None, "wait")
    line, _ = wait_ci(FakeCi([ci_run()]), pr=pull_request(baseChangedAt="2026-01-01T00:00:00Z"))
    assert line["result"] == "pass"


# axis: a pull request pointed at another base branch stops the review, on CI and on the local command
def test_a_pull_request_pointed_at_another_base_stops(repo, tmp_path):
    other, why = pull_request(baseRefName="release"), "the pull request now points at release, but it was reviewed against main"
    release = ci_run(id=2, pull_requests=[{"number": 7, "base": {"ref": "release"}}])
    failed, _ = wait_ci(FakeCi([ci_run(conclusion="failure")]))
    for line in (None, failed):
        line, want = wait_ci(FakeCi([release]), line, pr=other, max_wait=600)
        assert (line["result"], line["why"], want) == ("stopped", why, None)
    marker = tmp_path / "ran"
    line, want = local(repo, "touch %s" % shlex.quote(str(marker)), seams={"pull_request": lambda ctx: other})
    assert (line["result"], line["why"], want, marker.exists()) == ("stopped", why, None, False)

    def unread(ctx):
        raise OSError("gh")

    assert local(repo, "true", seams={"pull_request": unread})[0]["result"] == "pass"


# axis: time in which every unfinished run is only queued never reaches the limit
def test_queued_time_is_not_counted():
    ci = FakeCi([running("queued")])
    line, want = wait_ci(ci, max_wait=90, timeout=60)
    assert (line["result"], want, line["spent"], ci.now) == (None, "wait", 0, 90)


# axis: time in which a run is in progress is counted and ends the wait
def test_running_time_is_counted():
    line, want = wait_ci(FakeCi([running()]), max_wait=90, timeout=60)
    assert (line["result"], want, line["spent"]) == ("timeout", None, 60)


# axis: a green run of a workflow with another name is no run of the named one
def test_a_green_run_of_another_workflow_does_not_count():
    line, want = wait_ci(FakeCi([ci_run(name="Lint")]), max_wait=90, timeout=60)
    assert (line["result"], line["why"], want) == ("unknown", "no run of CI that the pull request started, against the base branch it has now, appeared", None)


# axis: a green run of another commit, listed beside this one's, does not count
def test_a_green_run_of_another_commit_does_not_count():
    line, want = wait_ci(FakeCi([ci_run(head_sha="f" * 40)]), max_wait=90, timeout=60)
    assert (line["result"], want) == ("unknown", None)


# axis: a green run of the right workflow from a `push` event does not count
def test_a_green_push_run_does_not_count():
    line, want = wait_ci(FakeCi([ci_run(event="push")]))
    assert (line["result"], want) == (None, "wait")


# axis: a skipped conclusion is a failure, never a success
def test_a_skipped_conclusion_is_not_a_pass():
    ci = FakeCi([ci_run(conclusion="skipped")], [ci_run(2, conclusion="skipped")])
    line, want = wait_ci(ci, max_wait=30)
    assert (line["result"], want, ci.reruns) == ("fail", None, [1])
    assert loop_tests.text(line) == "Tests: failed twice on aaaaaaa (CI workflow CI)."


# axis: a pull request behind the final commit asks for a push, and the module never pushes
def test_a_pull_request_behind_the_final_commit_asks_for_a_push():
    ci = FakeCi([ci_run()])
    line, want = wait_ci(ci, pr=pull_request(headRefOid="c" * 40), max_wait=600)
    assert (line["result"], want, ci.reads, ci.pushes) == (None, "push", 0, [])
    source = inspect.getsource(loop_tests)
    assert ".push(" not in source and "_ci_push" not in source and '"push"]' not in source


# axis: a re-run that never starts, refused or left without its runs, ends as no result
def test_a_rerun_that_never_starts_is_unknown():
    def refuse(cwd, run_id):
        raise RuntimeError("refused")

    ci = FakeCi([ci_run(conclusion="failure")])
    ci.rerun_failed = refuse
    line, want = wait_ci(ci, max_wait=90, timeout=60)
    assert (line["result"], line["why"], want, line["spent"]) == (
        "unknown", "the re-run did not start", None, 60)
    line, _ = wait_ci(FakeCi([ci_run(conclusion="failure")]))
    line, want = wait_ci(FakeCi([ci_run()]), line, pr=pull_request(baseChangedAt="2026-01-03T00:00:00Z"),
                         max_wait=90, timeout=60)
    assert (line["result"], line["why"], want) == ("unknown", "no run of CI that the pull request started, against the base branch it has now, appeared", None)


# axis: a pull request that cannot be read, or stays unsettled, ends as no result
def test_an_unreadable_pull_request_is_unknown():
    unread = loop_tests.step(CTX, CAL, loop_tests.new_line("ci", HEAD), "/path/to/session",
                             max_wait=90, timeout=60,
                             seams={"ci": FakeCi([ci_run()]), "pull_request": lambda ctx: None})
    unsettled = wait_ci(FakeCi([ci_run()]), pr=pull_request(mergeable="UNKNOWN"), max_wait=90,
                        timeout=60)
    for line, want in (unread, unsettled):
        assert (line["result"], line["why"], want, line["spent"]) == (
            "unknown", "the pull request or its runs could not be read", None, 60)


# axis: a completed run beside a queued one is not counted, an in-progress one beside it is
def test_a_completed_run_beside_a_queued_one_is_not_counted():
    queued = ci_run(status="queued", conclusion=None, id=2)
    line, want = wait_ci(FakeCi([ci_run(), queued]), max_wait=90, timeout=60)
    assert (line["result"], want, line["spent"]) == (None, "wait", 0)
    line, want = wait_ci(FakeCi([running(), queued]), max_wait=90, timeout=60)
    assert (line["result"], want, line["spent"]) == ("timeout", None, 60)


# axis: CI is used only with the setting on and a workflow named
def test_via_for_needs_the_setting_and_a_workflow():
    assert loop_tests.via_for(CAL) == "ci"
    assert loop_tests.via_for(dict(CAL, ciWorkflow=None)) == "local"
    assert loop_tests.via_for(dict(CAL, settings={})) == "local"


# axis: of two kept runs only the failed one is asked to run again
def test_only_the_failed_run_of_two_is_rerun():
    other = ci_run(id=2)
    ci = FakeCi([other, ci_run(conclusion="failure")], [other, ci_run(2)])
    line, want = wait_ci(ci, max_wait=30)
    assert (line["result"], want, ci.reruns) == ("pass", None, [1])


# axis: a green run that names no pull request, or only another one, does not count
def test_a_green_run_that_names_no_pull_request_does_not_count():
    other = {"number": 8, "base": {"ref": "main"}}
    for listed in (None, [], [other]):
        line, want = wait_ci(FakeCi([ci_run(pull_requests=listed)]))
        assert (line["result"], want) == (None, "wait"), listed
    line, _ = wait_ci(FakeCi([ci_run(pull_requests=[other, {"number": 7, "base": {"ref": "main"}}])]))
    assert line["result"] == "pass"


# axis: the time between the polls of two calls is counted, so calls that never wait still reach the limit
def test_calls_that_never_wait_still_reach_the_limit():
    ci, line = FakeCi([running()]), None
    for _ in range(3):
        line, want = wait_ci(ci, line, timeout=60)
        line = json.loads(json.dumps(line))
        ci.now += 30
    assert (line["result"], want, line["spent"]) == ("timeout", None, 60)


# axis: a clock that went back, a push, a queued poll or an old line starts the interval again
def test_the_interval_between_two_calls_starts_again():
    line, _ = wait_ci(FakeCi([running()]))
    ci = FakeCi([running()])
    ci.now = 500
    line, _ = wait_ci(ci, line)
    behind, want = wait_ci(ci, line, pr=pull_request(headRefOid="c" * 40))
    ci.now = 540
    after, _ = wait_ci(ci, behind)
    assert (line["spent"], want, after["spent"], after["countedAt"]) == (500, "push", 500, 540)
    held = FakeCi([running("queued")])
    held.now = 580
    queued, _ = wait_ci(held, after)
    # axis: the time up to a poll that finds the run still queued is not counted
    assert (queued["spent"], queued["countedAt"]) == (500, None)
    old = {key: value for key, value in queued.items() if key != "countedAt"}
    for saved in (queued, old, dict(after, countedAt=9000)):
        got, want = wait_ci(ci, saved)
        assert (got["spent"], want, got["countedAt"]) == (500, "wait", 540), saved


# axis: a restart keeps the time already counted and the attempt already retried
def test_the_wait_goes_on_from_the_saved_line():
    line, want = wait_ci(FakeCi([running()]), max_wait=30, timeout=60)
    assert (line["spent"], want) == (30, "wait")
    line, want = wait_ci(FakeCi([running()]), json.loads(json.dumps(line)), max_wait=30, timeout=60)
    assert (line["result"], line["spent"]) == ("timeout", 60)
    failed, saved = [ci_run(conclusion="failure")], []
    # the call dies while it asks for the retry, so only a line saved before that is there to go on from
    dying = FakeCi(failed)
    dying.rerun_failed = lambda *args: (_ for _ in ()).throw(KeyboardInterrupt())
    with pytest.raises(KeyboardInterrupt):
        wait_ci(dying, save=lambda line: saved.append(json.dumps(line)))
    ci = FakeCi(failed)
    line, want = wait_ci(ci, json.loads(saved[-1]))
    assert (line["result"], want, ci.reruns) == (None, "wait", [])
    line, want = wait_ci(FakeCi([ci_run(2)]), json.loads(json.dumps(line)))
    assert (line["result"], want) == ("pass", None)
