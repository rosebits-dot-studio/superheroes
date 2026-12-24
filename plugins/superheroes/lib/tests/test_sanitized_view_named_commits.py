"""Tests for named commits and extra files inside the sanitized view."""
import hashlib
import os
import subprocess
import sys

import pytest

_LIB = os.path.join(os.path.dirname(__file__), "..")
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

import sanitized_view as sv

# sha256 of today's notice text for _NOTICE_VIEWS, taken before named commits existed.
_PINNED_NOTICE_SHA256 = "3af6472265257cbbaca8cb44d06883420ebd0640c1a4ccb096908e5edd0bfe75"

_FULL_VIEW = {
    "headSha": "a" * 40,
    "diffBase": "b" * 40,
    "diffPath": "SUPERHEROES_REVIEW_DIFF.patch",
    "diffLeftOut": ["copy.py"],
    "diffWithheldCount": 2,
    "configDiffPath": "SUPERHEROES_CONFIG_CHANGES_UNDER_REVIEW.txt",
    "calibrationShown": [".claude/superheroes/core.md"],
    "stripped": ["CLAUDE.md", ".claude"],
}
_NOTICE_VIEWS = [
    (_FULL_VIEW, "review"),
    (_FULL_VIEW, "brief-check"),
    (dict(_FULL_VIEW, diffPath=None), "review"),
    ({"stripped": ["escaping-link"], "diffWithheldCount": 1}, "review"),
    ({}, "review"),
]


@pytest.fixture(autouse=True)
def _pin_temp_base_to_tmp_path(tmp_path, monkeypatch):
    base = str(tmp_path / "sanitized-temp-base")
    os.makedirs(base, exist_ok=True)
    monkeypatch.setattr(sv.tempfile, "gettempdir", lambda: base)
    monkeypatch.setattr(sv.tempfile, "tempdir", base)
    yield


def _git(repo, *args):
    proc = subprocess.run(
        ["git", "-C", repo, "-c", "user.email=t@t", "-c", "user.name=t",
         "-c", "commit.gpgsign=false", *args],
        capture_output=True,
        check=True,
    )
    return proc.stdout


def _write(repo, rel, content):
    path = os.path.join(repo, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "wb") as fh:
        fh.write(content)


def _commit(repo):
    _git(repo, "add", "-A", "-f")
    _git(repo, "commit", "-q", "--allow-empty", "-m", "c")
    return _git(repo, "rev-parse", "HEAD").decode().strip()


def _repo(tmp_path, name="repo"):
    repo = str(tmp_path / name)
    os.makedirs(repo)
    _git(repo, "init", "-q")
    return repo


def _history(tmp_path):
    """Three commits (main, reviewed, before) and a HEAD after them."""
    repo = _repo(tmp_path)
    ids = {}
    _write(repo, "app.py", b"old\n")
    _write(repo, "users.py", b"same\n")
    ids["main"] = _commit(repo)
    _write(repo, "app.py", b"reviewed\n")
    ids["reviewed"] = _commit(repo)
    _write(repo, "app.py", b"before\n")
    ids["before"] = _commit(repo)
    _write(repo, "app.py", b"head\n")
    _write(repo, "added.py", b"added\n")
    _commit(repo)
    return repo, ids


def _source_file(tmp_path, name="trusted.md", content=b"trusted\n"):
    path = tmp_path / name
    path.write_bytes(content)
    return str(path)


def _all_paths(view_path):
    """Every path in every commit of the copy."""
    found = set()
    for commit in _git(view_path, "rev-list", "--all").decode().split():
        listing = _git(view_path, "ls-tree", "-r", "-z", "--name-only", commit)
        found.update(p.decode("utf-8", "surrogateescape") for p in listing.split(b"\0") if p)
    return found


def test_named_commits_open_the_old_bytes(tmp_path):
    # axis: each name opens that source commit's bytes, not another commit's
    repo, ids = _history(tmp_path)
    view = sv.build_sanitized_view(repo, named_commits=ids)
    assert view["namedCommits"] == ids
    assert _git(view["path"], "show", "main:app.py") == b"old\n"
    assert _git(view["path"], "show", "reviewed:app.py") == b"reviewed\n"
    assert _git(view["path"], "show", "before:app.py") == b"before\n"
    assert _git(view["path"], "show", "HEAD:app.py") == b"head\n"


