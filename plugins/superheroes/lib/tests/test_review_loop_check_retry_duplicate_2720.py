from review_loop_fakes import World, entry, finding, listed, look


def test_a_findings_retry_cannot_add_an_already_answered_problem(tmp_path):
    # axis: the retry can answer the missing finding without duplicating a settled check entry
    world = World(tmp_path)
    world.engine.answers["look-A-1"] = look(finding("first"), finding("second", line=2))
    initial_rows = []

    def first_check(prompt):
        initial_rows.extend(listed(prompt, "The findings:\n"))
        return {"findings": [entry(initial_rows[0])], "dropped": []}

    def retry(_prompt):
        return {"findings": [entry(row) for row in initial_rows], "dropped": []}

    world.engine.answers.update({"check-1": first_check, "check-1-again": retry})
    out = world.run()

    assert out["action"] == "fix", out
    problems = listed(out["prompt"], "The problems:\n")
    assert sorted(problem["id"] for problem in problems) == sorted(row["id"] for row in initial_rows)
