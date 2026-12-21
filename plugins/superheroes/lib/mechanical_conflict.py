#!/usr/bin/env python3
"""Mechanical files: bring a pull request current when every conflicting file is one a machine reproduces.

A project declares, in calibration item 24 (``mechanicalFiles``), the files whose correct content a
command reproduces: each entry is ``{"pattern", "rule", "command"}``. ``pattern`` is an ``fnmatch`` glob over
repo-relative paths (a star crosses a slash, as in the size-exclude globs). ``rule`` is ``generator`` (the
file is rewritten from its sources, so the command starts from git's own conflicted automatic merge of it)
or ``ledger`` (the file is an append-only record, so the command starts from the base's version and adds
this pull request's lines). ``command`` is one line, split with ``shlex.split`` and run without a shell.

The resolver (``resolve``) merges the base into a pristine checkout of the pull request head and commits one
merge commit, only when every file that conflicts matches a declared entry. One undeclared conflicting file
refuses the whole resolution before the merge starts. After the commands run, the staged tree may differ
from git's own automatic merge tree only in declared paths; anything else, a failed or timed-out command or
a path still unmerged refuses, aborts the merge and commits nothing. It never pushes and never runs a shell.

CLI (each prints one JSON object; exit 0 committed / entries, 1 refused, 2 usage error)::

    mechanical_conflict.py resolve --worktree DIR --head SHA --base SHA --declarations-from DIR [--timeout S]
    mechanical_conflict.py entries --cwd DIR

Stdlib and sibling lib modules only.
"""
import argparse
import fnmatch
import json
import os
import re
import select
import shlex
import signal
import subprocess
import sys
import threading
import time

_LIB_DIR = os.path.dirname(os.path.abspath(__file__))
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)

import core_md  # noqa: E402
import project_config  # noqa: E402
import returning_review  # noqa: E402

RULE_GENERATOR = project_config.MECHANICAL_RULE_GENERATOR
RULE_LEDGER = project_config.MECHANICAL_RULE_LEDGER
RULES = project_config.MECHANICAL_RULES
# where each rule's replay starts: the base side's version (a ledger) or git's own conflicted merge text (a generator).
# Every rule validation accepts must have an entry here; a rule without one refuses the replay rather than falling back
# to either behaviour (a test checks the keys equal RULES)
SEED_BASE = "base"
SEED_CONFLICTED = "conflicted"
SEED_FROM = {RULE_LEDGER: SEED_BASE, RULE_GENERATOR: SEED_CONFLICTED}

REASON_NONE_DECLARED = "none-declared"
REASON_DECLARATION_MALFORMED = "declaration-malformed"
REASON_DECLARATION_UNREADABLE = "declaration-unreadable"
REASON_UNDECLARED_FILES = "undeclared-files"
REASON_WORKTREE_NOT_PRISTINE = "worktree-not-pristine"
REASON_NO_CONFLICT = "no-conflict"
REASON_GIT_FAILED = "git-failed"
REASON_CONFLICTS_DIFFER = "conflicts-differ"
REASON_COMMAND_FAILED = "command-failed"
REASON_UNDECLARED_CHANGES = "undeclared-changes"
REASON_UNRESOLVED = "unresolved"
REASONS = (
    REASON_NONE_DECLARED, REASON_DECLARATION_MALFORMED, REASON_DECLARATION_UNREADABLE,
    REASON_UNDECLARED_FILES, REASON_WORKTREE_NOT_PRISTINE, REASON_NO_CONFLICT, REASON_GIT_FAILED,
    REASON_CONFLICTS_DIFFER, REASON_COMMAND_FAILED, REASON_UNDECLARED_CHANGES, REASON_UNRESOLVED,
)

OUTCOME_COMMITTED = "committed"
OUTCOME_REFUSED = "refused"

_FULL_SHA = re.compile(r"[0-9a-f]{40}")
# the state files git keeps while an operation is in progress; an empty status does not rule one out
# (``sequencer`` holds a multi-commit cherry-pick or revert that is paused, even with no *_HEAD file left)
_OPERATION_MARKERS = (
    "MERGE_HEAD", "CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer", "rebase-merge", "rebase-apply")
_OUTPUT_TAIL = 2000


