"""The review skill's page against the review program (#2721): token checks only.

Actions, verbs, flags, ending words and ruling kinds are read from the program; no sentence of the page is pinned.
"""
import ast
import re
import shlex
from pathlib import Path

import pytest

import review_loop
import review_loop_shapes

PLUGIN = Path(__file__).resolve().parents[2]
SKILL_DIR = PLUGIN / "skills" / "review-code"
PAGE = (SKILL_DIR / "SKILL.md").read_text(encoding="utf-8")
# The pages of a review started on the old loop; only they may run it.
OLD_LOOP_PAGES = {
    "old-loop.md", "setup.md", "round-driver.md", "auto-fix-loop.md", "verification-pass.md", "synthesis-pass.md",
}
# Its program as the script of a Python command, or first in backticks, with a word after it.
_RUNS_OLD_LOOP = re.compile(r"(?:`|python3?(?:\s+-X\s+[^\s-]\S*|\s+-\w+)*\s+[\"']?)(?:<[^<>]*>|[^\s\"'`<])*"
                            r"round_driver\.py(?:[\"']*\s+[\"']*|`\s+`)[a-z<]")


def _program_actions():
    found = set()
    for name in ("review_loop.py", "review_loop_flow.py"):
        for node in ast.walk(ast.parse((PLUGIN / "lib" / name).read_text(encoding="utf-8"))):
            if not isinstance(node, ast.Dict):
                continue
            for key, value in zip(node.keys, node.values):
                if isinstance(key, ast.Constant) and key.value == "action":
                    assert isinstance(value, ast.Constant), "%s builds an action this test cannot read" % name
                    found.add(value.value)
    return found


def _section(heading):
    return PAGE.split("\n%s\n" % heading, 1)[1].split("\n## ", 1)[0]


def _first_cells(heading):
    """The backticked first cells of the section's table, below its header."""
    body = re.split(r"^\|[ :|-]+\|$", _section(heading), maxsplit=1, flags=re.M)[1]
    return re.findall(r"^\| `([^`]+)` \|", body, re.M)


def test_the_action_table_names_every_action_and_no_other():
    # axis: every action the program can print has a row, and no row names another
    assert sorted(_first_cells("## The loop")) == sorted(_program_actions())


def test_every_flag_the_page_names_exists_and_every_verb_is_named():
    verbs = next(a.choices for a in review_loop._parser()._actions if a.dest == "verb")
    flags = {flag for command in verbs.values() for a in command._actions for flag in a.option_strings}
    named = set(re.findall(r"(?<![\w!-])--[a-z][a-z-]*", PAGE))
    # axis: a flag on the page that no verb of the parser takes
    assert named and not named - flags, sorted(named - flags)
    # axis: a verb of the parser the page never names
    assert not [verb for verb in verbs if "`%s`" % verb not in PAGE]


def recipe(verb, makers=("anthropic",)):
    """The arguments of the page's one command line for `verb`, its placeholders filled in as the page says."""
    [line] = re.findall(r"^python3 -B <plugin root>/lib/review_loop\.py %s .*$" % verb, PAGE, re.M)
    if verb == "start":
        assert line.count("--maker <value>") == line.count("--replay <value>") == 1
    line = line.replace("--maker <value>", " ".join("--maker %s" % maker for maker in makers))
    line = line.replace("--replay <value>", "--replay no")
    return shlex.split(re.sub(r"<[^<>]+>", "/filled", line))[3:]


def test_each_command_line_of_the_page_is_one_its_own_verb_takes():
    # axis: a flag of another verb on a command line, or the makers' flag gone from the line that starts a review
    started = review_loop._parser().parse_args(recipe("start", makers=("anthropic", "openai")))
    assert (started.verb, started.maker, started.replay, started.lane) == (
        "start", ["anthropic", "openai"], "no", "full")
    assert review_loop._parser().parse_args(recipe("next")).verb == "next"
    with pytest.raises(SystemExit) as refused:
        review_loop._parser().parse_args([*recipe("next"), "--replay", "no"])
    assert refused.value.code == 2


def test_the_ending_words_and_ruling_kinds_are_the_programs():
    # axis: the page's ending words are exactly the program's
    assert sorted(_first_cells("## How a review ends")) == sorted(review_loop_shapes.ENDINGS)
    # axis: the page's ruling kinds are exactly the program's
    assert set(re.findall(r'"ruling": "([^"]+)"', _section("## Rulings"))) == set(review_loop_shapes.RULING_KINDS)


@pytest.mark.parametrize("line, runs", [
    ("python3 -B <plugin root>/lib/round_driver.py checkpoint --session-dir SESSION --stop-reason park", True),
    ('python3 -B "<plugin root>/lib/round_driver.py" attest --session-dir SESSION', True),
    ("Run `round_driver.py` `next`.", True),
    ("The old loop (`lib/round_driver.py`) starts no new review.", False),
    ("What `round_driver.py` saves stays.", False),
    ("scripts/pinned-python -B -X pycache_prefix=/tmp/x lib/round_driver.py next --session-dir SESSION", True),
    ("Run `<plugin root>/lib/round_driver.py next`.", True),
    ("rg -n checkpoint lib/round_driver.py lib/review_loop.py", False),
    ("Read it with `rg -n checkpoint lib/round_driver.py lib/review_loop.py`.", False),
])
def test_a_command_of_the_old_loop_is_known_by_its_program_not_its_verb(line, runs):
    # axis: a verb nobody listed, a sentence that only names the program, or a command that only reads its file
    assert bool(_RUNS_OLD_LOOP.search(line)) is runs


def test_no_page_outside_the_old_loops_own_runs_the_old_loop():
    pages = [path for path in SKILL_DIR.rglob("*.md") if path.name not in OLD_LOOP_PAGES]
    assert SKILL_DIR / "SKILL.md" in pages
    # axis: a command line of the old loop on a page a new review reads
    hits = ["%s:%d" % (path.name, number)
            for path in pages
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
            if _RUNS_OLD_LOOP.search(line)]
    assert not hits, hits
