"""#2692: the project's CI-verify review setting — CI on the exact pushed head stands in for the verify gate.

With the setting on (the session pin carries `reviewSettings.ciVerify` true), `round_driver.py run-verify`
does not run the verify command. It pushes the head to the branch's upstream by an explicit refspec,
waits for every run of the declared `ciWorkflow` on that exact commit, and lands `pass` only when all of
them concluded `success`. The submit chokepoint then folds only what the driver landed itself.

Every `git` and `gh` call the verb makes goes through its injectable `ci` seam, faked here by `FakeCi`;
nothing in this file reaches the network. The refusal string is the contract: each edge asserts the exact
`result`, `reason` or decision kind.
"""
import hashlib
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)
import test_round_driver_advance as TA  # noqa: E402
from test_round_driver_advance import adapters  # noqa: E402,F401  (a fixture)
import test_round_driver_run_verify_2133 as T21  # noqa: E402
import test_verify_ci_head_2072 as T72  # noqa: E402
from test_verify_ci_head_2072 import real_verify_assembly  # noqa: E402,F401  (a fixture)

import payload_contracts  # noqa: E402
import review_record  # noqa: E402

RD = TA.RD
RR = TA.RR
RP = TA.RP
COMMAND = "make test"
LOCAL_PASS = "ci-verify-setting-local-pass"
NOT_DRIVER = "ci-verify-setting-not-driver-written"
UNRESOLVED = "verify-ci-setting-unresolved"
SHA = "a" * 40
OTHER_SHA = "c" * 40


# =============================================================================================
# helpers
# =============================================================================================

def run(sha, run_id, *, name="CI", status="completed", conclusion="success", attempt=1):
    """One run as `GET actions/runs?head_sha=` lists it (the keys the driver reads, plus the live extras)."""
    return {"id": run_id, "name": name, "event": "push", "status": status, "conclusion": conclusion,
            "head_sha": sha, "run_attempt": attempt,
            "html_url": "https://github.com/o/r/actions/runs/%d" % run_id}


class FakeCi(object):
    """The `ci` seam: every method returns what the test set (an exception value is raised), records its
    call, and never touches git or gh. `answers` is one entry per poll (the last repeats): a list of runs
    (served 100 to a page), an exception (raised), or any other value (returned as the page itself)."""

    def __init__(self, sha, *answers):
        self.sha = sha
        self.answers = list(answers)
        self.clean = True
        self.upstream_value = ("origin", "refs/heads/feature")
        self.remote = "o/r"
        self.api = "o/r"
        self.push_result = (0, "To github.com:o/r.git\n")
        self.rerun_error = None
        self.now = 0.0
        self.calls = []
        self.pushes = []
        self.reruns = []
        self.pages = []
        self.polls = 0

    @staticmethod
    def _give(value):
        if isinstance(value, BaseException):
            raise value
        return value

    def head(self, cwd):
        self.calls.append("head")
        return self._give(self.sha)

    def tree_clean(self, cwd):
        self.calls.append("tree_clean")
        return self._give(self.clean)

    def upstream(self, cwd):
        self.calls.append("upstream")
        return self._give(self.upstream_value)

    def remote_repo(self, cwd, remote):
        self.calls.append("remote_repo")
        return self._give(self.remote)

    def api_repo(self, cwd):
        self.calls.append("api_repo")
        return self._give(self.api)

    def push(self, cwd, remote, sha, merge_ref):
        self.calls.append("push")
        self.pushes.append((remote, sha, merge_ref))
        return self._give(self.push_result)

    def list_runs(self, cwd, sha, page):
        self.calls.append("list_runs")
        self.pages.append(page)
        if page == 1:
            self.polls += 1
        answer = self.answers[min(self.polls, len(self.answers)) - 1] if self.answers else []
        if isinstance(answer, BaseException):
            raise answer
        if not isinstance(answer, list):
            return answer
        return {"total_count": len(answer), "workflow_runs": answer[(page - 1) * 100:page * 100]}

    def rerun_failed(self, cwd, run_id):
        self.calls.append("rerun_failed")
        self.reruns.append(run_id)
        if self.rerun_error is not None:
            raise self.rerun_error

    def sleep(self, seconds):
        self.now += seconds

    def clock(self):
        return self.now


@pytest.fixture(autouse=True)
def declared_ci(monkeypatch):
    """The project declares `CI` as its workflow; no test reads a real profile."""
    monkeypatch.setattr(review_record, "_ci_workflow", lambda repo_root: ("declared", "CI"))


def _set_pin(d, settings):
    state = TA._state(d)
    pin = dict(state.get("calibrationPin") or {})
    pin.pop("reviewSettings", None)
    if settings is not None:
        pin["reviewSettings"] = settings
    state["calibrationPin"] = pin
    RD.save_state(d, state)


