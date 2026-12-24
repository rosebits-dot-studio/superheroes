from review_loop_fakes import World, finding, look
from test_review_loop import ruling


def test_a_ruling_on_the_last_finding_keeps_the_submitted_fix(tmp_path):
    # axis: a ruling concurrent with a valid fix leaves the fixed head reviewable
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding())
    action = world.run()
    assert action["action"] == "fix", action
    world.answer(action)
    fixed_head = world.head()
    ruling(world, "LA1-1")

    out = world.drive(world.call("next"))

    assert (out["action"], out["ending"], out["testsPassed"]) == ("done", "reviewed", True), out
    assert world.record()["finalCommit"]["sha"] == fixed_head
