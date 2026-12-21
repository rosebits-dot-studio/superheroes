# plugins/superheroes/lib/tests/test_head_coverage_mechanical_2704.py
"""Issue 2704: the head-coverage check covers a declared mechanical resolution (``--mechanical``), on real repositories.

A bring-current whose conflicts are all in files a machine reproduces has no three-way reconstruction. With
``mechanical=True`` the check proves it: every new commit is a merge of the base, every path the merge changed beyond git's
automatic merge and every path it conflicts in is declared (calibration item 24), and a replay of the declared commands in
a throwaway worktree writes the merge's own tree.

One test per row of the order, and the fail-closed edges:

M7: a declared-only resolution reads proven (proven-mechanical), two bring-currents too, and a ledger rule too;
M4: an extra undeclared changed file, or an undeclared conflicting path, reads ``undeclared``;
M5: a declared file whose bytes are not its generator's output reads ``not-reproduced``; a generator that skips an
existing file reads ``command-failed``, whether the merge holds a hand resolution or git's own conflicted text (the replay
seeds each path from its side and refuses a file the commands left as seeded or holding a conflict marker); a failing
command reads ``command-failed``; a command that moves HEAD reads ``head-moved``; the throwaway worktree is removed, and a
removal git refuses leaves the scratch and its registration where they are and says so (``mechanical.scratchLeft``);
M3: a plain commit, a merge of a side branch and a merge built on an older commit read ``not-a-bring-current``;
M6: nothing declared, or a malformed declaration, reads the declaration's reason;
M1: without the flag the result is today's, key for key;
M2: an answer already proven stays; an unreadable check is not consulted; any failure leaves the answer as it was.

Bite-proof record: i2704_head_coverage_mechanical
"""
import json
import os
import shlex
import subprocess
import sys
import tempfile

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import core_md as CM  # noqa: E402
import head_coverage as HC  # noqa: E402
import mechanical_conflict as MC  # noqa: E402
import project_config as PC  # noqa: E402
import returning_review as R  # noqa: E402
import test_returning_review_c1l11 as TR  # noqa: E402
from test_returning_review_c1l11 import _isolated_git  # noqa: E402,F401  (autouse: no global git config)

