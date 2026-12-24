import liveness_cache
import preflight_probe
import review_loop_looks as looks
from test_returning_review_c1l11 import Repo, _isolated_git  # noqa: F401


def test_review_liveness_receipt_belongs_to_reviewed_checkout(tmp_path, monkeypatch):
    # axis: invoking review from another checkout cannot select that checkout's liveness receipt
    caller = Repo(tmp_path / "caller")
    reviewed = Repo(tmp_path / "reviewed")
    monkeypatch.chdir(caller.root)
    seen = {}

    def probe(engines, **kwargs):
        seen.update(kwargs)
        return ["claude", "codex"], [], {}, [], "probed", {}

    monkeypatch.setattr(preflight_probe, "live_vendors_for_composition", probe)
    caller_receipt = liveness_cache.receipt_path(caller.root)
    reviewed_receipt = liveness_cache.receipt_path(reviewed.root)
    assert caller_receipt != reviewed_receipt

    looks.seats(reviewed.root, {"openai"}, {}, prefs={})

    assert seen["cache_path"] == reviewed_receipt
