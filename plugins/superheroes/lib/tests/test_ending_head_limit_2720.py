"""Multipart records preserve long ending lists."""
import review_record as rr
from test_review_loop_record import Fake, data, post, readers


def test_a_long_unread_list_can_be_posted_in_parts(tmp_path):
    # axis: an unread list over the comment limit must fit the compact head and survive in the parts
    unread = [
        f"look-A-1: packages/project_area/component_{i:04d}/service_subsystem/tests/test_business_rules.py was not read"
        for i in range(800)
    ]
    fake = Fake()
    account_data = data(tmp_path, ending="reviewed", blk={"codeRead": False, "unread": unread})
    written = post(tmp_path, fake, account_data)
    assert written["ok"], written
    # axis: the list really goes out in parts, and no comment posted is over the writer's limit or GitHub's own
    assert any(c["body"].startswith(rr.PART_MARKER) for c in fake.comments)
    assert all(len(c["body"]) <= min(rr.MAX_BODY_CHARS, rr.GITHUB_MAX_CHARS) for c in fake.comments)
    posted = rr.read(7, readers=readers(fake))
    assert posted["ending"]["unread"] == unread