_SCRIPT = os.path.join(_LIB, "head_coverage.py")
SLUG = PC.MECHANICAL_FILES_SLUG
PY = shlex.quote(sys.executable)
IDENT = ["-c", "user.name=T", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false"]
CORE_FACTS = {"verifyCommand": "npm test", "stackTags": ["node"], "threatModel": "single-user", "patterns": "- x: a.ts:1"}
KEYS = set(HC._result(None, None))

SRC_FILE = "values.src"
GEN_FILE = "values.gen"
LEDGER_FILE = "entries.ledger"
SRC = "".join(c + "\n" for c in "abcdefg")
GEN_LINE = "lines = open('values.src').read().splitlines()\n"
GEN_WRITE = "open('values.gen', 'w').write('first=%s last=%s\\n' % (lines[0], lines[-1]))\n"
GEN_SCRIPT = GEN_LINE + GEN_WRITE
SKIP_SCRIPT = "import os\nif not os.path.exists('values.gen'):\n" + "".join("\t" + part + "\n" for part in (GEN_LINE + GEN_WRITE).splitlines())
APPEND_SCRIPT = "import sys\nwith open(sys.argv[1], 'a') as fh:\n\tfh.write(sys.argv[2] + '\\n')\n"
FAIL_SCRIPT = "import sys\nsys.exit(3)\n"
MOVE_SOFT_SCRIPT = "import subprocess\nsubprocess.run(['git', 'reset', '--soft', 'HEAD~1'], check=True)\n" + GEN_SCRIPT
MOVE_CHECKOUT_SCRIPT = ("import subprocess\nsubprocess.run(['git', 'checkout', '-q', '-f', '--detach', 'HEAD~1'], check=True)\n"
                        + GEN_SCRIPT)
FORK_FILES = {SRC_FILE: SRC, GEN_FILE: "first=a last=g\n", LEDGER_FILE: "l0\n", "other.cfg": "o0\n",
              "tools/gen.py": GEN_SCRIPT, "tools/skip.py": SKIP_SCRIPT, "tools/append.py": APPEND_SCRIPT,
              "tools/fail.py": FAIL_SCRIPT, "tools/move_soft.py": MOVE_SOFT_SCRIPT,
              "tools/move_checkout.py": MOVE_CHECKOUT_SCRIPT}

GENERATOR = {"pattern": GEN_FILE, "rule": "generator", "command": "%s tools/gen.py" % PY}
LEDGER = {"pattern": LEDGER_FILE, "rule": "ledger", "command": "%s tools/append.py %s pr-line" % (PY, LEDGER_FILE)}

GEN_PR = {SRC_FILE: SRC.replace("a\n", "a-pr\n", 1), GEN_FILE: "first=a-pr last=g\n"}
GEN_MAIN = {SRC_FILE: SRC.replace("g\n", "g-main\n"), GEN_FILE: "first=a last=g-main\n"}
GEN_RESOLVED = "first=a-pr last=g-main\n"
LEDGER_PR = {LEDGER_FILE: "l0\npr-line\n"}
LEDGER_MAIN = {LEDGER_FILE: "l0\nmain-line\n"}
LEDGER_RESOLVED = "l0\nmain-line\npr-line\n"
STALE = {SRC_FILE: SRC.replace("a\n", "a-pr\n", 1), GEN_FILE: "first=a-pr last=STALE\n"}
REGENERATED = "first=a-pr last=g\n"


@pytest.fixture(autouse=True)
def _identity(monkeypatch):
    for who in ("AUTHOR", "COMMITTER"):
        monkeypatch.setenv("GIT_%s_NAME" % who, "T")
        monkeypatch.setenv("GIT_%s_EMAIL" % who, "t@example.com")


def tokens(got):
    return [w.split(":", 1)[0] for w in got["why"]]


class Scene:
    """A fork holding the mechanical fixtures; an optional ``pre`` leg; the pull request's reviewed commit X holding the
    ``pr`` files; ``main`` moved on by one commit holding the ``main`` files (``None``: main is X itself). The calibration
    declares ``entries`` in the repository the check reads. The repository is left on ``pr``."""

    def __init__(self, tmp_path, pr, main, entries=(GENERATOR, LEDGER), pre=None, fork=None):
        repo = self.repo = TR.Repo(tmp_path)
        for rel, text in {**FORK_FILES, **(fork or {})}.items():
            repo.write(rel, text)
        repo.commit("fork files")
        repo.git("branch", "-f", "main", "pr")
        self.fork = repo.git("rev-parse", "HEAD")
        self.leg1 = None
        if pre is not None:
            for rel, text in pre.items():
                repo.write(rel, text)
            self.leg1 = repo.commit("leg one")
        _, self.x, self.record = TR.returning(repo, first=pr, areas=None)
        if main is None:
            repo.git("branch", "-f", "main", "pr")
        else:
            repo.git("checkout", "-q", "main")
            for rel, text in main.items():
                repo.write(rel, text)
            repo.commit("base moves")
            repo.git("checkout", "-q", "pr")
        self.base = repo.git("rev-parse", "main")
        CM.write(repo.root, dict(CORE_FACTS), "confirmed")
        if entries:
            self.declare(list(entries))

    def declare(self, entries):
        got = PC.set_item(self.repo.root, SLUG, entries)
        assert got["action"] == "written", got

    def tip(self):
        return self.repo.git("rev-parse", "HEAD")

    def resolve(self, base=None):
        got = MC.resolve(self.repo.root, self.tip(), base or self.base, self.repo.root)
        assert got["outcome"] == "committed", got
        # the resolver never moves the caller's branch: ``pr`` is moved to its commit here, by a fast-forward only
        self.repo.git("merge", "--ff-only", got["commit"])
        assert self.tip() == got["commit"]
        return got["commit"]

    def start_merge(self):
        argv = ["git", "-C", self.repo.root, *IDENT, "merge", "--no-ff", "--no-commit", "main"]
        assert subprocess.run(argv, capture_output=True, text=True).returncode != 0, "the fixture needs a real conflict"

    def hand_merge(self, files, message="merge main"):
        """Merge main into ``pr``; ``files`` are then written by hand and the merge is committed."""
        self.start_merge()
        for rel, text in files.items():
            self.repo.write(rel, text)
        return self.repo.commit(message)

    def plain_commit(self, files, message="regenerate"):
        for rel, text in files.items():
            self.repo.write(rel, text)
        return self.repo.commit(message)

    def odd_merge(self, files, parents, message="odd merge"):
        """A commit of X's tree with ``files`` written over it and the given parents, made without touching ``pr``."""
        repo = self.repo
        for rel, text in files.items():
            repo.write(rel, text)
        repo.git("add", "-A")
        tree = repo.git("write-tree")
        args = [arg for parent in parents for arg in ("-p", parent)]
        return repo.git("commit-tree", tree, *args, "-m", message)

    def check(self, head, mechanical=True, record=None, **kwargs):
        got = HC.check(self.repo.root, self.base, self.record if record is None else record, head, mechanical=mechanical,
                       **kwargs)
        want = KEYS | ({"mechanical"} if mechanical else set())
        assert set(got) == want and got["answer"] in HC.ANSWERS and got["why"], got
        assert all(w.split(":", 1)[0] in HC.WHY_TOKENS for w in got["why"]), got
        if mechanical:
            assert got["mechanical"]["reason"] in (None, *HC.MECHANICAL_REASONS), got
        return got

    def worktrees(self):
        lines = self.repo.git("worktree", "list", "--porcelain").splitlines()
        return [line for line in lines if line.startswith("worktree ")]


def ignored(got, without, reason):
    """``got`` is ``without`` plus one ``mechanical-ignored: <reason>`` line and an unused ``mechanical``, exactly."""
    assert got["mechanical"]["used"] is False and got["mechanical"]["reason"] == reason, got
    assert got["why"] == without["why"] + ["mechanical-ignored: %s" % reason], got
    assert got["answer"] == without["answer"] and got["files"] == without["files"] and got["hunks"] == without["hunks"]
    assert {k: v for k, v in got.items() if k not in ("mechanical", "why")} == {k: v for k, v in without.items() if k != "why"}
    return got


def refused(scene, head, reason, **kwargs):
    """The check with the flag is the check without it, plus one ignored line (the answer was never proven by the check)."""
    without = scene.check(head, mechanical=False, **kwargs)
    assert without["answer"] != "proven", without
    return ignored(scene.check(head, **kwargs), without, reason)


def gen_scene(tmp_path, **kwargs):
    kwargs.setdefault("entries", (GENERATOR,))
    return Scene(tmp_path, GEN_PR, GEN_MAIN, **kwargs)


def both_scene(tmp_path, **kwargs):
    return Scene(tmp_path, {**GEN_PR, **LEDGER_PR}, {**GEN_MAIN, **LEDGER_MAIN}, **kwargs)


# --- row 1 (M7): a declared-only resolution ------------------------------------------------------------------------------


def test_row_1_a_declared_only_resolution_reads_proven_mechanical(tmp_path):
    s = both_scene(tmp_path)
    head = s.resolve()
    without = s.check(head, mechanical=False)
    assert without["answer"] != "proven", without
    got = s.check(head)
    assert got["answer"] == "proven" and got["files"] == [] and got["hunks"] == [] and got["certified"] == s.x
    assert tokens(got) == [HC.WHY_PROVEN_MECHANICAL] == ["proven-mechanical"]
    assert got["why"][0].startswith("proven-mechanical: ") and "1 merge(s)" in got["why"][0]
    assert "2 declared path(s)" in got["why"][0]
    assert got["mechanical"] == {"used": True, "reason": None, "merges": [head], "entries": [GENERATOR, LEDGER],
                                 "paths": [LEDGER_FILE, GEN_FILE], "scratchLeft": None}
    assert HC.outcome(got["answer"], "green") == {"outcome": "READY", "why": "covered", "review": "none", "sheet": "none"}
    assert s.tip() == head and s.repo.git("status", "--porcelain") == ""


def test_row_1_a_hand_resolution_with_the_same_bytes_reads_proven_mechanical_too(tmp_path):
    s = both_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED, LEDGER_FILE: LEDGER_RESOLVED})
    got = s.check(head)
    assert got["answer"] == "proven" and tokens(got) == [HC.WHY_PROVEN_MECHANICAL]
    assert got["mechanical"]["merges"] == [head]


