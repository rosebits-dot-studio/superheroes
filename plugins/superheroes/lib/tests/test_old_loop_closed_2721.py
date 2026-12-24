"""The old review loop starts no new review, and one already under way still finishes (#2721)."""
import ast
import json
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
_PLUGIN = os.path.dirname(_LIB)
if _HERE not in sys.path:
    sys.path.insert(0, _HERE)

import review_record as rr  # noqa: E402
import round_commit  # noqa: E402
import round_driver as RD  # noqa: E402
import round_records  # noqa: E402
import test_round_driver_integration as drive  # noqa: E402
from test_review_record_session import Fake, send  # noqa: E402
from test_round_driver_removed_verbs_1721 import _repo, _session  # noqa: E402

TOKEN = "new-review-on-old-loop"
_DRIVER = os.path.join(_LIB, "round_driver.py")


def _next(session_dir, *extra, cwd=None, env=None):
    """`next` on the shipped command line, in its own process."""
    proc = subprocess.run([sys.executable, "-B", _DRIVER, "next", "--session-dir", str(session_dir), *extra],
                          capture_output=True, text=True, timeout=120, cwd=cwd, env=env)
    out = json.loads(proc.stdout) if proc.stdout.strip() else None
    return proc, out


def _snapshot(root):
    found = {}
    for base, dirs, files in os.walk(str(root)):
        for name in dirs:
            found[os.path.relpath(os.path.join(base, name), str(root))] = None
        for name in files:
            with open(os.path.join(base, name), "rb") as fh:
                found[os.path.relpath(os.path.join(base, name), str(root))] = fh.read()
    return found


def _empty_folder(tmp_path):
    folder = tmp_path / "session"
    folder.mkdir()
    return folder


def _state_path(session_dir):
    return os.path.join(session_dir, RD.STATE_FILE)


def _read_bytes(path):
    with open(path, "rb") as fh:
        return fh.read()


def _assert_new_review_refused(proc, out):
    assert out is not None, proc.stderr
    assert out["reason"] == TOKEN, out
    assert out["ok"] is False and "review_loop.py start" in out["detail"]
    assert proc.returncode == 1


# --- a folder with no saved state ---------------------------------------------------------------

@pytest.mark.parametrize("env_name_set", (False, True))
def test_next_on_an_empty_folder_refuses_and_leaves_it_as_it_was(tmp_path, env_name_set):
    # axis: an empty folder; the old loop opening a review there, a variable named like its switch letting it, or a
    # refusal that writes
    repo = _repo(tmp_path)
    folder = _empty_folder(tmp_path)
    git_dir_before = sorted(os.listdir(os.path.join(repo["root"], ".git")))
    env = dict(os.environ, NEW_REVIEWS_ALLOWED="1") if env_name_set else None
    proc, out = _next(folder, cwd=repo["root"], env=env)
    _assert_new_review_refused(proc, out)
    assert _snapshot(folder) == {}
    assert sorted(os.listdir(os.path.join(repo["root"], ".git"))) == git_dir_before


@pytest.mark.parametrize("flag,value", (
    ("--vendors", '["codex","cursor"]'),
    ("--vendors", "no-such-vendor"),
    ("--seat-map", "{seats}"),
    ("--seat-map", "{missing}"),
))
def test_next_with_fresh_session_flags_reads_the_same_refusal(tmp_path, flag, value):
    # axis: a new review's own flags; one of them read, or refused for its value, before the old loop says it is closed
    folder = _empty_folder(tmp_path)
    seats = tmp_path / "seats.json"
    seats.write_text("{}", encoding="utf-8")
    value = value.replace("{seats}", str(seats)).replace("{missing}", str(tmp_path / "none.json"))
    proc, out = _next(folder, flag, value)
    _assert_new_review_refused(proc, out)
    assert _snapshot(folder) == {}


def test_cmd_next_refuses_and_writes_nothing(tmp_path, monkeypatch):
    # axis: the function under the command line; the refusal kept only by the command line, or the git folder written to
    repo = _repo(tmp_path)
    folder = _empty_folder(tmp_path)
    git_dir = os.path.join(repo["root"], ".git")
    git_dir_before = _snapshot(git_dir)
    monkeypatch.chdir(repo["root"])
    monkeypatch.setattr(RD, "NEW_REVIEWS_ALLOWED", False)
    out = RD.cmd_next(str(folder), {"vendors": ["claude", "codex"]})
    assert out["ok"] is False and out["reason"] == TOKEN, out
    assert _snapshot(folder) == {}
    assert _snapshot(git_dir) == git_dir_before


