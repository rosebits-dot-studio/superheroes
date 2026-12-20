import pytest

import review_record_session as rs
from test_review_record_session import Fake, HEAD, Session, extras


@pytest.mark.parametrize("verified_by_ci", [False, True])
def test_ci_setting_label_does_not_claim_a_local_verify(tmp_path, verified_by_ci):
    # axis: a setting discloses its own state without crediting a local verify when no local run is recorded
    review_round = {}
    if verified_by_ci:
        review_round["verifyVia"] = {
            "via": "ci-exact-head",
            "workflow": "CI",
            "runId": "1",
            "headSha": HEAD,
            "conclusion": "success",
            "reason": "local runner unavailable",
        }
    session = Session(
        tmp_path,
        terminal=None,
        calibrationPin={"reviewSettings": {"ciVerify": True}},
        rounds={"1": review_round},
    ).seat("code-reviewer").save()

    account = rs.account_from_session(session, extras(), Fake().readers(), abandoned="stopped")

    assert account["reviewSettings"] == {"ciVerifyGate": True}
    (settings_line,) = [line for line in account["checked"] if line.startswith("Review settings on")]
    assert "CI stands in for the verify gate" in settings_line
    assert "local verify command ran" not in settings_line
    if verified_by_ci:
        assert any(line.startswith("Verify in round 1: CI workflow CI") for line in account["checked"])
