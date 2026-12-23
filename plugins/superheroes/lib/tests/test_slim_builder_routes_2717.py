"""The pages the slim builder charter leans on carry the commands and pointers a builder needs.

Structure only: a command its own CLI accepts, a citation whose heading exists, a named variable.
"""
import os
import re
import shlex
import subprocess
import tempfile
from unittest import mock

import pytest

import build_lane
import model_registry
import preflight_probe
import returning_review as R

_PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_MECHANICS = "skills/workhorse/reference/dispatch-mechanics.md"
_ORCHESTRATION = "skills/showrunner/reference/orchestration.md"
_HANDBACK = "skills/workhorse/reference/handback.md"
_SETUP = "skills/review-code/reference/setup.md"
_PREFLIGHT = "skills/configure/reference/preflight.md"
_DISCIPLINE = "rubric/review-discipline.md"
_PARKS = "Lapsed-pass parks and the send-back"
_MOVES_UP = "A build that moves up a lane"


def _read(rel):
    with open(os.path.join(_PLUGIN, rel), encoding="utf-8") as fh:
        return fh.read()


def _section(rel, heading):
    """The text under ``heading``, to the next heading of its level or above."""
    parts = re.split(r"(?m)^(#{2,3}) %s.*$" % re.escape(heading), _read(rel))
    assert len(parts) == 3, "%s: expected one %r heading" % (rel, heading)
    body = re.split(r"(?m)^#{2,%d} " % len(parts[1]), parts[2])[0]
    return " ".join(body.split())


def test_a_plan_check_park_has_an_advisor_side():
    # axis: the builder's park and the advisor's recovery point at each other, and the recovery relaunches
    park = _section(_MECHANICS, "Brief-check dispatch")
    assert "`%s` § %s" % (_ORCHESTRATION, _PARKS) in park
    assert "`skills/workhorse/reference/cloud.md` § Terminal comments" in park
    assert "head SHA" in park
    recovery = _section(_ORCHESTRATION, _PARKS)
    entry = recovery.split("**A plan-check park", 1)[1].split("**Checks after", 1)[0]
    assert "`%s` § Brief-check dispatch" % _MECHANICS in entry
    for token in ("§ Adoption mechanics", "`park`", "record-confirmation"):
        assert token in entry, token
    launch = shlex.split(re.search(r"`launcher\.py launch ([^`]+)`", entry).group(1))
    assert launch[launch.index("--place") + 1] == "cloud" and "--cloud-sessions-file" in launch
    # the file covers every earlier session the launcher asks about, not only the one just archived
    reads = [s for s in re.split(r"(?<=\.) ", entry) if "`get_session`" in s and "`adoptsBranch`" in s]
    assert len(reads) == 1 and re.search(r"\b(every|each|all)\b", reads[0]), reads


@pytest.mark.parametrize("rel, heading", [
    (_SETUP, "Compose the panel seat map"),
    (_MECHANICS, "Supervised write dispatch"),
])
def test_a_light_build_is_sent_to_the_move_up_rule_before_a_helper_or_the_full_review(rel, heading):
    # axis: both ways into the full lane name the rule, and the rule names the declare verb build_lane has
    assert "`%s` § %s" % (_DISCIPLINE, _MOVES_UP) in _section(rel, heading)
    assert "`lib/build_lane.py declare`" in _section(_DISCIPLINE, _MOVES_UP)
    assert callable(build_lane.declare)


def compose_argv(**env):
    """The arguments the setup page's own compose block hands ``seat_map.py``, read by a stand-in ``python3``."""
    blocks = [b for b in re.findall(r"(?ms)^```bash\n(.*?)^```", _read(_SETUP)) if "seat_map.py\" compose" in b]
    assert len(blocks) == 1, len(blocks)
    stand_ins = ('python3() { printf "%s\\0" "$@" > "$ARGV_OUT"; echo "{}"; }\n'
                 "git() { echo 0123; }\njq() { cat > /dev/null; }\n")
    with tempfile.TemporaryDirectory() as folder:
        out = os.path.join(folder, "argv")
        subprocess.run(["bash", "-c", stand_ins + blocks[0]], check=True, capture_output=True, text=True,
                       env={"PATH": os.environ["PATH"], "ARGV_OUT": out, "ROOT_DIR": _PLUGIN, **env})
        with open(out, encoding="utf-8") as fh:
            argv = fh.read().split("\0")[:-1]
    return argv[argv.index("compose") + 1:]


def passed(argv, flag):
    return [argv[i + 1] for i, word in enumerate(argv) if word == flag]


def test_a_helpers_family_reaches_the_seat_map():
    # axis: the families the dispatch page tells the builder to name are the ones compose receives — see bite-proof record wo_2717_slim_builder
    assert "`MAKER_FAMILIES`" in _section(_MECHANICS, "Supervised write dispatch")
    argv = compose_argv(MAKER_FAMILIES="openai cursor")
    assert passed(argv, "--maker-family") == ["openai", "cursor"]
    assert passed(compose_argv(), "--maker-family") == []