def read_entries(cwd, root=None):
    """The declared mechanical files as ``{"entries", "reason", "detail"}``. Never raises, never writes.
    ``none-declared`` (no core calibration, the key absent, or ``[]``), ``declaration-malformed`` (a stored
    value item 24 refuses, a stored null included) and ``declaration-unreadable`` (a core.md that cannot be
    parsed, names a key twice, or a read that failed) all carry no entries."""
    def answer(entries, reason=None, detail=None):
        return {"entries": entries, "reason": reason, "detail": detail}

    try:
        # the strict reader, never the display read: a core.md that cannot be parsed, or that names
        # the key twice, reads unreadable here instead of an unset row, and a stored null is present
        got = core_md.read_project_config_value(cwd, project_config.MECHANICAL_FILES_SLUG, root)
        if got["reason"] == core_md.PROJECT_CONFIG_REASON_CORE_ABSENT:
            return answer([], REASON_NONE_DECLARED)
        if got["reason"] is not None:
            return answer([], REASON_DECLARATION_UNREADABLE, got["detail"] or got["reason"])
        if not got["present"]:
            return answer([], REASON_NONE_DECLARED)
        raw = got["value"]
        if raw == []:
            return answer([], REASON_NONE_DECLARED)
        item = project_config._item_by_slug(project_config.MECHANICAL_FILES_SLUG)
        invalid = project_config.validate_item_value(item, raw)
        if invalid is not None:
            return answer([], REASON_DECLARATION_MALFORMED, invalid)
        return answer([dict(entry) for entry in raw])
    except Exception as exc:
        return answer([], REASON_DECLARATION_UNREADABLE, "%s: %s" % (type(exc).__name__, exc))


def _match_index(path, entries):
    # git names paths repo-relative with "/" separators; a backslash is part of a POSIX file name, so the path
    # is matched exactly as git wrote it, never rewritten into a directory separator
    for index, entry in enumerate(entries):
        if fnmatch.fnmatchcase(path, entry["pattern"]):
            return index
    return None


def match(path, entries):
    """The first entry whose pattern matches the repo-relative ``path``, else None."""
    index = _match_index(path, entries)
    return None if index is None else entries[index]


def plan(paths, entries):
    """Whether every path in ``paths`` is declared: ``{"ok", "reason", "undeclared", "entries"}``, where
    ``entries`` are the distinct matched entries in declaration order."""
    undeclared = set()
    used = set()
    for path in paths:
        index = _match_index(path, entries)
        if index is None:
            undeclared.add(path)
        else:
            used.add(index)
    # axis: E-plan-all one undeclared path refuses the whole plan, whatever else is declared — see bite-proof record i2704_mechanical_conflict
    ok = not undeclared
    return {
        "ok": ok,
        "reason": None if ok else REASON_UNDECLARED_FILES,
        "undeclared": sorted(undeclared),
        "entries": [dict(entries[i]) for i in sorted(used)],
    }


def merge_conflicts(run, ours, theirs):
    """``{"tree", "conflicts"}`` of git's automatic merge of ``theirs`` into ``ours`` (``merge-tree``), or None
    when git cannot answer (an exit other than 0 and 1, a malformed tree id, or a conflicted merge that names no
    path)."""
    code, text = run(["merge-tree", "--write-tree", "--name-only", "-z", ours, theirs])
    if code not in (0, 1):
        return None
    fields = text.split("\0")
    tree = fields[0].strip()
    if not returning_review._is_sha(tree):
        return None
    conflicts = set()
    for name in fields[1:]:
        if name == "":
            break
        conflicts.add(name)
    if code == 1 and not conflicts:
        return None
    return {"tree": tree, "conflicts": sorted(conflicts)}


def _tail(text):
    return text[-_OUTPUT_TAIL:]


def _unsafe_path(path):
    return os.path.isabs(path) or ".." in path.split("/")