def test_diff_before_head_lists_only_source_changes(tmp_path):
    # axis: no generated file is committed, so a tree diff shows only source changes
    repo, ids = _history(tmp_path)
    view = sv.build_sanitized_view(
        repo, named_commits=ids, diff_base=ids["before"],
        extra_files={"NOTES.md": _source_file(tmp_path)},
    )
    assert view["diffPath"] == sv.REVIEW_DIFF_FILE_NAME
    names = _git(view["path"], "diff", "--no-renames", "--name-only", "before", "HEAD")
    assert sorted(names.decode().split()) == ["added.py", "app.py"]


def test_no_stripped_path_in_any_commit(tmp_path):
    # axis: stripped files, stripped folders and submodules reach no commit of the copy
    repo = _repo(tmp_path)
    _write(repo, "app.py", b"app\n")
    _write(repo, "CLAUDE.md", b"config\n")
    _write(repo, "pkg/AGENTS.md", b"config\n")
    _write(repo, ".claude/settings.json", b"{}\n")
    _write(repo, ".claude/superheroes/core.md", b"old\n")
    first = _commit(repo)
    _git(repo, "update-index", "--add", "--cacheinfo", "160000,%s,vendored" % first)
    _git(repo, "commit", "-q", "-m", "sub")
    with_sub = _git(repo, "rev-parse", "HEAD").decode().strip()
    _write(repo, ".claude/superheroes/core.md", b"new\n")
    _git(repo, "add", "-f", ".claude/superheroes/core.md")
    _git(repo, "commit", "-q", "-m", "calibration")
    view = sv.build_sanitized_view(
        repo, named_commits={"main": first, "before": with_sub}, diff_base=with_sub
    )
    assert _all_paths(view["path"]) == {"app.py", ".claude/superheroes/core.md"}
    assert _git(view["path"], "show", "main:.claude/superheroes/core.md") == b"old\n"
    assert _git(view["path"], "status", "--porcelain", "--untracked-files=all") == b""


def test_escaping_symlink_left_out_of_named_commit(tmp_path):
    # axis: a symlink pointing outside the copy is in no named commit
    repo = _repo(tmp_path)
    _write(repo, "app.py", b"app\n")
    os.symlink("app.py", os.path.join(repo, "inside"))
    os.symlink("/etc/hosts", os.path.join(repo, "absolute"))
    os.symlink("../../outside", os.path.join(repo, "relative"))
    linked = _commit(repo)
    os.unlink(os.path.join(repo, "absolute"))
    os.unlink(os.path.join(repo, "relative"))
    _commit(repo)
    view = sv.build_sanitized_view(repo, named_commits={"reviewed": linked})
    assert _all_paths(view["path"]) == {"app.py", "inside"}


def test_named_commits_have_no_parents_and_no_remote(tmp_path):
    # axis: the copy carries no history and no remote
    repo, ids = _history(tmp_path)
    view = sv.build_sanitized_view(repo, named_commits=ids)
    lines = _git(view["path"], "rev-list", "--all", "--parents").decode().splitlines()
    assert len(lines) == 4
    assert all(len(line.split()) == 1 for line in lines)
    assert _git(view["path"], "remote") == b""
    assert _git(view["path"], "symbolic-ref", "HEAD") == b"refs/heads/change-under-review\n"


def test_invalid_named_commits_refuse(tmp_path):
    # axis: a bad id or name never reaches the copy
    repo, ids = _history(tmp_path)
    head = ids["main"]
    _git(repo, "tag", "-a", "-m", "t", "v1", head)
    bad = [
        {"main": _git(repo, "rev-parse", head + "^{tree}").decode().strip()},
        {"main": _git(repo, "rev-parse", head + ":app.py").decode().strip()},
        {"main": _git(repo, "rev-parse", "v1").decode().strip()},
        {"main": head[:12]},
        {"main": "HEAD"},
        {"main": "0" * 40},
        {"other": head},
        {},
        [("main", head)],
    ]
    for named in bad:
        with pytest.raises(sv.SanitizedViewError) as exc:
            view = sv.build_sanitized_view(repo, named_commits=named)
            sv.destroy_sanitized_view(view["path"])
        assert exc.value.detail == sv.NAMED_COMMIT_INVALID_DETAIL, named


