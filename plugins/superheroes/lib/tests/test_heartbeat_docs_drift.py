"""Heartbeat doc sync: docs name heartbeat identifiers where code and doc both need them."""
import os
import re
import shlex
from unittest import mock

import heartbeat as hb
import wave_watch as ww

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN = os.path.abspath(os.path.join(_HERE, "..", ".."))
_REPO_ROOT = os.path.abspath(os.path.join(_PLUGIN, "..", ".."))


def _read_repo(rel):
    with open(os.path.join(_REPO_ROOT, rel), encoding="utf-8") as fh:
        return fh.read()


def _read_plugin(rel):
    with open(os.path.join(_PLUGIN, rel), encoding="utf-8") as fh:
        return fh.read()


def _assert_tokens_present(text, label, tokens):
    missing = [tok for tok in tokens if tok not in text]
    assert not missing, "%s missing token(s): %r" % (label, missing)


def _conventions_section_15():
    text = _read_repo("CONVENTIONS.md")
    m = re.search(r"## 15\. Builder liveness heartbeat.*?(?=\n## 16\.|\Z)", text, re.DOTALL)
    assert m, "CONVENTIONS §15 not found (renumbered or moved?)"
    return m.group(0)


def test_conventions_section_15_names_heartbeat_identifiers():
    """§15 names env vars and the quiet-window identifier where builders read them."""
    section = _conventions_section_15()
    _assert_tokens_present(
        section,
        "CONVENTIONS.md §15",
        [hb.HEARTBEAT_ROOT_ENV, hb.LAUNCH_ID_ENV, "LIVENESS_QUIET_WINDOW_SECONDS"],
    )
    assert "_LAUNCH_ID_RE" in section
    assert "lib/heartbeat.py" in section


def test_wave_watch_doc_cites_the_quiet_window_constant():
    doc = _read_plugin("skills/showrunner/reference/wave-watch.md")
    _assert_tokens_present(
        doc,
        "reference/wave-watch.md",
        ["LIVENESS_QUIET_WINDOW_SECONDS", "lib/heartbeat.py"],
    )


def test_wave_watch_doc_pins_the_loop_wire_contract():
    doc = _read_plugin("skills/showrunner/reference/wave-watch.md")
    _assert_tokens_present(
        doc, "reference/wave-watch.md",
        ["`%s`" % ww.RESULT_KEY_PASSED_OVER,
         "`%s`" % ww.RESULT_KEY_PASSED_OVER_COUNT,
         "`%s`" % ww.RESULT_KEY_LIVE_LOOP],
    )


def _assert_stamp_recipe_runs(section):
    """The documented stamp command, its placeholders filled, is one the CLI accepts."""
    recipe = re.search(r"`python3 -B <plugin root>/lib/heartbeat\.py (stamp [^`]+)`", section)
    assert recipe, "launch-doctrine § Heartbeat stamps: no full stamp command"
    filled = recipe.group(1)
    for hole, value in (("<worktree>", "/path/to/repo"), ("<state>", "working"),
                        ("<phase>", "build"), ("<n>", "7")):
        filled = filled.replace(hole, value)
    assert "<" not in filled, filled
    with mock.patch.object(hb, "_cli_stamp", return_value={"ok": True}) as stamp:
        try:
            hb.main(shlex.split(filled))
        except SystemExit as exc:
            raise AssertionError("the CLI refuses the documented command: %s" % filled) from exc
    args = stamp.call_args.args[0]
    assert (args.state, args.phase, args.issue) == ("working", "build", 7)


def test_workhorse_charter_matches_heartbeat_constants():
    """The builder's half: the charter's situations-table row names the script and states, and the
    launch doctrine's § Heartbeat stamps carries the full command."""
    rows = [line for line in _read_plugin("skills/workhorse/SKILL.md").splitlines()
            if line.startswith("|") and hb.LAUNCH_ID_ENV in line]
    assert len(rows) == 1, "workhorse situations table: expected one launch-id row, found %d" % len(rows)
    _assert_tokens_present(rows[0], "workhorse launch-id row", ["CONVENTIONS §15", "lib/heartbeat.py"])
    named = set(re.findall(r"`([a-z-]+)`", rows[0]))
    assert named <= hb.STATES, "workhorse launch-id row names unknown state(s): %r" % (named - hb.STATES)
    assert hb.TERMINAL_STATES | {"working", "blocked"} <= named

    chunks = re.split(r"(?m)^## ", _read_plugin("rubric/launch-doctrine.md"))
    stamps = [c for c in chunks if c.split("\n", 1)[0] == "Heartbeat stamps"]
    assert len(stamps) == 1, "launch-doctrine: expected one Heartbeat stamps section"
    tokens = [
        hb.LAUNCH_ID_ENV,
        "lib/heartbeat.py stamp",
        "--state",
        "blocked",
        "blocker clears",
    ] + sorted(hb.TERMINAL_STATES)
    _assert_tokens_present(stamps[0], "launch-doctrine § Heartbeat stamps", tokens)
    _assert_stamp_recipe_runs(stamps[0])


