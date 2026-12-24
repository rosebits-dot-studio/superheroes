import review_loop_state
from review_loop_fakes import World, finding, kept, listed, look


def test_search_checks_touched_lines_and_lists_context_outside(tmp_path):
    # axis: a search hit on unchanged context in a changed file stays out of the fix queue
    base = "old = 1\nkeep = 1\n"
    world = World(tmp_path, base={"app.py": base},
                  change={"app.py": base + "added = 1\nalso_added = 1\n"})
    world.engine.answers["look-A-1"] = look(finding(file="app.py", line=3))
    world.engine.answers["check-1"] = kept(kind="unchecked name", search="another unchecked name")
    world.engine.answers["search-1-1"] = {"hits": [
        {"file": "app.py", "line": 4, "what": "new use"},
        {"file": "app.py", "line": 1, "what": "pre-existing use"},
    ]}

    out = world.run()

    assert out["action"] == "fix", out
    problems = listed(out["prompt"], "The problems:\n")
    assert sorted(p["line"] for p in problems if p["file"] == "app.py") == [3, 4]
    outside = review_loop_state.load(world.session)["outside"]
    assert [(hit["file"], hit["line"]) for row in outside for hit in row["hits"]] == [("app.py", 1)]
