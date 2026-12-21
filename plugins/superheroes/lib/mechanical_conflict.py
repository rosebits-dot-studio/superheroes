#!/usr/bin/env python3
"""Mechanical files: bring a pull request current when every conflicting file is one a machine reproduces.

A project declares, in calibration item 24 (``mechanicalFiles``), the files whose correct content a
command reproduces: each entry is ``{"pattern", "rule", "command"}``. ``pattern`` is an ``fnmatch`` glob over
repo-relative paths (a star crosses a slash, as in the size-exclude globs). ``rule`` is ``generator`` (the
file is rewritten from its sources, so the command starts from git's own conflicted automatic merge of it)
or ``ledger`` (the file is an append-only record, so the command starts from the base's version and adds
this pull request's lines). ``command`` is one line, split with ``shlex.split`` and run without a shell.

The resolver (``resolve``) merges the base into the pull request head in a scratch worktree of its own and
commits one merge commit there, only when every file that conflicts matches a declared entry, and never writes
the caller's checkout. One undeclared conflicting file refuses the whole resolution before any scratch worktree
is made. After the commands run, the staged tree may differ from git's own automatic merge tree only in
declared paths; anything else, a failed or timed-out command, a command that left a process running, a
conflicted path left as it was seeded or still holding a conflict-marker line, or a path still unmerged
refuses and commits nothing. It never pushes and never runs a shell.

CLI (each prints one JSON object; exit 0 committed / entries, 1 refused, 2 usage error)::

    mechanical_conflict.py resolve --repo DIR --head SHA --base SHA --declarations-from DIR [--timeout S]
    mechanical_conflict.py entries --cwd DIR

Stdlib and sibling lib modules only.
"""
import argparse
import contextlib
import fnmatch
import json
import os
import re
import select
import shlex
import signal
import subprocess
import sys
import tempfile
import threading
import time

_LIB_DIR = os.path.dirname(os.path.abspath(__file__))
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)

import core_md  # noqa: E402
import git_routing  # noqa: E402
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
REASON_INPUT_INVALID = "input-invalid"
REASON_NO_CONFLICT = "no-conflict"
REASON_GIT_FAILED = "git-failed"
REASON_CONFLICTS_DIFFER = "conflicts-differ"
REASON_COMMAND_FAILED = "command-failed"
REASON_UNDECLARED_CHANGES = "undeclared-changes"
REASON_UNRESOLVED = "unresolved"
REASONS = (
    REASON_NONE_DECLARED, REASON_DECLARATION_MALFORMED, REASON_DECLARATION_UNREADABLE,
    REASON_UNDECLARED_FILES, REASON_INPUT_INVALID, REASON_NO_CONFLICT, REASON_GIT_FAILED,
    REASON_CONFLICTS_DIFFER, REASON_COMMAND_FAILED, REASON_UNDECLARED_CHANGES, REASON_UNRESOLVED,
)

OUTCOME_COMMITTED = "committed"
OUTCOME_REFUSED = "refused"

