from session_checkout import _git
from test_review_ci_verify_2692 import RD, World
from test_review_ci_verify_2692 import adapters, declared_ci  # noqa: F401


def test_ci_refuses_a_remote_whose_push_repository_differs(tmp_path, adapters, declared_ci):
    # axis: a matching fetch URL cannot authorize a push to a different repository
    world = World(tmp_path)
    checkout = tmp_path / "checkout"
    _git(checkout, "config", "remote.origin.url", "https://github.com/example/ci.git")
    _git(checkout, "config", "remote.origin.pushurl", "https://github.com/example/mirror.git")
    ci = world.ci([world.run()])
    ci.api = "example/ci"
    ci.remote_repo = RD._VerifyCi().remote_repo

    landed = world.verb(ci)

    assert ci.pushes == [] and ci.polls == 0
    assert landed["result"] == "unverified", landed
