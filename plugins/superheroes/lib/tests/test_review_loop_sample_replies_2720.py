"""The sample reply each prompt shows is an answer the program can read (#2720)."""
import json

import pytest

import review_loop_flow as flow
import review_loop_prompts as prompts
from review_loop_fakes import World, finding, look
from test_engine_dispatch import _pin_temp_base_to_tmp_path  # noqa: F401  autouse: keeps views under tmp_path
from test_review_loop_shapes import _branch, _grade

NAMES = {"diff": "change.diff", "calibration": "calibration.md", "issue": "issue.md"}
PART = {"k": 1, "n": 2, "files": ["users.py"]}
GROUPS = [["users.py"], ["pay.py"]]
SAMPLES = {
    **{"look-%s-%s-%s" % (start, "rules" if rules else "plain", form):
       ("look", prompts.look(start, NAMES, test_rules=rules, **extra))
       for start in "AB" for rules in (False, True)
       for form, extra in (("whole", {}), ("part", {"part": PART}), ("since", {"delta": "since.diff"}),
                           ("since-part", {"delta": "since.diff", "part": PART}))},
    "groups": ("look", prompts.groups_look(NAMES, GROUPS)),
    "groups-since": ("look", prompts.groups_look(NAMES, GROUPS, delta="since.diff")),
    **{"findings-check-%s-%s" % (rules, bool(again)):
       ("findings-check", prompts.findings_check(NAMES, 2, [], [], test_rules=rules, again=again))
       for rules in (False, True) for again in (None, ["LA1-1"])},
    "fixes-check": ("fixes-check", prompts.fixes_check(NAMES, "before", [], [])),
    "search": ("search", flow.SEARCH),
}


def _chosen(value):
    """The sample with a choice made wherever it lists choices, and words wherever it leaves them out."""
    if isinstance(value, dict):
        return {key: _chosen(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_chosen(item) for item in value]
    if not isinstance(value, str):
        return value
    return value.split("|")[0].replace("...", "some words")


def sample(prompt):
    """The JSON object the prompt tells its reader to reply with."""
    after = prompt.split("End your reply with one JSON object in a ```json block", 1)[1]
    return _chosen(json.JSONDecoder().raw_decode(after[after.index("{"):])[0])


def test_the_builders_own_sample_reply_is_taken_as_it_stands(tmp_path):
    # axis: the reply the fix text shows; refused for a field it never named, or another than the action's own
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding())
    out = world.run()
    after = out["prompt"].split("write one JSON object to the answers file the program names: ", 1)[1]
    reply, end = json.JSONDecoder().raw_decode(after)
    assert after[:end] == out["answersShape"]
    reply = _chosen(reply)
    # only the values the sample leaves to the builder are filled in, each in the place the sample gives it
    reply["answers"][0]["id"], reply["commits"][0], reply["makers"][0] = "LA1-1", world.commit("a = 3\n"), "anthropic"
    with open(out["answersFile"], "w", encoding="utf-8") as fh:
        json.dump(reply, fh)
    out = world.drive(world.call("next"))
    assert (out["ending"], out["testsPassed"]) == ("reviewed", True), out


def omitted(name):
    """What the answer to the sample prompt `name` may leave out; the last test here holds the program to the same."""
    return prompts.TEST_FIELDS if SAMPLES[name][0] == "look" and not name.startswith("look-A-rules") else ()


@pytest.mark.parametrize("name", sorted(SAMPLES))
def test_every_prompts_own_sample_reply_is_read(tmp_path, name):
    # axis: a reply in exactly the form its prompt shows is refused for a field the prompt never named
    kind, prompt = SAMPLES[name]
    reply = sample(prompt)
    grade, _ = _grade(tmp_path, kind, _branch(kind, reply), may_omit=omitted(name))
    assert grade.get("ok") is True, grade
    assert {key: value for key, value in grade[kind].items() if value is not None or key in reply} == reply


@pytest.mark.parametrize("field", prompts.TEST_FIELDS)
def test_a_look_given_test_rules_must_answer_for_them(tmp_path, field):
    # axis: a look that was asked about the tests and says nothing of them passes as one with nothing to say
    prompt = SAMPLES["look-A-rules-whole"][1]
    reply = {key: value for key, value in sample(prompt).items() if key != field}
    grade, _ = _grade(tmp_path, "look", _branch("look", reply), may_omit=omitted("look-A-rules-whole"))
    assert grade.get("forfeit") is True and grade["detail"] == "native-result-schema-invalid", grade


@pytest.mark.parametrize("rules", [True, False])
def test_only_the_looks_given_test_rules_owe_the_test_fields(tmp_path, rules):
    # axis: what a look may leave out never reaches its dispatch, a check is let off a field too, or a focus note that
    # quotes the test fields is taken for the test rules
    world = World(tmp_path, base={"CLAUDE.md": "Fixtures are Review-Enforced.\n"} if rules else None)
    world.engine.answers["look-A-1"] = look(finding(), tests=[])
    world.run("--focus", "check the form of " + prompts.TEST_RULES_JSON, replay="yes")
    said = {call["key"]: tuple(call.get("may_omit", ())) for call in world.engine.calls}
    assert {key: said[key] for key in ("look-A-1", "look-B-1", "check-1")} == {
        "look-A-1": () if rules else prompts.TEST_FIELDS, "look-B-1": prompts.TEST_FIELDS, "check-1": ()}