def test_row_1_two_bring_currents_are_replayed_in_one_throwaway_worktree(tmp_path, monkeypatch):
    s = Scene(tmp_path, LEDGER_PR, LEDGER_MAIN, entries=(LEDGER,))
    first = s.resolve()
    second_base = s.repo.main_commit(LEDGER_FILE, "l0\nmain-line\nmain-line2\n")
    second = s.resolve(base=second_base)
    s.base = second_base
    made = []
    real = tempfile.mkdtemp
    monkeypatch.setattr(HC.tempfile, "mkdtemp", lambda *a, **k: made.append(real(*a, **k)) or made[-1])
    got = s.check(second)
    assert got["answer"] == "proven" and tokens(got) == [HC.WHY_PROVEN_MECHANICAL], got
    assert got["mechanical"]["merges"] == [first, second] and got["mechanical"]["paths"] == [LEDGER_FILE]
    assert "2 merge(s)" in got["why"][0] and len(made) == 1
    assert s.repo.git("show", "%s:%s" % (second, LEDGER_FILE)) == "l0\nmain-line\nmain-line2\npr-line"


def test_row_1_a_wrong_first_merge_is_not_reproduced_even_when_the_second_reproduces(tmp_path):
    s = Scene(tmp_path, LEDGER_PR, LEDGER_MAIN, entries=(LEDGER,))
    s.hand_merge({LEDGER_FILE: "l0\nmain-line\nWRONG\n"})
    second_base = s.repo.main_commit(LEDGER_FILE, "l0\nmain-line\nmain-line2\n")
    second = s.resolve(base=second_base)
    s.base = second_base
    assert s.repo.git("show", "%s:%s" % (second, LEDGER_FILE)) == "l0\nmain-line\nmain-line2\npr-line"
    got = refused(s, second, "not-reproduced")
    assert got["mechanical"]["differs"] == [LEDGER_FILE], got


# --- row 2 (M4): an extra changed file outside the declared list -----------------------------------------------------------


def test_row_2_an_extra_changed_file_outside_the_declared_list_reads_undeclared(tmp_path):
    s = both_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED, LEDGER_FILE: LEDGER_RESOLVED, "settings.cfg": "sneaked = 1\n"})
    got = refused(s, head, "undeclared")
    assert got["mechanical"]["undeclared"] == ["settings.cfg"] and got["mechanical"]["merges"] == []


# --- row 3 (M5): a declared file that is not its generator's output ------------------------------------------------------


def test_row_3_a_declared_file_that_is_not_its_generators_output_reads_not_reproduced(tmp_path):
    s = gen_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: "first=a-pr last=WRONG\n"})
    got = refused(s, head, "not-reproduced")
    assert got["mechanical"]["differs"] == [GEN_FILE]


def test_row_3_the_same_scene_with_the_generators_own_output_reads_proven(tmp_path):
    s = gen_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    assert s.check(head)["answer"] == "proven"


# --- row 4 (M5): a generator that skips an existing file ---------------------------------------------------------------------


LEFT_AS_SEEDED = "left it as it was seeded"


def test_row_4_a_generator_that_skips_an_existing_file_reads_command_failed_because_the_replay_leaves_it_as_seeded(tmp_path):
    skipping = {"pattern": GEN_FILE, "rule": "generator", "command": "%s tools/skip.py" % PY}
    s = gen_scene(tmp_path, entries=(skipping,))
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    got = refused(s, head, "command-failed")
    assert LEFT_AS_SEEDED in got["mechanical"]["detail"], got
    s.declare([GENERATOR])
    assert s.check(head)["answer"] == "proven"


@pytest.mark.parametrize("command", ["%s tools/skip.py" % PY, "true"], ids=["skip-script", "true"])
def test_row_4_a_merge_that_committed_gits_conflict_block_is_refused_by_the_proof_and_by_the_resolver(
        tmp_path, monkeypatch, command):
    # this test's point is not the leftover-process check, so that check is told there is none
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    s = gen_scene(tmp_path, entries=({"pattern": GEN_FILE, "rule": "generator", "command": command},))
    before = s.tip()
    # the merge the old resolver made: git's own merge, then add -A and a commit; no byte is typed by hand
    head = s.hand_merge({})
    committed = s.repo.git("cat-file", "blob", "%s:%s" % (head, GEN_FILE))
    assert "<<<<<<<" in committed and "=======" in committed and ">>>>>>>" in committed, committed
    got = refused(s, head, "command-failed")
    assert LEFT_AS_SEEDED in got["mechanical"]["detail"], got
    assert got["mechanical"]["used"] is False and got["mechanical"]["merges"] == [], got
    refusal = MC.resolve(s.repo.root, before, s.base, s.repo.root)
    assert refusal["outcome"] == "refused" and refusal["reason"] == "command-failed" and refusal["commit"] is None, refusal
    assert LEFT_AS_SEEDED in refusal["detail"], refusal
    assert s.tip() == head and s.repo.git("status", "--porcelain") == ""


# --- row 5 (M3): a plain commit -----------------------------------------------------------------------------------------------


def test_row_5_a_plain_commit_that_only_regenerates_a_declared_file_reads_not_a_bring_current(tmp_path):
    s = Scene(tmp_path, STALE, {"other.cfg": "o-main\n"}, entries=(GENERATOR,))
    head = s.plain_commit({GEN_FILE: REGENERATED})
    refused(s, head, "not-a-bring-current")


