from review_loop_fakes import World, look


def test_a_quoted_extensionless_second_file_keeps_a_changed_file_unread(tmp_path):
    # axis: unchanged portions of a quoted root Makefile are taken to qualify a different unread file
    world = World(tmp_path, base={"Makefile": "all:\n\ttrue\n"})
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["`users.py`, unchanged portions of `Makefile`"])

    out = world.run()

    assert "look-A-1-again" in world.engine.keys()
    assert out["ending"] == "not reviewed", out
    assert any("unread:users.py" in line for line in out["why"]), out