class World(object):
    """One session parked at `run-verify`, the CI-verify setting on unless `setting` says otherwise."""

    def __init__(self, tmp_path, *, name="s", command=COMMAND, setting=True):
        self.tmp_path = tmp_path
        self.d = T21._at_verify(tmp_path, name=name, command=command)
        if setting is not None:
            _set_pin(self.d, {"ciVerify": setting})
        self.sha = RD._verified_head_at_fold(self.d, TA._state(self.d))[0]
        assert self.sha and len(self.sha) == 40

    def ci(self, *answers):
        return FakeCi(self.sha, *answers)

    def run(self, sha=None, run_id=11, **over):
        return run(sha or self.sha, run_id, **over)

    def verb(self, ci, timeout=3600):
        return RD.cmd_run_verify(self.d, timeout=timeout, run=T21._never_run, ci=ci)

    def payload(self, out):
        payload, err = RR.read_json(out["landingPath"])
        assert err is None, err
        return payload

    def to_seat_record(self, out):
        payload = self.payload(out)
        os.remove(out["landingPath"])
        TA._land_and_record(self.d, "verify", payload=payload)
        return payload

    def advance(self):
        return TA._advance(self.d, self.tmp_path)

    def state(self):
        return TA._state(self.d)

    def round_row(self):
        return self.state()["rounds"]["1"]

    def kinds(self):
        return [dec["kind"] for dec in self.state()["decisions"]]

    def hand_path(self):
        state = self.state()
        state.pop("_advanceUsed", None)
        RD.save_state(self.d, state)

    def hand_submit(self, payload):
        pend = TA._pending(self.d)
        return RD.cmd_submit(self.d, pend["phase"], pend["attempt"], RD.state_hash(self.state()), payload)

    def land(self, *answers, **kw):
        """Run the verb against `answers` and return (out, payload)."""
        out = self.verb(self.ci(*answers), **kw)
        assert out["ok"] is True, out
        return out, self.payload(out)


def _ids(runs):
    return [{"id": r["id"], "attempt": r["run_attempt"], "conclusion": r["conclusion"]} for r in runs]


# =============================================================================================
# T1 — the setting off: today's local run
# =============================================================================================

@pytest.mark.parametrize("setting", [None, False, "true", 1, "yes"],
                         ids=["absent", "false", "string", "int", "text"])
def test_t1_with_the_setting_off_the_verb_runs_the_local_command(tmp_path, adapters, setting):
    """E1: absent, false and every malformed value read off — the local command runs, the seam stays untouched."""
    w = World(tmp_path, setting=setting)
    ci = w.ci([w.run()])
    calls = []
    out = RD.cmd_run_verify(w.d, run=TA._verb_run(0, b"ok\n", calls), ci=ci)
    assert out["ok"] is True and out["result"] == "pass", out
    assert calls and calls[0][0][2] == COMMAND
    assert ci.calls == []
    payload = w.payload(out)
    assert payload["command"] == COMMAND and payload["exitCode"] == 0
    assert not {"via", "ci", "ciRuns", "ciWaitSeconds"} & set(payload)


def test_t1_a_malformed_reviewsettings_block_reads_off(tmp_path, adapters):
    w = World(tmp_path, setting=None)
    state = w.state()
    state["calibrationPin"] = {"reviewSettings": ["ciVerify"]}
    RD.save_state(w.d, state)
    ci = w.ci([w.run()])
    calls = []
    out = RD.cmd_run_verify(w.d, run=TA._verb_run(0, b"ok\n", calls), ci=ci)
    assert out["result"] == "pass" and calls and ci.calls == []


# =============================================================================================
# T2 — a pass, through every route to the fold
# =============================================================================================

@pytest.mark.parametrize("route", ["bare", "seat"])
def test_t2_every_ci_run_on_the_head_succeeded_so_the_gate_passes_and_advance_folds_it(
        tmp_path, real_verify_assembly, route):
    w = World(tmp_path)
    runs = [w.run(run_id=49058087754), w.run(run_id=49058087760, attempt=1)]
    ci = w.ci(runs + [w.run(run_id=49058087714, name="Release Please")])
    out = w.verb(ci)
    assert out["ok"] is True and out["result"] == "pass", out
    payload = w.payload(out)
    assert payload["ranBy"] == "round-driver" and payload["headSha"] == w.sha
    assert payload["via"] == "ci-exact-head"
    assert payload["ci"] == {"workflow": "CI", "runId": 49058087754, "headSha": w.sha, "conclusion": "success"}
    assert payload["ciRuns"] == _ids(runs) and payload["ci"]["runId"] in [r["id"] for r in runs]
    assert payload["reason"].startswith("the project's reviewCiVerify setting")
    assert isinstance(payload["ciWaitSeconds"], int) and payload["ciWaitSeconds"] == 0
    assert "exitCode" not in payload and "command" not in payload
    assert RP.verify_result_fault(payload) is None
    assert payload_contracts._verify_payload_fault(payload, "verify") is None
    # the log is one line per push, poll and run, with the id, attempt, status, conclusion and url
    with open(out["outputPath"], "rb") as fh:
        raw = fh.read()
    log = raw.decode("utf-8")
    assert RR.payload_sha256(payload) == out["payloadSha256"]
    assert payload["outputSha256"] == hashlib.sha256(raw).hexdigest()
    assert "push origin %s:refs/heads/feature" % w.sha in log
    assert "run 49058087754 attempt 1 status completed conclusion success https://github.com/o/r/actions/runs/49058087754" in log
    assert "49058087714" not in log
    assert [e for e in TA._journal(w.d) if e.get("cmd") == "run-verify" and e.get("outcome") == "landed"]

    if route == "seat":
        w.to_seat_record(out)
    folded = w.advance()
    assert folded["ok"] is True, folded
    assert w.round_row().get("verifyResult") == "pass"
    via = w.round_row().get("verifyVia")
    assert via["via"] == "ci-exact-head" and via["workflow"] == "CI" and via["runId"] == "49058087754"
    assert via["headSha"] == w.sha and via["conclusion"] == "success"


# =============================================================================================
# T3 — only the declared workflow's runs on the pushed head count
# =============================================================================================

