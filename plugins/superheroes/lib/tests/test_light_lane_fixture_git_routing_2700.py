"""The light-lane seat tests' git fixture keeps its index inside the temporary repository."""
from pathlib import Path
import runpy


def test_collection_time_index_routing_does_not_redirect_fixture_writes(tmp_path, monkeypatch):
    # axis: a git index inherited when the module is loaded cannot redirect a light-lane fixture commit — see bite-proof record i2700_light_test_seat
    inherited_index = tmp_path / "caller-index"
    monkeypatch.setenv("GIT_INDEX_FILE", str(inherited_index))
    fixture_path = Path(__file__).with_name("test_light_lane_test_seat_2700.py")
    helpers = runpy.run_path(str(fixture_path))
    monkeypatch.delenv("GIT_INDEX_FILE")

    repo, _ = helpers["_repo"](tmp_path)

    assert not inherited_index.exists()
    assert (repo / ".git" / "index").is_file()
