import subprocess

from test_review_ci_verify_2692 import FakeCi, RD, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


class RealRemoteLookup(FakeCi):
    def remote_repo(self, cwd, remote):
        return RD._VerifyCi().remote_repo(cwd, remote)


def test_ci_preflight_rejects_a_different_push_repository(tmp_path, adapters):
    # axis: a fetch repository matching the CI API does not authorize a push to another repository.
    world = World(tmp_path)
    checkout = tmp_path / 'checkout'
    remote = 'ci-review-fixture'
    subprocess.run(['git', 'config', '--local', 'remote.' + remote + '.url',
                    'https://github.com/example/read.git'], cwd=checkout, check=True)
    subprocess.run(['git', 'config', '--local', 'remote.' + remote + '.pushurl',
                    'https://github.com/example/write.git'], cwd=checkout, check=True)
    # Push and API calls are simulated, so this exercises local destination resolution without network access.
    ci = RealRemoteLookup(world.sha, [world.run()])
    ci.upstream_value = (remote, 'refs/heads/feature')
    ci.api = 'example/read'
    out = world.verb(ci)
    assert out['result'] == 'unverified', out
    assert ci.pushes == [] and ci.polls == 0
