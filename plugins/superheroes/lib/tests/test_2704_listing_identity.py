from test_mechanical_conflict_2704 import MC, foreign_proc_world
from test_mechanical_conflict_2704 import _identity  # noqa: F401 (autouse: Git identity)
from test_returning_review_c1l11 import _isolated_git  # noqa: F401 (autouse: isolate Git configuration)


def test_resolve_refuses_a_foreign_listing_with_a_colliding_pid(tmp_path, monkeypatch):
    # axis: a matching PID from an unrelated process must never make a foreign listing trustworthy
    monkeypatch.setattr(MC.tempfile, "tempdir", str(tmp_path))
    # Supply deterministic process rows. Host listing commands and parsers are outside this test.
    world = foreign_proc_world(
        tmp_path, monkeypatch, lambda leader: [(leader, "S", leader + 1)]
    )

    result = world.resolve()

    assert result["reason"] == MC.REASON_COMMAND_FAILED, result
    assert result["commit"] is None
