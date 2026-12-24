import json

from review_loop_fakes import World, look


def test_a_file_skipped_by_both_attempts_keeps_the_review_from_clearing(tmp_path):
    # axis: a changed file still unread after the retry prevents a clean review
    world = World(tmp_path / "world")
    result = tmp_path / "review-result.json"
    for job in ("look-A-1", "look-A-1-again"):
        world.engine.answers[job] = look(notRead=["users.py"])

    world.run("--result-file", str(result))

    record = world.record()
    assert record["ending"]["codeRead"] is False
    action = json.loads(result.read_text(encoding="utf-8"))["action"]
    assert (record["status"], action) == ("not-reviewed", "halt")
