# plugins/superheroes/lib/tests/test_mechanical_conflict_2704.py
"""Issue 2704: declared mechanical files (calibration item 24) and the conflict resolver, on real repositories.

A project declares the files a machine reproduces; ``mechanical_conflict.resolve`` brings a pull request current when
every file that conflicts is declared, in one merge commit, and refuses everything else before anything is committed.

Rows: 1 the validator; 2 ``read_entries``; 3 ``match`` / ``plan``; 4 a generator conflict is committed; 5 a ledger
conflict is committed; 6 a mixed conflict refuses before the merge starts; 7 a dirty worktree refuses; 8 a clean merge
refuses ``no-conflict``; 9 a command that also writes an undeclared file refuses; 10 a failing command refuses;
11 nothing declared refuses; 12 the CLI. The fail-closed edges (git failing at each step, a timeout, an OSError) follow.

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


class World:
    """A repository on ``pr`` (the pull request) beside ``main`` (the moved base), and a separate directory that
    holds the calibration. ``head`` and ``base`` are the two tips."""

    def __init__(self, tmp_path, pr, main, extra=None):
        self.root = str(tmp_path / "repo")
        self.decl = str(tmp_path / "decl")
        for path in (self.root, self.decl):
            os.makedirs(path)
            git(path, "init", "-q", "-b", "main")
        CM.write(self.decl, dict(CORE_FACTS), "confirmed")
        files = {"src.txt": SRC, "gen.txt": "first=a last=g\n", "ledger.txt": "l0\n", "other.txt": "o0\n",
                 "tools/gen.py": GEN_SCRIPT, "tools/stray.py": STRAY_SCRIPT, "tools/append.py": APPEND_SCRIPT,
                 "tools/fail.py": FAIL_SCRIPT, "tools/sleep.py": SLEEP_SCRIPT, **(extra or {})}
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

    def status(self):
        return git(self.root, "status", "--porcelain", "--untracked-files=all")

    def resolve(self, **kwargs):
        return MC.resolve(self.root, self.head, self.base, self.decl, **kwargs)

    def recording(self):
        """A git runner over the repository that notes every argv it is given."""
        real = R.production_git(self.root)
        calls = []

        def run(argv):
            calls.append(list(argv))
            return real(argv)
        return run, calls


def merge_started(calls):
    return any("merge" in argv for argv in calls)


def tampered(world, predicate, code=1, text="", real_first=False):
    """A git runner that answers ``(code, text)`` for the argv ``predicate`` picks (after running the real command
    when ``real_first``) and is the real runner for every other."""
    real = R.production_git(world.root)

    def run(argv):
        if predicate(argv):
            if real_first:
                real(argv)
            return code, text
        return real(argv)
    return run


def gen_world(tmp_path, **kwargs):
    return World(tmp_path, GEN_PR, GEN_MAIN, **kwargs)


def entry(**changes):
    return {**GENERATOR, **changes}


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
    second = '"mechanicalFiles": %s,\n    "mechanicalFiles":' % json.dumps([LEDGER])
    assert text.count('"mechanicalFiles":') == 1
    path.write_text(text.replace('"mechanicalFiles":', second, 1), encoding="utf-8")
    got = MC.read_entries(world.decl)
    assert got["entries"] == [] and got["reason"] == MC.REASON_DECLARATION_UNREADABLE, got
    assert "duplicate-core-key" in got["detail"]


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
    assert got["conflicts"] == ["gen.txt"] and got["undeclared"] == [] and got["aborted"] is False
    parents = git(world.root, "rev-list", "--parents", "-n", "1", got["commit"]).split()
    assert parents == [got["commit"], world.head, world.base]
    assert git(world.root, "rev-parse", "HEAD") == got["commit"]
    assert world.read("gen.txt") == "first=a-pr last=g-main\n"
    assert "a-pr" in world.read("src.txt") and "g-main" in world.read("src.txt")
    assert world.status() == "" and not world.merge_in_progress()


def test_row_4_a_generator_path_is_seeded_with_gits_conflicted_text_before_its_command_runs(tmp_path):
    seen = "open('seen.txt', 'w').write(open('gen.txt').read())\n"
    world = gen_world(tmp_path, extra={"tools/peek.py": seen + GEN_SCRIPT})
    # *.txt declares gen.txt (the conflict) and seen.txt (the copy of the seed the command leaves behind)
    world.declare([entry(command="%s tools/peek.py" % PY, pattern="*.txt")])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    seed = world.read("seen.txt")
    assert "<<<<<<<" in seed and "=======" in seed and ">>>>>>>" in seed
    assert world.read("gen.txt") == "first=a-pr last=g-main\n"


def test_row_5_a_ledger_conflict_is_committed_as_the_bases_version_plus_the_commands_line(tmp_path):
    world = World(tmp_path, LEDGER_PR, LEDGER_MAIN)
    world.declare([LEDGER])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert world.read("ledger.txt") == "l0\nmain-line\npr-line\n"
    parents = git(world.root, "rev-list", "--parents", "-n", "1", got["commit"]).split()
    assert parents[1:] == [world.head, world.base]
    assert world.status() == ""


def test_row_5_a_ledger_path_the_base_removed_is_removed_before_the_command_runs(tmp_path):
    # the base deletes the ledger, the pull request edits it: modify/delete conflict; the base's side has no file
    world = World(tmp_path, LEDGER_PR, OTHER_MAIN)
    git(world.root, "checkout", "-q", "main")
    git(world.root, "rm", "-q", "ledger.txt")
    git(world.root, "commit", "-q", "-m", "base drops the ledger")
    world.base = git(world.root, "rev-parse", "HEAD")
    git(world.root, "checkout", "-q", "pr")
    world.declare([LEDGER])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert world.read("ledger.txt") == "pr-line\n"


# --- row 6: a mixed conflict refuses before the merge starts -------------------------------------------------------


def test_row_6_a_mixed_conflict_refuses_before_any_merge_starts(tmp_path):
    world = World(tmp_path, {**GEN_PR, **OTHER_PR}, {**GEN_MAIN, **OTHER_MAIN})
    world.declare([GENERATOR])
    run, calls = world.recording()
    got = world.resolve(git=run)
    assert not merge_started(calls), calls
    assert not world.merge_in_progress()
    assert git(world.root, "rev-parse", "HEAD") == world.head
    assert world.status() == ""
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_UNDECLARED_FILES, got
    assert got["undeclared"] == ["other.txt"] and got["conflicts"] == ["gen.txt", "other.txt"]
    assert got["commit"] is None and got["aborted"] is False and got["ok"] is False
    assert "other.txt" in got["detail"] and "gen.txt" not in got["detail"]


def test_row_6_a_conflict_that_is_wholly_undeclared_names_every_path(tmp_path):
    world = World(tmp_path, {**LEDGER_PR, **OTHER_PR}, {**LEDGER_MAIN, **OTHER_MAIN})
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["reason"] == MC.REASON_UNDECLARED_FILES and got["undeclared"] == ["ledger.txt", "other.txt"]


# --- row 7: a dirty worktree ---------------------------------------------------------------------------------------


def test_row_7_an_untracked_file_refuses_and_nothing_is_touched(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    world.write("scratch.txt", "mine\n")
    run, calls = world.recording()
    got = world.resolve(git=run)
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE, got
    assert not merge_started(calls) and not world.merge_in_progress()
    assert git(world.root, "rev-parse", "HEAD") == world.head
    assert world.status() == "?? scratch.txt"
    assert world.read("scratch.txt") == "mine\n"


def test_row_7_a_modified_tracked_file_refuses(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    world.write("other.txt", "edited\n")
    assert world.resolve()["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE
    assert world.read("other.txt") == "edited\n"


def test_row_7_a_head_that_is_not_the_pull_request_head_refuses(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    git(world.root, "checkout", "-q", "main")
    got = world.resolve()
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and "HEAD" in got["detail"]
    assert git(world.root, "rev-parse", "HEAD") == world.base


@pytest.mark.parametrize("which", ["head", "base"])
@pytest.mark.parametrize("bad", ["main", "abc123", "", "G" * 40, "a" * 39, None])
def test_row_7_a_sha_that_is_not_a_full_40_hex_refuses(tmp_path, which, bad):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    args = {"head": world.head, "base": world.base, which: bad}
    got = MC.resolve(world.root, args["head"], args["base"], world.decl)
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and which in got["detail"], got
    assert not world.merge_in_progress() and world.status() == ""


# --- row 8: a clean merge ------------------------------------------------------------------------------------------


def test_row_8_a_clean_merge_refuses_no_conflict(tmp_path):
    world = World(tmp_path, OTHER_PR, LEDGER_MAIN)
    world.declare([GENERATOR])
    run, calls = world.recording()
    got = world.resolve(git=run)
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_NO_CONFLICT and got["conflicts"] == [], got
    assert not merge_started(calls) and git(world.root, "rev-parse", "HEAD") == world.head


# --- rows 9 and 10: a replay that goes wrong aborts ----------------------------------------------------------------


CLOBBER_SCRIPT = GEN_SCRIPT + "open('other.txt', 'w').write('clobbered\\n')\n"
REMOVE_SCRIPT = GEN_SCRIPT + "import os\nos.remove('other.txt')\n"


@pytest.mark.parametrize("script, stray", [
    ("tools/stray.py", "stray.txt"),     # adds an undeclared file
    ("tools/clobber.py", "other.txt"),   # overwrites an undeclared tracked file
    ("tools/remove.py", "other.txt"),    # deletes an undeclared tracked file
])
def test_row_9_a_command_that_also_writes_an_undeclared_file_refuses_and_aborts(tmp_path, script, stray):
    world = gen_world(tmp_path, extra={"tools/clobber.py": CLOBBER_SCRIPT, "tools/remove.py": REMOVE_SCRIPT})
    world.declare([entry(command="%s %s" % (PY, script))])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_UNDECLARED_CHANGES, got
    assert got["undeclared"] == [stray] and got["aborted"] is True and got["commit"] is None
    assert not world.merge_in_progress()
    assert git(world.root, "rev-parse", "HEAD") == world.head
    assert world.status() == ""
    assert world.read("other.txt") == "o0\n"


def test_row_10_a_command_that_exits_non_zero_refuses_and_aborts(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/fail.py" % PY)])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.REASON_COMMAND_FAILED, got
    assert "tools/fail.py" in got["detail"] and "exit 3" in got["detail"]
    assert got["aborted"] is True and got["commit"] is None
    assert not world.merge_in_progress()
    assert git(world.root, "rev-parse", "HEAD") == world.head


def test_a_command_that_cannot_start_refuses_and_aborts(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="tools/no-such-program")])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "tools/no-such-program" in got["detail"], got
    assert got["aborted"] is True and not world.merge_in_progress()


def test_a_command_that_runs_past_the_timeout_refuses_and_aborts(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/sleep.py" % PY)])
    got = world.resolve(timeout=1)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "timed out" in got["detail"], got
    assert got["aborted"] is True and not world.merge_in_progress()
    assert git(world.root, "rev-parse", "HEAD") == world.head


def _exclude(world, pattern):
    path = os.path.join(world.root, git(world.root, "rev-parse", "--git-path", "info/exclude"))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "a", encoding="utf-8") as fh:
        fh.write(pattern + "\n")


def test_an_ignored_local_file_at_a_path_the_base_brings_in_refuses_before_the_merge(tmp_path):
    world = World(tmp_path, GEN_PR, {**GEN_MAIN, "local.env": "from-base\n"})
    world.declare([GENERATOR])
    _exclude(world, "local.env")
    world.write("local.env", "my-local-secret\n")
    assert world.status() == ""
    run, calls = world.recording()
    got = MC.resolve(world.root, world.head, world.base, world.decl, git=run)
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and "local.env" in got["detail"], got
    assert not merge_started(calls)
    assert world.read("local.env") == "my-local-secret\n"
    assert git(world.root, "rev-parse", "HEAD") == world.head


def test_an_ignored_file_where_an_incoming_path_needs_a_directory_refuses(tmp_path):
    world = World(tmp_path, GEN_PR, {**GEN_MAIN, "cache/data.json": "{}\n"})
    world.declare([GENERATOR])
    _exclude(world, "cache")
    world.write("cache", "a local file named cache\n")
    got = world.resolve()
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and "cache" in got["detail"], got
    assert world.read("cache") == "a local file named cache\n"


def _pr_commit(world, *argv):
    """Change the pull request tip with one more commit made by the git command ``argv``."""
    git(world.root, *argv)
    world.commit("pull request, more")
    world.head = git(world.root, "rev-parse", "HEAD")


def test_an_ignored_file_where_a_directory_rename_carries_a_base_file_refuses(tmp_path):
    # the pull request renames old/ to moved/ and the base adds old/local.env; with directory renames on, git's merge
    # writes the base's file at moved/local.env, a path neither tip tracks
    world = World(tmp_path, GEN_PR, {**GEN_MAIN, "old/local.env": "from-base\n"},
                  extra={"old/a.txt": "a\n", "old/b.txt": "b\n"})
    _pr_commit(world, "mv", "old", "moved")
    git(world.root, "config", "merge.directoryRenames", "true")
    world.declare([GENERATOR])
    _exclude(world, "local.env")
    world.write("moved/local.env", "my-local-secret\n")
    assert world.status() == ""
    run, calls = world.recording()
    got = MC.resolve(world.root, world.head, world.base, world.decl, git=run)
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and "moved/local.env" in got["detail"], got
    assert not merge_started(calls)
    assert world.read("moved/local.env") == "my-local-secret\n"


def test_an_ignored_copy_of_a_file_only_the_pull_request_deleted_does_not_block(tmp_path):
    world = gen_world(tmp_path)
    _pr_commit(world, "rm", "-q", "other.txt")
    world.declare([GENERATOR])
    _exclude(world, "other.txt")
    world.write("other.txt", "my local copy\n")
    assert world.status() == ""
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert world.read("other.txt") == "my local copy\n"


def test_a_failed_recipe_leaves_no_new_file_after_the_abort(tmp_path):
    partial = "open('partial.txt', 'w').write('partial\\n')\nraise SystemExit(3)\n"
    world = gen_world(tmp_path, extra={"tools/partial.py": partial})
    world.declare([entry(command="%s tools/partial.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and got["aborted"] is True, got
    assert not os.path.exists(os.path.join(world.root, "partial.txt"))
    assert world.status() == "" and git(world.root, "rev-parse", "HEAD") == world.head


def test_an_ignored_file_the_base_does_not_touch_does_not_block_the_resolution(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    _exclude(world, "*.tmp")
    world.write("scratch.tmp", "keep me\n")
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    assert world.read("scratch.tmp") == "keep me\n"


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
    assert got["aborted"] is True and not world.merge_in_progress()
    assert git(world.root, "rev-parse", "HEAD") == world.head


@pytest.mark.parametrize("marker", ["CHERRY_PICK_HEAD", "REVERT_HEAD", "sequencer", "rebase-merge"])
def test_another_git_operation_in_progress_refuses_and_is_left_alone(tmp_path, marker):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    path = os.path.join(world.root, git(world.root, "rev-parse", "--git-path", marker))
    if marker == "sequencer":
        # a paused multi-commit cherry-pick keeps only its sequence: no *_HEAD file, an empty status
        os.makedirs(path)
        with open(os.path.join(path, "todo"), "w", encoding="utf-8") as fh:
            fh.write("pick %s next\n" % world.base)
    elif marker == "rebase-merge":
        os.makedirs(path)
    else:
        with open(path, "w", encoding="utf-8") as fh:
            fh.write(world.base + "\n")
    run, calls = world.recording()
    got = MC.resolve(world.root, world.head, world.base, world.decl, git=run)
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and marker in got["detail"], got
    assert got["aborted"] is False and not merge_started(calls)
    assert os.path.lexists(path)


LATE_WORKER = "import sys, time\ntime.sleep(float(sys.argv[1]))\nopen('late.txt', 'w').write('late\\n')\n"
WAITS_ON_WORKER = (
    "import subprocess, sys\n"
    "subprocess.Popen([sys.executable, 'tools/late.py', '3']).wait()\n"
)
LEAVES_WORKER = GEN_SCRIPT + (
    "import subprocess, sys\n"
    "subprocess.Popen([sys.executable, 'tools/late.py', '1.5'], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)\n"
)
# the launcher exits 0 at once; the worker it starts keeps the captured output and writes the resolution later
DELEGATES = (
    "import subprocess, sys\n"
    "subprocess.Popen([sys.executable, 'tools/worker.py'])\n"
)
DELEGATED_WORKER = "import time\ntime.sleep(1)\n" + GEN_SCRIPT


def test_a_timed_out_command_leaves_no_worker_that_writes_after_the_resolver_returns(tmp_path):
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER, "tools/waits.py": WAITS_ON_WORKER})
    world.declare([entry(command="%s tools/waits.py" % PY)])
    _exclude(world, "late.txt")  # no cleanup can remove a late write, so only a stopped worker leaves no file
    got = world.resolve(timeout=1)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "timed out" in got["detail"], got
    assert got["aborted"] is True
    time.sleep(3.5)
    assert not os.path.exists(os.path.join(world.root, "late.txt"))
    assert world.status() == ""


def test_a_command_that_exits_leaves_no_worker_that_writes_after_the_commit(tmp_path):
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER, "tools/leaves.py": LEAVES_WORKER})
    world.declare([entry(command="%s tools/leaves.py" % PY)])
    got = world.resolve(timeout=30)
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    time.sleep(2.5)
    assert not os.path.exists(os.path.join(world.root, "late.txt"))
    assert world.status() == ""


def test_a_worker_that_holds_the_output_finishes_the_resolution_after_its_launcher_exits(tmp_path):
    world = gen_world(tmp_path, extra={"tools/delegates.py": DELEGATES, "tools/worker.py": DELEGATED_WORKER})
    world.declare([entry(command="%s tools/delegates.py" % PY)])
    got = world.resolve(timeout=30)
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got
    # the worker's own output is committed, never the conflicted text the path was seeded with
    assert git(world.root, "show", "HEAD:gen.txt") + "\n" == "first=a-pr last=g-main\n"


def test_a_worker_still_holding_the_output_at_the_deadline_refuses_and_is_stopped(tmp_path):
    holds = "import subprocess, sys\nsubprocess.Popen([sys.executable, 'tools/late.py', '3'])\n"
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER, "tools/holds.py": holds})
    world.declare([entry(command="%s tools/holds.py" % PY)])
    _exclude(world, "late.txt")  # no cleanup can remove a late write, so only a stopped worker leaves no file
    got = world.resolve(timeout=1)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and "holding its output" in got["detail"], got
    assert got["aborted"] is True
    time.sleep(3.5)
    assert not os.path.exists(os.path.join(world.root, "late.txt"))
    assert world.status() == ""


def test_the_recipe_wait_needs_no_platform_specific_wait_call(tmp_path, monkeypatch):
    # macOS has no os.waitid; the runner waits through Popen alone, so a missing waitid changes nothing
    monkeypatch.delattr(os, "waitid", raising=False)
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve()
    assert got["outcome"] == MC.OUTCOME_COMMITTED, got


@pytest.mark.parametrize("script, timeout", [("tools/gen.py", 30), ("tools/sleep.py", 1)])
def test_the_last_group_signal_is_sent_before_the_leader_is_reaped(tmp_path, monkeypatch, script, timeout):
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
    MC._run_command(world.root, "%s %s" % (PY, script), timeout)
    assert "signal" in order and "reap" in order and order.index("signal") < order.index("reap"), order


def test_the_abort_cleanup_keeps_a_file_that_appears_after_the_abort_begins(tmp_path):
    partial = "open('partial.txt', 'w').write('partial\\n')\nraise SystemExit(3)\n"
    world = gen_world(tmp_path, extra={"tools/partial.py": partial})
    world.declare([entry(command="%s tools/partial.py" % PY)])
    real = R.production_git(world.root)

    def owner_writes_during_the_abort(argv):
        if argv == ["merge", "--abort"]:
            world.write("owner.txt", "mine\n")
        return real(argv)
    got = world.resolve(git=owner_writes_during_the_abort)
    assert got["reason"] == MC.REASON_COMMAND_FAILED and got["aborted"] is True, got
    assert not os.path.exists(os.path.join(world.root, "partial.txt"))
    assert world.read("owner.txt") == "mine\n"


def test_an_ignored_file_at_a_name_both_sides_renamed_away_refuses_before_the_merge(tmp_path):
    # the pull request renames x.gen to y.gen and the base renames it to z.gen; x.gen is then a conflicted path that
    # neither tip nor git's merge result holds, and seeding would remove whatever is on disk there
    world = gen_world(tmp_path, extra={"x.gen": "x\n"})
    git(world.root, "checkout", "-q", "main")
    git(world.root, "mv", "x.gen", "z.gen")
    world.commit("base renames")
    world.base = git(world.root, "rev-parse", "HEAD")
    git(world.root, "checkout", "-q", "pr")
    _pr_commit(world, "mv", "x.gen", "y.gen")
    world.declare([GENERATOR, entry(pattern="*.gen")])
    _exclude(world, "x.gen")
    world.write("x.gen", "my-local-copy\n")
    assert world.status() == ""
    run, calls = world.recording()
    got = MC.resolve(world.root, world.head, world.base, world.decl, git=run)
    assert "x.gen" in MC.merge_conflicts(run, world.head, world.base)["conflicts"]
    assert got["reason"] == MC.REASON_WORKTREE_NOT_PRISTINE and "x.gen" in got["detail"], got
    assert not merge_started(calls)
    assert world.read("x.gen") == "my-local-copy\n"


@pytest.mark.skipif(not hasattr(signal, "setitimer"), reason="needs an interval timer to interrupt the wait")
def test_an_interrupted_wait_stops_the_command_before_the_interruption_goes_on(tmp_path):
    world = gen_world(tmp_path, extra={"tools/late.py": LATE_WORKER})

    def interrupt(signum, frame):
        raise KeyboardInterrupt

    previous = signal.signal(signal.SIGALRM, interrupt)
    try:
        signal.setitimer(signal.ITIMER_REAL, 0.5)
        with pytest.raises(KeyboardInterrupt):
            MC._run_command(world.root, "%s tools/late.py 2" % PY, 30)
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        signal.signal(signal.SIGALRM, previous)
    time.sleep(2.5)
    assert not os.path.exists(os.path.join(world.root, "late.txt"))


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
    assert world.read("gen.txt") == "first=a-pr last=g-main\n"
    assert world.read("ledger.txt") == "l0\nmain-line\npr-line\n"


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
    assert git(world.root, "show", "HEAD:replay.txt") == "ledger\ngenerator"
    assert world.read("ledger.txt") == "l0\nmain-line\npr-line\n"
    assert world.read("other.txt") == "o-resolved\n"


# --- the fail-closed edges: git failing at each step ---------------------------------------------------------------


def test_a_merge_tree_that_cannot_answer_refuses_git_failed_before_the_merge(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(world, lambda argv: argv[0] == "merge-tree", code=2))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is False
    assert not world.merge_in_progress() and git(world.root, "rev-parse", "HEAD") == world.head


def test_a_merge_that_exits_clean_after_merge_tree_said_conflict_aborts_conflicts_differ(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    run = tampered(world, lambda argv: "--no-commit" in argv, code=0, real_first=True)
    got = world.resolve(git=run)
    assert got["reason"] == MC.REASON_CONFLICTS_DIFFER and got["aborted"] is True, got
    assert not world.merge_in_progress() and git(world.root, "rev-parse", "HEAD") == world.head


def test_a_merge_that_exits_other_than_0_or_1_refuses_git_failed_without_an_abort(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    run, calls = world.recording()
    tamper = tampered(world, lambda argv: "--no-commit" in argv, code=128)

    def both(argv):
        calls.append(list(argv))
        return tamper(argv)
    got = world.resolve(git=both)
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is False, got
    assert ["merge", "--abort"] not in calls
    assert not world.merge_in_progress() and git(world.root, "rev-parse", "HEAD") == world.head


def test_a_merge_another_session_started_after_the_preflight_is_never_aborted(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    real = R.production_git(world.root)

    def owner_merges_first(argv):
        if "--no-commit" in argv and "-s" not in argv:
            # the owner's own merge lands between the preflight and the resolver's merge, which git then refuses
            real(["merge", "--no-ff", "--no-commit", "-s", "ours", world.base])
            return real(argv)
        return real(argv)
    got = world.resolve(git=owner_merges_first)
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is False, got
    assert world.merge_in_progress() and git(world.root, "rev-parse", "MERGE_HEAD") == world.base


def test_an_unmerged_set_that_differs_from_merge_tree_aborts_conflicts_differ(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    run = tampered(world, lambda argv: "--diff-filter=U" in argv, code=0, text="other.txt\0")
    got = world.resolve(git=run)
    assert got["reason"] == MC.REASON_CONFLICTS_DIFFER and got["aborted"] is True, got
    assert not world.merge_in_progress()


def test_an_unmerged_read_that_fails_aborts_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(world, lambda argv: "--diff-filter=U" in argv, code=128))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is True and not world.merge_in_progress()


def test_a_seed_that_fails_aborts_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(world, lambda argv: argv[0] == "checkout", code=1))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is True and not world.merge_in_progress()


def test_an_add_that_fails_aborts_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    real = R.production_git(world.root)
    adds = []

    def run(argv):
        if argv[:2] == ["add", "-A"]:
            adds.append(argv)
            if len(adds) == 1:
                return 1, ""
        return real(argv)

    got = world.resolve(git=run)
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is True and not world.merge_in_progress(), got
    assert git(world.root, "rev-parse", "HEAD") == world.head and world.status() == ""


def test_a_command_that_half_writes_a_seeded_path_and_fails_still_aborts_cleanly(tmp_path):
    half = "open('gen.txt', 'w').write('partial\\n')\nraise SystemExit(3)\n"
    world = gen_world(tmp_path, extra={"tools/half.py": half})
    world.declare([entry(command="%s tools/half.py" % PY)])
    got = world.resolve()
    assert got["reason"] == MC.REASON_COMMAND_FAILED and got["aborted"] is True, got
    assert not world.merge_in_progress() and git(world.root, "rev-parse", "HEAD") == world.head
    assert world.status() == ""


def test_a_write_tree_that_fails_aborts_unresolved(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(world, lambda argv: argv == ["write-tree"], code=128))
    assert got["reason"] == MC.REASON_UNRESOLVED and got["aborted"] is True and not world.merge_in_progress()


def test_a_staged_delta_read_that_fails_aborts_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    # the staged-tree diff names git's merge tree and the staged tree, never the head (the preflight's names the head)
    run = tampered(world, lambda argv: "--no-renames" in argv and world.head not in argv, code=128)
    got = world.resolve(git=run)
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is True and not world.merge_in_progress()


@pytest.mark.parametrize("step", ["incoming", "tracked"])
def test_a_failed_read_of_the_paths_the_base_brings_in_refuses_before_the_merge(tmp_path, step):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    if step == "incoming":
        picks = lambda argv: "--no-renames" in argv and world.head in argv  # noqa: E731
    else:
        picks = lambda argv: argv[:1] == ["ls-files"]  # noqa: E731
    real, calls = world.recording()
    run = tampered(world, picks, code=128)

    def both(argv):
        calls.append(list(argv))
        return run(argv)
    got = world.resolve(git=both)
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is False, got
    assert not merge_started(calls)


def test_a_commit_that_fails_aborts_git_failed(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    got = world.resolve(git=tampered(world, lambda argv: argv[0] == "commit", code=1))
    assert got["reason"] == MC.REASON_GIT_FAILED and got["aborted"] is True and got["commit"] is None
    assert not world.merge_in_progress() and git(world.root, "rev-parse", "HEAD") == world.head


ARGV_SCRIPT = "import sys\nopen('gen.txt', 'w').write(sys.argv[1] + '\\n')\n"


def test_the_resolver_never_pushes_or_runs_a_shell(tmp_path, monkeypatch):
    # a shell would expand the variable; the resolver hands the recipe its argument literally
    monkeypatch.setenv("MECHANICAL_TEST_VALUE", "expanded")
    world = gen_world(tmp_path, extra={"tools/argv.py": ARGV_SCRIPT})
    world.declare([entry(command="%s tools/argv.py $MECHANICAL_TEST_VALUE" % PY)])
    run, calls = world.recording()
    assert world.resolve(git=run)["outcome"] == MC.OUTCOME_COMMITTED
    assert not any(argv and argv[0] in ("push", "fetch", "pull") for argv in calls)
    assert git(world.root, "show", "HEAD:gen.txt") == "$MECHANICAL_TEST_VALUE"


# --- row 11: nothing declared --------------------------------------------------------------------------------------


def test_row_11_nothing_declared_refuses_with_the_reason_read_entries_gave(tmp_path):
    world = gen_world(tmp_path)
    run, calls = world.recording()
    got = world.resolve(git=run)
    assert got["outcome"] == MC.OUTCOME_REFUSED and got["reason"] == MC.read_entries(world.decl)["reason"] == MC.REASON_NONE_DECLARED
    assert calls == [] and not world.merge_in_progress()


def test_row_11_a_malformed_declaration_refuses_declaration_malformed(tmp_path):
    world = gen_world(tmp_path)
    CM.write_project_config_item(world.decl, SLUG, "not-a-list")
    got = world.resolve()
    assert got["reason"] == MC.REASON_DECLARATION_MALFORMED and got["detail"] == PC.REASON_MECHANICAL_NOT_A_LIST


# --- row 12: the CLI -----------------------------------------------------------------------------------------------


def run_cli(*args):
    proc = subprocess.run([sys.executable, _SCRIPT, *args], capture_output=True, text=True)
    return proc.returncode, proc.stdout, proc.stderr


def test_row_12_the_cli_prints_a_refusal_and_exits_1(tmp_path):
    world = gen_world(tmp_path)
    world.declare([entry(command="%s tools/fail.py" % PY)])
    code, out, err = run_cli("resolve", "--worktree", world.root, "--head", world.head, "--base", world.base,
                             "--declarations-from", world.decl)
    assert code == 1, (out, err)
    payload = json.loads(out)
    assert payload["outcome"] == MC.OUTCOME_REFUSED and payload["reason"] == MC.REASON_COMMAND_FAILED and payload["aborted"] is True


def test_row_12_the_cli_commits_and_exits_0(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    code, out, err = run_cli("resolve", "--worktree", world.root, "--head", world.head, "--base", world.base,
                             "--declarations-from", world.decl, "--timeout", "30")
    assert code == 0, (out, err)
    payload = json.loads(out)
    assert payload["outcome"] == MC.OUTCOME_COMMITTED and payload["ok"] is True
    assert git(world.root, "rev-parse", "HEAD") == payload["commit"]


def test_row_12_the_cli_entries_prints_read_entries_and_exits_0(tmp_path):
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    code, out, err = run_cli("entries", "--cwd", world.decl)
    assert code == 0, (out, err)
    assert json.loads(out) == {"entries": [GENERATOR], "reason": None, "detail": None}


def test_row_12_the_cli_exits_2_on_a_usage_error():
    code, out, err = run_cli("resolve", "--worktree", "x")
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
    run, calls = gen_world(tmp_path).recording()
    future = {"pattern": "gen.txt", "rule": "future-rule", "command": "true"}
    got = MC.seed_and_run(run, str(tmp_path), ["gen.txt"], [future], "a" * 40, "b" * 40, 5)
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
        "worktree-not-pristine", "no-conflict", "git-failed", "conflicts-differ", "command-failed",
        "undeclared-changes", "unresolved",
    )
    assert (MC.OUTCOME_COMMITTED, MC.OUTCOME_REFUSED) == ("committed", "refused")
