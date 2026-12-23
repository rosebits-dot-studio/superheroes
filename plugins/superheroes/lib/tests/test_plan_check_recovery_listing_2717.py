import re

from test_adopt_original_session import (
    _adopt,
    _assess,
    _fixture,
    _no_account_reading,  # noqa: F401 - autouse fixture
    _seed_lane,
)
from test_launcher_cloud import _cloud_repo, _isolated  # noqa: F401 - autouse fixture
from test_slim_builder_routes_2717 import _section


def test_documented_plan_check_recovery_can_adopt_a_pushed_branch(tmp_path):
    # axis: the issue-only park recipe passes the archived-session evidence the adoption gate needs.
    recovery = _section(
        "skills/showrunner/reference/orchestration.md", "Lapsed-pass parks and the send-back"
    )
    step = recovery.split("`cloud_recover.py successor`", 1)[1].split("**Checks after", 1)[0]
    command = re.search(r"`launcher\.py launch\b([^`]*)`", step)
    assert command is not None
    has_listing = any(
        arg == "--cloud-sessions-file" or arg.startswith("--cloud-sessions-file=")
        for arg in command.group(1).split()
    )
    repo = _cloud_repo(tmp_path)
    _seed_lane(repo, outcome="park")
    _assess(repo, evidence="session-archived")
    listing = _fixture("list_page_complete_archived.json") if has_listing else None
    result, calls = _adopt(repo, tmp_path, listing)
    assert result["ok"] is True, result
    assert len(calls) == 1
