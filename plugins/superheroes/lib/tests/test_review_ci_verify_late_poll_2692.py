from test_review_ci_verify_2692 import FakeCi, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


class SlowFinalPoll(FakeCi):
    def list_runs(self, cwd, sha, page):
        answer = super().list_runs(cwd, sha, page)
        if self.polls == 2:
            self.now += 100
        return answer


def test_success_first_observed_after_the_deadline_times_out(tmp_path, adapters):
    # axis: a completed success read after the CI deadline cannot pass the gate.
    # The fake clock advances on sleeps and on the simulated slow read. Real transport timing is outside this test.
    world = World(tmp_path)
    pending = world.run(status='in_progress', conclusion=None)
    ci = SlowFinalPoll(world.sha, [pending], [world.run()])
    out = world.verb(ci, timeout=100)
    assert out['result'] == 'timeout', out
    assert world.advance().get('terminal') == 'halted'
