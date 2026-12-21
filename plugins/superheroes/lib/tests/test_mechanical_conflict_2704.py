# plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py
"""Issue 2704: declared mechanical files (calibration item 24) and the conflict resolver, on real repositories.

A project declares the files a machine reproduces; ``mechanical_conflict.resolve`` brings a pull request current when
every file that conflicts is declared, in one merge commit made in a scratch worktree of its own, and refuses everything
else before anything is committed. The caller's checkout is never written.

Rows: 1 the validator; 2 ``read_entries``; 3 ``match`` / ``plan``; 4 a generator conflict is committed; 5 a ledger
conflict is committed; 6 a mixed conflict refuses before any scratch worktree is made; 8 a clean merge refuses
``no-conflict``; 9 a command that also writes an undeclared file refuses; 10 a failing command refuses; 11 nothing
declared refuses; 12 the CLI. The fail-closed edges (git failing at each step, a timeout, an OSError) follow.
The ``fix_row_N`` tests are the layer-1 fix order's rows: 1 a command that does nothing, 2 a command that skips an
existing file, 3 a command that leaves the marker lines, 4 the head-coverage call shape, 5 a ledger command that does
nothing, 6 a ``=======`` line is not a marker, 7 a process left running, 8 a leftover check that cannot be made,
9 the caller's checkout is never touched, 10 a failed scratch removal, 11 a refusal before any scratch, 12 a clean
finish sends no signal, 13 the CLI.

Bite-proof record: i2704_mechanical_conflict
"""
import json
import os
import shlex
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_md as CM  # noqa: E402
import mechanical_conflict as MC  # noqa: E402
import project_config as PC  # noqa: E402
import returning_review as R  # noqa: E402
from test_returning_review_c1l11 import _isolated_git  # noqa: E402,F401  (autouse: no global git config)