def test_row_5_a_plain_commit_on_a_base_that_holds_the_reviewed_commit_is_refused_by_the_merge_rule_alone(tmp_path):
    # main is X itself, so a one-parent commit's only parent is an ancestor of the base: only "every new commit is a
    # two-parent merge" refuses it
    s = Scene(tmp_path, STALE, None, entries=(GENERATOR,))
    assert s.base == s.x
    head = s.plain_commit({GEN_FILE: REGENERATED})
    got = refused(s, head, "not-a-bring-current")
    assert got["mechanical"]["detail"].endswith("is not a two-parent merge")


def test_row_5_a_head_with_no_new_commit_reads_not_a_bring_current(tmp_path):
    s = gen_scene(tmp_path)
    got = refused(s, s.base, "not-a-bring-current")
    assert "no new commit" in got["mechanical"]["detail"]


# --- row 6 (M3): a merge of a side branch ---------------------------------------------------------------------------------


def test_row_6_a_merge_whose_second_parent_is_not_the_base_or_an_ancestor_reads_not_a_bring_current(tmp_path):
    # the second parent is the pull request's own first leg: reachable from X (so no new commit), not an ancestor of the base
    s = Scene(tmp_path, {"notes.cfg": "n\n"}, {"other.cfg": "o-main\n"}, entries=(GENERATOR,), pre=STALE)
    head = s.odd_merge({GEN_FILE: REGENERATED}, [s.x, s.leg1])
    got = refused(s, head, "not-a-bring-current")
    assert "not the base or its ancestor" in got["mechanical"]["detail"]


def test_row_6_a_merge_built_on_an_older_commit_reads_not_a_bring_current(tmp_path):
    # the first parent is the pull request's first leg, so the merge drops the reviewed commit's own change
    s = Scene(tmp_path, {"notes.cfg": "n\n"}, {"other.cfg": "o-main\n"}, entries=(GENERATOR,), pre=STALE)
    merged = s.repo.git("merge-tree", "--write-tree", s.leg1, s.base)
    head = s.repo.git("commit-tree", merged, "-p", s.leg1, "-p", s.base, "-m", "merge built on the first leg")
    got = refused(s, head, "not-a-bring-current")
    assert "not built on the certified commit" in got["mechanical"]["detail"]


# --- row 7 (M4): an undeclared conflicting path that a hand resolution settled ---------------------------------------------


def test_row_7_an_undeclared_conflicting_path_that_a_hand_resolution_settled_reads_undeclared(tmp_path):
    s = Scene(tmp_path, {**GEN_PR, "other.cfg": "o-pr\n"}, {**GEN_MAIN, "other.cfg": "o-main\n"}, entries=(GENERATOR,))
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED, "other.cfg": "o-resolved\n"})
    got = refused(s, head, "undeclared")
    assert got["mechanical"]["undeclared"] == ["other.cfg"]


def test_row_7_an_undeclared_conflict_committed_as_gits_own_conflicted_text_reads_undeclared(tmp_path):
    s = Scene(tmp_path, {**GEN_PR, "other.cfg": "o-pr\n"}, {**GEN_MAIN, "other.cfg": "o-main\n"}, entries=(GENERATOR,))
    merged = MC.merge_conflicts(R.production_git(s.repo.root), s.tip(), s.base)
    assert merged is not None and "other.cfg" in merged["conflicts"], merged
    conflicted = s.repo.git("cat-file", "blob", "%s:other.cfg" % merged["tree"]) + "\n"
    assert "<<<<<<<" in conflicted, conflicted
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED, "other.cfg": conflicted})
    assert s.repo.git("diff", "--name-only", merged["tree"], head, "--", "other.cfg") == ""
    got = refused(s, head, "undeclared")
    assert got["mechanical"]["undeclared"] == ["other.cfg"]


# --- row 8 (M6): the declaration -----------------------------------------------------------------------------------------------


def test_row_8_nothing_declared_reads_none_declared_and_the_answer_is_unchanged(tmp_path):
    s = gen_scene(tmp_path, entries=())
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    refused(s, head, "none-declared")


def test_row_8_a_malformed_declaration_reads_declaration_malformed(tmp_path):
    s = gen_scene(tmp_path, entries=())
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    assert CM.write_project_config_item(s.repo.root, SLUG, "not-a-list")["action"] == "written"
    refused(s, head, "declaration-malformed")


def test_row_8_an_unreadable_declaration_reads_declaration_unreadable(tmp_path, monkeypatch):
    s = gen_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    # the resolver reads item 24 through the strict core.md reader; a read that fails answers unreadable there
    monkeypatch.setattr(CM, "read_project_config_value", lambda *a, **k: {
        "present": False, "value": None, "reason": CM.PROJECT_CONFIG_REASON_UNREADABLE,
        "detail": "planted read failure", "behind": False})
    refused(s, head, "declaration-unreadable")


# --- row 9 (M5): a failing command and a command that moves HEAD -------------------------------------------------------------


def test_row_9_a_command_that_fails_reads_command_failed(tmp_path):
    failing = {"pattern": GEN_FILE, "rule": "generator", "command": "%s tools/fail.py" % PY}
    s = gen_scene(tmp_path, entries=(failing,))
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    got = refused(s, head, "command-failed")
    assert "exit 3" in got["mechanical"]["detail"]


@pytest.mark.parametrize("script", ["tools/move_soft.py", "tools/move_checkout.py"])
def test_row_9_a_command_that_moves_head_reads_head_moved(tmp_path, script):
    moving = {"pattern": GEN_FILE, "rule": "generator", "command": "%s %s" % (PY, script)}
    s = gen_scene(tmp_path, entries=(moving,))
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    refused(s, head, "head-moved")


# --- row 10 (M1): without the flag the result is today's -------------------------------------------------------------------------