def test_a_session_that_takes_over_a_branch_can_name_who_wrote_it(tmp_path):
    # axis: the trailer the page puts on a helper's commit is what its read-back command finds, and compose gets it
    section = _section(_MECHANICS, "Supervised write dispatch")
    trailer = re.search(r"`([\w-]+): <family>`", section).group(1)
    read_back = re.search(r"`(git log [^`]*<base>\.\.HEAD)`", section).group(1).replace("<base>", "base")

    def git(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], cwd=tmp_path,
                       check=True, capture_output=True)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "base")
    git("tag", "base")
    git("commit", "-q", "--allow-empty", "-m", "helper work\n\n%s: openai\nCo-Authored-By: a <a@example.invalid>" % trailer)
    git("commit", "-q", "--allow-empty", "-m", "own work")
    found = subprocess.run(["bash", "-c", read_back], cwd=tmp_path, check=True, capture_output=True, text=True).stdout
    assert found.split() == ["openai"]
    assert passed(compose_argv(MAKER_FAMILIES=found), "--maker-family") == ["openai"]


def test_the_builders_own_refusals_have_a_row():
    # axis: the build session is a row of the provenance section, and the no-refusal line covers every row — see bite-proof record wo_2717_slim_builder
    bullet = _section(_HANDBACK, "The build record").split("a dispatch provenance section", 1)[1].split(" - **In both lanes**", 1)[0]
    said = re.split(r"(?<=\.) ", bullet)
    assert [s for s in said if "build session" in s and re.search(r"\brow\b", s) and re.search(r"\brefus", s)], said
    empty = [s for s in said if "`Refusals: none`" in s]
    assert len(empty) == 1 and "dispatch" not in empty[0], empty


def test_the_preflight_readout_sends_provenance_to_the_build_record():
    # axis: the page that prints the configured roles names the section filled from the runs themselves
    readout = _section(_PREFLIGHT, "B — Engine + model availability")
    assert "`%s` § The build record" % _HANDBACK in readout
    assert _section(_HANDBACK, "The build record")


def test_the_handback_page_asks_the_decider_with_a_command_it_accepts():
    # axis: the documented decide command parses, and its lastReviewed answer is what the seat command takes
    page = _read(_HANDBACK)
    recipe = re.search(r"`python3 -B <plugin root>/lib/returning_review\.py (decide [^`]+)`", page)
    assert recipe
    argv = [re.sub(r"<[^>]+>", "x", word) for word in shlex.split(re.sub(r"<([^>]+)>", "x", recipe.group(1)))]
    with mock.patch.object(R, "_decide_cli", return_value=0) as run:
        assert R.main(argv) == 0
    assert run.call_args.args[0].earlier_record == "x"
    carried = [s for s in re.split(r"(?<=\.) ", " ".join(page.split())) if "`lastReviewed`" in s]
    assert [set(re.findall(r"`(--[\w-]+)`", s)) for s in carried] == [{"--last-reviewed"}], carried
    assert "lastReviewed" in R._result()


def test_each_decider_answer_has_its_own_route():
    # axis: a full answer runs the full review, and only a changed answer seats the light reviewers on the saved patch
    routes = dict(re.findall(r"(?ms)^  - `(\w+)`: (.*?)(?=^ {0,2}- |^$)", _read(_HANDBACK)))
    assert set(routes) == {R.READ_FULL, R.READ_CHANGED}
    assert _MOVES_UP in " ".join(routes["full"].split()) and "`review-code`" in routes["full"]
    assert "light-seats" not in routes["full"]
    saved = re.search(r"--delta-out <([^>]+)>", _read(_HANDBACK)).group(1)
    assert "`light-seats`" in routes["changed"] and saved in " ".join(routes["changed"].split())


def test_the_plan_check_recipe_seats_the_reviewer_the_family_check_picked():
    # axis: BRIEF_REVIEWER replaces the calibrated engine in the seat, and unset keeps the calibrated one
    resolver = re.search(r"(?ms)^read -r BRIEF_ENGINE .*?<<<\"\$\(.*?\)\"$", _read(_MECHANICS)).group(0)
    calibrated = next(r for r in preflight_probe.dispatch_calibration() if r.get("role") == "brief-check")["engine"]
    for picked in ("", "claude", "codex", "cursor"):
        run = subprocess.run(["bash", "-c", resolver + '\necho "$BRIEF_ENGINE $BRIEF_ENGINE_MODEL $BRIEF_EFFORT"'],
                             capture_output=True, text=True, check=True,
                             env={**os.environ, "ROOT_DIR": _PLUGIN, "BRIEF_REVIEWER": picked})
        engine = picked or calibrated
        model, effort = model_registry.matrix_config("brief-check", engine)
        assert run.stdout.split() == [engine, model, *([effort] if effort else [])]


def test_the_decide_command_reads_ci_as_the_review_loop_does(tmp_path, capsys):
    # axis: an earlier record written with CI pending is settled by CI's state now, on the command line too
    seen = {}

    def fake_decide(*args, **kwargs):
        seen.update(kwargs)
        return {"deltaDiff": "", "read": "changed"}

    with mock.patch.object(R, "decide", fake_decide), \
            mock.patch.object(R, "production_ci_state", lambda root: ("reader", root)):
        assert R.main(["decide", "--repo-root", str(tmp_path), "--base", "b", "--head", "h",
                       "--earlier-record", str(tmp_path / "none.json")]) == 0
    assert seen["ci_state"] == ("reader", str(tmp_path))
    assert '"read": "changed"' in capsys.readouterr().out
