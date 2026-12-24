"""The new review program's saved state and engine runs (#2720). No test starts a real engine."""
import inspect
import json
import os
import subprocess

import pytest

import engine_dispatch
import review_loop_state as rls

COMMIT = "a" * 40
OTHER = "b" * 40
REPO = "/path/to/repo"
FINDING = {"severity": "Minor", "title": "t", "file": "users.py", "line": 1}
RUNNING = {"ok": False, "terminal": False, "reason": "running"}


def job(key="look-1", **changes):
    base = {"key": key, "kind": "look",
            "seat": {"vendor": "codex", "model": "m", "effort": "high", "role": "reviewer", "extraKey": 1},
            "prompt": "read users.py", "commit": COMMIT, "repoRoot": REPO, "diffBase": OTHER,
            "named": None, "extra": None}
    return dict(base, **changes)


def answered(payload=None, kind="look", commit=COMMIT, read="engaged"):
    payload = {"findings": [FINDING]} if payload is None else payload
    return {"ok": True, "terminal": True, "attempts": 1, "resultKind": kind, kind: payload,
            "engagement": {"read": read}, "sanitizedView": {"headSha": commit}}


def failed(attempts=1, detail="boom"):
    return {"ok": False, "terminal": True, "attempts": attempts, "reason": "forfeit", "detail": detail}


def unopened():
    return failed(0, "run-dir-not-empty-unopened")


class Fake:
    """A dispatch that plays `results` in turn (the last one repeats) and marks each folder it opens."""

    def __init__(self, *results, opens=True):
        self.results = list(results)
        self.opens = opens
        self.calls = []

    def __call__(self, **kwargs):
        self.calls.append(kwargs)
        if self.opens:
            os.makedirs(kwargs["run_dir"], exist_ok=True)
            open(os.path.join(kwargs["run_dir"], "journal"), "w").close()
        return self.results.pop(0) if len(self.results) > 1 else self.results[0]

    def folders(self):
        return [os.path.basename(c["run_dir"]) for c in self.calls]


@pytest.fixture
def session(tmp_path):
    return str(tmp_path)


def ask(session, state, dispatch, jobs=None, head=COMMIT, **kwargs):
    return rls.ask_all(session, state, jobs or [job()], dispatch=dispatch, head=lambda root: head, **kwargs)


def state_path(session):
    return os.path.join(session, rls.STATE_NAME)


def test_state_is_saved_and_loaded_and_absent_is_none(session):
    # axis: what was saved is what loads, and no file is None rather than a damaged review
    assert rls.load(session) is None
    state = rls.new({"round": 1})
    assert state["schema"] == "review-loop/3" and state["runs"] == {} and len(state["generation"]) == 12
    rls.save(session, state)
    assert rls.load(session) == state


def test_one_changed_character_in_the_state_is_damaged(session):
    # axis: valid JSON with one character changed never loads
    rls.save(session, rls.new({"note": "users"}))
    with open(state_path(session), encoding="utf-8") as fh:
        text = fh.read()
    with open(state_path(session), "w", encoding="utf-8") as fh:
        fh.write(text.replace('"users"', '"userz"'))
    with pytest.raises(rls.Damaged):
        rls.load(session)