def test_a_mirror_that_cannot_be_trusted_opens_no_new_review(tmp_path):
    # axis: a torn mirror and no state; taken for a review under way, or for leave to start one
    folder = _empty_folder(tmp_path)
    (folder / RD.MIRROR_FILE).write_text("{torn", encoding="utf-8")
    before = _snapshot(folder)
    proc, out = _next(folder)
    _assert_new_review_refused(proc, out)
    assert _snapshot(folder) == before


def test_a_folder_that_does_not_exist_is_refused_by_the_command_line_and_not_made(tmp_path):
    # axis: a folder that is not there; made by the refusal
    folder = tmp_path / "absent"
    proc, out = _next(folder)
    assert proc.returncode == 2 and out is None
    assert not folder.exists()


# --- a review already under way -----------------------------------------------------------------

def test_next_on_saved_state_gives_its_pending_step(tmp_path):
    # axis: a review under way; refused with the new ones, or given another step than its own
    repo = _repo(tmp_path)
    session_dir, _diff = _session(tmp_path, repo)
    ok, state = RD.load_state(session_dir)
    assert ok
    proc, out = _next(session_dir, "--repo-root", repo["root"])
    assert proc.returncode == 0 and out["ok"] is True, (out, proc.stderr)
    assert out["phase"] == RD.P_PANEL and out["expectedStateHash"] == RD.state_hash(state)


def test_a_missing_state_with_a_valid_mirror_is_repaired_and_goes_on(tmp_path):
    # axis: a lost state with a good mirror; taken for a folder with no review, or repaired to something else
    repo = _repo(tmp_path)
    session_dir, _diff = _session(tmp_path, repo)
    saved = _read_bytes(_state_path(session_dir))
    os.remove(_state_path(session_dir))
    proc, out = _next(session_dir, "--repo-root", repo["root"])
    assert proc.returncode == 0 and out["ok"] is True, (out, proc.stderr)
    assert out["phase"] == RD.P_PANEL
    assert _read_bytes(_state_path(session_dir)) == saved


def test_a_first_state_still_held_by_a_sealed_commit_is_saved_state(tmp_path, monkeypatch):
    # axis: a first state sealed and not yet written out; taken for a folder with no review
    repo = _repo(tmp_path)
    real_begin = round_commit.begin

    def stop_at_the_seal(session_dir, kind, **kw):
        if kind == "orders-emit":
            kw["stop_at"] = "sealed"
        return real_begin(session_dir, kind, **kw)

    with monkeypatch.context() as patched:
        patched.setattr(round_commit, "begin", stop_at_the_seal)
        with pytest.raises(round_commit.StopPoint):
            _session(tmp_path, repo)
    session_dir = str(tmp_path / "session")
    assert not os.path.exists(_state_path(session_dir))
    assert not os.path.exists(os.path.join(session_dir, RD.MIRROR_FILE))
    proc, out = _next(session_dir, "--repo-root", repo["root"],
                      "--diff-path", os.path.join(session_dir, "round-1", "diff.txt"))
    assert proc.returncode == 0 and out["ok"] is True, (out, proc.stderr)
    assert out["phase"] == RD.P_PANEL and os.path.exists(_state_path(session_dir))


def test_an_old_review_at_its_last_steps_finishes_and_writes_its_record(tmp_path, monkeypatch):
    # axis: a review past its fixes; stopped before its end, or before its record is posted
    session, gitdir, head_path = drive._bootstrap(tmp_path)
    findings = [drive._blocking_finding("missing bounds guard", 2)]
    drive._drive_to_phase(session, gitdir, findings, head_path, RD.P_AUDITS)
    monkeypatch.setattr(RD, "NEW_REVIEWS_ALLOWED", False)
    drive._drive_to_terminal(session, gitdir, findings, head_path)
    again = RD.cmd_next(session)
    assert again["ok"] is True and again["action"] == RD.P_TERMINAL, again
    fake = Fake()
    out = send(tmp_path, session, fake)
    assert out["ok"], out
    assert len(fake.marked()) == 1
    record = rr.read(7, readers=fake.readers())
    assert [f["outcome"] for f in record["findings"] if f["title"] == "missing bounds guard"] == ["fixed"]


