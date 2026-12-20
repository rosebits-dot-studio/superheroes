from test_review_ci_verify_2692 import RD, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


def test_ci_pass_for_the_previous_head_is_refused_at_fold(tmp_path, adapters, declared_ci, monkeypatch):
    # axis: a genuine driver landing for a previous commit cannot pass verification for the fold head
    world = World(tmp_path)
    landed, payload = world.land([world.run()])
    assert landed["result"] == "pass"
    assert payload["ci"]["headSha"] == world.sha

    replacement_head = ("b" if world.sha[0] == "a" else "a") * 40
    monkeypatch.setattr(RD, "_verified_head_at_fold", lambda session_dir, state: (replacement_head, None))

    folded = world.advance()
    assert folded["ok"] is False and folded["reason"] == "fold-refused", folded
    assert folded["detail"] == "ci-verify-sha-mismatch", folded
    assert world.round_row().get("verifyResult") is None
