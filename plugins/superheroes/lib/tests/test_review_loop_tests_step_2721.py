"""The test step with nobody there (#2721): the approval hook lets the `tests` call through, and the command that
then runs is the one the project's saved calibration names at that moment."""
import importlib.util
import json
import os
import shlex
import subprocess
import sys

import pytest

import mode_registry
import review_loop_inputs as inputs
import review_loop_state as rls
from review_loop_fakes import CALM, World
from test_review_loop_inputs import core, put

_PLUGIN = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_HOOK = os.path.join(_PLUGIN, "hooks", "plugin_scripts_allow.py")
_LOOP = os.path.join(_PLUGIN, "lib", "review_loop.py")
_spec = importlib.util.spec_from_file_location("plugin_scripts_allow_2721", _HOOK)
hook = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(hook)


def payload(command, cwd):
    return {"tool_name": "Bash", "tool_input": {"command": command}, "cwd": cwd}


def decided(command, cwd):
    return hook.decide(payload(command, cwd), hook.plugin_roots({}))


def through_the_hook(command, cwd):
    """What the real hook prints for `command`."""
    done = subprocess.run([sys.executable, _HOOK], input=json.dumps(payload(command, cwd)), capture_output=True,
                          text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    return done.stdout


def asked(world):
    """Drive the review until it hands back its test run."""
    out = world.start()
    while out["action"] == "again":
        out = world.call("next")
    assert out["action"] == "run-tests", out
    return out["command"]


def run_it(world, command):
    """The printed command, run in this process with the stand-ins."""
    import review_loop
    return review_loop.call(shlex.split(command)[3:], world.seams)


def test_the_printed_command_is_approved_and_runs_the_projects_own(tmp_path):
    # axis: nobody has to approve the test step, and what runs is the project's own command
    world = World(tmp_path)
    command = asked(world)
    out = json.loads(through_the_hook(command, world.root))
    assert out["hookSpecificOutput"]["permissionDecision"] == "allow"
    assert run_it(world, command)["action"] == "again"
    assert world.tests_run == [["bash", "-c", "pytest -q"]]


@pytest.mark.parametrize("tail", [
    " extra", " --max-wait 1", " --session-dir /tmp/other", " --", " -- true", " --verify-command true",
])
def test_the_printed_command_with_any_further_token_gets_no_decision(tmp_path, tail):
    # axis: the folder is the whole argument list
    world = World(tmp_path)
    assert through_the_hook(asked(world) + tail, world.root) == ""


def saved(folder, **over):
    """A review folder whose saved review is at its test step and has asked for a run, but for `over`."""
    os.makedirs(str(folder), exist_ok=True)
    state = rls.new(dict({"step": "tests", "wantRun": True}, **over))
    rls.save(str(folder), state)
    return str(folder)


def command_for(tail):
    return "python3 -B %s tests %s" % (shlex.quote(_LOOP), tail)


def test_both_spellings_of_the_folder_are_approved(tmp_path):
    folder = shlex.quote(saved(tmp_path / "s"))
    assert decided(command_for("--session-dir %s" % folder), str(tmp_path)) is True
    assert decided(command_for("--session-dir=%s" % folder), str(tmp_path)) is True


@pytest.mark.parametrize("tail", [
    "extra --session-dir {s}", "--session-dir {s} extra", "--session-dir={s} extra",
    "--session-dir {s} --session-dir {s}", "--session-dir={s} --session-dir={s}",
    "--session {s}", "--session={s}", "--session-dir -- {s}", "-- --session-dir {s}", "--session-dir --",
    "--session-dir=", "--session-dir", "",
])
def test_no_other_argument_list_is_approved(tmp_path, tail):
    # axis: exactly `--session-dir VALUE` or `--session-dir=VALUE`
    folder = shlex.quote(saved(tmp_path / "s"))
    assert decided(command_for(tail.format(s=folder)), str(tmp_path)) is False


def test_a_folder_with_no_state_file_gets_no_decision(tmp_path):
    assert decided(command_for("--session-dir %s" % shlex.quote(str(tmp_path))), str(tmp_path)) is False


def test_a_state_changed_by_hand_gets_no_decision(tmp_path):
    # axis: the sum beside the state has to match it
    folder = saved(tmp_path / "s", wantRun=False)
    path = os.path.join(folder, rls.STATE_NAME)
    with open(path, encoding="utf-8") as fh:
        record = json.load(fh)
    record["state"]["wantRun"] = True
    put(folder, rls.STATE_NAME, json.dumps(record))
    assert decided(command_for("--session-dir %s" % shlex.quote(folder)), str(tmp_path)) is False


def test_a_review_at_another_step_gets_no_decision(tmp_path):
    # axis: `step` is `tests`
    folder = saved(tmp_path / "s", step="fix")
    assert decided(command_for("--session-dir %s" % shlex.quote(folder)), str(tmp_path)) is False


@pytest.mark.parametrize("want", [False, None, "true", 1])
def test_a_review_that_asked_for_no_run_gets_no_decision(tmp_path, want):
    # axis: `wantRun` is true
    folder = saved(tmp_path / "s", wantRun=want)
    assert decided(command_for("--session-dir %s" % shlex.quote(folder)), str(tmp_path)) is False


def test_a_state_of_another_schema_gets_no_decision(tmp_path):
    # axis: the schema is the program's own, even when the sum matches
    folder = saved(tmp_path / "s", schema="review-loop/2")
    assert decided(command_for("--session-dir %s" % shlex.quote(folder)), str(tmp_path)) is False


def test_a_relative_folder_is_read_against_the_cwd(tmp_path, monkeypatch):
    # axis: two folders of one name; the one under the call's working directory is read, never the one under the hook's
    saved(tmp_path / "asked" / "s")
    saved(tmp_path / "not asked" / "s", wantRun=False)
    monkeypatch.chdir(tmp_path / "not asked")
    assert decided(command_for("--session-dir s"), str(tmp_path / "asked")) is True
    monkeypatch.chdir(tmp_path / "asked")
    assert decided(command_for("--session-dir s"), str(tmp_path / "not asked")) is False
    assert decided(command_for("--session-dir s"), None) is False
    assert decided(command_for("--session-dir s"), "not/absolute") is False


def test_a_quoted_folder_with_a_space_is_approved(tmp_path):
    folder = saved(tmp_path / "a review")
    assert decided(command_for("--session-dir %s" % shlex.quote(folder)), str(tmp_path)) is True


class StoreWorld(World):
    """A project whose calibration is in the store, outside the repository."""

    def __init__(self, tmp):
        super().__init__(tmp)
        mode_registry.write_registry(self.root, mode_registry.GLOBAL, "rk")
        self.core_file = os.path.join(mode_registry.project_store_dir(self.root), mode_registry.CONFIG_DIRNAME,
                                      "core.md")
        self.write_core("pytest -q")

    def write_core(self, verify):
        put(os.path.dirname(self.core_file), "core.md", core(verify=verify, config=dict(CALM)))


@pytest.mark.parametrize("verify", ["echo another", "none"])
def test_a_command_changed_or_removed_after_the_start_runs_nothing(tmp_path, verify):
    # axis: a command other than the one the review was planned with, or none at all, runs nothing
    world = StoreWorld(tmp_path)
    command = asked(world)
    world.write_core(verify)
    out = run_it(world, command)
    assert (out["action"], out["reason"]) == ("refused", "tests-command-changed")
    assert "start a new review" in out["detail"].lower()
    assert world.tests_run == []
    # the run is still asked for, and with the command as it was it runs
    assert rls.load(world.session)["wantRun"] is True
    world.write_core("pytest -q")
    assert run_it(world, command)["action"] == "again"
    assert world.tests_run == [["bash", "-c", "pytest -q"]]


def test_a_source_that_cannot_be_read_runs_nothing(tmp_path):
    # axis: an unreadable core.md is refused, and the saved command is no stand-in
    world = StoreWorld(tmp_path)
    command = asked(world)
    put(os.path.dirname(world.core_file), "core.md", "nothing to parse\n")
    out = run_it(world, command)
    assert (out["action"], out["reason"]) == ("refused", "calibration-unreadable")
    assert "start a new review" in out["detail"].lower()
    assert world.tests_run == []
    assert rls.load(world.session)["wantRun"] is True


def test_what_runs_is_what_was_just_read(tmp_path, monkeypatch):
    # axis: the runner is given the text read now, not the text saved at the start
    class Fresh(str):
        """Equal to the saved command, and told apart from it."""

    real = inputs.read_core

    def fresh(ctx, *args):
        facts, *rest = real(ctx, *args)
        return (dict(facts, verifyCommand=Fresh(facts["verifyCommand"])), *rest)

    world = World(tmp_path)
    command = asked(world)
    monkeypatch.setattr(inputs, "read_core", fresh)
    run_it(world, command)
    assert [type(argv[2]) for argv in world.tests_run] == [Fresh]


def test_a_moved_head_is_answered_before_the_command_is_read(tmp_path, monkeypatch):
    # axis: the calibration read, or a command run, for a commit that is not under review
    world = StoreWorld(tmp_path)
    command = asked(world)
    world.write_core("echo another")
    world.commit("a = 9\n")
    reads, real = [], inputs.read_core
    monkeypatch.setattr(inputs, "read_core", lambda *args: reads.append(args) or real(*args))
    assert run_it(world, command)["action"] == "moved"
    assert reads == [] and world.tests_run == []