def test_t3_other_workflows_and_other_heads_are_ignored(tmp_path, adapters):
    w = World(tmp_path)
    mine = w.run(run_id=11)
    noise = [w.run(run_id=12, name="Release Please", conclusion="failure"),
             w.run(OTHER_SHA, run_id=13, conclusion="failure"),
             w.run(OTHER_SHA, run_id=99, conclusion="success")]
    out, payload = w.land(noise + [mine])
    assert payload["result"] == "pass", payload
    assert payload["ciRuns"] == _ids([mine])
    assert payload["ci"]["runId"] == 11


def test_t3_a_newer_success_on_another_head_or_workflow_never_passes_the_gate(tmp_path, adapters):
    w = World(tmp_path)
    answer = [w.run(OTHER_SHA, run_id=500), w.run(run_id=501, name="Release Please")]
    ci = w.ci(answer)
    out = w.verb(ci, timeout=100)
    payload = w.payload(out)
    assert payload["result"] == "unverified" and "ciRuns" not in payload and "via" not in payload
    assert ci.polls >= 2


# =============================================================================================
# T4 — a failure among successes fails the gate; the first failure earns the one re-run
# =============================================================================================

@pytest.mark.parametrize("conclusion", ["failure", "cancelled"])
@pytest.mark.parametrize("route", ["bare", "seat"])
def test_t4_one_failed_run_among_successes_fails_and_the_runs_ride_to_the_rerun(
        tmp_path, real_verify_assembly, conclusion, route):
    w = World(tmp_path)
    runs = [w.run(run_id=11), w.run(run_id=12, conclusion=conclusion)]
    out = w.verb(w.ci(runs))
    assert out["result"] == "fail", out
    payload = w.payload(out)
    assert payload["result"] == "fail" and payload["exitCode"] is None
    assert payload["command"] == "CI workflow CI on %s" % w.sha
    assert not {"via", "ci", "reason"} & set(payload)
    assert payload["ciRuns"] == _ids(runs)
    assert RP.verify_result_fault(payload) is None
    if route == "seat":
        w.to_seat_record(out)
    folded = w.advance()
    assert folded["ok"] is True and folded.get("terminal") is None, folded
    state = w.state()
    assert state["_verifyRerun"]["ciRuns"] == _ids(runs)
    assert "verify-rerun" in w.kinds()
    assert TA._pending(w.d)["attempt"] == 1


# =============================================================================================
# T5 — the re-run: ask for the failed runs' jobs again, wait for the later attempt
# =============================================================================================

def _first_failure(w, route="bare"):
    first = [w.run(run_id=11), w.run(run_id=12, conclusion="failure")]
    out = w.verb(w.ci(first))
    assert out["result"] == "fail", out
    if route == "seat":
        w.to_seat_record(out)
    assert w.advance()["ok"] is True
    return first


@pytest.mark.parametrize("route", ["bare", "seat"])
def test_t5_the_rerun_asks_for_the_failed_run_only_and_waits_for_its_second_attempt(
        tmp_path, real_verify_assembly, route):
    # axis: on the durable seat path both CI attempts fold through the real verify assembly and are still runs that ran — see bite-proof record i2692_ci_verify (H20)
    w = World(tmp_path)
    first = _first_failure(w, route)
    ci = w.ci(first,
              [w.run(run_id=11), w.run(run_id=12, status="in_progress", conclusion=None, attempt=2)],
              [w.run(run_id=11), w.run(run_id=12, attempt=2)])
    out = w.verb(ci)
    assert out["result"] == "pass", out
    assert ci.reruns == [12]
    # the old completed attempt is not the answer: the wait took three polls, and the asks came before the first one
    assert ci.polls == 3
    assert ci.calls.index("push") < ci.calls.index("rerun_failed") < ci.calls.index("list_runs")
    payload = w.payload(out)
    assert payload["ciRuns"] == [{"id": 11, "attempt": 1, "conclusion": "success"},
                                 {"id": 12, "attempt": 2, "conclusion": "success"}]
    assert payload["ciWaitSeconds"] == 60
    if route == "seat":
        w.to_seat_record(out)
    assert w.advance()["ok"] is True
    entry = w.round_row()["rerunChecks"][-1]
    assert entry["decision"] == "went-on"
    # axis: both completed CI attempts are recorded as runs that ran, and the record reads them as CI's answers — see bite-proof record i2692_ci_verify (H13)
    import review_record
    assert [(r["status"], r["exitCode"], r["reason"]) for r in entry["runs"]] == [
        ("ran", None, "ci-failed"), ("ran", None, "ci-passed")]
    assert all(review_record._run_fault(r) is None for r in entry["runs"])
    assert [review_record._run_result(r) for r in entry["runs"]] == ["failed on CI", "passed on CI"]
    assert all(r["output"] for r in entry["runs"])
    assert w.round_row().get("verifyResult") == "pass"
    assert w.state().get("terminal") != "halted" and "verify-fail" not in w.kinds()


def test_t5_a_second_attempt_that_fails_halts(tmp_path, adapters):
    w = World(tmp_path)
    first = _first_failure(w)
    ci = w.ci(first, [w.run(run_id=11), w.run(run_id=12, conclusion="failure", attempt=2)])
    out = w.verb(ci)
    assert out["result"] == "fail" and ci.reruns == [12] and ci.polls == 2
    folded = w.advance()
    assert folded["ok"] is True and folded.get("terminal") == "halted", folded
    assert w.state()["terminal"] == "halted" and "verify-fail" in w.kinds()
    assert w.round_row()["rerunChecks"][-1]["decision"] == "failed"
    import review_record
    assert [review_record._run_result(r) for r in w.round_row()["rerunChecks"][-1]["runs"]] == [
        "failed on CI", "failed on CI"]