def test_invalid_extra_files_refuse(tmp_path):
    # axis: a bad name or source never reaches the copy
    repo, _ids = _history(tmp_path)
    good = _source_file(tmp_path)
    link = str(tmp_path / "link.md")
    os.symlink(good, link)
    bad = [
        {"NOTES.md": link},
        {"sub/NOTES.md": good},
        {"..": good},
        {".": good},
        {".GIT": good},
        {sv.REVIEW_DIFF_FILE_NAME.lower(): good},
        {sv.PR_BODY_FILE_NAME: good},
        {sv.CONFIG_CHANGES_FILE_NAME: good},
        {"app.py": good},
        {"NOTES.md": str(tmp_path / "missing.md")},
        {"NOTES.md": str(tmp_path)},
        {"NOTES.md": "trusted.md"},
        {"NOTES.md": os.path.join(repo, "users.py")},
        {"NOTES.md": _source_file(tmp_path, "empty.md", b"")},
        {"NOTES.md": _source_file(tmp_path, "big.md", b"x" * (sv.EXTRA_FILE_MAX_BYTES + 1))},
    ]
    for extra in bad:
        with pytest.raises(sv.SanitizedViewError) as exc:
            sv.build_sanitized_view(repo, extra_files=extra)
        assert exc.value.detail == sv.EXTRA_FILE_INVALID_DETAIL, extra
    assert os.listdir(sv.tempfile.gettempdir()) == []


def test_without_new_arguments_nothing_changes(tmp_path):
    # axis: with neither argument the dict, the repository and the notice are as before
    repo = _repo(tmp_path)
    _write(repo, "app.py", b"app\n")
    _write(repo, "CLAUDE.md", b"config\n")
    _commit(repo)
    view = sv.build_sanitized_view(repo)
    assert set(view) == {
        "path", "strategy", "stripped", "strippedCount", "headSha", "sourceDirty",
        "buildSeconds", "bytes", "fileCount", "diffBase", "diffPath", "diffBytes",
        "diffWithheldCount", "calibrationShown", "diffLeftOut", "configDiffPath",
        "configDiffBytes", "prBodyPath", "prBodyBytes",
    }
    assert _git(view["path"], "rev-list", "--all", "--count") == b"1\n"
    assert _git(view["path"], "ls-tree", "-r", "--name-only", "HEAD") == b"app.py\n"
    text = "\x00".join(sv.sanitized_view_notice(v, mode=m) for v, m in _NOTICE_VIEWS)
    assert hashlib.sha256(text.encode("utf-8")).hexdigest() == _PINNED_NOTICE_SHA256


def test_extra_file_without_named_commits_keeps_one_commit(tmp_path):
    # axis: an extra file is written after the single commit, even under a stripped name
    repo = _repo(tmp_path)
    _write(repo, "app.py", b"app\n")
    _write(repo, "claude.md", b"untrusted\n")
    _commit(repo)
    view = sv.build_sanitized_view(repo, extra_files={"CLAUDE.md": _source_file(tmp_path)})
    assert view["extraFiles"] == ["CLAUDE.md"]
    assert "namedCommits" not in view
    with open(os.path.join(view["path"], "CLAUDE.md"), "rb") as fh:
        assert fh.read() == b"trusted\n"
    assert _all_paths(view["path"]) == {"app.py"}


def test_named_notice_names_what_is_present(tmp_path):
    # axis: the named-mode notice lists exactly the present names and drops `investigated`
    named = {"before": "c" * 40, "main": "d" * 40}
    view = dict(_FULL_VIEW, namedCommits=named, extraFiles=["CLAUDE.md"])
    for mode in ("review", "brief-check"):
        for variant in (view, dict(view, diffPath=None)):
            text = sv.sanitized_view_notice(variant, mode=mode)
            assert text.startswith("CLEANED COPY: ")
            assert "at commit %s, not" % ("a" * 40) in text
            assert "at an earlier point: main, before. `git show NAME:<path>`" in text
            assert "investigat" not in text
            assert "SANITIZED REVIEW VIEW" not in text
            assert "Stripped agent/IDE" not in text
            assert "\nLeft out of this copy: .claude (2 path(s)).\n" in text
    none_left = sv.sanitized_view_notice(dict(view, extraFiles=["CLAUDE.md"], stripped=["CLAUDE.md"]))
    assert "Left out of this copy" not in none_left


def test_named_notice_does_not_say_read_it_first():
    # axis: named mode drops "read it first" from both notice lines, and only named mode does
    named = dict(_FULL_VIEW, namedCommits={"main": "d" * 40})
    patch = "the patch at %s" % named["diffPath"]
    config = "under review is in %s" % named["configDiffPath"]
    for mode in ("review", "brief-check"):
        for view, line in ((named, patch), (dict(named, diffPath=None), config)):
            text = sv.sanitized_view_notice(view, mode=mode)
            assert line + ". " in text
            assert "read it first" not in text
            plain = sv.sanitized_view_notice(dict(view, namedCommits=None), mode=mode)
            assert line + " — read it first. " in plain


