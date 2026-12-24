"""Generated notes stay out of Git status in named review copies."""
from pathlib import Path

import sanitized_view as sv
from test_sanitized_view_named_commits import _commit, _git, _repo, _source_file, _write


def test_a_project_ignore_negation_keeps_review_notes_out_of_status(tmp_path, monkeypatch):
    # axis: a tracked ignore negation must not surface generated calibration as an untracked project change
    view_base = tmp_path / "views"
    view_base.mkdir()
    monkeypatch.setattr(sv.tempfile, "gettempdir", lambda: str(view_base))
    repo = _repo(tmp_path)
    _write(repo, ".gitignore", b"!*.md\n")
    _write(repo, "app.py", b"old\n")
    base = _commit(repo)
    _write(repo, "app.py", b"new\n")
    _commit(repo)
    view = sv.build_sanitized_view(
        repo,
        diff_base=base,
        named_commits={"main": base},
        extra_files={"calibration.md": _source_file(tmp_path)},
    )
    try:
        assert (Path(view["path"]) / "calibration.md").read_bytes() == b"trusted\n"
        assert _git(view["path"], "status", "--porcelain") == b""
    finally:
        sv.destroy_sanitized_view(view["path"])