def _kill_group(pgid):
    try:
        os.killpg(pgid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        pass


def _leader_exited(proc, timeout):
    """Wait up to ``timeout`` seconds for the group leader to exit WITHOUT reaping it, True once it has exited.

    An unreaped leader keeps its pid, and so the group id, out of the kernel's hands, so a group signal sent
    afterwards reaches only this command's group. Linux answers through ``waitid`` with ``WNOWAIT``, macOS and
    the BSDs through a kqueue exit event; a platform with neither falls back to ``Popen.wait``, which reaps."""
    deadline = time.monotonic() + timeout
    if hasattr(os, "waitid") and hasattr(os, "WNOWAIT"):
        while os.waitid(os.P_PID, proc.pid, os.WEXITED | os.WNOHANG | os.WNOWAIT) is None:
            if time.monotonic() >= deadline:
                return False
            time.sleep(0.05)
        return True
    if hasattr(select, "kqueue"):
        queue = select.kqueue()
        try:
            event = select.kevent(proc.pid, filter=select.KQ_FILTER_PROC,
                                  flags=select.KQ_EV_ADD | select.KQ_EV_ONESHOT, fflags=select.KQ_NOTE_EXIT)
            try:
                queue.control([event], 0, 0)
            except ProcessLookupError:
                return True  # already exited (a zombie the kqueue will not watch), still unreaped
            while not queue.control(None, 1, min(max(deadline - time.monotonic(), 0), 0.25)):
                if time.monotonic() >= deadline:
                    return False
            return True
        finally:
            queue.close()
    try:
        proc.wait(timeout=timeout)
    except subprocess.TimeoutExpired:
        return False
    return True


def _run_command(worktree, command, timeout):
    """``None`` when the command ran and exited 0, else the failure detail.

    The command runs as the leader of its own process group. It has finished when the leader has exited AND
    its captured output has closed, so a worker that still holds the output is waited for within the same
    budget, never cut short. A group still running when the budget runs out (a hung leader, or a worker still
    holding the output) is killed before this returns, and so is the group when the wait is interrupted (a
    Ctrl-C above all, from the moment the command starts), and so is any member that let go of the output and
    kept running after a finished recipe: a recipe can never write into the checkout after the resolver has
    gone on. The leader is reaped only after the last group signal, so the group id cannot have passed to
    another process when the signal is sent."""
    try:
        argv = shlex.split(command)
        if not argv:
            return "%s: no command" % command
        proc = subprocess.Popen(
            argv, cwd=worktree, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    except (OSError, ValueError) as exc:
        return "%s: %s: %s" % (command, type(exc).__name__, exc)
    chunks = []
    readers = []

    def output():
        return _tail(((chunks[0] if chunks else b"") or b"").decode("utf-8", "replace"))

    def stop():
        # signal first, reap after: the unreaped leader keeps the group id reserved, so the kill reaches only
        # this command's group
        _kill_group(proc.pid)
        proc.wait()
        for reader in readers:
            reader.join(5)

    try:
        deadline = time.monotonic() + timeout
        reader = threading.Thread(target=lambda: chunks.append(proc.stdout.read()), daemon=True)
        readers.append(reader)
        reader.start()
        if not _leader_exited(proc, max(deadline - time.monotonic(), 0)):
            # axis: E-res-timeout-group a group still running when the budget runs out is killed before the resolver goes on, so a worker cannot write after it returns — see bite-proof record i2704_mechanical_conflict
            stop()
            return "%s: timed out after %s seconds\n%s" % (command, timeout, output())
        reader.join(max(deadline - time.monotonic(), 0))
        if reader.is_alive():
            stop()
            return "%s: timed out after %s seconds with a process still holding its output\n%s" % (
                command, timeout, output())
        # the recipe is finished (leader exited, output closed); a member that let go of the output and is
        # still running is not part of the result, so it is stopped before the resolver stages the files
        # axis: E-res-signal-order the last group signal is sent before the leader is reaped — see bite-proof record i2704_mechanical_conflict
        stop()
    except BaseException:
        # axis: E-res-interrupt an interrupted wait (Ctrl-C) stops the command's group before the interruption goes on — see bite-proof record i2704_mechanical_conflict
        stop()
        raise
    # axis: E-res-cmdfail a command that exits non-zero refuses, whatever it wrote — see bite-proof record i2704_mechanical_conflict
    if proc.returncode != 0:
        return "%s: exit %s\n%s" % (command, proc.returncode, output())
    return None


def seed_and_run(run, worktree, paths, entries, base_side, conflicted_tree, timeout):
    """The replay core: seed each path in ``paths`` from its side, then run each matched entry's command once.

    A ledger path is seeded with the version at ``base_side`` and a generator path with the version in
    ``conflicted_tree`` (removed when the source does not hold it). Then each entry that ``plan`` matches runs its
    command, in declaration order. A matched rule with no entry in ``SEED_FROM`` refuses ``declaration-malformed``
    before anything is seeded. ``{"ok", "reason": None|"declaration-malformed"|"git-failed"|"command-failed",
    "detail"}``."""
    def failed(reason, detail):
        return {"ok": False, "reason": reason, "detail": detail}

    for path in sorted(paths):
        entry = match(path, entries)
        # axis: E-res-rule-seed a rule with no replay decision refuses before anything is seeded, never replayed as another rule — see bite-proof record i2704_mechanical_conflict
        if entry is not None and entry["rule"] not in SEED_FROM:
            return failed(REASON_DECLARATION_MALFORMED, "%s: rule %r has no replay decision" % (path, entry["rule"]))
    for path in sorted(paths):
        entry = match(path, entries)
        if entry is None or _unsafe_path(path):
            return failed(REASON_GIT_FAILED, "%s: no declared entry or not a repo-relative path" % path)
        # axis: E-res-ledger-base a ledger path is seeded with the base's version, a generator path with git's conflicted merge text — see bite-proof record i2704_mechanical_conflict
        source = base_side if SEED_FROM[entry["rule"]] == SEED_BASE else conflicted_tree
        code, _ = run(["cat-file", "-e", "%s:%s" % (source, path)])
        if code == 0:
            code, _ = run(["checkout", source, "--", path])
            if code != 0:
                return failed(REASON_GIT_FAILED, "%s: checkout from %s exited %s" % (path, source, code))
        elif code in (1, 128):
            code, _ = run(["rm", "-q", "-f", "--ignore-unmatch", "--", path])
            if code != 0:
                return failed(REASON_GIT_FAILED, "%s: rm exited %s" % (path, code))
            leftover = os.path.join(worktree, *path.split("/"))
            if os.path.lexists(leftover):
                try:
                    os.remove(leftover)
                except OSError as exc:
                    return failed(REASON_GIT_FAILED, "%s: could not remove: %s" % (path, exc))
        else:
            return failed(REASON_GIT_FAILED, "%s: cat-file exited %s" % (path, code))
    for entry in plan(paths, entries)["entries"]:
        detail = _run_command(worktree, entry["command"], timeout)
        if detail is not None:
            return failed(REASON_COMMAND_FAILED, detail)
    return {"ok": True, "reason": None, "detail": None}


def _lines(text):
    return sorted({name for name in text.split("\0") if name})


def _ignored_in_the_way(run, worktree, head, merged_tree, conflicts):
    """The paths the merge (or a seeding checkout) could write over on disk although the pull request head does
    not track them, sorted, or None when git cannot answer. ``status --porcelain`` never lists an ignored file, so
    after an empty status anything untracked at a path the merge writes is an ignored local file git's merge
    would overwrite without asking: one at the written path itself, or a file where the path needs a directory.
    The written paths are read from git's own merge result (``merged_tree``, the ``merge-tree`` answer), so a path
    git creates by combining the branches (a directory rename carrying a base-side file) counts, and a path the
    pull request deleted that the base left alone does not. Every conflicted path counts too, since seeding writes
    or removes each one: a name left only in the unmerged index (the source of a file the two sides renamed
    apart) is in neither tree."""
    code, text = run(["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none", head, merged_tree])
    if code != 0:
        return None
    # axis: E-res-ignored-conflict an ignored local file at a conflicted path neither tree holds refuses, never removed by seeding — see bite-proof record i2704_mechanical_conflict
    incoming = sorted(set(_lines(text)) | set(conflicts))
    code, text = run(["ls-files", "-z"])
    if code != 0:
        return None
    tracked = set(_lines(text))
    blocked = set()
    for path in incoming:
        parts = path.split("/")
        for depth in range(1, len(parts) + 1):
            rel = "/".join(parts[:depth])
            if rel in tracked:
                continue
            full = os.path.join(worktree, *parts[:depth])
            leaf = depth == len(parts)
            if os.path.lexists(full) and (leaf or os.path.islink(full) or not os.path.isdir(full)):
                blocked.add(rel)
                break
    return sorted(blocked)


def resolve(worktree, head, base, declarations_from, timeout=600, git=None):
    """Merge ``base`` into the pull request ``head`` checked out at ``worktree`` and commit one merge commit,
    when every conflicting file is declared. Result keys: ``ok``, ``outcome`` (``committed`` or ``refused``),
    ``reason``, ``detail``, ``undeclared``, ``conflicts``, ``commit``, ``aborted``. Never pushes."""
    result = {"ok": False, "outcome": OUTCOME_REFUSED, "reason": None, "detail": None, "undeclared": [],
              "conflicts": [], "commit": None, "aborted": False}

    def refuse(reason, detail=None):
        result["reason"] = reason
        result["detail"] = detail
        return result

    read = read_entries(declarations_from)
    if read["reason"] is not None:
        return refuse(read["reason"], read["detail"])
    entries = read["entries"]

    # axis: E-res-pristine the resolver starts only from a clean checkout of the pull request head — see bite-proof record i2704_mechanical_conflict
    for name, value in (("head", head), ("base", base)):
        if not isinstance(value, str) or _FULL_SHA.fullmatch(value) is None:
            return refuse(REASON_WORKTREE_NOT_PRISTINE, "%s is not a full 40-hex sha" % name)
    run = git if git is not None else returning_review.production_git(worktree)
    code, text = run(["rev-parse", "HEAD"])
    if code != 0 or text.strip() != head:
        return refuse(REASON_WORKTREE_NOT_PRISTINE, "HEAD is not %s (rev-parse exit %s)" % (head, code))
    # axis: E-res-operation a merge, cherry-pick, revert or rebase already in progress refuses, so the resolver never aborts an operation it did not start — see bite-proof record i2704_mechanical_conflict
    for marker in _OPERATION_MARKERS:
        code, text = run(["rev-parse", "--git-path", marker])
        if code != 0:
            return refuse(REASON_GIT_FAILED, "rev-parse --git-path %s exited %s" % (marker, code))
        if os.path.lexists(os.path.join(worktree, text.strip())):
            return refuse(REASON_WORKTREE_NOT_PRISTINE, "a git operation is already in progress (%s)" % marker)
    code, text = run(["status", "--porcelain", "--untracked-files=all", "--ignore-submodules=none"])
    if code != 0 or text != "":
        return refuse(REASON_WORKTREE_NOT_PRISTINE, "git status is not empty (exit %s)" % code)
    merged = merge_conflicts(run, head, base)
    if merged is None:
        return refuse(REASON_GIT_FAILED, "merge-tree could not be read")
    conflicts = merged["conflicts"]
    tree = merged["tree"]
    in_the_way = _ignored_in_the_way(run, worktree, head, tree, conflicts)
    if in_the_way is None:
        return refuse(REASON_GIT_FAILED, "the paths the merge writes could not be read")
    # axis: E-res-ignored an ignored local file at a path the merge writes refuses before the merge, never overwritten — see bite-proof record i2704_mechanical_conflict
    if in_the_way:
        return refuse(REASON_WORKTREE_NOT_PRISTINE,
                      "ignored local files the merge would overwrite: %s" % ", ".join(in_the_way))
    result["conflicts"] = conflicts
    if not conflicts:
        return refuse(REASON_NO_CONFLICT, "the merge is clean; a plain bring-current needs no recipe")

    planned = plan(conflicts, entries)
    # axis: E-res-before-merge a conflict that is not wholly declared refuses before the merge starts — see bite-proof record i2704_mechanical_conflict
    if not planned["ok"]:
        result["undeclared"] = planned["undeclared"]
        return refuse(REASON_UNDECLARED_FILES, "not declared: %s" % ", ".join(planned["undeclared"]))

    def abort(reason, detail):
        # the untracked files present now are what the replay left: the worktree held none at the start; read
        # them before the abort, so a file that appears later (the owner's own, say) is never removed below
        listed, text = run(["ls-files", "--others", "--exclude-standard", "--directory", "-z"])
        leftovers = _lines(text) if listed == 0 else None
        code, _ = run(["merge", "--abort"])
        if code != 0:
            # a seeded path a command then changed (or half wrote) is a worktree change the index does not hold,
            # which "merge --abort" will not overwrite; staging it first makes the index hold it, so the abort can reset
            # it (the worktree was pristine at the start, so nothing but this merge's work is staged)
            run(["add", "-A"])
            code, _ = run(["merge", "--abort"])
        if code != 0:
            return refuse(reason, "%s (merge --abort exited %s)" % (detail, code))
        # "merge --abort" resets tracked paths only; a file the replay created is untracked, so the files read
        # before the abort are removed, and only those (ignored files are kept: -x is never passed, so nothing the
        # owner's ignore rules cover is touched)
        result["aborted"] = True
        if leftovers is None:
            return refuse(reason, "%s (the replay's untracked files could not be read, ls-files exited %s, so none "
                                  "was removed)" % (detail, listed))
        # axis: E-res-abort-clean a successful abort leaves no file the replay created — see bite-proof record i2704_mechanical_conflict
        if leftovers:
            # axis: E-res-abort-scope the cleanup removes only what was there before the abort, never a file that appeared after — see bite-proof record i2704_mechanical_conflict
            # the runner reads every pathspec literally (GIT_LITERAL_PATHSPECS), so a listed name is never a pattern
            code, _ = run(["clean", "-fdq", "--"] + leftovers)
            if code != 0:
                return refuse(reason, "%s (clean after the abort exited %s)" % (detail, code))
        return refuse(reason, detail)

    code, _ = run(["-c", "rerere.enabled=false", "merge", "--no-ff", "--no-commit", base])
    if code == 0:
        return abort(REASON_CONFLICTS_DIFFER, "the merge did not conflict, though merge-tree said it would")
    if code != 1:
        # axis: E-res-merge-start a merge git refused to start is never aborted: the state it left (another session's
        # merge started after the preflight, say) is not the resolver's — see bite-proof record i2704_mechanical_conflict
        return refuse(REASON_GIT_FAILED, "merge exited %s; nothing was aborted, since the resolver may not own any merge "
                                         "state now in place" % code)
    code, text = run(["diff", "--name-only", "--diff-filter=U", "-z", "--ignore-submodules=none"])
    if code != 0:
        return abort(REASON_GIT_FAILED, "diff of the unmerged paths exited %s" % code)
    if _lines(text) != conflicts:
        return abort(REASON_CONFLICTS_DIFFER,
                     "unmerged %s, merge-tree %s" % (", ".join(_lines(text)), ", ".join(conflicts)))

    replayed = seed_and_run(run, worktree, conflicts, entries, base, tree, timeout)
    if not replayed["ok"]:
        return abort(replayed["reason"], replayed["detail"])

    code, _ = run(["add", "-A"])
    if code != 0:
        return abort(REASON_GIT_FAILED, "add -A exited %s" % code)
    code, text = run(["write-tree"])
    staged = text.strip()
    if code != 0 or not returning_review._is_sha(staged):
        return abort(REASON_UNRESOLVED, "a path is still unmerged (write-tree exited %s)" % code)
    # axis: E-res-submodules the path inventories pin submodule visibility, so a local ignore setting cannot hide an undeclared pointer change — see bite-proof record i2704_mechanical_conflict
    code, text = run(["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none", tree, staged])
    if code != 0:
        return abort(REASON_GIT_FAILED, "diff of the staged tree exited %s" % code)
    changed = _lines(text)
    # axis: E-res-delta the staged tree differs from git's automatic merge only in declared paths — see bite-proof record i2704_mechanical_conflict
    stray = sorted(path for path in changed if match(path, entries) is None)
    if stray:
        result["undeclared"] = stray
        return abort(REASON_UNDECLARED_CHANGES, "changed outside the declared files: %s" % ", ".join(stray))

    code, _ = run(["commit", "--no-edit", "-q"])
    if code != 0:
        return abort(REASON_GIT_FAILED, "commit exited %s" % code)
    code, text = run(["rev-parse", "HEAD"])
    if code != 0 or not returning_review._is_sha(text.strip()):
        return refuse(REASON_GIT_FAILED, "the commit was made but HEAD could not be read")
    result.update({"ok": True, "outcome": OUTCOME_COMMITTED, "commit": text.strip()})
    return result


def _emit(payload):
    sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")


def main(argv):
    parser = argparse.ArgumentParser(description="Resolve conflicts in declared mechanical files")
    sub = parser.add_subparsers(dest="cmd", required=True)
    res = sub.add_parser("resolve")
    res.add_argument("--worktree", required=True)
    res.add_argument("--head", required=True)
    res.add_argument("--base", required=True)
    res.add_argument("--declarations-from", required=True, dest="declarations_from")
    res.add_argument("--timeout", type=int, default=600)
    ent = sub.add_parser("entries")
    ent.add_argument("--cwd", required=True)
    args = parser.parse_args(argv[1:])
    if args.cmd == "entries":
        _emit(read_entries(args.cwd))
        return 0
    result = resolve(args.worktree, args.head, args.base, args.declarations_from, timeout=args.timeout)
    _emit(result)
    return 0 if result["outcome"] == OUTCOME_COMMITTED else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
