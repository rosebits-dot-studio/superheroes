# plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py
"""A light-lane review seats test-role beside its one independent reviewer exactly when the pull
request's change touches a test file, read over the whole PR against its base and, on a returning
round, also over what the earlier round reviewed and the delta since; an unreadable change seats it
(#2700). Bite-proof record: bite_proofs/i2700_light_test_seat.md.

Fixture file names carry no extension on purpose: size_count.is_test_path classifies tests/test_app
as test code by its tests/ directory."""
import importlib.util
import json
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.join(_HERE, "..")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)


def _load():
    spec = importlib.util.spec_from_file_location("seat_map", os.path.join(_LIB, "seat_map.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


SM = _load()

import returning_review as RR

REVIEWER = "independent-reviewer"
TEST_SEAT = "test-role"
_GIT_ID = ["-c", "user.name=t", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
# The cloud signer is unreachable in the write sandbox, so the test repos read no global or system git config.
# inherited GIT_* routing (GIT_INDEX_FILE, GIT_DIR, GIT_WORK_TREE...) would send a fixture's git call to
# the caller's repository, so none of it is kept; the two pins are the only GIT_* the fixtures get
_GIT_ENV = {**{k: v for k, v in os.environ.items() if not k.startswith("GIT_")},
            "GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"}


def _git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *_GIT_ID, *args], capture_output=True, text=True,
                          check=True, env=_GIT_ENV)
    return done.stdout.strip()


def _write(repo, rel, text):
    path = repo / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def _commit(repo, message):
    _git(repo, "add", "-A")
    _git(repo, "commit", "-q", "-m", message)
    return _git(repo, "rev-parse", "HEAD")


def _repo(tmp_path, base_files=None):
    """A git repo whose first commit holds `base_files` (default one non-test file). Returns (repo, base)."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    for rel, text in (base_files or {"README": "base\n"}).items():
        _write(repo, rel, text)
    return repo, _commit(repo, "base")


def _light(capsys, repo, base, head, last_reviewed=None):
    argv = ["x", "light-seats", "--repo-root", str(repo), "--base-ref", base, "--head-sha", head]
    if last_reviewed is not None:
        argv += ["--last-reviewed", last_reviewed]
    assert SM.main(argv) == 0
    return json.loads(capsys.readouterr().out)


def test_a_change_touching_a_test_file_seats_the_test_reviewer(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    _write(repo, "tests/test_app", "t\n")
    head = _commit(repo, "change")
    # The checkout moves off the pinned head: a read of the checkout instead of --head-sha would list
    # tests/test_later, which no read of the pinned head can, so the exact testPaths pins the head.
    (repo / "tests" / "test_app").unlink()
    _write(repo, "tests/test_later", "l\n")
    _commit(repo, "drop test, add another")
    out = _light(capsys, repo, base, head)
    assert out["ok"] is True
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/test_app"]
    assert out["pathsUnreadable"] is None


def test_a_change_touching_no_test_seats_only_the_one_reviewer(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    _write(repo, "docs/notes", "n\n")
    head = _commit(repo, "change")
    out = _light(capsys, repo, base, head)
    assert out["seats"] == [REVIEWER]
    assert out["testPaths"] == []
    assert out["pathsUnreadable"] is None


def test_a_returning_round_keeps_the_test_seat_while_the_test_is_still_in_the_pr(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    _write(repo, "tests/test_app", "t\n")
    c1 = _commit(repo, "round one")
    _write(repo, "src/app", "y\n")
    c2 = _commit(repo, "fix")
    with_flag = _light(capsys, repo, base, c2, last_reviewed=c1)
    assert with_flag["seats"] == [REVIEWER, TEST_SEAT]
    # The delta alone (c1..c2) touches no test; the whole-PR read is what keeps the seat.
    whole_pr = _light(capsys, repo, base, c2)
    assert whole_pr["seats"] == [REVIEWER, TEST_SEAT]
    assert whole_pr["testPaths"] == ["tests/test_app"]


def test_a_fix_that_restores_the_test_to_base_still_seats_it_on_the_returning_round(tmp_path, capsys):
    repo, base = _repo(tmp_path, {"README": "base\n", "src/app": "a\n", "tests/test_app": "one\n"})
    _write(repo, "tests/test_app", "two\n")
    _write(repo, "src/app", "b\n")
    c1 = _commit(repo, "round one")
    _write(repo, "tests/test_app", "one\n")
    _write(repo, "src/app", "c\n")
    c2 = _commit(repo, "fix restores the test")
    with_flag = _light(capsys, repo, base, c2, last_reviewed=c1)
    assert with_flag["seats"] == [REVIEWER, TEST_SEAT]
    assert with_flag["testPaths"] == ["tests/test_app"]
    # base...c2 alone no longer lists the test; the read of every commit in base..c2 still does.
    assert _git(repo, "diff", "--name-only", base + "..." + c2).split() == ["src/app"]
    whole_pr_only = _light(capsys, repo, base, c2)
    assert whole_pr_only["seats"] == [REVIEWER, TEST_SEAT]
    assert whole_pr_only["testPaths"] == ["tests/test_app"]


def test_a_test_only_the_delta_read_lists_still_seats_the_test_reviewer_on_the_returning_round(tmp_path, capsys):
    # axis: the direct last_reviewed-to-head read lists a test path the two three-dot reads cannot — see bite-proof record i2700_light_test_seat
    repo, b0 = _repo(tmp_path)
    _git(repo, "checkout", "-q", "-b", "base")
    _git(repo, "checkout", "-q", "-b", "pr")
    _write(repo, "src/app", "x\n")
    last = _commit(repo, "reviewed head")
    _git(repo, "checkout", "-q", "base")
    _write(repo, "tests/test_app", "t\n")
    b1 = _commit(repo, "base advances with a test")
    _git(repo, "checkout", "-q", "pr")
    _git(repo, "merge", "-q", "--no-ff", "--no-edit", b1)
    head = _git(repo, "rev-parse", "HEAD")
    paths_h, _ = SM._light_changed_paths(str(repo), b1, head)
    paths_l, _ = SM._light_changed_paths(str(repo), b1, last)
    assert paths_h is not None and paths_l is not None
    assert "tests/test_app" not in paths_h
    assert "tests/test_app" not in paths_l
    out = _light(capsys, repo, b1, head, last_reviewed=last)
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/test_app"]
    assert out["pathsUnreadable"] is None


def test_an_unknown_base_sha_seats_the_test_reviewer_and_names_why(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    head = _commit(repo, "change")
    out = _light(capsys, repo, "deadbeef" * 5, head)
    assert out["ok"] is True
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == []
    assert isinstance(out["pathsUnreadable"], str) and out["pathsUnreadable"]


@pytest.mark.parametrize("which", ["base", "head", "last"])
@pytest.mark.parametrize("value", ["", "  "])
def test_an_empty_revision_seats_the_test_reviewer_and_names_why(tmp_path, capsys, which, value):
    # axis: an empty revision is refused before any range is built — see bite-proof record i2700_light_test_seat
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    head = _commit(repo, "change")
    args = {"base": base, "head": head, "last": head}
    args[which] = value
    out = _light(capsys, repo, args["base"], args["head"], last_reviewed=args["last"])
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert isinstance(out["pathsUnreadable"], str) and "is not a revision" in out["pathsUnreadable"]


@pytest.mark.parametrize("which", [1, 2, 3])
def test_an_option_shaped_revision_is_refused_and_never_reaches_git(tmp_path, which):
    # axis: a dash-leading revision is refused before git can read it as an option — see bite-proof record i2700_light_test_seat
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    head = _commit(repo, "change")
    args = [str(repo), base, head, head]
    args[which] = "--output=" + str(tmp_path / "written")
    paths, unreadable = SM._light_changed_paths(*args)
    assert paths is None
    assert "is not a revision" in unreadable
    assert not (tmp_path / "written").exists()


def test_a_test_only_the_earlier_round_read_lists_still_seats_the_test_reviewer(tmp_path, capsys):
    # axis: base...last_reviewed lists a test path that the whole-PR, history and delta reads cannot — see bite-proof record i2700_light_test_seat
    repo, b0 = _repo(tmp_path, {"README": "base\n", "tests/test_app": "a\n"})
    _git(repo, "checkout", "-q", "-b", "base")
    _git(repo, "checkout", "-q", "-b", "old")
    _write(repo, "tests/test_app", "b\n")
    last = _commit(repo, "reviewed head edits the test")
    _git(repo, "checkout", "-q", "base")
    _write(repo, "tests/test_app", "b\n")
    b1 = _commit(repo, "base takes the same test edit")
    _git(repo, "checkout", "-q", "-b", "pr")
    _write(repo, "src/app", "x\n")
    head = _commit(repo, "rebuilt PR changes product only")
    paths_h, _ = SM._light_changed_paths(str(repo), b1, head)
    assert paths_h == ["src/app"]
    delta = _git(repo, "diff", "--name-only", last, head)
    assert "tests/test_app" not in delta.split()
    out = _light(capsys, repo, b1, head, last_reviewed=last)
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/test_app"]
    assert out["pathsUnreadable"] is None


def test_a_test_edited_and_restored_only_by_merge_resolutions_keeps_the_seat(tmp_path, capsys):
    # axis: the per-commit read lists a test path that only a merge's own resolution changed — see bite-proof record i2700_light_test_seat
    repo, base = _repo(tmp_path, {"README": "base\n", "tests/test_app": "original\n"})
    _git(repo, "checkout", "-q", "-b", "side")
    _write(repo, "src/side", "s\n")
    _commit(repo, "side work")
    _git(repo, "checkout", "-q", "-b", "pr", base)
    _write(repo, "src/pr", "p\n")
    _commit(repo, "pr work")
    _git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    _write(repo, "tests/test_app", "edited\n")
    first = _commit(repo, "merge resolution edits the test")
    _git(repo, "checkout", "-q", "side")
    _write(repo, "src/side2", "s2\n")
    _commit(repo, "more side work")
    _git(repo, "checkout", "-q", "pr")
    _git(repo, "merge", "-q", "--no-ff", "--no-commit", "side")
    _write(repo, "tests/test_app", "original\n")
    second = _commit(repo, "merge resolution restores the test")
    _write(repo, "src/app", "x\n")
    third = _commit(repo, "product only")
    no_merges = _git(repo, "log", "--no-merges", "--name-only", "--format=", base + ".." + third)
    assert "tests/test_app" not in no_merges.split()
    out = _light(capsys, repo, base, third, last_reviewed=second)
    assert out["pathsUnreadable"] is None
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/test_app"]
    # The test edit was in the PR once: the first merge's resolution made it.
    assert "tests/test_app" in _git(repo, "diff", "--name-only", base, first).split()


def test_merges_that_take_a_parents_test_version_keep_the_seat(tmp_path, capsys):
    # axis: the PR is read as it stood at each commit, so a merge whose result equals one parent's test still lists it — see bite-proof record i2700_light_test_seat
    repo, _ = _repo(tmp_path, {"README": "r\n", "tests/test_app": "edited\n"})
    ancestor = _git(repo, "rev-parse", "HEAD")
    _write(repo, "tests/test_app", "original\n")
    base = _commit(repo, "base restores the test")
    _git(repo, "checkout", "-q", "-b", "old", ancestor)
    _write(repo, "src/old", "o\n")
    _commit(repo, "product work on a branch that still holds the edited test")
    _git(repo, "checkout", "-q", "-b", "fresh", base)
    _write(repo, "src/fresh", "f\n")
    _commit(repo, "product work on a branch from the base")
    _git(repo, "checkout", "-q", "-b", "pr", base)
    _write(repo, "src/pr", "p\n")
    _commit(repo, "pr work")
    _git(repo, "merge", "-q", "--no-ff", "--no-commit", "old")
    _write(repo, "tests/test_app", "edited\n")
    first = _commit(repo, "merge takes the old branch's test")
    _git(repo, "merge", "-q", "--no-ff", "--no-commit", "fresh")
    _write(repo, "tests/test_app", "original\n")
    second = _commit(repo, "merge takes the base's test back")
    _write(repo, "src/app", "x\n")
    third = _commit(repo, "product only")
    cc = _git(repo, "log", "--cc", "--name-only", "--format=", base + ".." + third)
    assert "tests/test_app" not in cc.split()
    assert "tests/test_app" in _git(repo, "diff", "--name-only", base, first).split()
    out = _light(capsys, repo, base, third, last_reviewed=second)
    assert out["pathsUnreadable"] is None
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/test_app"]


def test_every_read_lists_gitlink_changes(tmp_path, monkeypatch):
    # axis: each git read itself asks for gitlink changes, so no read leans on another for them — see bite-proof record i2700_light_test_seat
    import returning_review

    seen = []
    real = returning_review.production_git

    def recording(repo_root):
        run = real(repo_root)

        def wrapped(argv):
            seen.append(list(argv))
            return run(argv)
        return wrapped

    monkeypatch.setattr(returning_review, "production_git", recording)
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    head = _commit(repo, "change")
    paths, why = SM._light_changed_paths(str(repo), base, head, last_reviewed=head)
    assert why is None and paths == ["src/app"]
    diffs = [argv for argv in seen if argv[0] == "diff"]
    assert len(diffs) == 4  # the whole PR, the one commit, the earlier round, the delta
    for argv in diffs:
        assert "--ignore-submodules=none" in argv, argv


def test_the_pure_function_seats_the_test_reviewer_for_an_unreadable_change():
    assert SM.light_lane_seats(None) == {"seats": [REVIEWER, TEST_SEAT], "testPaths": []}


def test_the_pure_function_lists_sorted_unique_test_paths():
    out = SM.light_lane_seats(["src/app", "tests/test_b", "tests/test_a", "tests/test_b"])
    assert out == {"seats": [REVIEWER, TEST_SEAT], "testPaths": ["tests/test_a", "tests/test_b"]}
    assert SM.light_lane_seats(["src/app", "docs/notes"]) == {"seats": [REVIEWER], "testPaths": []}
    assert SM.light_lane_seats([]) == {"seats": [REVIEWER], "testPaths": []}


def test_a_gitlink_under_a_test_path_is_listed_even_when_the_repo_hides_submodule_changes(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    _git(repo, "config", "diff.ignoreSubmodules", "all")
    _git(repo, "update-index", "--add", "--cacheinfo", "160000,%s,tests/vendored" % ("a" * 40))
    _git(repo, "commit", "-q", "-m", "gitlink")
    base = _git(repo, "rev-parse", "HEAD")
    _git(repo, "update-index", "--cacheinfo", "160000,%s,tests/vendored" % ("b" * 40))
    _git(repo, "commit", "-q", "-m", "gitlink moves")
    head = _git(repo, "rev-parse", "HEAD")
    out = _light(capsys, repo, base, head)
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/vendored"]


def test_a_test_file_renamed_to_a_non_test_path_still_seats_the_test_reviewer(tmp_path, capsys):
    repo, base = _repo(tmp_path, {"README": "base\n", "tests/test_app": "t\n"})
    (repo / "src").mkdir()
    _git(repo, "mv", "tests/test_app", "src/moved")
    head = _commit(repo, "rename")
    out = _light(capsys, repo, base, head)
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["testPaths"] == ["tests/test_app"]


def test_an_empty_change_seats_only_the_one_reviewer(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    out = _light(capsys, repo, base, base)
    assert out["seats"] == [REVIEWER]
    assert out["testPaths"] == []
    assert out["pathsUnreadable"] is None


def _bare(capsys, monkeypatch, repo, *flags):
    """`light-seats` as the builder charter writes it, run from the checkout."""
    monkeypatch.chdir(repo)
    assert SM.main(["x", "light-seats", *flags]) == 0
    return json.loads(capsys.readouterr().out)


def test_the_bare_command_reads_the_checkout_against_the_remote_default_branch(tmp_path, capsys, monkeypatch):
    # axis: with no revision given, the branch's own change is read, and the output says what was read
    repo, base = _repo(tmp_path)
    _git(repo, "update-ref", "refs/remotes/origin/main", base)
    _git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    _write(repo, "src/app", "x\n")
    code_only = _commit(repo, "code")
    out = _bare(capsys, monkeypatch, repo)
    assert out["seats"] == [REVIEWER]
    assert (out["base"], out["head"], out["derived"]) == (base, code_only, ["--base-ref", "--head-sha"])
    _write(repo, "tests/test_app", "t\n")
    _commit(repo, "test")
    assert _bare(capsys, monkeypatch, repo)["seats"] == [REVIEWER, TEST_SEAT]
    # a revision the caller names is the one read
    named = _bare(capsys, monkeypatch, repo, "--head-sha", code_only)
    assert (named["seats"], named["derived"]) == ([REVIEWER], ["--base-ref"])


def test_a_bare_command_that_cannot_find_the_change_seats_the_test_reviewer(tmp_path, capsys, monkeypatch):
    # axis: (a) no remote default branch and (b) an empty derived change both seat test-role — see bite-proof record wo_2717_slim_builder
    repo, base = _repo(tmp_path)
    no_remote = _bare(capsys, monkeypatch, repo)
    assert no_remote["seats"] == [REVIEWER, TEST_SEAT]
    assert "--base-ref" in no_remote["pathsUnreadable"]
    _git(repo, "update-ref", "refs/remotes/origin/HEAD", base)
    empty = _bare(capsys, monkeypatch, repo)
    assert empty["seats"] == [REVIEWER, TEST_SEAT]
    assert "empty" in empty["pathsUnreadable"]


def test_a_git_that_cannot_run_seats_the_test_reviewer(tmp_path, capsys, monkeypatch):
    repo, base = _repo(tmp_path)
    monkeypatch.setattr(RR, "production_git", lambda repo_root: (lambda argv: (-1, "")))
    out = _light(capsys, repo, base, base)
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert "exited -1" in out["pathsUnreadable"]


def test_a_failed_earlier_round_read_never_falls_back_to_the_whole_pr_read(tmp_path, capsys):
    repo, base = _repo(tmp_path)
    _write(repo, "src/app", "x\n")
    head = _commit(repo, "change")
    out = _light(capsys, repo, base, head, last_reviewed="deadbeef" * 5)
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert isinstance(out["pathsUnreadable"], str) and out["pathsUnreadable"]


def test_an_exception_inside_the_verb_seats_the_test_reviewer_and_names_it(tmp_path, capsys, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("no git today")

    monkeypatch.setattr(SM, "_light_changed_paths", boom)
    out = _light(capsys, tmp_path, "a", "b")
    assert out["seats"] == [REVIEWER, TEST_SEAT]
    assert out["pathsUnreadable"] == "RuntimeError: no git today"
