"""The old-loop caller census follows a state maker assigned to a local name."""
import pytest

import test_old_loop_closed_2721 as census


def test_the_census_rejects_an_unlisted_state_maker_alias(tmp_path, monkeypatch):
    # axis: a call through a local name for new_state enters the caller census
    (tmp_path / "unlisted.py").write_text(
        "from round_driver import new_state\n"
        "start_review = new_state\n"
        "def open_review(session_dir):\n"
        "    return start_review(session_dir=session_dir)\n",
        encoding="utf-8",
    )
    monkeypatch.setattr(census, "_PLUGIN", str(tmp_path))
    monkeypatch.setattr(census, "_CALLERS", {})
    with pytest.raises(AssertionError):
        census.test_every_shipped_caller_of_a_state_maker_is_named()