def test_row_10_without_the_flag_the_result_has_no_mechanical_key_and_no_mechanical_line(tmp_path, monkeypatch):
    s = both_scene(tmp_path)
    head = s.resolve()
    with monkeypatch.context() as patch:
        patch.setattr(HC, "_with_mechanical", lambda *a, **k: 1 / 0)
        patch.setattr(HC, "_mechanical_proof", lambda *a, **k: 1 / 0)
        got = HC.check(s.repo.root, s.base, s.record, head)
        also = HC.check(s.repo.root, s.base, s.record, head, mechanical=False)
    assert set(got) == KEYS and "mechanical" not in got and got == also
    assert not any(t in (HC.WHY_MECHANICAL_IGNORED, HC.WHY_PROVEN_MECHANICAL) for t in tokens(got)), got
    assert got["answer"] != "proven"
    assert got == HC.check(s.repo.root, s.base, s.record, head, mechanical=False, git=R.production_git(s.repo.root))
    assert len(s.worktrees()) == 1
    same = HC.check(s.repo.root, s.base, s.record, s.x)
    assert set(same) == KEYS and same["answer"] == "proven"
    failed = HC.check(s.repo.root, s.base, s.record, head, git=lambda argv: 1 / 0)
    assert set(failed) == KEYS and tokens(failed) == [HC.WHY_CHECK_FAILED]


# --- row 11 (M2): never worse -------------------------------------------------------------------------------------------------


def test_row_11_an_answer_already_proven_stays_proven_with_an_unused_mechanical(tmp_path):
    s = both_scene(tmp_path)
    without = s.check(s.x, mechanical=False)
    got = s.check(s.x)
    assert got["answer"] == "proven" and tokens(got) == [HC.WHY_SAME_COMMIT]
    assert got["mechanical"]["used"] is False and got["mechanical"]["reason"] is None
    assert {k: v for k, v in got.items() if k != "mechanical"} == without


def test_row_11_an_unusable_record_is_not_consulted(tmp_path):
    s = both_scene(tmp_path)
    head = s.resolve()
    unusable = dict(s.record, ok=False)
    got = s.check(head, record=unusable)
    assert got["answer"] == "needs-review" and got["certified"] is None
    assert tokens(got) == [HC.WHY_RECORD_UNUSABLE, HC.WHY_MECHANICAL_IGNORED]
    assert got["mechanical"]["used"] is False and got["mechanical"]["reason"] == "not-consulted"
    assert s.check(head)["answer"] == "proven"


def test_row_11_invalid_inputs_are_not_consulted(tmp_path):
    s = both_scene(tmp_path)
    s.resolve()
    invalid = s.check("not-a-sha")
    assert tokens(invalid) == [HC.WHY_INPUT_INVALID, HC.WHY_MECHANICAL_IGNORED]
    assert invalid["mechanical"]["reason"] == "not-consulted"


def _review_diff(argv):
    """The check's own review diff: a ``git diff`` that is not one of the proof's path diffs."""
    return argv[:1] == ["diff"] and argv[1:2] not in (["--name-only"], ["--cached"])


def test_row_11_an_unreadable_diff_is_not_consulted_even_though_the_proof_could_run(tmp_path, monkeypatch):
    s = both_scene(tmp_path)
    head = s.resolve()
    assert s.check(head)["answer"] == "proven"
    tampered(monkeypatch, _review_diff, 128, "")
    broken = s.check(head)
    assert broken["certified"] == s.x, broken
    assert tokens(broken) == [HC.WHY_DIFF_UNREADABLE, HC.WHY_MECHANICAL_IGNORED], broken
    assert broken["mechanical"]["reason"] == "not-consulted" and broken["answer"] != "proven", broken


def test_row_11_the_git_test_seam_cannot_address_a_second_worktree_so_it_is_not_consulted(tmp_path):
    s = both_scene(tmp_path)
    head = s.resolve()
    seam = s.check(head, git=R.production_git(s.repo.root))
    assert seam["answer"] != "proven" and seam["mechanical"]["reason"] == "not-consulted"
    assert len(s.worktrees()) == 1


def test_row_11_an_exception_in_the_check_reads_check_failed_and_not_consulted(tmp_path):
    s = both_scene(tmp_path)
    head = s.resolve()
    got = HC.check(s.repo.root, s.base, s.record, head, mechanical=True, git=lambda argv: 1 / 0)
    assert got["answer"] == "needs-review" and tokens(got) == [HC.WHY_CHECK_FAILED, HC.WHY_MECHANICAL_IGNORED]
    assert got["mechanical"]["used"] is False and got["mechanical"]["reason"] == "not-consulted"


def test_row_11_an_exception_inside_the_proof_leaves_the_answer_as_it_was(tmp_path, monkeypatch):
    s = both_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED, LEDGER_FILE: LEDGER_RESOLVED, "settings.cfg": "x = 1\n"})
    without = s.check(head, mechanical=False)

    def boom(*args, **kwargs):
        raise RuntimeError("the proof blew up")

    monkeypatch.setattr(HC, "_mechanical_proof", boom)
    got = s.check(head)
    assert got["mechanical"]["used"] is False and got["mechanical"]["reason"] == "git-failed"
    assert got["why"] == without["why"] + ["mechanical-ignored: git-failed (RuntimeError: the proof blew up)"]
    assert got["answer"] == without["answer"] and got["files"] == without["files"] and got["hunks"] == without["hunks"]


# --- the fail-closed edges: every git read of the proof -------------------------------------------------------------------------


def tampered(monkeypatch, predicate, code=128, text=""):
    """Every git runner ``returning_review.production_git`` makes answers ``(code, text)`` for the argv ``predicate``
    picks, and is the real runner for every other."""
    make = R.production_git

    def production_git(path):
        real = make(path)

        def run(argv):
            return (code, text) if predicate(list(argv)) else real(argv)
        return run

    monkeypatch.setattr(R, "production_git", production_git)


