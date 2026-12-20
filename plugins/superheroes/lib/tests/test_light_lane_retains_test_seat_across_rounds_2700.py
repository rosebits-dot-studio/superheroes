"""A returning light-lane review retains its test reviewer after a fix restores the test."""
from pathlib import Path
import runpy


def test_test_reviewer_stays_seated_on_the_second_return(tmp_path, capsys, monkeypatch):
    # axis: a test reviewer seated on the restore round remains seated on the next product-only round.
    monkeypatch.setenv("HOME", str(tmp_path))
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    helpers = runpy.run_path(str(Path(__file__).with_name("test_light_lane_test_seat_2700.py")))
    repo, base = helpers["_repo"](tmp_path, {"tests/test_app": "original\n"})
    write = helpers["_write"]
    commit = helpers["_commit"]
    light = helpers["_light"]
    expected_seats = ["independent-reviewer", "test-role"]

    write(repo, "tests/test_app", "edited\n")
    first = commit(repo, "edit test")
    assert light(capsys, repo, base, first)["seats"] == expected_seats

    write(repo, "tests/test_app", "original\n")
    second = commit(repo, "restore test")
    assert light(capsys, repo, base, second, last_reviewed=first)["seats"] == expected_seats

    write(repo, "src/app", "product fix\n")
    third = commit(repo, "fix product")
    result = light(capsys, repo, base, third, last_reviewed=second)
    assert result["pathsUnreadable"] is None
    assert result["seats"] == expected_seats