def test_t5_a_refused_ask_is_logged_and_the_wait_goes_on(tmp_path, adapters):
    w = World(tmp_path)
    first = _first_failure(w)
    ci = w.ci(first, [w.run(run_id=11), w.run(run_id=12, attempt=2)])
    ci.rerun_error = RuntimeError("gh api exited 403")
    out = w.verb(ci)
    assert out["result"] == "pass", out
    with open(out["outputPath"], "rb") as fh:
        assert b"rerun-failed-jobs for run 12 refused" in fh.read()


def test_t5_a_run_that_had_succeeded_and_is_missing_from_the_answer_leaves_the_wait_unmet(tmp_path, adapters):
    w = World(tmp_path)
    _first_failure(w)
    ci = w.ci([w.run(run_id=12, attempt=2)])  # run 11 (earlier success) is absent
    out = w.verb(ci, timeout=100)
    assert out["result"] == "timeout", out
    assert w.payload(out)["ciRuns"] == [{"id": 12, "attempt": 2, "conclusion": "success"}]
    folded = w.advance()
    assert folded.get("terminal") == "halted" and "verify-unresolved" in w.kinds()


def test_t5_the_first_attempt_asks_for_no_rerun(tmp_path, adapters):
    w = World(tmp_path)
    ci = w.ci([w.run(run_id=11)])
    assert w.verb(ci)["result"] == "pass" and ci.reruns == []


# =============================================================================================
# T6 — no run, a run still pending, an unreadable answer: never a pass
# =============================================================================================

def test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command(tmp_path, adapters):
    w = World(tmp_path, command="none")
    ci = w.ci([])
    out = w.verb(ci, timeout=100)
    assert out["result"] == "unverified", out
    payload = w.payload(out)
    # the last wait is clamped to the bound and no poll starts at it: polls at 0, 30, 60 and 90, never at 100 or 120
    assert "ciRuns" not in payload and "via" not in payload and payload["ciWaitSeconds"] == 100
    assert ci.polls == 4
    folded = w.advance()
    assert folded["ok"] is True and folded.get("terminal") == "halted", folded
    assert UNRESOLVED in w.kinds()
    assert w.state()["certification"]["shape"] is None
    assert "_verifyRerun" not in w.state()


def test_t6_runs_still_pending_at_the_bound_are_a_timeout_and_halt(tmp_path, adapters):
    w = World(tmp_path)
    ci = w.ci([w.run(run_id=11), w.run(run_id=12, status="in_progress", conclusion=None)])
    out = w.verb(ci, timeout=100)
    assert out["result"] == "timeout", out
    payload = w.payload(out)
    assert payload["ciRuns"] == [{"id": 11, "attempt": 1, "conclusion": "success"},
                                 {"id": 12, "attempt": 1, "conclusion": None}]
    assert "via" not in payload and "ci" not in payload
    folded = w.advance()
    assert folded.get("terminal") == "halted", folded
    state = w.state()
    assert "verify-unresolved" in w.kinds() and UNRESOLVED not in w.kinds()
    assert "_verifyRerun" not in state and state["certification"]["shape"] is None


@pytest.mark.parametrize("answer", [RuntimeError("gh api exited 1"), {"workflow_runs": "nope"}, {"total_count": 0},
                                    "not-a-page"],
                         ids=["raises", "runs-not-a-list", "no-runs-key", "string"])
def test_t6_an_unreadable_answer_is_unverified_and_is_retried_until_the_bound(tmp_path, adapters, answer):
    w = World(tmp_path)
    ci = w.ci(answer)
    out = w.verb(ci, timeout=100)
    assert out["result"] == "unverified", out
    assert ci.polls == 4
    assert w.advance().get("terminal") == "halted" and UNRESOLVED in w.kinds()


def test_t6_a_read_that_fails_after_runs_were_seen_keeps_the_last_readable_set(tmp_path, adapters):
    w = World(tmp_path)
    ci = w.ci([w.run(run_id=11, status="queued", conclusion=None)], RuntimeError("boom"))
    out = w.verb(ci, timeout=100)
    assert out["result"] == "timeout"
    assert w.payload(out)["ciRuns"] == [{"id": 11, "attempt": 1, "conclusion": None}]


def test_t6_a_kept_run_with_no_readable_status_is_an_unreadable_poll(tmp_path, adapters):
    # axis: a readable success beside a malformed kept run never passes on the readable subset — see bite-proof record i2692_ci_verify (H12)
    w = World(tmp_path)
    broken = w.run(run_id=11)
    del broken["status"]
    out = w.verb(w.ci([w.run(run_id=10), broken]), timeout=60)
    assert out["result"] == "unverified", out
    payload = w.payload(out)
    assert "via" not in payload and "ciRuns" not in payload


def test_t6_a_success_that_would_first_show_at_the_bound_is_never_read(tmp_path, adapters):
    # axis: no poll starts at or after the bound — see bite-proof record i2692_ci_verify (H19)
    w = World(tmp_path)
    pending = [w.run(run_id=11, status="in_progress", conclusion=None)]
    ci = w.ci(pending, pending, pending, pending, [w.run(run_id=11)])
    out = w.verb(ci, timeout=100)
    assert out["result"] == "timeout", out
    assert ci.polls == 4
    assert "via" not in w.payload(out)
    with open(out["outputPath"], "rb") as fh:
        log = fh.read().decode("utf-8")
    assert "poll 4: the bound was reached; no further poll" in log and "poll 5" not in log