EDGES = {
    "rev-list": (lambda a: a[:2] == ["rev-list", "--parents"], 128, ""),
    "unparsable-commit-line": (lambda a: a[:2] == ["rev-list", "--parents"], 0, "not-a-sha\n"),
    "is-ancestor": (lambda a: a[:2] == ["merge-base", "--is-ancestor"], 128, ""),
    "merge-tree": (lambda a: a[:1] == ["merge-tree"], 128, ""),
    "delta-diff": (lambda a: a[:2] == ["diff", "--name-only"] and "--no-renames" in a, 128, ""),
    "worktree-add": (lambda a: a[:2] == ["worktree", "add"], 128, ""),
    "checkout": (lambda a: a[:1] == ["checkout"] and "--detach" in a, 128, ""),
    "clean": (lambda a: a[:1] == ["clean"], 128, ""),
    "rev-parse-head": (lambda a: a == ["rev-parse", "HEAD"], 128, ""),
    "add": (lambda a: a == ["add", "-A"], 128, ""),
    "write-tree": (lambda a: a == ["write-tree"], 128, ""),
    "seed-checkout": (lambda a: a[:1] == ["checkout"] and "--" in a and "--detach" not in a, 128, ""),
}


@pytest.mark.parametrize("edge", sorted(EDGES))
def test_every_failed_git_read_of_the_proof_leaves_the_answer_as_it_was(tmp_path, monkeypatch, edge):
    s = both_scene(tmp_path)
    head = s.resolve()
    assert s.check(head)["answer"] == "proven"
    predicate, code, text = EDGES[edge]
    tampered(monkeypatch, predicate, code, text)
    got = refused(s, head, "git-failed")
    assert got["mechanical"]["merges"] == [] and got["mechanical"]["paths"] == []
    assert got["mechanical"]["scratchLeft"] is None, got
    assert len(s.worktrees()) == 1


def _registrations(s):
    """The names under ``.git/worktrees`` (git's records of the repository's linked worktrees)."""
    admin = os.path.join(s.repo.root, ".git", "worktrees")
    return set(os.listdir(admin)) if os.path.isdir(admin) else set()


def _drop_left_behind(s, scratch):
    """The scratch a failed removal left: git's own removal of the checkout, then its empty parent."""
    subprocess.run(["git", "-C", s.repo.root, "worktree", "remove", "--force", os.path.join(scratch, os.path.basename(scratch))],
                   capture_output=True, text=True)
    if os.path.isdir(scratch):
        os.rmdir(scratch)


@pytest.mark.parametrize("wrong", [False, True], ids=["proves", "refuses"])
def test_a_worktree_removal_git_refuses_twice_leaves_the_scratch_and_its_registration_and_says_so(tmp_path, monkeypatch, wrong):
    # the replay runs real commands; this test's point is not the leftover-process check
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    s = gen_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: "first=a-pr last=WRONG\n" if wrong else GEN_RESOLVED})
    works = s.check(head)
    assert (works["answer"] == "proven") is (not wrong), works
    assert works["mechanical"]["used"] is (not wrong) and works["mechanical"]["scratchLeft"] is None, works
    before = _registrations(s)
    made, calls = [], []
    real_mkdtemp = tempfile.mkdtemp
    make = R.production_git

    def production_git(path):
        real = make(path)

        def run(argv):
            if list(argv[:2]) == ["worktree", "remove"]:
                calls.append(list(argv))
                return 1, ""
            return real(argv)
        return run
    try:
        with monkeypatch.context() as patch:
            patch.setattr(HC.tempfile, "mkdtemp", lambda *a, **k: made.append(real_mkdtemp(*a, **k)) or made[-1])
            patch.setattr(R, "production_git", production_git)
            got = s.check(head)
        left = got["mechanical"]["scratchLeft"]
        # the answer is the answer with the removal working: only the state's scratchLeft differs
        assert {k: v for k, v in got.items() if k != "mechanical"} == {k: v for k, v in works.items() if k != "mechanical"}
        assert got["mechanical"] == {**works["mechanical"], "scratchLeft": left}, got
        # git was asked twice, for the worktree the replay checked out (the child of the scratch directory)
        assert len(made) == 1 and len(calls) == 2 and calls[0] == calls[1], (made, calls)
        assert left == calls[0][-1] == os.path.join(made[0], os.path.basename(made[0])), (left, made)
        assert os.path.isdir(left)
        # git still names it, and no registration was deleted: the only new one is this worktree's own
        assert os.path.realpath(left) in [os.path.realpath(line[len("worktree "):]) for line in s.worktrees()], s.worktrees()
        after = _registrations(s)
        assert before <= after and after - before == {os.path.basename(left)}, (before, after)
    finally:
        for scratch in made:
            _drop_left_behind(s, scratch)
    assert not os.path.exists(made[0]) and len(s.worktrees()) == 1


@pytest.mark.parametrize("add_fails", [False, True], ids=["after-a-removal", "after-a-failed-add"])
def test_a_scratch_directory_that_cannot_be_removed_is_named_in_the_state(tmp_path, monkeypatch, add_fails):
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    s = gen_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: GEN_RESOLVED})
    made = []
    real_mkdtemp, real_rmdir = tempfile.mkdtemp, os.rmdir

    def rmdir(path, *args, **kwargs):
        if path in made:
            raise OSError("planted: the scratch directory cannot be removed")
        return real_rmdir(path, *args, **kwargs)
    try:
        with monkeypatch.context() as patch:
            patch.setattr(HC.tempfile, "mkdtemp", lambda *a, **k: made.append(real_mkdtemp(*a, **k)) or made[-1])
            patch.setattr(os, "rmdir", rmdir)
            if add_fails:
                tampered(patch, lambda a: a[:2] == ["worktree", "add"], 128, "")
            got = s.check(head)
        assert len(made) == 1 and got["mechanical"]["scratchLeft"] == made[0], (got, made)
        assert os.path.isdir(made[0]) and len(s.worktrees()) == 1
        assert got["mechanical"]["used"] is (not add_fails), got
        assert (got["answer"] == "proven") is (not add_fails), got
    finally:
        for scratch in made:
            _drop_left_behind(s, scratch)


# --- row 12 (M5): cleanup ----------------------------------------------------------------------------------------------------------