def test_status_is_clean_with_patch_and_extra_file(tmp_path):
    # axis: generated files are ignored, the index matches HEAD and no conversion dirties it
    repo = _repo(tmp_path)
    _write(repo, "crlf.txt", b"one\r\ntwo\r\n")
    _write(repo, "app.py", b"old\n")
    base = _commit(repo)
    _write(repo, ".gitattributes", b"* text\n")
    _write(repo, "app.py", b"new\n")
    _git(repo, "add", ".gitattributes", "app.py")
    _git(repo, "commit", "-q", "-m", "attributes")
    view = sv.build_sanitized_view(
        repo, named_commits={"before": base}, diff_base=base,
        extra_files={"CLAUDE.md": _source_file(tmp_path), "odd [1]*.md": _source_file(tmp_path)},
    )
    assert view["extraFiles"] == ["CLAUDE.md", "odd [1]*.md"]
    assert os.path.isfile(os.path.join(view["path"], view["diffPath"]))
    assert _git(view["path"], "status", "--porcelain", "--untracked-files=all") == b""


def test_odd_names_survive_in_a_named_commit(tmp_path):
    # axis: paths needing fast-import quoting arrive byte for byte
    repo = _repo(tmp_path)
    names = ["a b.py", 'q"uote.py', "new\nline.py", "\u00e9.py", "e\u0301-nfd.py", "back\\slash.py"]
    for name in names:
        _write(repo, name, name.encode("utf-8"))
    _git(repo, "config", "core.precomposeunicode", "false")
    first = _commit(repo)
    view = sv.build_sanitized_view(repo, named_commits={"main": first})
    assert _all_paths(view["path"]) == set(names)
    for name in names:
        assert _git(view["path"], "show", "main:" + name) == name.encode("utf-8")
    assert _git(view["path"], "status", "--porcelain", "--untracked-files=all") == b""


def test_a_large_file_reaches_a_named_commit_in_small_pieces(tmp_path, monkeypatch):
    # axis: how a tracked file gets into the copy's commits; a whole large asset held in memory
    repo = _repo(tmp_path)
    big = bytes(range(256)) * 40 + b"no newline at the end"
    _write(repo, "asset.bin", big)
    _write(repo, "empty.txt", b"")
    first = _commit(repo)
    _write(repo, "app.py", b"new\n")
    _commit(repo)
    monkeypatch.setattr(sv, "_CATFILE_READ_CHUNK", 1000)
    real_popen, pieces = sv._git_popen, []

    class Watched:
        def __init__(self, pipe):
            self.pipe = pipe

        def write(self, data):
            pieces.append(len(data))
            return self.pipe.write(data)

        def __getattr__(self, name):
            return getattr(self.pipe, name)

    def watched_popen(argv, **kwargs):
        proc = real_popen(argv, **kwargs)
        if "fast-import" in argv:
            proc.stdin = Watched(proc.stdin)
        return proc

    monkeypatch.setattr(sv, "_git_popen", watched_popen)
    view = sv.build_sanitized_view(repo, named_commits={"main": first})
    assert sum(pieces) > len(big) and max(pieces) <= 1000
    for name in ("HEAD", "main"):
        assert _git(view["path"], "show", name + ":asset.bin") == big
        assert _git(view["path"], "show", name + ":empty.txt") == b""


@pytest.mark.parametrize("fault", ["fast-import-exit", "fast-import-missing", "deadline"])
def test_named_commit_build_failure_refuses_and_removes_the_copy(tmp_path, monkeypatch, fault):
    # axis: a failure while the commits are built gives the one token and leaves no copy
    repo, ids = _history(tmp_path)
    real_popen = sv._git_popen
    clock = [0.0]

    def faulty_popen(argv, **kwargs):
        if "fast-import" in argv:
            if fault == "fast-import-missing":
                raise FileNotFoundError("git")
            if fault == "fast-import-exit":
                argv = argv + ["--no-such-option"]
            else:
                clock[0] = sv.SANITIZED_VIEW_EXPORT_TIMEOUT_SECONDS + 1.0
        return real_popen(argv, **kwargs)

    monkeypatch.setattr(sv, "_git_popen", faulty_popen)
    monkeypatch.setattr(sv.time, "monotonic", lambda: clock[0])
    with pytest.raises(sv.SanitizedViewError) as exc:
        sv.build_sanitized_view(repo, named_commits=ids)
    assert exc.value.detail == sv.NAMED_COMMIT_FAILED_DETAIL
    assert os.listdir(sv.tempfile.gettempdir()) == []
