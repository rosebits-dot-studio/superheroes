from test_c4_sweep_recovery import _account, _stored


def test_stored_ci_setting_does_not_claim_an_unrun_local_verify(tmp_path):
    # axis: a CI setting in the pin records the setting without claiming a verify run on an abandoned session
    session = _stored(tmp_path, {}, calibrationPin={"reviewSettings": {"ciVerify": True}})
    account = _account(session)
    assert account["reviewSettings"] == {"ciVerifyGate": True}
    checked = account["checked"]
    assert any(line.startswith("Review settings on:") and "CI-verify" in line and "no effect" in line for line in checked)
    assert all("the local verify command ran" not in line for line in checked)