@pytest.mark.parametrize("wrong", [False, True], ids=["proven", "not-reproduced"])
def test_row_12_the_throwaway_worktree_and_its_directory_are_removed_whatever_the_answer(tmp_path, monkeypatch, wrong):
    s = gen_scene(tmp_path)
    head = s.hand_merge({GEN_FILE: "first=a-pr last=WRONG\n" if wrong else GEN_RESOLVED})
    made = []
    real = tempfile.mkdtemp
    monkeypatch.setattr(HC.tempfile, "mkdtemp", lambda *a, **k: made.append(real(*a, **k)) or made[-1])
    got = s.check(head)
    assert got["mechanical"]["used"] is (not wrong)
    assert len(made) == 1 and not os.path.exists(made[0]) and not made[0].startswith(s.repo.root)
    assert len(s.worktrees()) == 1 and s.worktrees()[0].endswith(s.repo.root)
    assert s.tip() == head and s.repo.git("status", "--porcelain") == ""


# --- row 13: the CLI -----------------------------------------------------------------------------------------------------------------


def _cli(*argv):
    return subprocess.run([sys.executable, _SCRIPT, *argv], capture_output=True, text=True,
                          env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})


def test_row_13_the_cli_check_mechanical_prints_the_answer(tmp_path):
    s = both_scene(tmp_path / "scene")
    head = s.resolve()
    record = tmp_path / "record.json"
    record.write_text(json.dumps(s.record), encoding="utf-8")
    common = ["check", "--repo-root", s.repo.root, "--base", s.base, "--record", str(record), "--head", head]
    with_flag = _cli(*common, "--mechanical")
    assert with_flag.returncode == 0, with_flag.stderr
    printed = json.loads(with_flag.stdout)
    assert printed["answer"] == "proven" and printed["why"][0].startswith("proven-mechanical: ")
    assert printed["mechanical"]["used"] is True and printed["mechanical"]["merges"] == [head]
    without = _cli(*common)
    assert without.returncode == 0 and json.loads(without.stdout)["answer"] != "proven"
    assert "mechanical" not in json.loads(without.stdout)
    assert len(s.worktrees()) == 1


# --- row 14: a ledger ---------------------------------------------------------------------------------------------------------------


def test_row_14_a_ledger_whose_rule_is_the_bases_side_then_one_appended_line_reads_covered(tmp_path):
    s = Scene(tmp_path, LEDGER_PR, LEDGER_MAIN, entries=(LEDGER,))
    head = s.resolve()
    assert s.repo.git("show", "%s:%s" % (head, LEDGER_FILE)) == "l0\nmain-line\npr-line"
    got = s.check(head)
    assert got["answer"] == "proven" and got["mechanical"]["entries"] == [LEDGER]
    assert got["mechanical"]["paths"] == [LEDGER_FILE]


def test_row_14_a_ledger_resolved_by_taking_the_pull_requests_side_reads_not_reproduced(tmp_path):
    s = Scene(tmp_path, LEDGER_PR, LEDGER_MAIN, entries=(LEDGER,))
    head = s.hand_merge({LEDGER_FILE: "l0\npr-line\n"})
    got = refused(s, head, "not-reproduced")
    assert got["mechanical"]["differs"] == [LEDGER_FILE]


# --- the names ----------------------------------------------------------------------------------------------------------------------------


def test_the_mechanical_names_are_exported():
    assert HC.WHY_PROVEN_MECHANICAL == "proven-mechanical" and HC.WHY_MECHANICAL_IGNORED == "mechanical-ignored"
    assert HC.WHY_PROVEN_MECHANICAL in HC.WHY_TOKENS and HC.WHY_MECHANICAL_IGNORED in HC.WHY_TOKENS
    assert HC.MECHANICAL_REASONS == ("not-consulted", "none-declared", "declaration-malformed", "declaration-unreadable",
                                     "not-a-bring-current", "undeclared", "git-failed", "command-failed", "head-moved",
                                     "not-reproduced")
    assert HC.MECHANICAL_TIMEOUT == 600


# --- review round 1 of PR 2709: gitlinks, ignored caches, scoped cleanup, shared tokens -------------------------------------------

CACHE_SCRIPT = ("import os\nif os.path.exists('gen.cache'):\n\ttext = open('gen.cache').read()\nelse:\n"
                "\tlines = open('values.src').read().splitlines()\n\ttext = 'first=%s last=%s\\n' % (lines[0], lines[-1])\n"
                "\topen('gen.cache', 'w').write(text)\nopen('values.gen', 'w').write(text)\n")
CACHED = {"pattern": GEN_FILE, "rule": "generator", "command": "%s tools/cache.py" % PY}


def test_the_shared_reason_tokens_are_the_resolvers_own():
    for token in (MC.REASON_NONE_DECLARED, MC.REASON_DECLARATION_MALFORMED, MC.REASON_DECLARATION_UNREADABLE,
                  MC.REASON_GIT_FAILED, MC.REASON_COMMAND_FAILED):
        assert token in HC.MECHANICAL_REASONS, token


def test_an_undeclared_gitlink_hidden_by_ignore_submodules_reads_undeclared(tmp_path):
    s = gen_scene(tmp_path)
    s.start_merge()
    s.repo.write(GEN_FILE, GEN_RESOLVED)
    s.repo.git("add", GEN_FILE)
    s.repo.git("update-index", "--add", "--cacheinfo", "160000,%s,vendor/dep" % s.fork)
    s.repo.git("commit", "-q", "-m", "merge main")
    head = s.tip()
    s.repo.git("config", "diff.ignoreSubmodules", "all")
    got = s.check(head)
    assert got["answer"] != "proven", got
    assert got["mechanical"]["used"] is False and got["mechanical"]["reason"] == "undeclared", got
    assert got["mechanical"]["undeclared"] == ["vendor/dep"], got


