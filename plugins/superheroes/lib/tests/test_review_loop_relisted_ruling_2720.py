from review_loop_fakes import finding, kept
from test_review_loop import next_session, ruling, with_finding


def test_relisted_security_finding_needs_owner_after_ruling_is_withdrawn(tmp_path):
    # axis: a previously ruled Minor security finding must still block after the ruling is withdrawn
    world = with_finding(tmp_path, finding(severity="Minor"))
    world.engine.answers["check-1"] = kept(security="yes")
    assert world.run()["action"] == "fix"
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    earlier, = world.record()["findings"]
    assert (earlier["outcome"], earlier["security"]) == ("ruling", "yes")

    world.comment = dict(world.comment, body="The ruling was withdrawn.")
    next_session(world)
    world.commit("value = 1\n", "other.py")
    assert world.run()["action"] == "done"
    posted = world.record()
    carried, = posted["findings"]
    assert carried["outcome"] == "left-for-owner"
    assert posted["status"] != "reviewed", posted
