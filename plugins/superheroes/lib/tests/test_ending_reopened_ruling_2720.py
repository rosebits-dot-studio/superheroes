"""How a review ended is worked out again when the record writer gives a finding back to the owner (#2720)."""
import json
import os

import pytest

import review_loop_looks as looks
import review_loop_record as rl
from review_loop_fakes import finding
from test_returning_review_c1l11 import Repo, _isolated_git  # noqa: F401
from test_review_loop import next_session, ruling, with_finding
from test_review_loop_record import DOC, LINK, WORDS, build, data, found, section

GONE = dict(DOC, body="taken back")


def ruled(**over):
    return found("La-1", "ruled", why=None, tried=None,
                 ruling={"ruling": "out-of-scope", "link": LINK, "by": "advisor", "note": WORDS}, **over)


@pytest.mark.parametrize("others, blk, before, after", [
    ([], {}, "reviewed", "waiting for the owner"),
    ([found("La-2")], {}, "reviewed, with these open problems", "waiting for the owner"),
    ([], {"notRun": ["look-B-1 did not run"]}, "not reviewed", "not reviewed"),
], ids=["reviewed", "open-problems", "not-reviewed"])
@pytest.mark.parametrize("severity", ["Important", "Minor"])
def test_a_removed_ruling_puts_its_finding_on_the_owners_list(tmp_path, severity, others, blk, before, after):
    # axis: an ending worked out while the ruling stood kept after the writer finds it gone, at any severity
    account = rl.account(data(tmp_path, ruled(severity=severity), *others, ending=before, blk=blk))
    stands, gone = build(account), build(account, doc=GONE)
    assert (stands["ending"]["ending"], stands["ending"]["held"]) == (before, [])
    assert gone["ending"]["ending"] == after and [x["id"] for x in gone["ending"]["held"]] == ["La-1"]
    assert [x["id"] for x in gone["ending"]["open"]] == [f["id"] for f in others]
    assert "La-1" in gone["leftForOwner"] and gone["status"] != "reviewed"
    assert section(gone).startswith("The review ended: %s." % after) and "Waiting for your decision" in section(gone)


def test_a_recheck_that_changes_nothing_leaves_the_block_as_it_was(tmp_path):
    # axis: every record's block rewritten, when only one with a reopened finding changes
    held = found("La-3", "held", tried=None, why=None)
    account = rl.account(data(tmp_path, ruled(), found("La-2"), held, ending="waiting for the owner"))
    assert build(account)["ending"] == account["ending"]


def small(ident, **over):
    """A small finding left for the owner, which the record lists for the merge verdict."""
    return dict({"id": ident, "title": "a leftover", "file": "users.py", "line": 3, "severity": "Minor",
                 "outcome": "left-for-owner", "reason": "small"}, **over)


def test_a_held_mark_an_account_brings_in_is_dropped(tmp_path):
    # axis: the mark is the writer's own; one that came in kept, so that a small finding waits for the owner
    account = rl.account(data(tmp_path, ending="reviewed"))
    account["findings"].append(small("La-9", heldForOwner=True))
    for with_block in (True, False):
        if not with_block:
            account.pop("ending")
        rec = build(account)
        assert ["heldForOwner" in f for f in rec["findings"]] == [False], with_block
        assert rec["listedForMerge"] == ["La-9"], with_block


def test_the_held_mark_goes_by_row_and_never_by_id(tmp_path):
    # axis: two findings under one id; the mark of the one given back put on another left for the owner too
    held = found("La-3", "held", tried=None, why=None)
    account = rl.account(data(tmp_path, ruled(), held, ending="waiting for the owner"))
    account["findings"].append(small("La-1"))
    rec = build(account, doc=GONE)
    assert [f.get("heldForOwner", False) for f in rec["findings"]] == [True, True, False]


def test_the_program_says_the_ending_its_record_says(tmp_path):
    # axis: the program's own answer; `reviewed` said beside a record that waits for the owner
    world = with_finding(tmp_path, finding(severity="Important"))
    world.run()
    ruling(world, "LA1-1")
    assert world.drive(world.call("next"))["ending"] == "reviewed"
    world.comment = dict(world.comment, body="The ruling was withdrawn.")
    next_session(world)
    world.commit("value = 1\n", "other.py")
    result = str(tmp_path / "result.json")
    out = world.run("--result-file", result)
    block = world.record()["ending"]
    assert (out["action"], out["ending"], block["ending"]) == ("done", "waiting for the owner", "waiting for the owner")
    assert ["held for the owner: %s %s" % (x["id"], x["title"]) for x in block["held"]] == out["why"][:1]
    with open(result, encoding="utf-8") as fh:
        assert json.load(fh)["action"] == "halt"


def test_a_binary_file_in_place_of_a_link_has_no_known_size(tmp_path):
    # axis: a binary file whose section also shows a changed line; that line's count taken for the file's size
    repo = Repo(tmp_path)
    os.symlink("README.md", os.path.join(repo.root, "logo"))
    base = repo.commit("link")
    os.remove(os.path.join(repo.root, "logo"))
    repo.write("logo", "a\x00b\n")
    changed = looks.change(repo.root, base, repo.commit("binary"))
    assert changed["binary"] == ["logo"] and changed["unsized"] == ["logo"]


def test_a_leftover_nobody_ruled_on_stays_listed(tmp_path):
    # axis: which findings join the owner's list; one that waited before the recheck made a new decision
    account = rl.account(data(tmp_path, ending="reviewed"))
    account["findings"].append({"id": "La-9", "title": "a leftover", "file": "users.py", "line": 3, "severity": "Minor",
                                "outcome": "left-for-owner", "reason": "small"})
    rec = build(account)
    assert (rec["ending"]["ending"], rec["ending"]["held"], rec["status"]) == ("reviewed", [], "reviewed")
    assert rec["listedForMerge"] == ["La-9"]


def test_a_reopened_ruling_with_few_fields_is_still_posted_and_waits(tmp_path):
    # axis: the fields of a ruled finding; the record lost for want of a severity, or reading reviewed for want of a reason
    account = rl.account(data(tmp_path, ruled(severity="Minor"), ending="reviewed"))
    whole, bare = build(account, doc=GONE), json.loads(json.dumps(account))
    for name in ("severity", "reason"):
        less = json.loads(json.dumps(account))
        less["findings"][0].pop(name)
        rec = build(less, doc=GONE)
        assert (rec["status"], rec["leftForOwner"]) == ("awaits-owner", ["La-1"]), (name, rec["whatIsMissing"])
    assert "is not on record" in whole["ending"]["held"][0]["why"] and bare == account
