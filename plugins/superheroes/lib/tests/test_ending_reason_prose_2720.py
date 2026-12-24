"""Posting a stopped review with a literal reason."""
import review_record as rr
from test_review_loop_record import Fake, data, post, readers


def test_a_literal_stop_reason_does_not_refuse_the_record(tmp_path):
    # axis: a phrase in the stop reason must not be checked as a claim made by the record
    reason = "the bug-free check did not run"
    fake = Fake()
    account_data = data(tmp_path, ending="not reviewed", blk={"notRun": [reason]})
    written = post(tmp_path, fake, account_data)
    assert written["ok"], written
    posted = rr.read(7, readers=readers(fake))
    assert posted["status"] == "not-reviewed"
    assert posted["ending"]["notRun"] == [reason]
