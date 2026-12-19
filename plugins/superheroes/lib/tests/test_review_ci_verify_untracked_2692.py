from test_review_ci_verify_2692 import FakeCi, RD, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


class RealTreeCheck(FakeCi):
    def tree_clean(self, cwd):
        return RD._VerifyCi().tree_clean(cwd)


def test_ci_preflight_stops_for_untracked_work(tmp_path, adapters):
    # axis: untracked, non-ignored work makes the CI preflight refuse before pushing.
    world = World(tmp_path)
    (tmp_path / 'checkout' / 'untracked-review-test.txt').write_text('new work\n', encoding='utf-8')
    # Only the local Git cleanliness check is real. Push and polling are simulated.
    ci = RealTreeCheck(world.sha, [world.run()])
    out = world.verb(ci)
    assert out['result'] == 'unverified', out
    assert ci.pushes == [] and ci.polls == 0