@pytest.mark.parametrize("change", [
    lambda text: "",
    lambda text: text[:len(text) // 2],
    lambda text: "[1]",
    lambda text: '{"state": {}}',
])
def test_a_state_file_of_the_wrong_shape_is_damaged(session, change):
    # axis: an empty, cut short or wrongly shaped state file is damaged, never a fresh review
    rls.save(session, rls.new({}))
    with open(state_path(session), encoding="utf-8") as fh:
        text = fh.read()
    with open(state_path(session), "w", encoding="utf-8") as fh:
        fh.write(change(text))
    with pytest.raises(rls.Damaged):
        rls.load(session)


def test_another_schema_and_an_unreadable_state_are_damaged(session):
    # axis: a well-summed state of another schema is damaged, and so is a path that cannot be read
    rls.save(session, dict(rls.new({}), schema="review-loop/1"))
    with pytest.raises(rls.Damaged):
        rls.load(session)
    os.unlink(state_path(session))
    os.mkdir(state_path(session))
    with pytest.raises(rls.Damaged):
        rls.load(session)


def test_a_second_call_while_one_holds_the_lock_is_busy(session):
    # axis: two calls at the same time never both hold the review
    with rls.locked(session):
        with pytest.raises(rls.Busy):
            with rls.locked(session):
                pass
    with rls.locked(session):
        pass


def test_the_lock_is_released_when_the_call_raises(session):
    # axis: an exception inside the lock leaves it free for the next call
    with pytest.raises(RuntimeError):
        with rls.locked(session):
            raise RuntimeError("x")
    with rls.locked(session):
        pass


def test_write_file_takes_one_plain_name(session):
    # axis: a name with a separator, a dot name or an empty name writes nothing
    path = rls.write_file(session, "note.md", "hi")
    with open(path, encoding="utf-8") as fh:
        assert fh.read() == "hi"
    for name in ("", ".", "..", "a/b", "/abs", "a/"):
        with pytest.raises(ValueError):
            rls.write_file(session, name, "x")


def test_a_finished_run_answers_with_its_raw_file(session):
    # axis: the dispatch gets exactly the job's words, and the answer and its raw file name that run
    state = rls.new({})
    fake = Fake(answered())
    got = ask(session, state, fake, jobs=[job(named={"before": OTHER}, extra={"n.md": "/x"})])["look-1"]
    folder = "run-%s-look-1-1" % state["generation"]
    run_dir = os.path.join(session, folder)
    assert got == {"ok": True, "payload": {"findings": [FINDING]}, "runDir": run_dir,
                   "raw": os.path.join(session, "answer-look-1.json")}
    with open(got["raw"], encoding="utf-8") as fh:
        assert json.load(fh) == {"key": "look-1", "kind": "look", "commit": COMMIT,
                                 "seat": {"vendor": "codex", "model": "m", "effort": "high"},
                                 "payload": {"findings": [FINDING]}}
    prompt_path = os.path.join(session, "prompt-look-1.md")
    assert fake.calls == [{
        "seat": {"vendor": "codex", "model": "m", "effort": "high", "role": "reviewer"},
        "prompt_path": prompt_path, "repo_root": REPO, "run_dir": run_dir, "max_wait": 0,
        "order_id": folder, "diff_base": OTHER, "expected_result_kind": "look",
        "named_commits": {"before": OTHER}, "extra_files": {"n.md": "/x"},
        "timeout": 1800, "retry_timeout": 1800}]
    with open(prompt_path, encoding="utf-8") as fh:
        assert fh.read() == "read users.py"
    assert rls.load(session) == state


def test_the_default_dispatch_is_the_shared_review_dispatch(session, monkeypatch):
    # axis: the only reviewer start is dispatch_review, called with parameters it really has
    real = inspect.signature(engine_dispatch.dispatch_review).parameters
    seen = []
    monkeypatch.setattr(engine_dispatch, "dispatch_review", lambda **kw: seen.append(kw) or RUNNING)
    assert rls.ask_all(session, rls.new({}), [job()], head=lambda root: COMMIT) is None
    assert len(seen) == 1 and set(seen[0]) <= set(real)


def test_the_default_head_reads_the_repository(session, tmp_path_factory, monkeypatch):
    # axis: with no head seam, the job's repository HEAD is what is compared
    repo = str(tmp_path_factory.mktemp("repo"))
    git = ["git", "-C", repo, "-c", "user.name=t", "-c", "user.email=t@example.com",
           "-c", "commit.gpgsign=false"]
    subprocess.run(git + ["init", "-q"], check=True)
    subprocess.run(git + ["commit", "-q", "--allow-empty", "-m", "one"], check=True)
    sha = subprocess.run(git + ["rev-parse", "HEAD"], check=True, capture_output=True,
                         text=True).stdout.strip()
    # axis: an inherited GIT_DIR never sends the read to another repository than the job's
    monkeypatch.setenv("GIT_DIR", os.path.join(repo, "elsewhere"))
    with pytest.raises(rls.Moved):
        rls.ask_all(session, rls.new({}), [job(repoRoot=repo)], dispatch=Fake(RUNNING))
    fake = Fake(RUNNING)
    assert rls.ask_all(session, rls.new({}), [job(repoRoot=repo, commit=sha)], dispatch=fake) is None
    assert len(fake.calls) == 1


def test_a_bad_key_is_refused_before_anything(session):
    # axis: a key that could leave the session folder raises before any dispatch
    fake = Fake(answered())
    with pytest.raises(ValueError):
        ask(session, rls.new({}), fake, jobs=[job(), job("../x")])
    assert fake.calls == []


def test_a_running_job_is_unfinished_and_goes_on_in_its_folder(session):
    # axis: a non-terminal result is no answer, and the next call returns to the same run
    state = rls.new({})
    fake = Fake(RUNNING, answered())
    assert ask(session, state, fake) is None
    assert ask(session, rls.load(session), fake)["look-1"]["ok"] is True
    assert fake.folders()[0] == fake.folders()[1]


def test_the_try_is_saved_before_the_dispatch(session):
    # axis: the folder a reviewer is started in is already on disk in the state
    seen = []

    def dispatch(**kwargs):
        saved = rls.load(session)
        seen.append([t["dir"] for t in ((saved or {}).get("runs", {}).get("look-1") or {}).get("tries", [])])
        return RUNNING

    state = rls.new({})
    ask(session, state, dispatch)
    assert seen == [["run-%s-look-1-1" % state["generation"]]]


def test_a_head_that_is_not_the_commit_dispatches_nothing(session):
    # axis: a moved HEAD stops a new run before any reviewer starts
    fake = Fake(answered())
    with pytest.raises(rls.Moved):
        ask(session, rls.new({}), fake, head=OTHER)
    assert fake.calls == []


def test_a_crash_before_the_dispatch_uses_the_saved_folder_and_checks_head(session):
    # axis: a saved try that never ran is still a first dispatch, so HEAD is checked again
    def crash(**kwargs):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        ask(session, rls.new({}), crash)
    state = rls.load(session)
    fake = Fake(answered())
    with pytest.raises(rls.Moved):
        ask(session, state, fake, head=OTHER)
    assert fake.calls == []
    assert ask(session, state, fake)["look-1"]["ok"] is True
    assert fake.folders() == ["run-%s-look-1-1" % state["generation"]]


def test_a_crash_after_the_run_opened_goes_back_to_that_run(session):
    # axis: a run that opened before the program died is polled again, not started over
    fake = Fake(answered())

    def crash(**kwargs):
        fake(**kwargs)
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        ask(session, rls.new({}), crash)
    assert ask(session, rls.load(session), fake, head=OTHER)["look-1"]["ok"] is True
    assert fake.folders()[0] == fake.folders()[1]


def test_a_commit_that_moved_under_an_open_run_lets_it_go_on(session):
    # axis: an open run reads its own copy, so a later HEAD does not stop it
    state = rls.new({})
    fake = Fake(RUNNING, answered())
    ask(session, state, fake)
    assert ask(session, state, fake, head=OTHER)["look-1"]["ok"] is True
    assert fake.folders()[0] == fake.folders()[1]


def test_a_crash_after_the_answer_and_before_the_save_reads_the_same_run(session, monkeypatch):
    # axis: an answer file with no saved record is not an answer; the same run is asked again
    state = rls.new({})
    fake = Fake(answered())
    real = rls.save

    def save(session_dir, value):
        if value["runs"]["look-1"]["answer"]:
            raise KeyboardInterrupt
        real(session_dir, value)

    monkeypatch.setattr(rls, "save", save)
    with pytest.raises(KeyboardInterrupt):
        ask(session, state, fake)
    monkeypatch.setattr(rls, "save", real)
    assert os.path.exists(os.path.join(session, "answer-look-1.json"))
    reloaded = rls.load(session)
    assert reloaded["runs"]["look-1"]["answer"] is None
    assert ask(session, reloaded, fake)["look-1"]["ok"] is True
    assert fake.folders()[0] == fake.folders()[1]


def test_a_finished_job_is_not_dispatched_again_after_a_reload(session):
    # axis: a saved answer is answered from disk, never asked twice
    first = ask(session, rls.new({}), Fake(answered()))
    fake = Fake(answered())
    assert ask(session, rls.load(session), fake, head=OTHER) == first
    assert fake.calls == []


@pytest.mark.parametrize("damage", ["changed", "gone"])
def test_a_changed_or_missing_raw_answer_is_damaged(session, damage):
    # axis: a raw answer that is not the one saved never reads as an answer
    state = rls.new({})
    raw = ask(session, state, Fake(answered()))["look-1"]["raw"]
    if damage == "gone":
        os.unlink(raw)
    else:
        with open(raw, encoding="utf-8") as fh:
            text = fh.read()
        with open(raw, "w", encoding="utf-8") as fh:
            fh.write(text.replace('"Minor"', '"Major"'))
    with pytest.raises(rls.Damaged):
        ask(session, state, Fake(answered()))


def test_a_failure_after_an_attempt_is_final(session):
    # axis: the dispatch already retried inside the run, so a launched failure is not sent again
    state = rls.new({})
    fake = Fake(failed(attempts=2))
    got = ask(session, state, fake)["look-1"]
    assert got["ok"] is False and "forfeit" in got["why"] and "boom" in got["why"]
    assert got["runDir"] == fake.calls[0]["run_dir"] and set(got) == {"ok", "why", "runDir"}
    assert ask(session, state, fake)["look-1"] == got
    assert len(fake.calls) == 1


def test_a_failure_before_any_launch_gets_one_more_folder(session):
    # axis: nothing launched earns exactly one more folder, and a second such failure is final
    state = rls.new({})
    fake = Fake(failed(attempts=0), opens=False)
    assert ask(session, state, fake)["look-1"]["ok"] is False
    assert len(fake.calls) == 2 and len(set(fake.folders())) == 2
    assert state["runs"]["look-1"]["refused"] == 1


def test_a_second_refusal_in_a_later_call_is_final(session):
    # axis: the one extra folder is counted across calls, not per call
    state = rls.new({})
    fake = Fake(failed(attempts=0), RUNNING, failed(attempts=0), RUNNING)
    assert ask(session, state, fake) is None
    assert ask(session, rls.load(session), fake)["look-1"]["ok"] is False
    assert len(fake.calls) == 3 and len(set(fake.folders())) == 2


@pytest.mark.parametrize("result", [
    answered(kind="search", payload={"hits": [{"file": "users.py"}]}),
    answered(payload="text"),
    dict(answered(), sanitizedView=None),
    dict(answered(), engagement=None, look={"findings": []}),
], ids=["other-kind", "not-a-dict", "no-view", "no-engagement"])
def test_an_ok_result_this_module_refuses_is_a_final_failure(session, result):
    # axis: another kind, a payload that is no object, or a missing receipt is a failed run
    fake = Fake(result)
    got = ask(session, rls.new({}), fake)["look-1"]
    assert got["ok"] is False and got["why"] and len(fake.calls) == 1
    assert not os.path.exists(os.path.join(session, "answer-look-1.json"))


def test_an_empty_answer_with_no_sign_of_reading_is_a_failed_run(session):
    # axis: an empty payload from a seat not seen to read is no clean look
    got = ask(session, rls.new({}), Fake(answered(payload={"findings": []}, read="unknown")))["look-1"]
    assert got["ok"] is False


@pytest.mark.parametrize("result", [
    answered(payload={"findings": []}),
    answered(read="unknown"),
], ids=["engaged", "items"])
def test_an_answer_with_a_sign_of_reading_counts(session, result):
    # axis: either an engaged read or listed items is enough
    assert ask(session, rls.new({}), Fake(result))["look-1"]["ok"] is True


def test_an_answer_read_from_another_commit_is_a_failed_run(session):
    # axis: a reviewer that read another commit has not answered this job
    got = ask(session, rls.new({}), Fake(answered(commit=OTHER)))["look-1"]
    assert got["ok"] is False


def test_an_unopened_folder_gets_a_fresh_one_that_is_not_the_retry(session):
    # axis: a run that never opened moves to a new folder and keeps the one retry
    state = rls.new({})
    fake = Fake(unopened(), answered())
    assert ask(session, state, fake)["look-1"]["ok"] is True
    assert len(set(fake.folders())) == 2 and state["runs"]["look-1"]["refused"] == 0


def test_an_unopened_folder_still_leaves_the_retry(session):
    # axis: after the fresh folder, a launch refusal still earns its one more folder
    fake = Fake(unopened(), failed(attempts=0), answered(), opens=False)
    assert ask(session, rls.new({}), fake)["look-1"]["ok"] is True
    assert len(set(fake.folders())) == 3


def test_a_changed_prompt_gets_a_fresh_folder(session):
    # axis: an open run for another prompt is not the answer to this one
    state = rls.new({})
    fake = Fake(RUNNING)
    ask(session, state, fake)
    ask(session, state, fake, jobs=[job(prompt="read users.py again")])
    assert len(set(fake.folders())) == 2
    with open(os.path.join(session, "prompt-look-1.md"), encoding="utf-8") as fh:
        assert fh.read() == "read users.py again"


CHANGED = "read users.py again"


def test_a_finished_job_whose_prompt_changed_is_asked_again(session):
    # axis: a saved answer is never returned for another prompt
    state = rls.new({})
    fake = Fake(answered(), RUNNING)
    assert ask(session, state, fake)["look-1"]["ok"] is True
    assert ask(session, state, fake, jobs=[job(prompt=CHANGED)]) is None
    assert len(set(fake.folders())) == 2


def test_a_saved_answer_that_does_not_say_what_was_asked_is_no_answer(session):
    # axis: a record with no question beside it is never used
    state = rls.new({})
    fake = Fake(answered(), RUNNING)
    ask(session, state, fake)
    del state["runs"]["look-1"]["answer"]["asked"]
    assert ask(session, state, fake) is None
    assert len(fake.calls) == 2


def test_a_crash_between_the_new_folder_and_its_answer_keeps_the_old_one_unused(session):
    # axis: a program killed under a new question goes back to the new run, not to the old answer
    state = rls.new({})
    ask(session, state, Fake(answered()))

    def crash(**kwargs):
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        ask(session, state, crash, jobs=[job(prompt=CHANGED)])
    fake = Fake(RUNNING)
    assert ask(session, rls.load(session), fake, jobs=[job(prompt=CHANGED)]) is None
    assert fake.folders() == ["run-%s-look-1-2" % state["generation"]]


def test_a_changed_question_gets_its_own_extra_folder(session):
    # axis: the extra folder after a run that never launched is counted per question, not per key
    state = rls.new({})
    fake = Fake(failed(attempts=0), failed(attempts=0), failed(attempts=0), answered(), opens=False)
    assert ask(session, state, fake)["look-1"]["ok"] is False
    assert ask(session, rls.load(session), fake, jobs=[job(prompt=CHANGED)])["look-1"]["ok"] is True
    assert len(set(fake.folders())) == 4


class Clock:
    """Time that passes only as a dispatch spends its slice."""

    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


class Slow(Fake):
    """Each folder finishes on its `looks`-th dispatch; `peak` is the most ever unfinished at once."""

    def __init__(self, clock=None, looks=2):
        super().__init__(RUNNING)
        self.clock, self.looks, self.seen, self.done, self.peak = clock, looks, {}, set(), 0

    def __call__(self, **kwargs):
        super().__call__(**kwargs)
        if self.clock:
            self.clock.now += kwargs["max_wait"]
        folder = os.path.basename(kwargs["run_dir"])
        self.seen[folder] = self.seen.get(folder, 0) + 1
        self.peak = max(self.peak, len(set(self.seen) - self.done))
        if self.seen[folder] < self.looks:
            return RUNNING
        self.done.add(folder)
        return answered()


MANY = ["look-%02d" % n for n in range(rls.AT_ONCE + 2)]


def test_more_jobs_than_places_never_pass_the_limit_and_all_finish(session):
    # axis: no more than AT_ONCE reviewers are unfinished at once, and none is left behind
    assert rls.AT_ONCE == 12
    state, fake = rls.new({}), Slow()
    for _ in range(6):
        got = ask(session, state, fake, jobs=[job(k) for k in MANY])
        if got is not None:
            break
    assert fake.peak == rls.AT_ONCE
    assert sorted(got) == MANY and all(a["ok"] for a in got.values())


def test_with_no_wait_every_running_job_is_looked_at_once(session):
    # axis: max_wait 0 is one look each, in order, at a slice of 0
    fake = Fake(RUNNING)
    assert ask(session, rls.new({}), fake, jobs=[job(k) for k in MANY]) is None
    assert [c["max_wait"] for c in fake.calls] == [0] * rls.AT_ONCE
    assert [f.split("-", 2)[2] for f in fake.folders()] == ["%s-1" % k for k in MANY[:rls.AT_ONCE]]


def test_slices_are_whole_and_never_pass_the_wait(session):
    # axis: a launch gets 5 seconds, a poll 3, and neither runs past max_wait
    clock = Clock()
    fake = Slow(clock=clock, looks=99)
    jobs = [job("a"), job("b")]
    assert ask(session, rls.new({}), fake, jobs=jobs, max_wait=14.5, clock=clock) is None
    assert [c["max_wait"] for c in fake.calls] == [5, 5, 3, 1]
    assert all(type(c["max_wait"]) is int for c in fake.calls)


def test_a_finished_job_makes_room_within_one_wait(session):
    # axis: with time left, the last two jobs start in the same call
    clock = Clock()
    fake = Slow(clock=clock)
    got = ask(session, rls.new({}), fake, jobs=[job(k) for k in MANY], max_wait=540, clock=clock)
    assert sorted(got) == MANY and fake.peak == rls.AT_ONCE
