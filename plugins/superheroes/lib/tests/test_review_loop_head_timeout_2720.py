import subprocess

import pytest

import review_loop_state as state
from test_review_loop_state import Fake, RUNNING, job


@pytest.mark.parametrize("error", [subprocess.TimeoutExpired(["git"], 60), FileNotFoundError("git")])
def test_unreadable_git_head_stops_before_dispatch(tmp_path, monkeypatch, error):
    # axis: a Git launch failure or timeout follows the same refusal path as an unreadable HEAD
    def fail(*args, **kwargs):
        raise error

    dispatch = Fake(RUNNING)
    monkeypatch.setattr(state.subprocess, "run", fail)
    with pytest.raises(state.Moved):
        state.ask_all(str(tmp_path), state.new({}), [job(repoRoot=str(tmp_path))], dispatch=dispatch)
    assert dispatch.calls == []