_SCRIPT = os.path.join(_LIB, "mechanical_conflict.py")
SLUG = PC.MECHANICAL_FILES_SLUG
ITEM = PC._item_by_slug(SLUG)
PY = shlex.quote(sys.executable)
IDENT = ["-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
CORE_FACTS = {"verifyCommand": "npm test", "stackTags": ["node"], "threatModel": "single-user",
              "patterns": "- x: a.ts:1"}

GEN_SCRIPT = (
    "lines = open('src.txt').read().splitlines()\n"
    "open('gen.txt', 'w').write('first=%s last=%s\\n' % (lines[0], lines[-1]))\n"
)
STRAY_SCRIPT = GEN_SCRIPT + "open('stray.txt', 'w').write('stray\\n')\n"
APPEND_SCRIPT = (
    "import sys\n"
    "with open(sys.argv[1], 'a') as fh:\n"
    "    fh.write(sys.argv[2] + '\\n')\n"
)
FAIL_SCRIPT = "import sys\nsys.exit(3)\n"
SLEEP_SCRIPT = "import time\ntime.sleep(60)\n"
SKIP_SCRIPT = "import os\nif not os.path.exists('gen.txt'):\n    open('gen.txt', 'w').write('generated\\n')\n"
SETEXT_SCRIPT = "open('gen.txt', 'w').write('Title\\n=======\\nbody\\n')\n"
SRC = "".join(c + "\n" for c in "abcdefg")

GENERATOR = {"pattern": "gen.txt", "rule": "generator", "command": "%s tools/gen.py" % PY}
LEDGER = {"pattern": "ledger.txt", "rule": "ledger", "command": "%s tools/append.py ledger.txt pr-line" % PY}

GEN_PR = {"src.txt": SRC.replace("a\n", "a-pr\n", 1), "gen.txt": "first=a-pr last=g\n"}
GEN_MAIN = {"src.txt": SRC.replace("g\n", "g-main\n"), "gen.txt": "first=a last=g-main\n"}
LEDGER_PR = {"ledger.txt": "l0\npr-line\n"}
LEDGER_MAIN = {"ledger.txt": "l0\nmain-line\n"}
OTHER_PR = {"other.txt": "o-pr\n"}
OTHER_MAIN = {"other.txt": "o-main\n"}


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv("GIT_%s_NAME" % who, "T")
        monkeypatch.setenv("GIT_%s_EMAIL" % who, "t@example.com")


def git(root, *args):
    proc = subprocess.run(["git", "-C", root, *IDENT, *args], capture_output=True, text=True)
    assert proc.returncode == 0, (args, proc.stdout, proc.stderr)
    return proc.stdout.strip()


def blob(root, commit, rel):
    """The text of ``rel`` in ``commit``, exactly (``git`` above strips)."""
    proc = subprocess.run(["git", "-C", root, "show", "%s:%s" % (commit, rel)], capture_output=True, text=True)
    assert proc.returncode == 0, (commit, rel, proc.stderr)
    return proc.stdout


class World:
    """A repository on ``pr`` (the pull request) beside ``main`` (the moved base), and a separate directory that
    holds the calibration. ``head`` and ``base`` are the two tips. ``resolve`` runs the resolver and asserts, on every
    outcome, that the caller's checkout is as it was and that no worktree but the caller's is left (unless told)."""

    def __init__(self, tmp_path, pr, main, extra=None):
        self.root = str(tmp_path / "repo")
        self.decl = str(tmp_path / "decl")
        for path in (self.root, self.decl):
            os.makedirs(path)
            git(path, "init", "-q", "-b", "main")
        CM.write(self.decl, dict(CORE_FACTS), "confirmed")
        files = {"src.txt": SRC, "gen.txt": "first=a last=g\n", "ledger.txt": "l0\n", "other.txt": "o0\n",
                 "tools/gen.py": GEN_SCRIPT, "tools/stray.py": STRAY_SCRIPT, "tools/append.py": APPEND_SCRIPT,
                 "tools/fail.py": FAIL_SCRIPT, "tools/sleep.py": SLEEP_SCRIPT, "tools/skip.py": SKIP_SCRIPT,
                 "tools/setext.py": SETEXT_SCRIPT, **(extra or {})}
        self.write_all(files)
        self.commit("base files")
        git(self.root, "checkout", "-q", "-b", "pr")
        self.write_all(pr)
        self.commit("pull request")
        self.head = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", "main")
        self.write_all(main)
        self.commit("base moves")
        self.base = git(self.root, "rev-parse", "HEAD")
        git(self.root, "checkout", "-q", "pr")

    def write_all(self, files):
        for rel, text in files.items():
            self.write(rel, text)

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(text)

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8") as fh:
            return fh.read()

    def commit(self, message):
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", message)

    def declare(self, entries):
        got = PC.set_item(self.decl, SLUG, entries)
        assert got["action"] == "written", got

    def merge_in_progress(self):
        path = git(self.root, "rev-parse", "--git-path", "MERGE_HEAD")
        return os.path.exists(os.path.join(self.root, path))

    def snapshot(self):
        """Everything of the caller's checkout the resolver must leave alone: HEAD, branch, index, working,
        untracked and ignored files, and any merge in progress."""
        return (git(self.root, "rev-parse", "HEAD"), git(self.root, "symbolic-ref", "-q", "HEAD"),
                git(self.root, "ls-files", "-s"),
                git(self.root, "status", "--porcelain", "--untracked-files=all", "--ignored"),
                self.merge_in_progress())

    def worktrees(self):
        out = git(self.root, "worktree", "list", "--porcelain")
        return [os.path.realpath(line[len("worktree "):]) for line in out.splitlines() if line.startswith("worktree ")]

    def only_the_caller(self):
        assert self.worktrees() == [os.path.realpath(self.root)]

    def resolve(self, solo=True, **kwargs):
        args = {"head": self.head, "base": self.base}
        args.update({key: kwargs.pop(key) for key in ("head", "base") if key in kwargs})
        before = self.snapshot()
        got = MC.resolve(self.root, args["head"], args["base"], self.decl, **kwargs)
        assert self.snapshot() == before, "the resolver wrote the caller's checkout"
        if solo:
            self.only_the_caller()
        if got["scratchRemoved"] is True:
            assert not os.path.exists(os.path.dirname(got["scratch"]))
        return got

    def recording(self):
        """A git seam over the repository that notes every argv it is given (``calls``), and which runner (by its
        working directory) was given which (``make.by_cwd``)."""
        calls = []

        def make(cwd):
            real = R.production_git(cwd)
            mine = make.by_cwd.setdefault(cwd, [])

            def run(argv):
                calls.append(list(argv))
                mine.append(list(argv))
                return real(argv)
            return run
        make.by_cwd = {}
        return make, calls


def merge_started(calls):
    return any("merge" in argv for argv in calls)


def tampered(predicate, code=1, text="", real_first=False):
    """A git seam whose runners answer ``(code, text)`` for the argv ``predicate`` picks (after running the real
    command when ``real_first``) and are the real runner for every other."""
    def make(cwd):
        real = R.production_git(cwd)

        def run(argv):
            if predicate(argv):
                if real_first:
                    real(argv)
                return code, text
            return real(argv)
        return run
    return make


def gen_world(tmp_path, **kwargs):
    return World(tmp_path, GEN_PR, GEN_MAIN, **kwargs)


def ledger_dropped_world(tmp_path):
    """The base deletes the ledger and the pull request edits it: a modify/delete conflict; the base's side has no file."""
    world = World(tmp_path, LEDGER_PR, OTHER_MAIN)
    git(world.root, "checkout", "-q", "main")
    git(world.root, "rm", "-q", "ledger.txt")
    git(world.root, "commit", "-q", "-m", "base drops the ledger")
    world.base = git(world.root, "rev-parse", "HEAD")
    git(world.root, "checkout", "-q", "pr")
    return world


def entry(**changes):
    return {**GENERATOR, **changes}


def _exclude(world, pattern):
    path = os.path.join(world.root, git(world.root, "rev-parse", "--git-path", "info/exclude"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(pattern + "\n")


def alive(pid):
    """Whether ``pid`` is a running process (a zombie is not)."""
    if os.path.isdir("/proc"):
        try:
            with open("/proc/%d/stat" % pid, "rb") as fh:
                text = fh.read().decode("utf-8", "replace")
        except OSError:
            return False
        return text[text.rindex(")") + 1:].split()[0] != "Z"
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    return True


# --- row 1: the validator ------------------------------------------------------------------------------------------


def test_item_24_is_registered_without_a_default():
    item = PC._item_by_slug(SLUG)
    assert item["number"] == 24 and item["name"] == "Mechanical files" and item["shape"] == "mechanicalFiles"
    assert item["home"] == PC.HOME_PROJECT_CONFIGURATION and item["plugin_default"] is None


def test_row_1_a_valid_declaration_and_an_empty_one_are_accepted():
    assert PC.validate_item_value(ITEM, [GENERATOR, LEDGER]) is None
    assert PC.validate_item_value(ITEM, []) is None


@pytest.mark.parametrize("value", [None, {}, "x", 3, {"pattern": "a", "rule": "ledger", "command": "x"}])
def test_row_1_a_value_that_is_not_a_list_is_refused(value):
    assert PC.validate_item_value(ITEM, value) == PC.REASON_MECHANICAL_NOT_A_LIST == "mechanical-files-not-a-list"


@pytest.mark.parametrize("bad", [
    "gen.txt",
    {"pattern": "a", "rule": "ledger"},
    {"pattern": "a", "rule": "ledger", "command": "x", "extra": 1},
    {"pattern": "a", "rule": "ledger", "cmd": "x"},
    [],
])
def test_row_1_an_entry_with_the_wrong_keys_is_refused(bad):
    assert PC.validate_item_value(ITEM, [GENERATOR, bad]) == PC.REASON_MECHANICAL_ENTRY_SHAPE
    assert PC.REASON_MECHANICAL_ENTRY_SHAPE == "mechanical-files-entry-shape"


@pytest.mark.parametrize("pattern", ["", " gen.txt", "gen.txt ", "/gen.txt", "./gen.txt", "a\\b", 3, None])
def test_row_1_a_pattern_that_is_not_a_plain_relative_glob_is_refused(pattern):
    assert PC.validate_item_value(ITEM, [entry(pattern=pattern)]) == PC.REASON_MECHANICAL_PATTERN
    assert PC.REASON_MECHANICAL_PATTERN == "mechanical-files-pattern"


@pytest.mark.parametrize("rule", ["Generator", "script", "", None, 3])
def test_row_1_a_rule_other_than_generator_or_ledger_is_refused(rule):
    assert PC.validate_item_value(ITEM, [entry(rule=rule)]) == PC.REASON_MECHANICAL_RULE
    assert PC.REASON_MECHANICAL_RULE == "mechanical-files-rule"


@pytest.mark.parametrize("command", [
    "", "   ", None, 3, ["a"], "echo a\necho b", "echo a\recho b", 'a "b',
    "echo " + "AKIA" + "A" * 16,
])
def test_row_1_a_command_that_is_not_one_plain_line_is_refused(command):
    assert PC.validate_item_value(ITEM, [entry(command=command)]) == PC.REASON_MECHANICAL_COMMAND
    assert PC.REASON_MECHANICAL_COMMAND == "mechanical-files-command"


def test_row_1_the_first_failing_check_names_the_reason():
    both = {"pattern": "/x", "rule": "nope", "command": ""}
    assert PC.validate_item_value(ITEM, [both]) == PC.REASON_MECHANICAL_PATTERN
    assert PC.validate_item_value(ITEM, [{**both, "pattern": "x"}]) == PC.REASON_MECHANICAL_RULE
    assert PC.validate_item_value(ITEM, [{**both, "pattern": "x", "rule": "ledger"}]) == PC.REASON_MECHANICAL_COMMAND
    assert PC.validate_item_value(ITEM, [{"pattern": "x"}, both]) == PC.REASON_MECHANICAL_ENTRY_SHAPE


# --- row 2: read_entries -------------------------------------------------------------------------------------------


def test_row_2_nothing_declared_reads_none_declared(tmp_path):
    world = gen_world(tmp_path)
    assert MC.read_entries(world.decl) == {"entries": [], "reason": MC.REASON_NONE_DECLARED, "detail": None}


def test_row_2_an_empty_list_reads_none_declared(tmp_path):
    world = gen_world(tmp_path)
    world.declare([])
    assert MC.read_entries(world.decl)["reason"] == MC.REASON_NONE_DECLARED


def test_row_2_a_declaration_reads_back_in_order(tmp_path):
    world = gen_world(tmp_path)
    world.declare([LEDGER, GENERATOR])
    got = MC.read_entries(world.decl)
    assert got == {"entries": [LEDGER, GENERATOR], "reason": None, "detail": None}


def test_row_2_a_stored_malformed_value_reads_declaration_malformed(tmp_path):
    world = gen_world(tmp_path)
    assert CM.write_project_config_item(world.decl, SLUG, "not-a-list")["action"] == "written"
    got = MC.read_entries(world.decl)
    assert got["entries"] == [] and got["reason"] == MC.REASON_DECLARATION_MALFORMED
    assert got["detail"] == PC.REASON_MECHANICAL_NOT_A_LIST


def test_row_2_a_stored_entry_with_a_bad_rule_reads_declaration_malformed(tmp_path):
    world = gen_world(tmp_path)
    CM.write_project_config_item(world.decl, SLUG, [entry(rule="nope")])
    got = MC.read_entries(world.decl)
    assert got["entries"] == [] and got["reason"] == MC.REASON_DECLARATION_MALFORMED
    assert got["detail"] == PC.REASON_MECHANICAL_RULE


def test_row_2_a_stored_null_reads_declaration_malformed_not_none_declared(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    # the writer drops a None value, so a sentinel is written and turned into a stored JSON null
    assert CM.write_project_config_item(world.decl, SLUG, "null-sentinel-2704")["action"] == "written"
    path = Path(CM.core_path(world.decl, persist_backfill=False))
    text = path.read_text(encoding="utf-8")
    assert text.count('"null-sentinel-2704"') == 1
    path.write_text(text.replace('"null-sentinel-2704"', "null"), encoding="utf-8")
    assert CM.read_project_config_value(world.decl, SLUG) == {
        "present": True, "value": None, "reason": None, "detail": None, "behind": False}
    got = MC.read_entries(world.decl)
    assert got["entries"] == [] and got["reason"] == MC.REASON_DECLARATION_MALFORMED, got
    assert got["detail"] == PC.REASON_MECHANICAL_NOT_A_LIST


def test_row_2_a_duplicate_key_reads_declaration_unreadable_never_the_last_recipe(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    path = Path(CM.core_path(world.decl, persist_backfill=False))
    text = path.read_text(encoding="utf-8")
    key = "%s:" % json.dumps(SLUG)
    second = "%s %s,\n    %s" % (key, json.dumps([LEDGER]), key)
    assert text.count(key) == 1
    path.write_text(text.replace(key, second, 1), encoding="utf-8")
    got = MC.read_entries(world.decl)
    assert got["entries"] == [] and got["reason"] == MC.REASON_DECLARATION_UNREADABLE, got
    assert CM.DUPLICATE_CORE_KEY_REASON in got["detail"]


def test_row_2_a_read_that_raises_reads_declaration_unreadable(tmp_path, monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("store gone")

    monkeypatch.setattr(CM, "read_project_config_value", boom)
    got = MC.read_entries(str(tmp_path))
    assert got["entries"] == [] and got["reason"] == MC.REASON_DECLARATION_UNREADABLE
    assert "RuntimeError" in got["detail"] and "store gone" in got["detail"]


# --- row 3: match and plan -----------------------------------------------------------------------------------------


def test_row_3_a_directory_star_matches_the_directory_and_one_level_deeper():
    entries = [{"pattern": "gen/*.txt", "rule": "generator", "command": "x"}]
    assert MC.match("gen/a.txt", entries) is entries[0]
    assert MC.match("gen/sub/a.txt", entries) is entries[0]
    assert MC.match("other/a.txt", entries) is None


def test_row_3_a_backslash_is_part_of_the_file_name_never_a_directory_separator():
    # on POSIX, git can name a root-level file "gen\a.txt"; it is not gen/a.txt and its declaration does not cover it
    entries = [{"pattern": "gen/*.txt", "rule": "generator", "command": "x"},
               {"pattern": "reports/index.json", "rule": "generator", "command": "y"}]
    assert MC.match("gen\\a.txt", entries) is None
    assert MC.match("reports\\index.json", entries) is None
    assert MC.plan(["reports/index.json", "reports\\index.json"], entries)["undeclared"] == ["reports\\index.json"]


def test_row_3_the_first_matching_entry_wins():
    first = {"pattern": "gen/*", "rule": "ledger", "command": "x"}
    second = {"pattern": "gen/a.txt", "rule": "generator", "command": "y"}
    assert MC.match("gen/a.txt", [first, second]) is first
    assert MC.match("gen/a.txt", [second, first]) is second


def test_row_3_a_mixed_set_refuses_naming_exactly_the_undeclared_paths_sorted():
    entries = [{"pattern": "gen/*.txt", "rule": "generator", "command": "x"}]
    got = MC.plan(["z.py", "gen/a.txt", "a.py", "gen/b/c.txt"], entries)
    assert got["ok"] is False and got["reason"] == MC.REASON_UNDECLARED_FILES
    assert got["undeclared"] == ["a.py", "z.py"]


def test_row_3_a_fully_declared_set_plans_each_matched_entry_once_in_declaration_order():
    one = {"pattern": "gen/*", "rule": "generator", "command": "one"}
    two = {"pattern": "ledger.txt", "rule": "ledger", "command": "two"}
    got = MC.plan(["ledger.txt", "gen/b", "gen/a"], [one, two])
    assert got == {"ok": True, "reason": None, "undeclared": [], "entries": [one, two]}


def test_row_3_no_paths_plans_ok_with_no_entries():
    assert MC.plan([], [GENERATOR]) == {"ok": True, "reason": None, "undeclared": [], "entries": []}


# --- merge_conflicts -----------------------------------------------------------------------------------------------


def test_merge_conflicts_reads_the_tree_and_the_sorted_conflicted_names(tmp_path):
    world = World(tmp_path, {**GEN_PR, **LEDGER_PR}, {**GEN_MAIN, **LEDGER_MAIN})
    got = MC.merge_conflicts(R.production_git(world.root), world.head, world.base)
    assert got["conflicts"] == ["gen.txt", "ledger.txt"]
    assert R._is_sha(got["tree"])


def test_merge_conflicts_of_a_clean_merge_has_no_conflicts(tmp_path):
    world = World(tmp_path, OTHER_PR, LEDGER_MAIN)
    got = MC.merge_conflicts(R.production_git(world.root), world.head, world.base)
    assert got["conflicts"] == [] and R._is_sha(got["tree"])


@pytest.mark.parametrize("answer", [(2, "x"), (128, ""), (-1, ""), (0, "not-a-tree\0"), (1, "short\0a\0"),
                                    (1, "%s\0" % ("a" * 40))])
def test_merge_conflicts_is_none_when_git_cannot_answer(answer):
    assert MC.merge_conflicts(lambda argv: answer, "a", "b") is None


# --- rows 4 and 5: committed ---------------------------------------------------------------------------------------


def test_row_4_a_generator_conflict_is_committed_as_one_merge_of_the_head_and_the_base(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["ok"] is True and got["outcome"] == MC.OUTCOME_COMMITTED and got["reason"] is None, got
    assert set(got) == {"ok", "outcome", "reason", "detail", "undeclared", "conflicts", "commit", "scratch",
                        "scratchRemoved"}
    assert got["conflicts"] == ["gen.txt"] and got["undeclared"] == [] and got["scratchRemoved"] is True
    parents = git(world.root, "rev-list", "--parents", "-n", "1", got["commit"]).split()
    assert parents == [got["commit"], world.head, world.base]
    assert git(world.root, "rev-parse", "HEAD") == world.head
    assert blob(world.root, got["commit"], "gen.txt") == "first=a-pr last=g-main\n"
    src = blob(world.root, got["commit"], "src.txt")
    assert "a-pr" in src and "g-main" in src


def test_row_4_a_generator_path_is_seeded_with_gits_conflicted_text_before_its_command_runs(tmp_path):
    seen = "open('seen.txt', 'w').write(open('gen.txt').read())\n"
    world = gen_world(tmp_path, extra={"tools/peek.py": seen + GEN_SCRIPT})
    # *.txt declares gen.txt (the conflict) and seen.txt (the copy of the seed the command leaves behind)
    world.declare([entry(command="%s tools/peek.py" % PY, pattern="*.txt")])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    seed = blob(world.root, got["commit"], "seen.txt")
    assert "<<<<<<<" in seed and "=======" in seed and ">>>>>>>" in seed
    assert blob(world.root, got["commit"], "gen.txt") == "first=a-pr last=g-main\n"


def test_row_5_a_ledger_conflict_is_committed_as_the_bases_version_plus_the_commands_line(tmp_path):
    world = World(tmp_path, LEDGER_PR, LEDGER_MAIN)
    world.declare([LEDGER])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert blob(world.root, got["commit"], "ledger.txt") == "l0\nmain-line\npr-line\n"
    parents = git(world.root, "rev-list", "--parents", "-n", "1", got["commit"]).split()
    assert parents[1:] == [world.head, world.base]


def test_row_5_a_ledger_path_the_base_removed_is_removed_before_the_command_runs(tmp_path):
    world = ledger_dropped_world(tmp_path)
    world.declare([LEDGER])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert blob(world.root, got["commit"], "ledger.txt") == "pr-line\n"


# --- row 6: a mixed conflict refuses before any scratch worktree is made -------------------------------------------


def test_row_6_a_mixed_conflict_refuses_before_any_scratch_worktree_or_merge(tmp_path):
    world = World(tmp_path, {**GEN_PR, **OTHER_PR}, {**GEN_MAIN, **OTHER_MAIN})
    world.declare([GENERATOR])
    make, calls = world.recording()
    got = world.resolve(git=make)
    assert not merge_started(calls) and not any(argv[0] == "worktree" for argv in calls), calls
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_UNDECLARED_FILES, got
    assert got["undeclared"] == ["other.txt"] and got["conflicts"] == ["gen.txt", "other.txt"]
    assert got["commit"] is None and got["ok"] is False
    assert got["scratch"] is None and got["scratchRemoved"] is None
    assert "other.txt" in got["detail"] and "gen.txt" not in got["detail"]


def test_row_6_a_conflict_that_is_wholly_undeclared_names_every_path(tmp_path):
    world = World(tmp_path, {**LEDGER_PR, **OTHER_PR}, {**LEDGER_MAIN, **OTHER_MAIN})
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["reason"] == MC.REASON_UNDECLARED_FILES and got["undeclared"] == ["ledger.txt", "other.txt"]


# --- row 8: a clean merge ------------------------------------------------------------------------------------------


def test_row_8_a_clean_merge_refuses_no_conflict(tmp_path):
    world = World(tmp_path, OTHER_PR, LEDGER_MAIN)
    world.declare([GENERATOR])
    make, calls = world.recording()
    got = world.resolve(git=make)
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_NO_CONFLICT and got["conflicts"] == [], got
    assert not merge_started(calls) and not any(argv[0] == "worktree" for argv in calls)
    assert got["scratch"] is None and got["scratchRemoved"] is None


# --- rows 9 and 10: a replay that goes wrong refuses ---------------------------------------------------------------


CLOBBER_SCRIPT = GEN_SCRIPT + "open('other.txt', 'w').write('clobbered\\n')\n"
REMOVE_SCRIPT = GEN_SCRIPT + "import os\nos.remove('other.txt')\n"


@pytest.mark.parametrize("script, stray", [
    ("tools/stray.py", "stray.txt"),     # adds an undeclared file
    ("tools/clobber.py", "other.txt"),   # overwrites an undeclared tracked file
    ("tools/remove.py", "other.txt"),    # deletes an undeclared tracked file
])
def test_row_9_a_command_that_also_writes_an_undeclared_file_refuses(tmp_path, script, stray):
    world = gen_world(tmp_path, extra={"tools/clobber.py": CLOBBER_SCRIPT, "tools/remove.py": REMOVE_SCRIPT})
    world.declare([entry(command="%s %s" % (PY, script))])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_UNDECLARED_CHANGES, got
    assert got["undeclared"] == [stray] and got["commit"] is None and got["scratchRemoved"] is True
    assert world.read("other.txt") == "o0\n" and not os.path.exists(os.path.join(world.root, "stray.txt"))


def test_row_10_a_command_that_exits_non_zero_refuses(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/fail.py" % PY)])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "tools/fail.py" in got["detail"] and "exit 3" in got["detail"]
    assert got["scratchRemoved"] is True and got["commit"] is None


def test_a_command_that_cannot_start_refuses(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="tools/no-such-program")])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "tools/no-such-program" in got["detail"], got
    assert got["scratchRemoved"] is True


def test_a_command_that_runs_past_the_timeout_refuses(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/sleep.py" % PY)])
    got = world.resolve(timeout=1)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "timed out" in got["detail"], got
    assert got["scratchRemoved"] is True


def test_a_failed_recipe_leaves_no_new_file_in_the_callers_checkout(tmp_path):
    partial = "open('partial.txt', 'w').write('partial\\n')\nraise SystemExit(3)\n"
    world = gen_world(tmp_path, extra={"tools/partial.py": partial})
    world.declare([entry(command="%s tools/partial.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert not os.path.exists(os.path.join(world.root, "partial.txt"))


GITLINK_SCRIPT = GEN_SCRIPT + (
    "import os, subprocess, sys\n"
    "os.makedirs('sub', exist_ok=True)\n"
    "subprocess.run(['git', 'update-index', '--add', '--cacheinfo', '160000,%s,sub' % sys.argv[1]], check=True)\n"
)


def test_an_undeclared_submodule_pointer_is_refused_even_when_local_config_hides_submodules(tmp_path):
    world = gen_world(tmp_path, extra={"tools/gitlink.py": GITLINK_SCRIPT})
    git(world.root, "config", "diff.ignoreSubmodules", "all")
    world.declare([entry(command="%s tools/gitlink.py %s" % (PY, world.base))])
    got = world.resolve()
    assert got["reason"] == MC.REASON_UNDECLARED_CHANGES and got["undeclared"] == ["sub"], got
    assert got["scratchRemoved"] is True and got["commit"] is None


# --- the recipe runner: waiting, timeouts, interruptions, leftover processes ---------------------------------------

# the late worker writes the file named by its second argument after the delay in its first, an absolute path outside
# the repository: the scratch worktree is gone by then, so a late write there could not be seen
LATE_WORKER = "import sys, time\ntime.sleep(float(sys.argv[1]))\nopen(sys.argv[2], 'w').write('late\\n')\n"
WAITS_ON_WORKER = (
    "import subprocess, sys\n"
    "subprocess.Popen([sys.executable, 'tools/late.py', '3', sys.argv[1]]).wait()\n"
)
HOLDS_OUTPUT = "import subprocess, sys\nsubprocess.Popen([sys.executable, 'tools/late.py', '3', sys.argv[1]])\n"
# the launcher exits 0 at once; the worker it starts keeps the captured output and writes the resolution later
DELEGATES = (
    "import subprocess, sys\n"
    "subprocess.Popen([sys.executable, 'tools/worker.py'])\n"
)
DELEGATED_WORKER = "import time\ntime.sleep(1)\n" + GEN_SCRIPT
# the recipe is correct, but it leaves a child running with its output redirected away (so the reader closes)
STRAGGLER = GEN_SCRIPT + (
    "import subprocess, sys\n"
    "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(25)'],\n"
    "                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
    "open(sys.argv[1], 'w').write(str(child.pid))\n"
)


def test_a_timed_out_command_leaves_no_worker_that_writes_after_the_resolver_returns(tmp_path):
    late = str(tmp_path / "late.txt")
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER, "tools/waits.py": WAITS_ON_WORKER})
    world.declare([entry(command="%s tools/waits.py %s" % (PY, shlex.quote(late)))])
    got = world.resolve(timeout=1)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "timed out" in got["detail"], got
    time.sleep(3.5)
    assert not os.path.exists(late)


def test_a_worker_that_holds_the_output_finishes_the_resolution_after_its_launcher_exits(tmp_path):
    world = gen_world(tmp_path, extra={"tools/delegates.py": DELEGATES, "tools/worker.py": DELEGATED_WORKER})
    world.declare([entry(command="%s tools/delegates.py" % PY)])
    got = world.resolve(timeout=30)
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    # the worker's own output is committed, never the conflicted text the path was seeded with
    assert blob(world.root, got["commit"], "gen.txt") == "first=a-pr last=g-main\n"


def test_a_worker_still_holding_the_output_at_the_deadline_refuses_and_is_stopped(tmp_path):
    late = str(tmp_path / "late.txt")
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER, "tools/holds.py": HOLDS_OUTPUT})
    world.declare([entry(command="%s tools/holds.py %s" % (PY, shlex.quote(late)))])
    got = world.resolve(timeout=1)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "holding its output" in got["detail"], got
    time.sleep(3.5)
    assert not os.path.exists(late)


def test_a_platform_with_no_non_reaping_wait_refuses_every_command_as_unable_to_tell(tmp_path, monkeypatch):
    # with neither waitid nor kqueue the leader is reaped by Popen.wait, so no listing holds it: fail closed
    monkeypatch.delattr(os, "waitid", raising=False)
    monkeypatch.delattr(MC.select, "kqueue", raising=False)
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "could not tell whether it left a process running" in got["detail"], got
    assert got["commit"] is None


def test_the_group_signal_of_a_timed_out_command_is_sent_before_the_leader_is_reaped(tmp_path, monkeypatch):
    # a reaped leader frees its pid, and so the group id, for another process; the signal must come first
    world = gen_world(tmp_path)
    order = []
    real_kill = MC._kill_group
    real_wait = subprocess.Popen.wait

    def kill(pgid):
        order.append("signal")
        real_kill(pgid)

    def wait(self, *args, **kwargs):
        if self.returncode is None:
            order.append("reap")
        return real_wait(self, *args, **kwargs)
    monkeypatch.setattr(MC, "_kill_group", kill)
    monkeypatch.setattr(subprocess.Popen, "wait", wait)
    MC._run_command(world.root, "%s tools/sleep.py" % PY, 1)
    assert "signal" in order and "reap" in order and order.index("signal") < order.index("reap"), order


@pytest.mark.skipif(not hasattr(signal, "setitimer"), reason="needs an interval timer to interrupt the wait")
def test_an_interrupted_wait_stops_the_command_before_the_interruption_goes_on(tmp_path):
    late = str(tmp_path / "late.txt")
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER})

    def interrupt(signum, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGALRM, interrupt)
    try:
        signal.setitimer(signal.ITIMER_REAL, 0.5)
        with pytest.raises(KeyboardInterrupt):
            MC._run_command(world.root, "%s tools/late.py 2 %s" % (PY, shlex.quote(late)), 30)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    time.sleep(2.5)
    assert not os.path.exists(late)


def test_an_interrupt_during_a_command_still_removes_the_scratch_worktree(tmp_path, monkeypatch):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])

    def interrupted(*args, **kwargs):
        raise KeyboardInterrupt

    monkeypatch.setattr(MC, "_run_command", interrupted)
    before = world.snapshot()
    with pytest.raises(KeyboardInterrupt):
        MC.resolve(world.root, world.head, world.base, world.decl)
    assert world.snapshot() == before
    world.only_the_caller()


def test_the_failed_commands_detail_keeps_only_the_last_2000_characters_of_its_output(tmp_path):
    noisy = "import sys\nsys.stdout.write('x' * 5000 + 'END')\nsys.exit(4)\n"
    world = gen_world(tmp_path, extra={"tools/noisy.py": noisy})
    world.declare([entry(command="%s tools/noisy.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and got["detail"].endswith("END")
    headline, output = got["detail"].split("\n", 1)
    assert "exit 4" in headline and len(output) == 2000 and output == "x" * 1997 + "END"


def test_two_declared_conflicts_are_each_committed_by_their_own_command(tmp_path):
    world = World(tmp_path, {**GEN_PR, **LEDGER_PR}, {**GEN_MAIN, **LEDGER_MAIN})
    world.declare([GENERATOR, LEDGER])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED and got["conflicts"] == ["gen.txt", "ledger.txt"], got
    assert blob(world.root, got["commit"], "gen.txt") == "first=a-pr last=g-main\n"
    assert blob(world.root, got["commit"], "ledger.txt") == "l0\nmain-line\npr-line\n"


ORDER_GEN = GEN_SCRIPT + "open('other.txt', 'w').write('o-resolved\\n')\nopen('replay.txt', 'a').write('generator\\n')\n"
ORDER_LEDGER = "open('ledger.txt', 'a').write('pr-line\\n')\nopen('replay.txt', 'a').write('ledger\\n')\n"


def test_each_matched_recipe_runs_once_in_declaration_order_not_once_per_path(tmp_path):
    # the generator matches two conflicts and sorts first by path; the ledger is declared first
    world = World(tmp_path, {**GEN_PR, **LEDGER_PR, **OTHER_PR}, {**GEN_MAIN, **LEDGER_MAIN, **OTHER_MAIN},
                  extra={"tools/order_gen.py": ORDER_GEN, "tools/order_ledger.py": ORDER_LEDGER})
    world.declare([{"pattern": "ledger.txt", "rule": "ledger", "command": "%s tools/order_ledger.py" % PY},
                   {"pattern": "*.txt", "rule": "generator", "command": "%s tools/order_gen.py" % PY}])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED and got["conflicts"] == ["gen.txt", "ledger.txt", "other.txt"], got
    assert blob(world.root, got["commit"], "replay.txt") == "ledger\ngenerator\n"
    assert blob(world.root, got["commit"], "ledger.txt") == "l0\nmain-line\npr-line\n"
    assert blob(world.root, got["commit"], "other.txt") == "o-resolved\n"


# --- the fail-closed edges: git failing at each step ---------------------------------------------------------------


def test_a_merge_tree_that_cannot_answer_refuses_git_failed_before_any_scratch(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv[0] == "merge-tree", code=2))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["scratch"] is None and got["scratchRemoved"] is None


def test_a_worktree_add_that_fails_refuses_git_failed_and_the_empty_directory_is_left_alone(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv[:2] == ["worktree", "add"], code=128))
    try:
        assert got["reason"] == MC.REASON_GIT_FAILED and "worktree add" in got["detail"], got
        # nothing was registered, so the removal fails too: the result says the scratch was not removed, and the
        # empty directory the resolver made is not deleted by hand
        assert got["scratchRemoved"] is False and os.path.isdir(os.path.dirname(got["scratch"]))
    finally:
        os.rmdir(os.path.dirname(got["scratch"]))


def test_a_scratch_worktree_that_is_not_at_the_head_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv == ["rev-parse", "HEAD"], code=0, text="0" * 40 + "\n"))
    assert got["reason"] == MC.REASON_GIT_FAILED and "scratch worktree is not at" in got["detail"], got
    assert got["scratchRemoved"] is True and got["commit"] is None


def test_a_merge_that_exits_clean_after_merge_tree_said_conflict_refuses_conflicts_differ(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: "--no-commit" in argv, code=0, real_first=True))
    assert got["reason"] == MC.REASON_CONFLICTS_DIFFER and got["scratchRemoved"] is True, got
    assert got["commit"] is None