def test_t6_no_further_page_is_asked_for_once_the_bound_has_passed(tmp_path, adapters):
    # axis: no page is asked for at or after the bound — see bite-proof record i2692_ci_verify (H19)
    w = World(tmp_path)

    class SlowFirstPage(FakeCi):
        def list_runs(self, cwd, sha, page):
            answer = super().list_runs(cwd, sha, page)
            if page == 1:
                self.now += 100
            return answer

    first_page = [w.run(OTHER_SHA, 1000 + n, name="Other") for n in range(100)]
    ci = SlowFirstPage(w.sha, first_page + [w.run(run_id=6)])
    out = w.verb(ci, timeout=60)
    assert out["result"] == "unverified", out
    assert ci.pages == [1]
    assert "via" not in w.payload(out)


class _ClockedStub(RD._VerifyCi):
    """The real seam with a fixed clock that records the timeout each process call is given."""

    def __init__(self, now):
        self.now = now
        self.timeouts = []

    def _run(self, argv, cwd, timeout=0):
        self.timeouts.append(timeout)
        return subprocess.CompletedProcess(argv, 0, stdout=b'{"workflow_runs": []}', stderr=b"")

    def clock(self):
        return self.now


@pytest.mark.parametrize("read_deadline, expected", [(None, RD.CI_VERIFY_STEP_SECONDS), (1007.0, 7),
                                                     (5000.0, RD.CI_VERIFY_STEP_SECONDS), (1000.25, 0.25),
                                                     (1001.9, 1.9)],
                         ids=["no-bound", "bound-near", "bound-far", "a-quarter-second-left",
                              "one-point-nine-seconds-left"])
def test_the_real_seam_gives_a_page_request_no_more_time_than_is_left(read_deadline, expected):
    # axis: a page request is given exactly the time left before the bound, fractions kept — see bite-proof record i2692_ci_verify (H19, H21)
    seam = _ClockedStub(1000.0)
    seam.read_deadline = read_deadline
    assert seam.list_runs("/r", "a" * 40, 1) == {"workflow_runs": []}
    assert seam.timeouts == [pytest.approx(expected)]


@pytest.mark.parametrize("read_deadline", [1000.0, 999.0], ids=["at-the-bound", "past-the-bound"])
def test_the_real_seam_starts_no_page_request_once_the_bound_has_passed(read_deadline):
    # axis: no page request starts once the bound has passed — see bite-proof record i2692_ci_verify (H21)
    seam = _ClockedStub(1000.0)
    seam.read_deadline = read_deadline
    with pytest.raises(RuntimeError):
        seam.list_runs("/r", "a" * 40, 1)
    assert seam.timeouts == []


# =============================================================================================
# T7 — pagination
# =============================================================================================

def test_t7_a_failing_run_on_the_second_page_fails_the_gate(tmp_path, adapters):
    w = World(tmp_path)
    first_page = [w.run(OTHER_SHA, 1000 + n, name="Other") for n in range(100)]
    ci = w.ci(first_page + [w.run(run_id=777, conclusion="failure")])
    out = w.verb(ci)
    assert out["result"] == "fail", out
    assert ci.pages == [1, 2]
    assert w.payload(out)["ciRuns"] == [{"id": 777, "attempt": 1, "conclusion": "failure"}]


def test_t7_a_page_that_cannot_be_read_makes_the_poll_unreadable(tmp_path, adapters):
    w = World(tmp_path)

    class SecondPageFails(FakeCi):
        def list_runs(self, cwd, sha, page):
            if page == 2:
                self.pages.append(page)
                raise RuntimeError("page 2 unreadable")
            return super().list_runs(cwd, sha, page)

    # axis: a success on the readable first page never passes when a later page cannot be read — see bite-proof record i2692_ci_verify (H12)
    first_page = [w.run(run_id=5)] + [w.run(OTHER_SHA, 1000 + n, name="Other") for n in range(99)]
    ci = SecondPageFails(w.sha, first_page + [w.run(run_id=6)])
    out = w.verb(ci, timeout=60)
    assert out["result"] == "unverified", out
    assert 2 in ci.pages
    payload = w.payload(out)
    assert "via" not in payload and "ciRuns" not in payload


# =============================================================================================
# T8 — what must hold before anything is pushed
# =============================================================================================

def _dirty(ci):
    ci.clean = False


def _tree_unreadable(ci):
    ci.clean = RuntimeError("git diff failed")


def _tree_not_a_bool(ci):
    ci.clean = "clean"


def _detached(ci):
    ci.upstream_value = None


def _upstream_raises(ci):
    ci.upstream_value = RuntimeError("git config failed")


def _upstream_malformed(ci):
    ci.upstream_value = ("origin",)


def _api_differs(ci):
    ci.api = "other/repo"


def _remote_unreadable(ci):
    ci.remote = None


def _api_unreadable(ci):
    ci.api = RuntimeError("gh api failed")


def _head_raises(ci):
    ci.sha = RuntimeError("git rev-parse failed")


def _head_malformed(ci):
    ci.sha = "abc123"


def _forcing_ref(ci):
    ci.upstream_value = ("origin", "+refs/heads/feature")


def _option_remote(ci):
    ci.upstream_value = ("--force", "refs/heads/feature")


@pytest.mark.parametrize("breaker", [
    _dirty, _tree_unreadable, _tree_not_a_bool, _detached, _upstream_raises, _upstream_malformed, _api_differs,
    _remote_unreadable, _api_unreadable, _head_raises, _head_malformed, _forcing_ref, _option_remote],
    ids=lambda f: f.__name__.lstrip("_"))
