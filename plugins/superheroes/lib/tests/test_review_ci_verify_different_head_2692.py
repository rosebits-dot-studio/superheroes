from test_review_ci_verify_2692 import OTHER_SHA, RD, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


def test_driver_ci_pass_for_a_different_verified_head_is_refused(tmp_path, adapters, monkeypatch):
    # axis: a genuine driver landing loses eligibility when the fold resolves a different commit.
    world = World(tmp_path)
    out = world.verb(world.ci([world.run()]))
    assert out['result'] == 'pass', out
    assert world.sha != OTHER_SHA
    # The fold resolver is pinned to a different SHA, so this does not model the timing of a real Git update.
    monkeypatch.setattr(RD, '_verified_head_at_fold', lambda session_dir, state: (OTHER_SHA, None))
    folded = world.advance()
    assert folded['ok'] is False, folded
    assert world.round_row().get('verifyResult') is None