_FULL_SHA = re.compile(r"[0-9a-f]{40}")
# git's conflict-block lines, at git's default width and at the path's conflict-marker-size; the middle ``=======``
# counts only beside one of these, so a setext underline passes
_MARKER_CHARS = (b"<", b"|", b">")
_MARKER_WIDTH = 7
_UNSET_ATTRS = ("unspecified", "unset")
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
    the BSDs through a kqueue exit event; a platform with neither falls back to ``Popen.wait``, which reaps.
    There no listing holds the leader, so every command refuses "could not tell": the intended fail-closed answer."""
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


def _read_proc():
    """``(pid, state, pgrp)`` per process in ``/proc`` (fields after the LAST ``)`` of stat), None if unreadable."""
    try:
        rows = []
        for name in os.listdir("/proc"):
            if not name.isdigit():
                continue
            try:
                with open("/proc/%s/stat" % name, "rb") as fh:
                    text = fh.read().decode("utf-8", "replace")
            except OSError:
                continue  # the process ended mid-scan
            fields = text[text.rindex(")") + 1:].split()
            rows.append((int(name), fields[0], int(fields[2])))
        return rows
    except (OSError, ValueError, IndexError):
        return None


def _read_ps():
    """``(pid, state, pgrp)`` per process ``ps`` lists (no shell), None when ``ps`` cannot answer."""
    try:
        proc = subprocess.run(["ps", "-A", "-o", "pid=", "-o", "pgid=", "-o", "stat="], capture_output=True,
                              text=True, timeout=5)
        rows = [line.split() for line in proc.stdout.splitlines() if line.strip()]
        return [(int(f[0]), f[2][:1], int(f[1])) for f in rows] if proc.returncode == 0 else None
    except (OSError, subprocess.SubprocessError, ValueError, IndexError):
        return None


def _proc_is_ours():
    """Whether ``/proc`` (when there is one) is this process's own pid namespace's: ``/proc/self`` names this pid."""
    if not os.path.isdir("/proc"):
        return True
    try:
        return os.readlink("/proc/self") == str(os.getpid())
    except OSError:
        return False


def _group_survivors(pgid, leader):
    """Sorted non-zombie pids but ``leader`` in group ``pgid``; None when no listing is trusted (one that does not hold the
    unreaped ``leader`` as the leader of its own group, as ``start_new_session`` made it, is not this process's own)."""
    # axis: E-res-own-listing a /proc that is not this pid namespace's own (ps reads it too) is not trusted at all — see bite-proof record i2704_mechanical_conflict
    if not _proc_is_ours():
        return None
    for read in (_read_proc, _read_ps):
        rows = read()
        # axis: E-res-own-listing a listing is trusted only when it holds the leader leading its own group, so another pid namespace (a colliding pid included) is not read as "no survivors" — see bite-proof record i2704_mechanical_conflict
        if rows is not None and any(row[0] == leader and row[2] == leader for row in rows):
            return sorted(pid for pid, state, pgrp in rows if pgrp == pgid and pid != leader and state != "Z")
    return None


def _run_command(worktree, command, timeout):
    """``None`` when the command ran and exited 0, else the failure detail.

    The command runs as the leader of its own process group and has finished when the leader has exited AND its
    output has closed (a worker holding the output is waited for within the same budget). A group still running at
    the deadline, or when the wait is interrupted (Ctrl-C), is killed before this returns. A member still running
    after the leader exited is a failure (so is a check that cannot tell): the group is stopped and the command
    refuses. A clean finish sends no signal. The leader is reaped only after any group signal."""
    try:
        argv = shlex.split(command)
        if not argv:
            return "%s: no command" % command
        # axis: E-res-routing a recipe runs with git's routing variables cleared, so a git call in it reaches the scratch worktree and never the caller's index or checkout — see bite-proof record i2704_mechanical_conflict
        env = {k: v for k, v in os.environ.items() if k not in git_routing.GIT_ROUTING_VARS}
        proc = subprocess.Popen(
            argv, cwd=worktree, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
    except (OSError, ValueError) as exc:
        return "%s: %s: %s" % (command, type(exc).__name__, exc)
    chunks = []
    readers = []

    def output():
        return _tail(((chunks[0] if chunks else b"") or b"").decode("utf-8", "replace"))

    def stop(signal_group=True):
        # signal first, reap after: the unreaped leader keeps the group id reserved, so the kill reaches only
        # this command's group; a clean finish passes False: no signal
        # axis: E-res-signal-order a group signal is sent before the leader is reaped — see bite-proof record i2704_mechanical_conflict
        if signal_group:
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
        survivors = _group_survivors(proc.pid, proc.pid)
        if survivors is None:
            stop()
            return "%s: could not tell whether it left a process running" % command
        # axis: E-res-straggler a recipe process still running after the leader exited refuses and is stopped — see bite-proof record i2704_mechanical_conflict
        if survivors:
            stop()
            return "%s: exited but left a process running (pid %s)" % (command, ", ".join(map(str, survivors)))
    except BaseException:
        # axis: E-res-interrupt an interrupted wait (Ctrl-C) stops the command's group before the interruption goes on — see bite-proof record i2704_mechanical_conflict
        stop()
        raise
    stop(signal_group=False)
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
    "detail"}``. After the commands (all exited 0), a path that still holds exactly what it was seeded with (or is
    still absent when its seed was absent), or that exists and holds a conflict-marker line (``_holds_marker``),
    refuses ``command-failed``. The head-coverage replay calls this function too, so both runs get both checks."""
    def failed(reason, detail):
        return {"ok": False, "reason": reason, "detail": detail}

    seeds = {}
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
        try:
            seeds[path] = _read_bytes(worktree, path)
        except OSError as exc:
            return failed(REASON_GIT_FAILED, "%s: the seed could not be read: %s" % (path, exc))
    # axis: E-res-markers the marker rule is read when git's seed is in place, before any command can rewrite the attributes — see bite-proof record i2704_mechanical_conflict
    seeded = {path: _marker_rule(run, path) for path in paths}
    for entry in plan(paths, entries)["entries"]:
        detail = _run_command(worktree, entry["command"], timeout)
        if detail is not None:
            return failed(REASON_COMMAND_FAILED, detail)
    for path in sorted(paths):
        try:
            data = _read_bytes(worktree, path)
        except OSError as exc:
            return failed(REASON_COMMAND_FAILED, "%s: could not be read after the declared commands ran: %s" % (path, exc))
        # axis: E-res-seed-unchanged a path a command left exactly as it was seeded refuses, so git's conflict block (or the base's side) is never committed — see bite-proof record i2704_mechanical_conflict
        if data == seeds[path]:
            return failed(REASON_COMMAND_FAILED, "%s: the declared commands left it as it was seeded" % path)
        if data is None:
            continue
        rules = (seeded[path], _marker_rule(run, path))  # the rule git seeded with and the one git stages with
        failure = next((rule[2] for rule in rules if rule[0] is None), None)
        if failure is not None:
            return failed(REASON_COMMAND_FAILED, failure)
        texts = [_as_text(data, rule[1]) for rule in rules]
        if None in texts:
            return failed(REASON_COMMAND_FAILED, "%s: not readable in its working-tree-encoding" % path)
        # axis: E-res-markers a path that holds a git conflict-marker line, read in the seeded and the final encoding at the seeded and the final width, after the commands ran refuses — see bite-proof record i2704_mechanical_conflict
        if any(_holds_marker(text, rule[0]) for text in texts for rule in rules):
            return failed(REASON_COMMAND_FAILED, "%s: holds a git conflict-marker line after the declared commands ran" % path)
    return {"ok": True, "reason": None, "detail": None}


def _read_bytes(worktree, path):
    """The bytes of ``path`` under ``worktree``, None when nothing is there; an OSError (a directory) goes up."""
    full = os.path.join(worktree, *path.split("/"))
    if not os.path.lexists(full):
        return None
    with open(full, "rb") as fh:
        return fh.read()


def _marker_rule(run, path):
    """``(width, encoding, None)``: the conflict-marker width git uses for ``path`` (its ``conflict-marker-size``, else
    7) and its ``working-tree-encoding`` (None when unset), or ``(None, None, detail)`` when git cannot say."""
    code, text = run(["check-attr", "-z", "conflict-marker-size", "working-tree-encoding", "--", path])
    fields = text.split("\0")
    attrs = dict(zip(fields[1::3], fields[2::3]))
    if code != 0 or set(attrs) != {"conflict-marker-size", "working-tree-encoding"}:
        return None, None, "%s: check-attr exited %s" % (path, code)
    encoding = attrs["working-tree-encoding"]
    encoding = None if encoding in _UNSET_ATTRS or encoding == "set" else encoding
    size = attrs["conflict-marker-size"]
    if size in _UNSET_ATTRS or size == "set":
        return _MARKER_WIDTH, encoding, None
    if not (size.isascii() and size.isdigit()) or int(size) < 1:
        return None, None, "%s: conflict-marker-size %r is not a width" % (path, size)
    return int(size), encoding, None


def _as_text(data, encoding):
    """``data`` as git reads it: decoded from the path's ``working-tree-encoding`` into UTF-8 (``encoding`` None: as it
    is), or None when it cannot be decoded."""
    if encoding is None:
        return data
    try:
        return data.decode(encoding).encode("utf-8")
    except (LookupError, UnicodeError):
        return None


def _holds_marker(data, width=_MARKER_WIDTH):
    """Whether a line (one trailing CR stripped) is ``<``, ``|`` or ``>`` repeated 7 or ``width`` times, alone or then a
    space."""
    for line in data.split(b"\n"):
        line = line[:-1] if line.endswith(b"\r") else line
        for size in {_MARKER_WIDTH, width}:
            for char in _MARKER_CHARS:
                if line == char * size or line.startswith(char * size + b" "):
                    return True
    return False


def _lines(text):
    return sorted({name for name in text.split("\0") if name})


def resolve(repo, head, base, declarations_from, timeout=600, git=None):
    """Merge ``base`` into the pull request ``head`` in a scratch worktree of its own and commit one merge commit
    there, when every conflicting file is declared. ``repo`` is the caller's checkout; only ``merge-tree``,
    ``worktree add`` and ``worktree remove`` run through it, so it is the same after the call on every outcome.
    ``git`` is a test seam: None, or ``git(cwd)`` returning a runner ``run(argv) -> (code, text)``, called once
    with ``repo`` and once with the scratch path. The scratch is removed (``worktree remove --force``) on every
    outcome; a failed removal leaves it and says so (``scratchRemoved`` False), and nothing deletes it by hand.
    The commit is an object in the shared repository: after the scratch is removed nothing names it, so the
    caller proves and pushes it by sha. Result keys: ``ok``, ``outcome``, ``reason``, ``detail``,
    ``undeclared``, ``conflicts``, ``commit``, ``scratch`` and ``scratchRemoved`` (both None when no scratch
    was made). Never pushes."""
    result = {"ok": False, "outcome": OUTCOME_REFUSED, "reason": None, "detail": None, "undeclared": [],
              "conflicts": [], "commit": None, "scratch": None, "scratchRemoved": None}

    def refuse(reason, detail=None):
        result.update(reason=reason, detail=detail)
        return result

    for name, value in (("head", head), ("base", base)):
        if not isinstance(value, str) or _FULL_SHA.fullmatch(value) is None:
            return refuse(REASON_INPUT_INVALID, "%s is not a full 40-hex sha" % name)
    read = read_entries(declarations_from)
    if read["reason"] is not None:
        return refuse(read["reason"], read["detail"])
    entries = read["entries"]
    make_git = git if git is not None else returning_review.production_git
    run_repo = make_git(repo)
    merged = merge_conflicts(run_repo, head, base)
    if merged is None:
        return refuse(REASON_GIT_FAILED, "merge-tree could not be read")
    conflicts, tree = merged["conflicts"], merged["tree"]
    result["conflicts"] = conflicts
    if not conflicts:
        return refuse(REASON_NO_CONFLICT, "the merge is clean; a plain bring-current needs no recipe")
    planned = plan(conflicts, entries)
    # axis: E-res-before-merge a conflict that is not wholly declared refuses before any scratch worktree is made — see bite-proof record i2704_mechanical_conflict
    if not planned["ok"]:
        result["undeclared"] = planned["undeclared"]
        return refuse(REASON_UNDECLARED_FILES, "not declared: %s" % ", ".join(planned["undeclared"]))

    try:
        scratch = tempfile.mkdtemp(prefix="mechanical-conflict-")
    except OSError as exc:
        return refuse(REASON_GIT_FAILED, "no scratch directory could be made: %s" % exc)
    worktree = os.path.join(scratch, os.path.basename(scratch))
    result["scratch"] = worktree
    try:
        # axis: E-res-scratch the resolver merges, runs the commands and commits only in its own scratch worktree, never in the caller's checkout — see bite-proof record i2704_mechanical_conflict
        code, _ = run_repo(["worktree", "add", "--detach", worktree, head])
        if code != 0:
            return refuse(REASON_GIT_FAILED, "worktree add exited %s" % code)
        inside = make_git(worktree)
        code, text = inside(["rev-parse", "HEAD"])
        if code != 0 or text.strip() != head:
            return refuse(REASON_GIT_FAILED, "the scratch worktree is not at %s (rev-parse exit %s)" % (head, code))
        code, _ = inside(["-c", "rerere.enabled=false", "merge", "--no-ff", "--no-commit", base])
        if code == 0:
            return refuse(REASON_CONFLICTS_DIFFER, "the merge did not conflict, though merge-tree said it would")
        if code != 1:
            return refuse(REASON_GIT_FAILED, "merge exited %s" % code)
        code, text = inside(["diff", "--name-only", "--diff-filter=U", "-z", "--ignore-submodules=none"])
        if code != 0:
            return refuse(REASON_GIT_FAILED, "diff of the unmerged paths exited %s" % code)
        if _lines(text) != conflicts:
            return refuse(REASON_CONFLICTS_DIFFER,
                          "unmerged %s, merge-tree %s" % (", ".join(_lines(text)), ", ".join(conflicts)))
        replayed = seed_and_run(inside, worktree, conflicts, entries, base, tree, timeout)
        if not replayed["ok"]:
            return refuse(replayed["reason"], replayed["detail"])
        code, _ = inside(["add", "-A"])
        if code != 0:
            return refuse(REASON_GIT_FAILED, "add -A exited %s" % code)
        code, text = inside(["write-tree"])
        staged = text.strip()
        if code != 0 or not returning_review._is_sha(staged):
            return refuse(REASON_UNRESOLVED, "a path is still unmerged (write-tree exited %s)" % code)
        # axis: E-res-submodules the path inventories pin submodule visibility, so a local ignore setting cannot hide an undeclared pointer change — see bite-proof record i2704_mechanical_conflict
        code, text = inside(["diff", "--name-only", "-z", "--no-renames", "--ignore-submodules=none", tree, staged])
        if code != 0:
            return refuse(REASON_GIT_FAILED, "diff of the staged tree exited %s" % code)
        # axis: E-res-delta the staged tree differs from git's automatic merge only in declared paths — see bite-proof record i2704_mechanical_conflict
        stray = sorted(path for path in _lines(text) if match(path, entries) is None)
        if stray:
            result["undeclared"] = stray
            return refuse(REASON_UNDECLARED_CHANGES, "changed outside the declared files: %s" % ", ".join(stray))
        code, _ = inside(["commit", "--no-edit", "-q"])
        if code != 0:
            return refuse(REASON_GIT_FAILED, "commit exited %s" % code)
        code, text = inside(["rev-parse", "HEAD"])
        if code != 0 or not returning_review._is_sha(text.strip()):
            return refuse(REASON_GIT_FAILED, "the commit was made but HEAD could not be read")
        result.update({"ok": True, "outcome": OUTCOME_COMMITTED, "commit": text.strip()})
        return result
    finally:
        code, _ = run_repo(["worktree", "remove", "--force", worktree])
        result["scratchRemoved"] = code == 0
        # axis: E-res-scratch-left a failed removal leaves the scratch where it is and says so; nothing deletes it by hand — see bite-proof record i2704_mechanical_conflict
        if code == 0:
            with contextlib.suppress(OSError):
                os.rmdir(scratch)  # the now-empty parent this call made, and nothing else


def _emit(payload):
    sys.stdout.write(json.dumps(payload, sort_keys=True) + "\n")


def main(argv):
    parser = argparse.ArgumentParser(description="Resolve conflicts in declared mechanical files")
    sub = parser.add_subparsers(dest="cmd", required=True)
    res = sub.add_parser("resolve")
    res.add_argument("--repo", required=True)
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
    result = resolve(args.repo, args.head, args.base, args.declarations_from, timeout=args.timeout)
    _emit(result)
    return 0 if result["outcome"] == OUTCOME_COMMITTED else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