def test_t8_a_failed_precondition_is_unverified_and_nothing_is_pushed(tmp_path, adapters, breaker):
    w = World(tmp_path)
    ci = w.ci([w.run(run_id=11)])
    breaker(ci)
    out = w.verb(ci)
    assert out["result"] == "unverified", out
    payload = w.payload(out)
    assert ci.pushes == [] and ci.polls == 0
    assert not {"via", "ci", "ciRuns"} & set(payload) and payload["ranBy"] == "round-driver"
    assert w.advance().get("terminal") == "halted" and UNRESOLVED in w.kinds()


@pytest.mark.parametrize("kind", ["absent", "unreadable"])
def test_t8_a_workflow_the_project_never_declared_is_unverified_and_nothing_is_pushed(
        tmp_path, adapters, monkeypatch, kind):
    w = World(tmp_path)
    monkeypatch.setattr(review_record, "_ci_workflow", lambda repo_root: (kind, None))
    ci = w.ci([w.run(run_id=11)])
    out = w.verb(ci)
    assert out["result"] == "unverified" and ci.pushes == [] and ci.polls == 0
    assert w.payload(out)["command"] == "CI workflow (undeclared) on %s" % w.sha


@pytest.mark.parametrize("push_result", [(1, "! [rejected] non-fast-forward"), RuntimeError("git not found"), "ok", (None, "")],
                         ids=["nonzero", "raises", "not-a-pair", "no-exit-code"])
def test_t8_a_push_that_failed_is_unverified_and_the_runs_are_never_read(tmp_path, adapters, push_result):
    w = World(tmp_path)
    ci = w.ci([w.run(run_id=11)])
    ci.push_result = push_result
    out = w.verb(ci)
    assert out["result"] == "unverified", out
    assert len(ci.pushes) == 1 and ci.polls == 0 and "list_runs" not in ci.calls
    assert "via" not in w.payload(out)


# =============================================================================================
# T9 — the push is never forced
# =============================================================================================

def test_t9_the_real_push_argv_is_exactly_the_plain_refspec(monkeypatch):
    seen = []

    def fake_run(argv, **kw):
        seen.append(list(argv))
        return subprocess.CompletedProcess(argv, 0, stdout=b"pushed\n", stderr=b"")

    monkeypatch.setattr(RD.subprocess, "run", fake_run)
    got = RD._VerifyCi().push("/repo", "origin", SHA, "refs/heads/feature")
    assert got == (0, "pushed\n")
    assert seen == [["git", "push", "origin", "%s:refs/heads/feature" % SHA]]
    argv = seen[0]
    assert not any(part in ("-f", "--force", "--force-with-lease") or part.startswith("+") for part in argv)


@pytest.mark.parametrize("remote,sha,ref", [
    ("origin", SHA, "+refs/heads/feature"), ("--force", SHA, "refs/heads/feature"), ("origin", "-f", "refs/heads/feature"),
    ("origin", SHA, "refs/heads/a:refs/heads/b"), ("", SHA, "refs/heads/feature"), ("origin", SHA, "")])
def test_t9_a_part_that_would_force_or_break_the_refspec_builds_no_argv(remote, sha, ref):
    with pytest.raises(ValueError):
        RD._ci_push_argv(remote, sha, ref)


class _GitStub(RD._VerifyCi):
    """The real seam with its process call replaced by a table of argv -> (exit code, stdout)."""

    def __init__(self, table):
        self.table = table
        self.argvs = []

    def _run(self, argv, cwd, timeout=0):
        self.argvs.append(list(argv))
        code, out = self.table.get(tuple(argv), (1, b""))
        return subprocess.CompletedProcess(argv, code, stdout=out, stderr=b"")


def test_the_real_seam_reads_the_upstream_from_the_branch_config():
    table = {("git", "symbolic-ref", "--short", "HEAD"): (0, b"feature\n"),
             ("git", "config", "branch.feature.remote"): (0, b"origin\n"),
             ("git", "config", "branch.feature.merge"): (0, b"refs/heads/feature-upstream\n")}
    assert _GitStub(table).upstream("/r") == ("origin", "refs/heads/feature-upstream")
    detached = dict(table)
    detached[("git", "symbolic-ref", "--short", "HEAD")] = (128, b"")
    assert _GitStub(detached).upstream("/r") is None
    no_merge = dict(table)
    del no_merge[("git", "config", "branch.feature.merge")]
    assert _GitStub(no_merge).upstream("/r") is None


@pytest.mark.parametrize("url,expected", [
    ("https://github.com/o/r.git", "o/r"), ("https://github.com/o/r", "o/r"),
    ("https://x-access-token:tok@github.com/o/r.git", "o/r"), ("git@github.com:o/r.git", "o/r"),
    ("ssh://git@github.com/o/r.git", "o/r"), ("https://gitlab.com/o/r.git", None),
    ("file:///srv/repo", None), ("https://github.com/o", None)])
def test_the_real_seam_parses_a_github_remote_url(url, expected):
    table = {("git", "remote", "get-url", "origin"): (0, url.encode() + b"\n"),
             ("git", "remote", "get-url", "--push", "--all", "origin"): (0, url.encode() + b"\n")}
    assert _GitStub(table).remote_repo("/r", "origin") == expected
    assert _GitStub({}).remote_repo("/r", "origin") is None


FETCH_ARGV = ("git", "remote", "get-url", "origin")
PUSH_ARGV = ("git", "remote", "get-url", "--push", "--all", "origin")


