from review_loop_fakes import World, look
from test_review_loop import next_session


def test_a_returning_review_holds_for_an_unread_whole_file_revert(tmp_path):
    # axis: restoring the whole file to the base leaves its returning patch to be read
    original = "value = 1\n"
    world = World(tmp_path, base={"notes.py": original}, change={"notes.py": "value = 2\n"})
    assert world.run()["ending"] == "reviewed"
    next_session(world)
    world.commit(original, "notes.py")
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["notes.py"])

    out = world.run()

    assert out["read"] == "changed", out
    assert "look-A-1-again" in world.engine.keys()
    assert (out["ending"], out["testsPassed"]) == ("not reviewed", False), out
    assert any("unread:notes.py" in line for line in out["why"]), out