def test_a_merge_that_exits_other_than_0_or_1_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: "--no-commit" in argv, code=128))
    assert got["reason"] == MC.REASON_GIT_FAILED and "merge exited 128" in got["detail"], got
    assert got["scratchRemoved"] is True


def test_an_unmerged_set_that_differs_from_merge_tree_refuses_conflicts_differ(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: "--diff-filter=U" in argv, code=0, text="other.txt\0"))
    assert got["reason"] == MC.REASON_CONFLICTS_DIFFER and got["scratchRemoved"] is True, got


def test_an_unmerged_read_that_fails_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: "--diff-filter=U" in argv, code=128))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["scratchRemoved"] is True


def test_a_seed_checkout_that_fails_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv[0] == "checkout", code=1))
    assert got["reason"] == MC.REASON_GIT_FAILED and "checkout" in got["detail"], got
    assert got["scratchRemoved"] is True


def test_a_seed_removal_that_fails_refuses_git_failed(tmp_path):
    world = ledger_dropped_world(tmp_path)
    world.declare([LEDGER])
    got = world.resolve(git=tampered(lambda argv: argv[0] == "rm", code=1))
    assert got["reason"] == MC.REASON_GIT_FAILED and "rm exited" in got["detail"], got
    assert got["scratchRemoved"] is True