def test_a_held_lock_on_saved_state_answers_as_before(tmp_path):
    # axis: a review another call holds; told the old loop is closed in place of `next-locked`
    repo = _repo(tmp_path)
    session_dir, _diff = _session(tmp_path, repo)
    with round_records.session_lock(session_dir):
        proc, out = _next(session_dir, "--repo-root", repo["root"])
    assert out["reason"] == "next-locked", (out, proc.stderr)


# --- folders that keep the answer they had ------------------------------------------------------

def test_a_damaged_state_with_no_mirror_keeps_its_own_answer(tmp_path):
    # axis: a state nobody can read; told the old loop is closed, which hides the damage
    folder = _empty_folder(tmp_path)
    (folder / RD.STATE_FILE).write_text("{torn", encoding="utf-8")
    proc, out = _next(folder)
    assert out["ok"] is False and out["reason"].startswith("loop-state.json is unreadable"), (out, proc.stderr)


def test_an_unfinished_state_of_an_earlier_version_meets_the_upgrade_refusal_first(tmp_path):
    # axis: a state of an earlier version; told the old loop is closed in place of what to do about the version
    folder = _empty_folder(tmp_path)
    (folder / RD.STATE_FILE).write_text(json.dumps({"schemaVersion": 2}), encoding="utf-8")
    proc, out = _next(folder)
    assert out["reason"] == RD.SESSION_FROM_EARLIER_VERSION, (out, proc.stderr)


# --- the census ---------------------------------------------------------------------------------

_MAKERS = ("new_state", "cmd_next", "run_loop")

# (file under plugins/superheroes, function holding the call) -> why it cannot start a new review
_CALLERS = {
    ("lib/round_driver.py", "run_loop"): "the in-process loop saves no state; only the evaluation harness runs it",
    ("lib/round_driver.py", "_cmd_next_locked"): "the chokepoint: it refuses before this call",
    ("lib/round_driver.py", "_advance_orchestrator_fulfilled_locked"): "`advance` has already loaded saved state",
    ("lib/round_driver.py", "_advance_locked"): "`advance` has already loaded saved state",
    ("lib/round_driver.py", "_dispatch"): "the `next` verb, which goes through the chokepoint",
    ("eval/review_loop_runner.py", "run_fixture"): "the evaluation harness on fixtures; it reviews no pull request",
}


def _driver_calls(path, relative):
    """The functions of one file that call a state maker of the driver."""
    with open(path, encoding="utf-8") as fh:
        tree = ast.parse(fh.read(), filename=path)
    modules, names = set(), {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules.update(a.asname or a.name for a in node.names if a.name == "round_driver")
        elif isinstance(node, ast.ImportFrom) and node.module == "round_driver":
            names.update((a.asname or a.name, a.name) for a in node.names)
    if relative == "lib/round_driver.py":
        names.update((name, name) for name in _MAKERS)

    def maker(called):
        """The state maker this expression names, or None."""
        if isinstance(called, ast.Name):
            return names.get(called.id) if names.get(called.id) in _MAKERS else None
        held = isinstance(called, ast.Attribute) and isinstance(called.value, ast.Name) and called.value.id in modules
        return called.attr if held and called.attr in _MAKERS else None

    # A name a state maker is assigned to is that maker; again until a pass finds no further name.
    known = -1
    while known != len(names):
        known = len(names)
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and maker(node.value):
                names.update((t.id, maker(node.value)) for t in node.targets if isinstance(t, ast.Name))

    def walk(node, function):
        for child in ast.iter_child_nodes(node):
            inner = child.name if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)) else function
            if isinstance(child, ast.Call) and maker(child.func):
                yield inner
            yield from walk(child, inner)

    return walk(tree, "<module>")


def test_every_shipped_caller_of_a_state_maker_is_named():
    # axis: a shipped function that makes the old loop's state and is not on the list above, or a line there with no
    # caller
    found = set()
    for base, dirs, files in os.walk(_PLUGIN):
        dirs[:] = [d for d in dirs if d != "tests"]
        for name in files:
            if name.endswith(".py"):
                path = os.path.join(base, name)
                relative = os.path.relpath(path, _PLUGIN).replace(os.sep, "/")
                found.update((relative, function) for function in _driver_calls(path, relative))
    assert found == set(_CALLERS)
