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


def test_a_quoted_name_is_a_second_file_only_where_the_project_holds_it(tmp_path):
    # axis: a helper's quoted name costing one more look, or a file in a folder, known by its own name, passed over
    world = World(tmp_path, base={"tools/Makefile": "all:\n\ttrue\n"})
    world.engine.answers["look-A-1"] = look(notRead=["`users.py` (unchanged `parse` helper)"])
    assert world.run()["ending"] == "reviewed" and "look-A-1-again" not in world.engine.keys()

    held = World(tmp_path / "held", base={"tools/Makefile": "all:\n\ttrue\n"})
    held.engine.answers["look-A-1"] = look(notRead=["`users.py`, unchanged portions of `Makefile`"])
    assert held.run()["ending"] == "reviewed" and "look-A-1-again" in held.engine.keys()