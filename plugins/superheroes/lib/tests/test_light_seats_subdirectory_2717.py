"""The flagless light-seat command reads the whole checkout from a subdirectory."""
import runpy
from pathlib import Path


def test_flagless_light_seats_reads_tests_outside_the_current_directory(tmp_path, capsys, monkeypatch):
    # axis: local relative diff settings cannot hide a changed test from flagless light-seats.
    helpers = runpy.run_path(str(Path(__file__).with_name("test_light_lane_test_seat_2700.py")))
    repo, base = helpers["_repo"](tmp_path)
    git = helpers["_git"]
    git(repo, "config", "diff.relative", "true")
    git(repo, "update-ref", "refs/remotes/origin/main", base)
    git(repo, "symbolic-ref", "refs/remotes/origin/HEAD", "refs/remotes/origin/main")
    helpers["_write"](repo, "src/app.py", "value = 1\n")
    helpers["_write"](repo, "tests/cases.json", "{}\n")
    helpers["_commit"](repo, "Change product and test files")

    result = helpers["_bare"](capsys, monkeypatch, repo / "src")

    assert result["pathsUnreadable"] is None
    assert result["testPaths"] == ["tests/cases.json"]
    assert "test-role" in result["seats"]