def test_an_add_that_fails_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv[:2] == ["add", "-A"], code=1))
    assert got["reason"] == MC.REASON_GIT_FAILED and "add -A" in got["detail"], got
    assert got["scratchRemoved"] is True and got["commit"] is None


def test_a_command_that_half_writes_a_seeded_path_and_fails_refuses(tmp_path):
    half = "open('gen.txt', 'w').write('partial\\n')\nraise SystemExit(3)\n"
    world = gen_world(tmp_path, extra={"tools/half.py": half})
    world.declare([entry(command="%s tools/half.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and got["scratchRemoved"] is True, got


def test_a_write_tree_that_fails_refuses_unresolved(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv == ["write-tree"], code=128))
    assert got["reason"] == MC.REASON_UNRESOLVED and got["scratchRemoved"] is True, got


def test_a_staged_delta_read_that_fails_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: "--no-renames" in argv, code=128))
    assert got["reason"] == MC.REASON_GIT_FAILED and "staged tree" in got["detail"], got
    assert got["scratchRemoved"] is True


def test_a_commit_that_fails_refuses_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(lambda argv: argv[0] == "commit", code=1))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["commit"] is None and got["scratchRemoved"] is True


def test_a_final_head_read_that_fails_refuses_git_failed_and_names_no_commit(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    seen = []

    def make(cwd):
        real = R.production_git(cwd)

        def run(argv):
            if argv == ["rev-parse", "HEAD"]:
                seen.append(argv)
                if len(seen) == 2:  # the first read checks the scratch worktree, the second reads the commit
                    return 128, ""
            return real(argv)
        return run

    got = world.resolve(git=make)
    assert got["reason"] == MC.REASON_GIT_FAILED and "HEAD could not be read" in got["detail"], got
    assert got["commit"] is None and got["scratchRemoved"] is True


ARGV_SCRIPT = "import sys\nopen('gen.txt', 'w').write(sys.argv[1] + '\\n')\n"


def test_the_resolver_never_pushes_or_runs_a_shell(tmp_path, monkeypatch):
    # a shell would expand the variable; the resolver hands the recipe its argument literally
    monkeypatch.setenv("MECHANICAL_TEST_VALUE", "expanded")
    world = gen_world(tmp_path, extra={"tools/argv.py": ARGV_SCRIPT})
    world.declare([entry(command="%s tools/argv.py $MECHANICAL_TEST_VALUE" % PY)])
    make, calls = world.recording()
    got = world.resolve(git=make)
    assert got["outcome"] == MC.OUTCOME_COMMITTED
    assert not any(argv and argv[0] in ("push", "fetch", "pull") for argv in calls)
    assert blob(world.root, got["commit"], "gen.txt") == "$MECHANICAL_TEST_VALUE\n"


def test_the_resolver_runs_only_merge_tree_and_worktree_add_and_remove_through_the_callers_checkout(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    make, calls = world.recording()
    got = world.resolve(git=make)
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert len(make.by_cwd) == 2 and world.root in make.by_cwd, list(make.by_cwd)
    assert {" ".join(argv[:2]) if argv[0] == "worktree" else argv[0] for argv in make.by_cwd[world.root]} == {
        "merge-tree", "worktree add", "worktree remove"}
    assert not any("prune" in argv for argv in calls)


# --- row 11: nothing declared --------------------------------------------------------------------------------------


def test_row_11_nothing_declared_refuses_with_the_reason_read_entries_gave(tmp_path):
    world = gen_world(tmp_path)
    make, calls = world.recording()
    got = world.resolve(git=make)
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.read_entries(world.decl)["reason"] == MC.REASON_NONE_DECLARED
    assert calls == [] and not world.merge_in_progress()


def test_row_11_a_malformed_declaration_refuses_declaration_malformed(tmp_path):
    world = gen_world(tmp_path)
    CM.write_project_config_item(world.decl, SLUG, "not-a-list")
    got = world.resolve()
    assert got["reason"] == MC.REASON_DECLARATION_MALFORMED and got["detail"] == PC.REASON_MECHANICAL_NOT_A_LIST
    assert got["scratch"] is None


def test_row_11_an_unreadable_declaration_refuses_declaration_unreadable(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    Path(CM.core_path(world.decl, persist_backfill=False)).write_text("corrupt calibration\n", encoding="utf-8")
    got = world.resolve()
    assert got["reason"] == MC.REASON_DECLARATION_UNREADABLE and got["scratch"] is None, got


# --- the layer-1 fix order's rows ----------------------------------------------------------------------------------


def test_fix_row_1_a_generator_whose_command_is_true_refuses_and_leaves_the_callers_checkout_alone(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="true")])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "gen.txt" in got["detail"] and "left it as it was seeded" in got["detail"], got
    assert got["commit"] is None and got["scratchRemoved"] is True
    assert not os.path.exists(got["scratch"]) and not os.path.exists(os.path.dirname(got["scratch"]))
    assert git(world.root, "rev-parse", "HEAD") == world.head
    assert git(world.root, "symbolic-ref", "HEAD") == "refs/heads/pr"
    assert git(world.root, "status", "--porcelain", "--untracked-files=all", "--ignored") == ""


def test_fix_row_2_a_generator_that_skips_an_existing_file_refuses(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/skip.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "gen.txt" in got["detail"], got
    assert "left it as it was seeded" in got["detail"] and got["commit"] is None and got["scratchRemoved"] is True


def test_fix_row_3_a_command_that_appends_to_the_conflicted_file_refuses_with_the_marker_detail(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/append.py gen.txt more" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "gen.txt" in got["detail"], got
    assert "holds a git conflict-marker line" in got["detail"] and "seeded" not in got["detail"], got
    assert got["commit"] is None and got["scratchRemoved"] is True


def test_fix_row_4_the_head_coverage_call_shape_refuses_a_command_that_leaves_gits_conflict_block(tmp_path):
    world = gen_world(tmp_path)
    run = R.production_git(world.root)
    merged = MC.merge_conflicts(run, world.head, world.base)
    # a merge commit that holds git's own conflict block, made by git itself: merge, add, commit
    merging = subprocess.run(["git", "-C", world.root, *IDENT, "merge", "--no-ff", "--no-commit", world.base],
                             capture_output=True, text=True)
    assert merging.returncode == 1, (merging.stdout, merging.stderr)
    git(world.root, "add", "-A")
    git(world.root, "commit", "-q", "--no-edit")
    assert "<<<<<<< HEAD" in world.read("gen.txt")
    # p2 is the base's side, the conflicted tree is merge-tree's
    nothing = MC.seed_and_run(run, world.root, merged["conflicts"], [entry(command="true")], world.base,
                              merged["tree"], 30)
    assert nothing["ok"] is False and nothing["reason"] == MC.REASON_COMMAND_FAILED, nothing
    assert "gen.txt" in nothing["detail"] and "left it as it was seeded" in nothing["detail"]
    real = MC.seed_and_run(run, world.root, merged["conflicts"], [GENERATOR], world.base, merged["tree"], 30)
    assert real == {"ok": True, "reason": None, "detail": None}
    assert world.read("gen.txt") == "first=a-pr last=g-main\n"


def test_fix_row_5_a_ledger_command_that_does_nothing_refuses(tmp_path):
    world = World(tmp_path, LEDGER_PR, LEDGER_MAIN)
    world.declare([{**LEDGER, "command": "true"}])
    got = world.resolve()
    # committed, the base's side would stand and the pull request's own line be lost
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "ledger.txt" in got["detail"], got
    assert "left it as it was seeded" in got["detail"] and got["commit"] is None


def test_fix_row_5_a_ledger_the_base_removed_whose_command_does_nothing_refuses(tmp_path):
    world = ledger_dropped_world(tmp_path)
    world.declare([{**LEDGER, "command": "true"}])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "ledger.txt" in got["detail"], got
    assert "left it as it was seeded" in got["detail"] and got["commit"] is None


def test_fix_row_6_a_generated_file_with_a_line_of_equals_signs_is_committed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/setext.py" % PY)])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert blob(world.root, got["commit"], "gen.txt") == "Title\n=======\nbody\n"


@pytest.mark.parametrize("data, holds", [
    (b"a\n<<<<<<< pr\nx\n", True), (b"<<<<<<<\n", True), (b"||||||| base\n", True), (b">>>>>>>\r\n", True),
    (b">>>>>>> main", True), (b"ok\n=======\n", False), (b"ok\r\n=======\r\n", False),
    (b"x <<<<<<< y\n", False), (b"<<<<<<<x\n", False), (b"", False),
])
def test_the_marker_rule_reads_git_blocks_and_not_a_heading_underline(data, holds):
    assert MC._holds_marker(data) is holds


@pytest.mark.parametrize("data, width, holds", [
    (b"<<<<<<<<<<<< pr\n", 12, True), (b">>>>>>>>>>>>\n", 12, True), (b"<<<<<<< pr\n", 12, True),
    (b"<<<<<<<<<<<< pr\n", 7, False), (b"<<<<<<<<<<<<< pr\n", 12, False), (b"||| x\n", 3, True),
])
def test_the_marker_rule_reads_the_width_git_used_and_the_default(data, width, holds):
    assert MC._holds_marker(data, width) is holds


@pytest.mark.parametrize("size", ["wide", "\u00b2", "0"])
def test_a_path_whose_marker_width_cannot_be_read_refuses(tmp_path, monkeypatch, size):
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path, extra={".gitattributes": "gen.txt conflict-marker-size=%s\n" % size})
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "is not a width" in got["detail"], got
    assert got["commit"] is None


# an untracked attributes file (no undeclared-change check sees it) that sets the width back after git seeded at 12
REWIDTH = ("import os, subprocess\n"
           "path = subprocess.run(['git', 'rev-parse', '--git-path', 'info/attributes'], capture_output=True, text=True,\n"
           "                      check=True).stdout.strip()\n"
           "os.makedirs(os.path.dirname(path), exist_ok=True)\n"
           "open(path, 'a').write('gen.txt conflict-marker-size=7\\n')\n"
           "open('gen.txt', 'w').write('<<<<<<<<<<<< pr\\nfirst=a-pr last=g-main\\n>>>>>>>>>>>> main\\n')\n")


def test_a_recipe_that_drops_the_marker_width_still_has_its_markers_read_at_the_seeded_width(tmp_path, monkeypatch):
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path, extra={".gitattributes": "gen.txt conflict-marker-size=12\n", "tools/rewidth.py": REWIDTH})
    world.declare([entry(command="%s tools/rewidth.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "holds a git conflict-marker line" in got["detail"], got
    assert got["commit"] is None


# keeps git's conflict block but writes it in UTF-16, and tells git (untracked attributes) to stage the path from UTF-16
TRANSCODE = ("import os, subprocess\n"
             "path = subprocess.run(['git', 'rev-parse', '--git-path', 'info/attributes'], capture_output=True, text=True,\n"
             "                      check=True).stdout.strip()\n"
             "os.makedirs(os.path.dirname(path), exist_ok=True)\n"
             "open(path, 'a').write('gen.txt working-tree-encoding=UTF-16\\n')\n"
             "block = '<<<<<<< pr\\nfirst=a-pr last=g-main\\n>>>>>>> main\\n'\n"
             "open('gen.txt', 'wb').write(block.encode('utf-16'))\n")
DELETE = "import os\nos.remove('gen.txt')\n"


def test_a_recipe_that_moves_the_path_to_another_encoding_still_has_its_markers_read(tmp_path, monkeypatch):
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path, extra={"tools/transcode.py": TRANSCODE})
    world.declare([entry(command="%s tools/transcode.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "holds a git conflict-marker line" in got["detail"], got
    assert got["commit"] is None


def test_a_recipe_that_removes_a_path_with_an_unreadable_width_is_not_refused_for_the_width(tmp_path, monkeypatch):
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path, extra={".gitattributes": "gen.txt conflict-marker-size=wide\n", "tools/delete.py": DELETE})
    world.declare([entry(command="%s tools/delete.py" % PY)])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got


def test_a_path_with_a_working_tree_encoding_is_read_in_it(tmp_path, monkeypatch):
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path, extra={".gitattributes": "gen.txt working-tree-encoding=ISO-8859-1\n"})
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    marked = "<<<<<<< pr\n".encode("utf-16")
    assert not MC._holds_marker(marked) and MC._holds_marker(MC._as_text(marked, "UTF-16"))
    assert MC._as_text(b"x", "no-such-encoding") is None and MC._as_text(b"\xff", "UTF-8") is None


def test_a_recipe_runs_with_gits_routing_variables_cleared(tmp_path, monkeypatch):
    # an inherited GIT_INDEX_FILE would send a recipe's own git calls to the caller's index
    envs = []

    class Spy(subprocess.Popen):
        def __init__(self, *args, **kwargs):
            envs.append(kwargs.get("env"))
            super().__init__(*args, **kwargs)

    monkeypatch.setattr(MC.subprocess, "Popen", Spy)
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path)
    (tmp_path / "stray").write_text("stray\n")
    stray = git(world.root, "hash-object", "-w", str(tmp_path / "stray"))
    scratch = tmp_path / "scratch"
    scratch.mkdir()
    subprocess.run(["git", "init", "-q", str(scratch)], check=True)
    index = os.path.join(world.root, ".git", "index")
    before = open(index, "rb").read()
    monkeypatch.setenv("GIT_INDEX_FILE", index)
    monkeypatch.setenv("GIT_DIR", os.path.join(world.root, ".git"))
    envs.clear()  # the spy patches the shared subprocess module, so the fixture's own git calls came through it
    got = MC._run_command(str(scratch), "git update-index --add --cacheinfo 100644,%s,stray.txt" % stray, 30)
    assert len(envs) == 1 and not set(envs[0]) & set(MC.git_routing.GIT_ROUTING_VARS), envs
    assert envs[0]["PATH"] == os.environ["PATH"]
    assert got is None and open(index, "rb").read() == before, got
    monkeypatch.delenv("GIT_INDEX_FILE")
    monkeypatch.delenv("GIT_DIR")
    assert git(str(scratch), "ls-files", "--cached") == "stray.txt"


def test_fix_row_7_a_survivor_list_that_is_not_empty_refuses_and_stops_the_group(tmp_path, monkeypatch):
    # the refusal branch alone, with the survivors named by the test, so it runs where /proc and ps cannot see
    stopped = []
    real_kill = MC._kill_group
    monkeypatch.setattr(MC, "_kill_group", lambda pgid: (stopped.append(pgid), real_kill(pgid))[1])
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [4242, 4243])
    got = MC._run_command(str(tmp_path), "true", 30)
    assert got is not None and got.endswith("exited but left a process running (pid 4242, 4243)"), got
    assert len(stopped) == 1
    stopped.clear()
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    assert MC._run_command(str(tmp_path), "true", 30) is None and stopped == []


NO_PROC = "this platform has no /proc"


# each case reads through one reader alone, the other turned off, so a reader that breaks fails its case; the skips are the
# shared guard's (proc_namespace: only in the claude write sandbox), never a skip on the production reader's own answer
@pytest.mark.parametrize("reader", [
    pytest.param("proc", marks=pytest.mark.proc_containment),
    pytest.param("ps", marks=pytest.mark.process_listing),
])
def test_fix_row_7_a_process_left_running_after_the_command_exits_refuses_and_is_stopped(tmp_path, monkeypatch, reader):
    if reader == "ps":
        monkeypatch.setattr(MC, "_read_proc", lambda: None)
    else:
        if not os.path.isdir("/proc"):
            pytest.skip(NO_PROC)
        monkeypatch.setattr(MC, "_read_ps", lambda: None)
    pidfile = str(tmp_path / "child.pid")
    world = gen_world(tmp_path, extra={"tools/straggler.py": STRAGGLER})
    world.declare([entry(command="%s tools/straggler.py %s" % (PY, shlex.quote(pidfile)))])
    got = world.resolve(timeout=30)
    pid = int(Path(pidfile).read_text())
    try:
        assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_COMMAND_FAILED, got
        assert "left a process running" in got["detail"] and str(pid) in got["detail"], got
        assert got["commit"] is None and got["scratchRemoved"] is True
        deadline = time.monotonic() + 5
        while alive(pid) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not alive(pid)
    finally:
        if alive(pid):
            os.kill(pid, signal.SIGKILL)


def test_a_proc_that_is_not_this_namespaces_own_is_not_trusted(monkeypatch):
    monkeypatch.setattr(MC, "_read_proc", lambda: None)
    monkeypatch.setattr(MC, "_read_ps", lambda: [(77, "S", 77)])
    monkeypatch.setattr(MC, "_proc_is_ours", lambda: True)  # the host's own /proc is not what this case reads
    assert MC._group_survivors(77, 77) == []
    monkeypatch.setattr(MC, "_proc_is_ours", lambda: False)
    assert MC._group_survivors(77, 77) is None


@pytest.mark.proc_containment
def test_this_processs_own_proc_is_trusted():
    assert MC._proc_is_ours() is True


def test_fix_row_8_a_leftover_check_that_cannot_be_made_counts_the_command_as_failed(tmp_path, monkeypatch):
    monkeypatch.setattr(MC, "_read_proc", lambda: None)
    monkeypatch.setattr(MC, "_read_ps", lambda: None)
    assert MC._group_survivors(1, 1) is None
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "could not tell whether it left a process running" in got["detail"], got
    assert got["commit"] is None and got["scratchRemoved"] is True


def foreign_proc_world(tmp_path, monkeypatch, ps_rows):
    """A resolution world whose ``/proc`` lists another pid namespace (no row for the leader) and whose ``ps`` answers
    ``ps_rows(leader)`` (None: it cannot answer). The leader's pid is read off the last ``Popen`` the runner made."""
    pids = []

    class Spy(subprocess.Popen):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            pids.append(self.pid)

    monkeypatch.setattr(MC.subprocess, "Popen", Spy)
    monkeypatch.setattr(MC, "_read_proc", lambda: [(pids[-1] + 100000, "S", pids[-1] + 100000)])
    monkeypatch.setattr(MC, "_read_ps", lambda: None if ps_rows is None else ps_rows(pids[-1]))
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    return world


def test_a_foreign_proc_listing_and_no_ps_refuses_could_not_tell(tmp_path, monkeypatch):
    world = foreign_proc_world(tmp_path, monkeypatch, None)
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "could not tell whether it left a process running" in got["detail"], got
    assert got["commit"] is None and got["scratchRemoved"] is True


def test_a_foreign_proc_listing_and_a_foreign_ps_listing_refuses_could_not_tell(tmp_path, monkeypatch):
    world = foreign_proc_world(tmp_path, monkeypatch, lambda leader: [(leader + 200000, "S", leader + 200000)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "could not tell whether it left a process running" in got["detail"], got
    assert got["commit"] is None


def test_a_foreign_proc_listing_falls_back_to_a_ps_listing_that_holds_the_leader(tmp_path, monkeypatch):
    world = foreign_proc_world(tmp_path, monkeypatch, lambda leader: [(leader, "Z", leader)])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got


def test_a_foreign_proc_listing_and_a_ps_listing_with_a_live_group_member_refuses_and_stops_the_group(
        tmp_path, monkeypatch):
    stopped = []
    real_kill = MC._kill_group
    monkeypatch.setattr(MC, "_kill_group", lambda pgid: (stopped.append(pgid), real_kill(pgid))[1])
    world = foreign_proc_world(
        tmp_path, monkeypatch, lambda leader: [(leader, "Z", leader), (leader + 1, "S", leader)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "left a process running" in got["detail"] and "could not tell" not in got["detail"], got
    assert got["commit"] is None and len(stopped) == 1


def test_group_survivors_trusts_a_listing_only_when_it_holds_the_leader(monkeypatch):
    ours = [(10, "Z", 10), (11, "S", 10), (12, "S", 10), (13, "Z", 10), (14, "S", 99)]
    foreign = [(500, "S", 10), (501, "S", 10)]
    monkeypatch.setattr(MC, "_read_proc", lambda: foreign)
    monkeypatch.setattr(MC, "_read_ps", lambda: foreign)
    assert MC._group_survivors(10, 10) is None
    monkeypatch.setattr(MC, "_read_ps", lambda: ours)
    assert MC._group_survivors(10, 10) == [11, 12]
    monkeypatch.setattr(MC, "_read_proc", lambda: [(10, "Z", 10)])
    monkeypatch.setattr(MC, "_read_ps", lambda: pytest.fail("ps is not asked when /proc holds the leader"))
    assert MC._group_survivors(10, 10) == []
    monkeypatch.setattr(MC, "_read_proc", lambda: None)
    monkeypatch.setattr(MC, "_read_ps", lambda: None)
    assert MC._group_survivors(10, 10) is None


@pytest.mark.proc_containment
def test_the_leftover_check_lists_a_live_member_of_the_group_and_not_the_leader(tmp_path, monkeypatch):
    if not os.path.isdir("/proc"):
        pytest.skip(NO_PROC)
    monkeypatch.setattr(MC, "_read_ps", lambda: None)  # the /proc reader alone answers, so its break fails here
    # the leader starts its own member, so the member inherits the leader's group (setpgid refuses a
    # move into a group of another session, so the test cannot place a member there itself)
    leader = (
        "import subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, \"-c\", \"import time; time.sleep(30)\"])\n"
        "print(child.pid, flush=True)\n"
        "time.sleep(30)\n"
    )
    proc = subprocess.Popen(
        [sys.executable, "-c", leader], start_new_session=True, stdout=subprocess.PIPE, text=True)
    try:
        member_pid = int(proc.stdout.readline())
        assert MC._group_survivors(proc.pid, proc.pid) == [member_pid]
        assert MC._group_survivors(proc.pid + 100000, proc.pid) == []
    finally:
        os.killpg(proc.pid, signal.SIGKILL)
        proc.wait()
        proc.stdout.close()


def test_fix_row_9_the_callers_checkout_is_never_touched_and_a_file_there_the_merge_writes_does_not_refuse(tmp_path):
    # the base brings in local.env (ignored in the caller's checkout) and notes.txt (untracked there)
    world = World(tmp_path, GEN_PR, {**GEN_MAIN, "local.env": "from-base\n", "notes.txt": "from-base\n"})
    world.declare([GENERATOR])
    _exclude(world, "local.env")
    world.write("local.env", "my-local-secret\n")
    world.write("notes.txt", "my untracked notes\n")
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert world.read("local.env") == "my-local-secret\n" and world.read("notes.txt") == "my untracked notes\n"
    assert git(world.root, "rev-parse", "HEAD") == world.head
    assert git(world.root, "symbolic-ref", "HEAD") == "refs/heads/pr"
    status = git(world.root, "status", "--porcelain", "--untracked-files=all", "--ignored")
    assert sorted(status.splitlines()) == ["!! local.env", "?? notes.txt"]
    assert git(world.root, "cat-file", "-t", got["commit"]) == "commit"
    parents = git(world.root, "rev-list", "--parents", "-n", "1", got["commit"]).split()
    assert parents == [got["commit"], world.head, world.base]
    assert blob(world.root, got["commit"], "local.env") == "from-base\n"


def test_fix_row_10_a_worktree_remove_that_fails_leaves_the_scratch_and_says_so(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    calls = []

    def seam(cwd):
        real = R.production_git(cwd)

        def run(argv):
            calls.append(list(argv))
            if argv[:2] == ["worktree", "remove"]:
                return 1, ""
            return real(argv)
        return run

    got = world.resolve(solo=False, git=seam)
    try:
        assert got["outcome"] == MC.OUTCOME_COMMITTED and got["scratchRemoved"] is False, got
        assert os.path.isdir(got["scratch"]), got
        assert os.path.realpath(got["scratch"]) in world.worktrees()
        # nothing deleted it by hand and nothing pruned the registration
        assert sum(1 for argv in calls if argv[:2] == ["worktree", "remove"]) == 1
        assert not any("prune" in argv for argv in calls)
    finally:
        git(world.root, "worktree", "remove", "--force", got["scratch"])
        os.rmdir(os.path.dirname(got["scratch"]))
    world.only_the_caller()


@pytest.mark.parametrize("case", ["undeclared", "no-conflict", "none-declared", "bad-sha", "bad-base"])
def test_fix_row_11_a_refusal_before_any_scratch_names_none_and_registers_no_worktree(tmp_path, case):
    declared, kwargs, reason = True, {}, None
    if case == "undeclared":
        world, reason = World(tmp_path, {**GEN_PR, **OTHER_PR}, {**GEN_MAIN, **OTHER_MAIN}), MC.REASON_UNDECLARED_FILES
    elif case == "no-conflict":
        world, reason = World(tmp_path, OTHER_PR, LEDGER_MAIN), MC.REASON_NO_CONFLICT
    elif case == "none-declared":
        world, reason, declared = gen_world(tmp_path), MC.REASON_NONE_DECLARED, False
    else:
        world, reason = gen_world(tmp_path), MC.REASON_INPUT_INVALID
        kwargs = {"head": "main"} if case == "bad-sha" else {"base": "a" * 39}
    if declared:
        world.declare([GENERATOR])
    make, calls = world.recording()
    got = world.resolve(git=make, **kwargs)
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == reason, got
    assert got["scratch"] is None and got["scratchRemoved"] is None, got
    assert not any(argv[0] == "worktree" for argv in calls)
    world.only_the_caller()


@pytest.mark.parametrize("which", ["head", "base"])
@pytest.mark.parametrize("bad", ["main", "abc123", "", "G" * 40, "a" * 39, None])
def test_a_sha_that_is_not_a_full_40_hex_refuses_input_invalid(tmp_path, which, bad):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(**{which: bad})
    assert got["reason"] == MC.REASON_INPUT_INVALID and which in got["detail"], got
    assert got["scratch"] is None and got["scratchRemoved"] is None


def test_fix_row_12_a_clean_finish_sends_no_group_signal(tmp_path, monkeypatch):
    sent = []
    real = os.killpg
    monkeypatch.setattr(os, "killpg", lambda *args: (sent.append(args), real(*args))[1])
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert MC._run_command(world.root, "true", 30) is None
    assert sent == []


# --- row 12: the CLI -----------------------------------------------------------------------------------------------


def run_cli(*args):
    proc = subprocess.run([sys.executable, _SCRIPT, *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def test_row_12_the_cli_prints_a_refusal_and_exits_1(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/fail.py" % PY)])
    code, out, err = run_cli("resolve", "--repo", world.root, "--head", world.head, "--base", world.base,
                             "--declarations-from", world.decl)
    assert code == 1, (out, err)
    payload = json.loads(out)
    assert payload["outcome"] == MC.OUTCOME_REFUSED and payload["reason"] == MC.REASON_COMMAND_FAILED
    assert payload["scratchRemoved"] is True and "aborted" not in payload
    world.only_the_caller()


def test_row_12_the_cli_commits_and_exits_0(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    before = world.snapshot()
    code, out, err = run_cli("resolve", "--repo", world.root, "--head", world.head, "--base", world.base,
                             "--declarations-from", world.decl, "--timeout", "30")
    assert code == 0, (out, err)
    payload = json.loads(out)
    assert payload["outcome"] == MC.OUTCOME_COMMITTED and payload["ok"] is True
    assert git(world.root, "cat-file", "-t", payload["commit"]) == "commit"
    assert world.snapshot() == before and git(world.root, "rev-parse", "HEAD") == world.head
    world.only_the_caller()


def test_row_12_the_cli_entries_prints_read_entries_and_exits_0(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    code, out, err = run_cli("entries", "--cwd", world.decl)
    assert code == 0, (out, err)
    assert json.loads(out) == {"entries": [GENERATOR], "reason": None, "detail": None}


def test_row_12_the_cli_exits_2_on_a_usage_error_and_no_longer_takes_worktree(tmp_path):
    code, out, err = run_cli("resolve", "--repo", "x")
    assert code == 2 and out == ""
    world = gen_world(tmp_path)
    code, out, err = run_cli("resolve", "--worktree", world.root, "--head", world.head, "--base", world.base,
                             "--declarations-from", world.decl)
    assert code == 2 and out == ""


# --- seed_and_run, called by the head-coverage check as well -------------------------------------------------------


def test_seed_and_run_seeds_a_ledger_from_the_base_and_a_generator_from_the_conflicted_tree(tmp_path):
    world = World(tmp_path, {**GEN_PR, **LEDGER_PR}, {**GEN_MAIN, **LEDGER_MAIN})
    run = R.production_git(world.root)
    merged = MC.merge_conflicts(run, world.head, world.base)
    # start a real merge so the paths are unmerged, then replay
    assert run(["-c", "rerere.enabled=false", "merge", "--no-ff", "--no-commit", world.base])[0] == 1
    recipe = [GENERATOR, LEDGER]
    got = MC.seed_and_run(run, world.root, merged["conflicts"], recipe, world.base, merged["tree"], 30)
    assert got == {"ok": True, "reason": None, "detail": None}
    assert world.read("ledger.txt") == "l0\nmain-line\npr-line\n"
    assert world.read("gen.txt") == "first=a-pr last=g-main\n"
    assert git(world.root, "ls-files", "-u") == ""


def test_seed_and_run_runs_each_matched_recipe_once_in_declaration_order(tmp_path):
    # called directly: the generator matches two conflicts and sorts first by path, the ledger is declared first
    world = World(tmp_path, {**GEN_PR, **LEDGER_PR, **OTHER_PR}, {**GEN_MAIN, **LEDGER_MAIN, **OTHER_MAIN},
                  extra={"tools/order_gen.py": ORDER_GEN, "tools/order_ledger.py": ORDER_LEDGER})
    run = R.production_git(world.root)
    merged = MC.merge_conflicts(run, world.head, world.base)
    assert merged["conflicts"] == ["gen.txt", "ledger.txt", "other.txt"], merged
    assert run(["-c", "rerere.enabled=false", "merge", "--no-ff", "--no-commit", world.base])[0] == 1
    recipe = [{"pattern": "ledger.txt", "rule": "ledger", "command": "%s tools/order_ledger.py" % PY},
              {"pattern": "*.txt", "rule": "generator", "command": "%s tools/order_gen.py" % PY}]
    got = MC.seed_and_run(run, world.root, merged["conflicts"], recipe, world.base, merged["tree"], 30)
    assert got == {"ok": True, "reason": None, "detail": None}
    assert world.read("replay.txt") == "ledger\ngenerator\n"


def test_every_accepted_rule_has_a_replay_decision():
    assert set(MC.SEED_FROM) == set(PC.MECHANICAL_RULES)


def test_seed_and_run_refuses_a_rule_with_no_replay_decision_before_seeding(tmp_path):
    make, calls = gen_world(tmp_path).recording()
    future = {"pattern": "gen.txt", "rule": "future-rule", "command": "true"}
    got = MC.seed_and_run(make(str(tmp_path)), str(tmp_path), ["gen.txt"], [future], "a" * 40, "b" * 40, 5)
    assert got["ok"] is False and got["reason"] == MC.REASON_DECLARATION_MALFORMED and "future-rule" in got["detail"]
    assert calls == []


def test_seed_and_run_names_a_path_with_no_declared_entry_git_failed(tmp_path):
    got = MC.seed_and_run(lambda argv: (0, ""), str(tmp_path), ["z.txt"], [GENERATOR], "a" * 40, "b" * 40, 5)
    assert got["ok"] is False and got["reason"] == MC.REASON_GIT_FAILED and "z.txt" in got["detail"]


# --- the one literal pin: the behaviour tests above compare against the module's constants -------------------------


def test_the_reason_and_outcome_spellings_are_pinned_once():
    # the CLI prints these words for a caller to read, so their spelling is pinned here, and only here
    assert MC.REASONS == (
        "none-declared", "declaration-malformed", "declaration-unreadable", "undeclared-files",
        "input-invalid", "no-conflict", "git-failed", "conflicts-differ", "command-failed",
        "undeclared-changes", "unresolved",
    )
    assert (MC.OUTCOME_COMMITTED, MC.OUTCOME_REFUSED) == ("committed", "refused")
