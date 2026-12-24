import json
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

from test_round_driver_removed_verbs_1721 import _repo, _session


PLUGIN = Path(__file__).resolve().parents[2]
PAGE = (PLUGIN / "skills" / "review-code" / "reference" / "old-loop.md").read_text(encoding="utf-8")


def _saved_review(tmp_path):
    """A review under way whose session folder and worktree both have a space in their path."""
    home = tmp_path / "two words"
    home.mkdir()
    repo = _repo(home)
    return Path(_session(home, repo)[0]), repo["root"]


def _run(heading, session_dir, worktree, cwd):
    """Run the first command under the page's `heading`, filled in as a reader would and only then split."""
    recipe = PAGE.split("\n%s\n" % heading, 1)[1].split("```bash\n", 1)[1].split("```", 1)[0]
    line = (recipe.replace("<plugin root>", str(PLUGIN)).replace("<session dir>", str(session_dir))
            .replace("<the build worktree>", worktree))
    done = subprocess.run([sys.executable, *shlex.split(line)[1:]], cwd=cwd, capture_output=True, text=True, timeout=120)
    assert done.stdout, done.stderr
    return done.returncode, json.loads(done.stdout)


@pytest.mark.parametrize("lost", [False, True])
def test_documented_next_resumes_from_outside_the_worktree(tmp_path, lost):
    # axis: the documented resume command selects the worktree of the saved review from another directory, a path with a
    # space whole, and puts a lost state back from its copy
    session_dir, worktree = _saved_review(tmp_path)
    state = session_dir / "loop-state.json"
    saved = state.read_bytes()
    assert (session_dir / "loop-state.mirror.json").exists()
    if lost:
        state.unlink()
    code, out = _run("## Go on with it", session_dir, worktree, tmp_path)
    assert (code, out["ok"], out.get("phase")) == (0, True, "dispatch-panel"), out
    assert state.read_bytes() == saved


def test_a_copy_that_is_not_whole_gets_the_refusal_the_page_names(tmp_path):
    # axis: a torn copy of a lost state; the page promises it back, or names another refusal than the program's
    session_dir, worktree = _saved_review(tmp_path)
    (session_dir / "loop-state.json").unlink()
    (session_dir / "loop-state.mirror.json").write_text("{torn", encoding="utf-8")
    _code, out = _run("## Go on with it", session_dir, worktree, tmp_path)
    [mirror] = [line for line in PAGE.splitlines() if line.startswith("- ") and "`loop-state.mirror.json`" in line]
    assert out["ok"] is False and "`%s`" % out["reason"] in mirror, out


def test_the_documented_first_state_command_takes_a_path_with_a_space(tmp_path):
    # axis: the other recipe of the page; a path with a space split in two. This review has its state, so the program names
    # the diff it was given and refuses it
    session_dir, worktree = _saved_review(tmp_path)
    _code, out = _run("## How to tell", session_dir, worktree, tmp_path)
    assert (out["reason"], out["value"]) == ("diff-path-not-fresh-state", str(session_dir / "round-1" / "diff.txt")), out