@pytest.mark.parametrize("fetch,push", [
    (b"https://github.com/o/r.git\n", b"https://github.com/o/mirror.git\n"),
    (b"https://github.com/o/r.git\n", b"https://github.com/o/r.git\nhttps://github.com/o/mirror.git\n"),
    (b"https://github.com/o/r.git\n", b"https://gitlab.com/o/r.git\n"),
    (b"https://github.com/o/r.git\n", b""),
])
def test_the_real_seam_refuses_a_push_destination_that_is_not_the_fetch_repository(fetch, push):
    # axis: a remote whose push URLs name another repository (or none) than its fetch URL is unreadable, so nothing is pushed
    stub = _GitStub({FETCH_ARGV: (0, fetch), PUSH_ARGV: (0, push)})
    assert stub.remote_repo("/r", "origin") is None
    assert list(PUSH_ARGV) in stub.argvs
    assert _GitStub({FETCH_ARGV: (0, fetch)}).remote_repo("/r", "origin") is None


def test_the_real_seam_accepts_matching_fetch_and_push_urls_of_one_repository():
    same = _GitStub({FETCH_ARGV: (0, b"https://github.com/o/r.git\n"),
                     PUSH_ARGV: (0, b"git@github.com:o/r.git\nssh://git@github.com/o/r.git\n")})
    assert same.remote_repo("/r", "origin") == "o/r"
    # GitHub names are case-insensitive: a case-only difference is the same repository
    cased = _GitStub({FETCH_ARGV: (0, b"https://github.com/o/r.git\n"),
                      PUSH_ARGV: (0, b"git@github.com:O/R.git\n")})
    assert cased.remote_repo("/r", "origin") == "o/r"


def _real_git(*args, cwd):
    subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True)


def test_a_further_fetch_url_kept_out_of_the_push_does_not_stop_the_check(tmp_path):
    # axis: with an explicit push URL, a second fetch URL that no push writes to is not read — see bite-proof record i2692_ci_verify (H17)
    repo = str(tmp_path)
    _real_git("init", "-q", cwd=repo)
    _real_git("remote", "add", "origin", "https://github.com/example/project.git", cwd=repo)
    _real_git("config", "--add", "remote.origin.url", "https://github.com/example/mirror.git", cwd=repo)
    _real_git("config", "remote.origin.pushurl", "https://github.com/example/project.git", cwd=repo)
    assert RD._VerifyCi().remote_repo(repo, "origin") == "example/project"


def test_a_further_fetch_url_with_no_push_url_is_a_push_destination_and_is_read(tmp_path):
    # axis: with no explicit push URL, every fetch URL is a push URL, so a second repository among them stops the check
    repo = str(tmp_path)
    _real_git("init", "-q", cwd=repo)
    _real_git("remote", "add", "origin", "https://github.com/example/project.git", cwd=repo)
    _real_git("config", "--add", "remote.origin.url", "https://github.com/example/mirror.git", cwd=repo)
    assert RD._VerifyCi().remote_repo(repo, "origin") is None


def test_the_real_seam_reads_a_clean_tree_from_the_diff_exit_code():
    argv = ("git", "diff", "HEAD", "--quiet")
    others = ("git", "ls-files", "--others", "--exclude-standard", "-z")
    assert _GitStub({argv: (0, b""), others: (0, b"")}).tree_clean("/r") is True
    assert _GitStub({argv: (1, b""), others: (0, b"")}).tree_clean("/r") is False
    with pytest.raises(RuntimeError):
        _GitStub({argv: (128, b""), others: (0, b"")}).tree_clean("/r")


def test_the_real_seam_reads_an_untracked_file_as_a_dirty_tree():
    # axis: tracked files that match HEAD do not make a clean tree while an untracked, non-ignored file exists — see bite-proof record i2692_ci_verify (H15)
    argv = ("git", "diff", "HEAD", "--quiet")
    others = ("git", "ls-files", "--others", "--exclude-standard", "-z")
    assert _GitStub({argv: (0, b""), others: (0, b"new.py\0")}).tree_clean("/r") is False
    with pytest.raises(RuntimeError):
        _GitStub({argv: (0, b""), others: (128, b"")}).tree_clean("/r")


# =============================================================================================
# T10 / T11 — the setting at the submit chokepoint
# =============================================================================================

def _local_pass():
    return {"result": "pass", "command": COMMAND, "exit": 0}


def _refused(w, out, reason):
    assert out["ok"] is False and (out["reason"] == reason or out.get("detail") == reason), out
    assert reason in [e.get("outcome") for e in TA._journal(w.d)]
    assert w.round_row().get("verifyResult") is None
    assert TA._pending(w.d)["phase"] == RD.P_VERIFY


def test_t10_a_hand_submitted_local_pass_is_refused_under_the_setting(tmp_path, adapters):
    w = World(tmp_path)
    w.hand_path()
    _refused(w, w.hand_submit(_local_pass()), LOCAL_PASS)


def test_t10_a_hand_submitted_ci_pass_the_driver_did_not_land_is_refused(tmp_path, adapters):
    w = World(tmp_path)
    w.hand_path()
    claimed = T72._payload(ci=T72._ci(headSha=w.sha))
    assert RP.verify_result_fault(claimed) is None
    _refused(w, w.hand_submit(claimed), NOT_DRIVER)


@pytest.mark.parametrize("payload", [{"result": "fail", "command": COMMAND, "exit": 1}, {"result": "unverified"},
                                     {"result": "none"}], ids=["fail", "unverified", "none"])