def test_an_ignored_cache_one_replay_wrote_never_feeds_the_next(tmp_path):
    # the resolver writes its cache in its own scratch worktree, never in the caller's checkout, so this test removes nothing
    # there and asserts on the replay's side only: the check's replay writes the cache for the first merge and must not
    # read it for the second
    s = gen_scene(tmp_path, entries=(CACHED,), fork={"tools/cache.py": CACHE_SCRIPT, ".gitignore": "gen.cache\n"})
    first = s.resolve()
    assert not os.path.exists(os.path.join(s.repo.root, "gen.cache"))
    s.repo.git("checkout", "-q", "main")
    s.repo.write(SRC_FILE, SRC.replace("g\n", "g-main2\n"))
    s.repo.write(GEN_FILE, "first=a last=g-main2\n")
    second_base = s.repo.commit("base moves again")
    s.repo.git("checkout", "-q", "pr")
    second = s.resolve(base=second_base)
    s.base = second_base
    assert s.repo.git("show", "%s:%s" % (second, GEN_FILE)) == "first=a-pr last=g-main2"
    got = s.check(second)
    assert got["answer"] == "proven" and tokens(got) == [HC.WHY_PROVEN_MECHANICAL], got
    assert got["mechanical"]["merges"] == [first, second], got


NESTED_CACHE_SCRIPT = (
    "import os, subprocess\n"
    "if os.path.exists(os.path.join('cache', 'gen.cache')):\n\ttext = open(os.path.join('cache', 'gen.cache')).read()\n"
    "else:\n"
    "\tsubprocess.run(['git', 'init', '-q', 'cache'], check=True)\n"
    "\tlines = open('values.src').read().splitlines()\n\ttext = 'first=%s last=%s\\n' % (lines[0], lines[-1])\n"
    "\topen(os.path.join('cache', 'gen.cache'), 'w').write(text)\n"
    "open('values.gen', 'w').write(text)\n")


def test_an_ignored_nested_repository_cache_never_feeds_the_next_replay(tmp_path):
    # the cache lives in an ignored directory that is its own git repository, which a single-force clean leaves in place
    nested = {"pattern": GEN_FILE, "rule": "generator", "command": "%s tools/nested.py" % PY}
    s = gen_scene(tmp_path, entries=(nested,), fork={"tools/nested.py": NESTED_CACHE_SCRIPT, ".gitignore": "cache/\n"})
    # as above: the resolver's cache lives in its own scratch worktree, so nothing is removed in the caller's checkout and
    # the assertion is on the replay's side only
    first = s.resolve()
    assert not os.path.exists(os.path.join(s.repo.root, "cache"))
    s.repo.git("checkout", "-q", "main")
    s.repo.write(SRC_FILE, SRC.replace("g\n", "g-main2\n"))
    s.repo.write(GEN_FILE, "first=a last=g-main2\n")
    second_base = s.repo.commit("base moves again")
    s.repo.git("checkout", "-q", "pr")
    second = s.resolve(base=second_base)
    s.base = second_base
    assert s.repo.git("show", "%s:%s" % (second, GEN_FILE)) == "first=a-pr last=g-main2"
    got = s.check(second)
    assert got["answer"] == "proven" and tokens(got) == [HC.WHY_PROVEN_MECHANICAL], got
    assert got["mechanical"]["merges"] == [first, second], got


def test_a_removal_that_fails_once_is_tried_again_by_git(tmp_path, monkeypatch):
    s = both_scene(tmp_path)
    head = s.resolve()
    calls = []
    make = R.production_git

    def production_git(path):
        real = make(path)

        def run(argv):
            if list(argv[:2]) == ["worktree", "remove"]:
                calls.append(argv[-1])
                if len(calls) == 1:
                    return 128, ""
            return real(argv)
        return run
    monkeypatch.setattr(R, "production_git", production_git)
    got = s.check(head)
    assert got["answer"] == "proven", got
    assert len(calls) == 2 and calls[0] == calls[1], calls
    assert got["mechanical"]["scratchLeft"] is None, got
    assert s.repo.git("worktree", "list", "--porcelain").count("worktree ") == 1


def test_the_proof_spells_no_resolver_reason_token_itself():
    # every resolver token the proof reports or advertises is read from the resolver, never a same-valued literal
    import ast
    with open(HC.__file__, encoding="utf-8") as fh:
        tree = ast.parse(fh.read())
    literals = {node.value for node in ast.walk(tree) if isinstance(node, ast.Constant) and isinstance(node.value, str)}
    # the proof's own ``WHY_*`` tokens are its own vocabulary, and one (``input-invalid``) now shares its name with a
    # resolver reason; those constants are excluded here, and a spelled copy of any other resolver token still fails
    literals -= {value for name, value in vars(HC).items() if name.startswith("WHY_") and isinstance(value, str)}
    assert not literals & set(MC.REASONS), sorted(literals & set(MC.REASONS))


def test_direct_git_failures_report_the_resolvers_own_reason_token(tmp_path, monkeypatch):
    s = gen_scene(tmp_path)
    head = s.resolve()
    tampered(monkeypatch, lambda a: a[:1] == ["clean"], 128, "")
    # a renamed resolver token: the advertised set follows it, and so must every direct git failure the proof emits
    monkeypatch.setattr(MC, "REASON_GIT_FAILED", "git-failed-renamed")
    monkeypatch.setattr(HC, "MECHANICAL_REASONS", HC.MECHANICAL_REASONS + ("git-failed-renamed",))
    got = s.check(head)
    assert got["mechanical"]["reason"] == "git-failed-renamed", got


def test_a_failed_removal_never_prunes_another_worktrees_registration(tmp_path, monkeypatch):
    s = both_scene(tmp_path)
    head = s.resolve()
    other = os.path.join(str(tmp_path), "other-worktree")
    s.repo.git("worktree", "add", "--detach", other, head)
    os.rename(other, other + ".moved")
    tampered(monkeypatch, lambda a: a[:2] == ["worktree", "remove"], 128, "")
    got = s.check(head)
    left = got["mechanical"]["scratchLeft"]
    try:
        assert got["answer"] == "proven" and got["mechanical"]["used"] is True, got
        # the failed removal leaves the replay's own worktree and touches no record: the moved worktree stays registered too
        assert any(line.endswith("other-worktree") for line in s.worktrees()), s.worktrees()
        assert len(s.worktrees()) == 3 and left is not None, s.worktrees()
    finally:
        if left is not None:
            _drop_left_behind(s, os.path.dirname(left))
