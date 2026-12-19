from test_review_ci_verify_2692 import FakeCi, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


class SlowSecondPoll(FakeCi):
    def list_runs(self, cwd, sha, page):
        if self.polls == 1:
            self.now = 101
        return super().list_runs(cwd, sha, page)


def test_ci_success_received_after_the_deadline_times_out(tmp_path, adapters, declared_ci):
    # axis: the polling bound still applies when an outstanding request returns a success
    world = World(tmp_path)
    pending = world.run(status="in_progress", conclusion=None)
    ci = SlowSecondPoll(world.sha, [pending], [world.run()])

    landed = world.verb(ci, timeout=100)

    assert landed["result"] == "timeout", landed
    assert "via" not in world.payload(landed)
    assert world.advance().get("terminal") == "halted"
