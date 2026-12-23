from review_loop_fakes import finding, kept, look
from test_review_loop import next_session, ruling, with_finding


def test_critical_repeat_keeps_its_fix_turn_after_an_advisor_scope_ruling(tmp_path):
    # axis: an earlier advisor scope ruling cannot settle a repeat now graded Critical
    world = with_finding(tmp_path)
    assert world.run()["action"] == "fix"
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    assert world.record()["findings"][0]["decidedBy"]["kind"] == "scope-ruling"

    next_session(world)
    world.commit("a = 9\n", "users.py")
    world.engine.answers["look-A-1"] = look(finding("unchecked name now breaks the batch", severity="Critical"))
    world.engine.answers["check-1"] = kept(repeats="E-LA1-1")

    out = world.run()
    assert out["action"] == "fix", out
