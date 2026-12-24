import json

import review_loop


def test_refused_start_preserves_unrelated_json_with_a_review_action(tmp_path):
    # axis: an action shared with a review result cannot authorize replacing an unrelated JSON document
    path = tmp_path / "workflow.json"
    original = json.dumps({"action": "review", "notes": ["keep this"]})
    path.write_text(original, encoding="utf-8")

    result = review_loop.call([
        "start", "--session-dir", str(tmp_path / "session"),
        "--repo-root", str(tmp_path), "--result-file", str(path),
    ])

    assert path.read_text(encoding="utf-8") == original
    assert result["reason"] == "result-file-not-ours"
