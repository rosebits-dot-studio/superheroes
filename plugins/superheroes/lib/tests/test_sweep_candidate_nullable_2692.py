import pytest

from test_review_no_sweep_2692 import _World, _cand, _ok, _page, _record, rr


@pytest.mark.parametrize("missing_field", ["file", "line"])
def test_missing_candidate_location_key_reports_only_the_bad_record(missing_field):
    # axis: a missing nullable location key is reported as malformed without losing a later PR's candidates
    malformed = _cand("F-1")
    del malformed[missing_field]
    world = _World([_page(5, 6)], {
        5: _ok(_record("u1", "a" * 40, [malformed])),
        6: _ok(_record("u2", "b" * 40, [_cand("F-2")])),
    })
    result = rr.sweep_candidates("o/r", readers=world.readers())
    assert result["ok"] is False
    assert result["reason"] == "records-unreadable"
    assert [entry["pr"] for entry in result["unreadable"]] == [5]
    assert [(entry["pr"], entry["id"]) for entry in result["candidates"]] == [(6, "F-2")]