def test_showrunner_orchestration_page_matches_heartbeat_constants():
    """The scheduled liveness sweep paragraph in the showrunner orchestration page tracks
    heartbeat.SWEEP_CLASSES and the sweep invocation tokens."""
    text = _read_plugin("skills/showrunner/reference/orchestration.md")
    m = re.search(
        r"\*\*Scheduled liveness sweep.*?(?=\n\s*\*\*Wave-preflight)",
        text,
        re.DOTALL,
    )
    assert m, (
        "showrunner reference/orchestration.md liveness sweep paragraph not found"
    )
    duty = m.group(0)
    tokens = (
        sorted(hb.SWEEP_CLASSES)
        + [
            "lib/heartbeat.py",
            "lib/wave_watch.py",
            "sweep",
            "run",
            "--repo-root",
            "--batch",
            "record-outcome",
            "lane-stale",
            "LIVENESS_QUIET_WINDOW_SECONDS",
        ]
    )
    _assert_tokens_present(
        duty, "skills/showrunner/reference/orchestration.md liveness sweep paragraph", tokens
    )


def test_resume_row_two_names_the_liveness_rule():
    text = _read_plugin("skills/showrunner-resume/SKILL.md")
    row_start = "| **2. re-arm** |"
    idx = text.find(row_start)
    assert idx != -1, "showrunner-resume row 2 not found"
    line_end = text.find("\n", idx)
    row = text[idx:line_end]
    assert "LIVENESS_QUIET_WINDOW_SECONDS" in row
    assert "terminal" in row or "parked" in row
    assert "`fresh`" not in row
    assert "staleAfterSeconds" not in row


_RETIRED_TOKENS = (
    "staleAfterSeconds",
    "stale-after",
    "DEFAULT_STALE_AFTER",
    "STALE_AFTER_MEASUREMENT",
    "staleSuppressed",
    "stale-suppressed-transcript-fresh",
    "`fresh`",
    "heartbeat promise",
)

_CENSUS_ALLOWLIST = frozenset({
    ("plugins/superheroes/lib/heartbeat.py", "stale-after"),
    ("plugins/superheroes/lib/heartbeat.py", "staleAfterSeconds"),
})

_CENSUS_TEXT_SUFFIXES = (
    ".py", ".md", ".json", ".sh", ".txt", ".yml", ".yaml", ".toml",
)


def test_no_reader_or_builder_keeps_the_retired_promise():
    offenders = []
    files = []
    for dirpath, dirnames, filenames in os.walk(_PLUGIN):
        parts = dirpath.split(os.sep)
        if "tests" in parts:
            dirnames.clear()
            continue
        dirnames[:] = [d for d in dirnames if d != "__pycache__"]
        for name in filenames:
            if name == "CHANGELOG.md":
                continue
            if not any(name.endswith(suffix) for suffix in _CENSUS_TEXT_SUFFIXES):
                continue
            files.append(os.path.join(dirpath, name))
    conv = os.path.join(_REPO_ROOT, "CONVENTIONS.md")
    if os.path.isfile(conv):
        files.append(conv)

    for path in files:
        try:
            rel = os.path.relpath(path, _REPO_ROOT)
        except ValueError:
            rel = path
        with open(path, encoding="utf-8", errors="replace") as fh:
            for lineno, line in enumerate(fh, start=1):
                for token in _RETIRED_TOKENS:
                    if token not in line:
                        continue
                    if (rel, token) in _CENSUS_ALLOWLIST:
                        continue
                    offenders.append("%s:%d:%s" % (rel, lineno, token))
    assert not offenders, "retired promise token(s) found:\n" + "\n".join(sorted(offenders))
