import json

import pytest

import review_record as rr


def _comment(candidates):
    record = {"schema": rr.RECORD_SCHEMA, "sweepCandidates": candidates}
    body = rr.MARKER + "\n" + rr.SWEEP_NOT_RUN_HEADING + "\n```json\n" + json.dumps(record) + "\n```\n</details>"
    return {"id": 1, "url": "https://example.invalid/comment", "body": body}


@pytest.mark.parametrize("missing", ["file", "line", None], ids=["file", "line", "null-block"])
def test_malformed_candidate_data_is_reported_without_losing_other_prs(missing):
    # axis: a present malformed candidate block names its PR and preserves readable candidates from other PRs
    valid = {
        "id": "F-1",
        "severity": "Important",
        "searchDescription": "retry: unbounded loop",
        "title": "Unbounded retry",
        "file": None,
        "line": None,
        "round": 1,
        "sweepId": "S-1",
    }
    malformed = None if missing is None else [{key: value for key, value in valid.items() if key != missing}]
    comments = {5: [_comment(malformed)], 6: [_comment([valid])]}
    result = rr.sweep_candidates("o/r", readers={
        "search": lambda query, page: {"items": [{"number": 5}, {"number": 6}], "incomplete_results": False},
        "list_comments": lambda pr, repo: comments[pr],
    })

    assert result["ok"] is False
    assert result["reason"] == "records-unreadable"
    assert [item["pr"] for item in result["unreadable"]] == [5]
    assert [(item["pr"], item["file"], item["line"]) for item in result["candidates"]] == [(6, None, None)]
