"""The settings of the earlier review that a project still carries are named, with the command that removes each
(#2721)."""
import json
import os
import re
import shlex
import subprocess

import configure_view
import core_md
import leftover_review_settings as leftover
import mode_registry
import review_loop_state as rls
import seat_map
from review_loop_fakes import CALM, World
from test_review_loop_inputs import CORE, Project, core, git, put

PINS = {"code-reviewer": {"vendor": "codex"}, "security-reviewer": {"vendor": "claude"},
        "premortem-reviewer": "not a pin the loader takes", "test-role": {"vendor": "codex"}}


def with_settings(text, pins=PINS, interpreter="python3"):
    """`text`, a core.md, with the earlier review's settings in its json block."""
    held = re.search(r"```json superheroes-core\n(.*?)\n```", text, re.DOTALL)
    block = json.loads(held.group(1))
    block["enginePreferences"] = {"seatPins": pins, "codexModels": {}, "effort": {"keep": "high"}}
    if interpreter:
        block["breakItInterpreter"] = interpreter
    return text[:held.start(1)] + json.dumps(block, indent=2) + text[held.end(1):]


def repo(tmp_path, text):
    """A throwaway project with `text` as its core.md."""
    root = str(tmp_path / "project")
    os.makedirs(root)
    git(root, "init", "--quiet")
    git(root, "remote", "add", "origin", "https://github.example/owner/name.git")
    mode_registry.write_registry(root, mode_registry.IN_REPO, "rk")
    put(root, CORE, text)
    return root


def names(items):
    return [(item["setting"], item["seat"]) for item in items]


def test_each_seat_pin_and_the_interpreter_are_named(tmp_path):
    # axis: one entry per seat, read raw, and one for the interpreter
    found = leftover.found(repo(tmp_path, with_settings(core())))
    assert names(found) == [("seatPins", "code-reviewer"), ("seatPins", "premortem-reviewer"),
                            ("seatPins", "security-reviewer"), ("seatPins", "test-role"),
                            ("breakItInterpreter", None)]


def test_the_pins_a_composed_panel_still_reads_carry_a_note(tmp_path):
    # axis: every seat a composed panel can hold says when to keep its pin, and no other does
    pins = dict(PINS, **{"test-reviewer": {}, "architecture-reviewer": {}, "no-such-seat": {}})
    found = leftover.found(repo(tmp_path, with_settings(core(), pins=pins)))
    noted = {item["seat"] for item in found if item["setting"] == "seatPins" and item["note"]}
    assert noted == {*seat_map.PANEL_ROSTER, "test-reviewer"}
    assert {item["seat"] for item in found if item["setting"] == "seatPins"} - noted == {
        "architecture-reviewer", "no-such-seat"}
    assert "seat_map.py compose" in found[1]["note"]


def test_the_interpreter_carries_a_note(tmp_path):
    # axis: the interpreter's entry, and no other, says when to keep it, and its line in the view ends with that
    root = repo(tmp_path, with_settings(core()))
    found = leftover.found(root)
    [item] = [item for item in found if item["setting"] == "breakItInterpreter"]
    assert item["note"] and "cloud" in item["note"]
    assert [other["setting"] for other in found if other["note"] == item["note"]] == ["breakItInterpreter"]
    [line] = [line for line in configure_view.render(root).splitlines() if item["remove"] in line]
    assert line.endswith(item["note"])


def test_nothing_left_over_or_nothing_readable_is_an_empty_list(tmp_path):
    # axis: no leftover, no file, no settings block, pins that are no map; an entry made up, or an error raised
    root = repo(tmp_path, core())
    assert leftover.found(root) == []
    assert leftover.found(root, str(tmp_path / "absent.md")) == []
    put(root, CORE, "nothing to parse\n")
    assert leftover.found(root) == []
    put(root, CORE, with_settings(core(), pins=["not", "a", "map"], interpreter=None))
    assert leftover.found(root) == []


def settings(root):
    with open(os.path.join(root, CORE), encoding="utf-8") as fh:
        return core_md.parse_core(fh.read())


def remove(item):
    """Run the printed command, with its standard input when it names one."""
    command, _, rest = item["remove"].partition(" with ")
    given = rest[:-len(" on standard input")] if rest else ""
    done = subprocess.run(shlex.split(command), input=given, capture_output=True, text=True, timeout=60)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["action"] == "written", done.stdout


def test_each_removal_command_removes_its_setting_and_no_other(tmp_path):
    # axis: both printed forms run as printed
    root = repo(tmp_path, with_settings(core()))
    by_seat = {item["seat"]: item for item in leftover.found(root)}
    remove(by_seat["security-reviewer"])
    facts = settings(root)
    assert sorted(facts["enginePreferences"]["seatPins"]) == ["code-reviewer", "premortem-reviewer", "test-role"]
    assert facts["breakItInterpreter"] == "python3"
    remove(by_seat[None])
    facts = settings(root)
    assert "breakItInterpreter" not in facts
    assert sorted(facts["enginePreferences"]["seatPins"]) == ["code-reviewer", "premortem-reviewer", "test-role"]
    assert facts["enginePreferences"]["effort"] == {"keep": "high"}
    assert facts["verifyCommand"] == "pytest -q"


def test_the_calibration_carries_the_leftovers(tmp_path):
    # axis: a project with leftovers; found, and left out of what the review reads at its start
    project = Project(tmp_path, base={CORE: with_settings(core())})
    assert names(project.calibration()["leftover"])[-1] == ("breakItInterpreter", None)


def test_the_programs_output_names_them_and_the_review_runs(tmp_path):
    # axis: `leftoverSettings`, removal commands and all, is in what the program prints at the start and when it goes on,
    # and nothing is stopped
    world = World(tmp_path, base={CORE: with_settings(core(config=dict(CALM)), pins={"security-reviewer": {}})})
    out = world.start()
    assert out["action"] != "refused"
    assert names(out["leftoverSettings"]) == [("seatPins", "security-reviewer"), ("breakItInterpreter", None)]
    assert out["leftoverSettings"] == leftover.found(world.root)
    assert all("core_md.py" in item["remove"] for item in out["leftoverSettings"])
    assert world.call("next")["leftoverSettings"] == out["leftoverSettings"]
    state = rls.load(world.session)
    del state["cal"]["leftover"]
    rls.save(world.session, state)
    assert "leftoverSettings" not in world.call("next")


def test_a_project_with_none_prints_nothing_extra(tmp_path):
    # axis: a project with no leftover; an empty `leftoverSettings` printed in every answer
    assert "leftoverSettings" not in World(tmp_path).start()


def test_the_settings_view_has_a_line_for_each(tmp_path):
    # axis: the view names each leftover with its command
    root = repo(tmp_path, with_settings(core()))
    lines = [line for line in configure_view.render(root).splitlines() if "leftover review setting" in line]
    found = leftover.found(root)
    assert len(lines) == len(found) == 5
    for item in found:
        assert sum(item["remove"] in line for line in lines) == 1
    assert sum("seat_map.py compose" in line for line in lines) == 4
