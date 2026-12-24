import json
import shlex
import subprocess
import sys
from pathlib import Path

from test_round_driver_removed_verbs_1721 import _repo, _session


def test_documented_next_resumes_from_outside_the_worktree(tmp_path):
    # axis: the documented resume command selects the worktree of the saved review from another directory
    repo = _repo(tmp_path)
    session_dir, _ = _session(tmp_path, repo)
    plugin = Path(__file__).resolve().parents[2]
    page = plugin / "skills" / "review-code" / "reference" / "old-loop.md"
    section = page.read_text(encoding="utf-8").split("## Go on with it\n", 1)[1]
    recipe = section.split("```bash\n", 1)[1].split("```", 1)[0]
    template = (recipe.replace("<plugin root>", "{plugin}")
                .replace("<session dir>", "{session}")
                .replace("<the build worktree>", "{worktree}"))
    argv = [word.format(plugin=plugin, session=session_dir, worktree=repo["root"])
            for word in shlex.split(template)]
    result = subprocess.run([sys.executable, *argv[1:]], cwd=tmp_path,
                            capture_output=True, text=True, timeout=120)
    assert result.returncode == 0, (result.stdout, result.stderr)
    out = json.loads(result.stdout)
    assert out["ok"] is True and out["phase"] == "dispatch-panel", out