def test_t10_every_hand_submitted_verify_result_must_match_the_drivers_landing(tmp_path, adapters, payload):
    w = World(tmp_path)
    w.hand_path()
    _refused(w, w.hand_submit(payload), NOT_DRIVER)


def test_t10_the_drivers_own_landing_may_be_handed_in_and_folds(tmp_path, adapters):
    """The A/B for the refusals above: the same hand submit, with the payload the driver landed, folds."""
    w = World(tmp_path)
    w.hand_path()
    out, payload = w.land([w.run(run_id=11)])
    folded = w.hand_submit(payload)
    assert folded["ok"] is True, folded
    assert w.round_row()["verifyResult"] == "pass" and w.round_row()["verifyVia"]["via"] == "ci-exact-head"


def test_t10_a_hand_written_landing_with_a_driver_row_still_cannot_pass_locally_through_advance(tmp_path, adapters):
    w = World(tmp_path)
    payload = _local_pass()
    TA._write_verify_payload(w.d, payload)
    RD._journal_append(w.d, {"cmd": "run-verify", "outcome": "landed", "phase": RD.P_VERIFY, "round": 1,
                             "attempt": 0, "payloadSha256": RR.payload_sha256(payload)})
    out = w.advance()
    assert out["ok"] is False and out["reason"] == "fold-refused" and out["detail"] == LOCAL_PASS, out
    assert w.round_row().get("verifyResult") is None


def test_t10_a_hand_written_landing_is_refused_through_advance(tmp_path, adapters):
    w = World(tmp_path)
    claimed = T72._payload(ci=T72._ci(headSha=w.sha))
    TA._write_verify_payload(w.d, claimed)
    out = w.advance()
    assert out["ok"] is False and out["reason"] == "fold-refused" and out["detail"] == NOT_DRIVER, out


def test_t10_with_the_setting_off_a_hand_local_pass_still_folds(tmp_path, adapters):
    w = World(tmp_path, setting=None)
    w.hand_path()
    assert w.hand_submit(_local_pass())["ok"] is True
    assert w.round_row()["verifyResult"] == "pass"


def test_t11_a_ci_pass_the_driver_landed_is_not_fetched_again(tmp_path, adapters, monkeypatch):
    def never(repo_root, run_id):
        raise AssertionError("the driver's own observation is not re-fetched")

    monkeypatch.setattr(RD, "_fetch_ci_run", never)
    w = World(tmp_path)
    out = w.verb(w.ci([w.run(run_id=11)]))
    assert out["result"] == "pass"
    folded = w.advance()
    assert folded["ok"] is True, folded
    assert w.round_row()["verifyResult"] == "pass"


def test_t11_with_the_setting_off_the_ci_claim_is_still_fetched(tmp_path, adapters, monkeypatch):
    seen = []

    def fetch(repo_root, run_id):
        seen.append(run_id)
        return None, "unreadable"

    monkeypatch.setattr(RD, "_fetch_ci_run", fetch)
    w = World(tmp_path, setting=None)
    w.hand_path()
    out = w.hand_submit(T72._payload(ci=T72._ci(headSha=w.sha)))
    assert out["ok"] is False and out["reason"] == "ci-verify-run-unreadable" and seen


# =============================================================================================
# the fold: a skipped, absent or unverified result under the setting
# =============================================================================================

def test_t6_off_a_skipped_result_with_no_verify_command_still_advances(tmp_path, adapters):
    """The control for the halt: the same `none` result, the setting off, advances unverified as before."""
    w = World(tmp_path, command="none", setting=None)
    out = RD.cmd_run_verify(w.d, run=T21._never_run)
    assert out["result"] == "none"
    folded = w.advance()
    assert folded["ok"] is True and folded.get("terminal") != "halted", folded
    assert "verify-skipped" in w.kinds() and UNRESOLVED not in w.kinds()
    assert w.state().get("terminal") != "halted"


def test_the_documented_recovery_after_a_stale_ci_pass_folds_a_fresh_run_for_the_new_head(
        tmp_path, adapters, monkeypatch):
    # axis: a stale driver-written CI pass stays in the slot until removed; the documented recovery (remove it, run-verify, advance) folds the new head — see bite-proof record i2692_ci_verify (H22)
    w = World(tmp_path)
    landed, payload = w.land([w.run()])
    assert landed["result"] == "pass" and payload["ci"]["headSha"] == w.sha
    new_head = ("b" if w.sha[0] == "a" else "a") * 40
    monkeypatch.setattr(RD, "_verified_head_at_fold", lambda session_dir, state: (new_head, None))

    # the driver never folds or replaces the stale pass on its own
    for _ in range(2):
        folded = w.advance()
        assert folded["ok"] is False and folded["detail"] == "ci-verify-sha-mismatch", folded
    again = w.verb(FakeCi(new_head, [run(new_head, 21)]))
    assert again["ok"] is False and again["reason"] == "run-verify-already-landed", again
    assert w.round_row().get("verifyResult") is None

    # the recovery: remove the stale bare landing, run run-verify for the current head, then advance
    os.remove(landed["landingPath"])
    fresh = w.verb(FakeCi(new_head, [run(new_head, 21)]))
    assert fresh["ok"] is True and fresh["result"] == "pass", fresh
    assert w.payload(fresh)["ci"]["headSha"] == new_head
    folded = w.advance()
    assert folded["ok"] is True, folded
    assert w.round_row().get("verifyResult") == "pass"
    assert w.round_row()["verifyVia"]["headSha"] == new_head
