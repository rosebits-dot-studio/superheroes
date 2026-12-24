"""Guards for the record of a review by the new program and the `ending` block the record writer reads."""
import hashlib
import json

import pytest

import canon
import review_loop_record as rl
import review_record as rr
from review_record_session import merged_into
from test_review_record import CODEX, EARLIER, HEAD, Fake, account, finding, reviewer

LINK = "https://github.com/o/r/issues/12#issuecomment-555"
WORDS = "leave that out of this change"
DOC = {"id": 555, "issue_url": "https://api.github.com/repos/o/r/issues/12",
       "body": canon.ruling_record("2026-10-18", "12:00", WORDS, "finding La-1")}
# the base commit's rendered comment and record for the fixture account below, `writtenAt` fixed
COMMENT_SHA = "9ca1862bd6f27a4dff530ef8a0f2914ff6879020182c1d401864e90e2398918f"
RECORD_SHA = "48b1c2be5edd31eff9edab717473c927cd1d12e3f3d55d5aca7d79352b67c650"


def readers(fake=None, doc=DOC):
    """The fake readers, with every file outside the risk areas, so a small finding can be listed away."""
    return {**(fake or Fake()).readers(), "finding_risk": lambda root, file: False,
            "owner_ruling_comment": lambda repo, comment_id: doc}


def found(fid="La-1", became="open", severity="Important", **over):
    return {"id": fid, "title": f"problem {fid}", "severity": severity, "file": "users.py", "line": 3,
            "situation": "a user with no name", "effect": "the page fails", "proof": "the call on line 3",
            "fix": "check the name", "security": "no", "became": became, "why": "the fix left one caller",
            "tried": "one fix", **over}


def block(ending, **over):
    return {"ending": ending, "notRun": [], "codeRead": True, "unread": [], "unasked": [],
            "missingTest": None, "needsProof": [], "fixCommits": [], "tests": "passed", **over}


def data(tmp_path, *findings, ending="reviewed, with these open problems", session="s2", blk=None, **over):
    seat = {"name": "code-reviewer", "vendor": "codex", "model": CODEX, "runDir": "/run/code-reviewer",
            "commit": HEAD, "ran": True}
    return {"ctx": {"repoRoot": str(tmp_path), "repo": "o/r", "pr": 7, "baseRef": EARLIER, "head": HEAD},
            "session": session, "lane": "full", "makers": [{"family": "anthropic"}], "rounds": 2, "cap": 3, "riskAreas": None,
            "residuals": None, "settings": {}, "seats": [seat], "raw": [], "findings": list(findings), "refused": [],
            "outside": [], "goAheads": [], "abandoned": None, "ending": block(ending, **(blk or {})), **over}


def build(acct, **kw):
    return rr.build_record(acct, readers(**kw))


def record(tmp_path, *findings, **kw):
    return build(rl.account(data(tmp_path, *findings, **kw)))


def post(tmp_path, fake, d):
    writer = lambda path, root, **kw: rr.write(path, root, readers(fake), **kw)  # noqa: E731
    return rl.write(d, str(tmp_path), writer=writer)


def section(rec):
    """The `How this review ended` lines of the posted text."""
    return rr.render(rec).split("How this review ended\n", 1)[1].split("\nLane: ", 1)[0].rsplit("\n\n", 1)[0]


def refused(acct):
    with pytest.raises(rr.Refusal) as got:
        build(acct)
    return got.value.detail


@pytest.mark.parametrize("name", ["open", "held", "unread"])
def test_the_smallest_summary_bounds_every_list_and_counts_the_rest(tmp_path, name):
    # axis: the size of the head comment; a long list that keeps the whole record from being posted
    long = "x" * 280
    if name == "unread":
        d = data(tmp_path, ending="reviewed", blk={"codeRead": False, "unread": [long + str(i) for i in range(400)]})
    else:
        became, ending = {"open": ("open", "reviewed, with these open problems"),
                          "held": ("held", "waiting for the owner")}[name]
        rows = [found("La-%d" % i, became, why=long, tried=long) for i in range(1, 201)]
        d = data(tmp_path, *rows, ending=ending)
    fake = Fake()
    assert post(tmp_path, fake, d)["ok"]
    head = fake.marked()[-1]["body"]
    listed = {"unread": "Still unread: 400, ", "open": "Still open: 200, ", "held": "Waiting for your decision: 200, "}
    assert len(head) <= rr.MAX_BODY_CHARS and listed[name] in head and long[:200] in head
    # axis: every row comes back from the parts whole, its proof and explanation included
    back = rr.read(7, readers=readers(fake))["ending"][name]
    assert len(back) == (400 if name == "unread" else 200) and back == rl.account(d)["ending"][name]


def test_only_the_reasons_a_review_stopped_for_are_left_out_of_the_claim_check(tmp_path):
    # axis: the claim check; the exemption for a quoted reason spreading to what the record itself says
    reason = "the check that said no bugs did not run"
    rec = record(tmp_path, ending="not reviewed", blk={"notRun": [reason]})
    assert reason in rr.render(rec).split("\n")[1]
    with pytest.raises(rr.Refusal):
        rr.render(dict(rec, whatIsMissing=rec["whatIsMissing"] + [reason]))
    with pytest.raises(rr.Refusal):
        rr.render(dict(rec, whatIsMissing=rec["whatIsMissing"] + ["bug-free"]))


def test_a_record_without_the_block_is_byte_identical():
    # axis: the additions; an account with no ending block writes or renders any byte differently from before
    acct = account(reviewers=[reviewer(model="fixture-model", runDir=None)], findings=[finding()])
    rec = rr.build_record(acct, Fake().readers())
    rec["writtenAt"] = "2026-01-02T00:00:00Z"
    assert hashlib.sha256(rr.render(rec).encode("utf-8")).hexdigest() == COMMENT_SHA
    assert hashlib.sha256(json.dumps(rec, sort_keys=True).encode("utf-8")).hexdigest() == RECORD_SHA


def test_reviewed_with_an_open_problem_is_refused(tmp_path):
    # axis: the ending word; `reviewed` accepted beside an open problem
    acct = rl.account(data(tmp_path, found(), ending="reviewed"))
    assert refused(acct).startswith("ending.ending")


def test_an_open_problem_reads_not_reviewed_and_is_named(tmp_path):
    # axis: the status; an open problem that nothing else withholds reading reviewed
    rec = record(tmp_path, found(severity="Minor"))
    assert rec["status"] == "not-reviewed"
    assert rec["whatIsMissing"] == ["open problems: 1 (La-1)"]


def test_a_held_finding_awaits_the_owner(tmp_path):
    # axis: the held marker; a small held finding outside every risk area listed away and read reviewed
    rec = record(tmp_path, found(became="held", severity="Minor", tried=None, why=None),
                 ending="waiting for the owner")
    assert rec["status"] == "awaits-owner" and rec["leftForOwner"] == ["La-1"] and rec["listedForMerge"] == []
    assert "- La-1 · Minor now · problem La-1 (users.py:3)" in section(rec)


def test_a_small_open_security_problem_never_reads_reviewed(tmp_path):
    # axis: the open list; a Minor security problem left off it, so that `reviewed` is accepted
    small = found(severity="Minor", security="yes")
    assert refused(rl.account(data(tmp_path, small, ending="reviewed"))).startswith("ending.ending")
    rec = record(tmp_path, small)
    assert rec["status"] == "not-reviewed" and [x["security"] for x in rec["ending"]["open"]] == ["yes"]


def test_a_look_that_did_not_run_reads_not_reviewed(tmp_path):
    # axis: the notRun lines; a check that did not run reading reviewed
    rec = record(tmp_path, ending="not reviewed", blk={"notRun": ["the fixes check did not run"]})
    assert rec["status"] == "not-reviewed" and rec["whatIsMissing"] == ["the fixes check did not run"]


def test_an_unsettled_important_left_out_of_the_block_is_refused(tmp_path):
    # axis: the cross-check; a null-outcome Important absent from `open` and `held`
    acct = rl.account(data(tmp_path, found()))
    acct["ending"] = dict(acct["ending"], ending="reviewed", open=[])
    assert "leaves out" in refused(acct)


def test_a_dropped_security_finding_is_marked(tmp_path):
    # axis: the security mark; a dropped security finding posted as an ordinary drop
    rec = record(tmp_path, found(became="dropped", security="yes"), ending="reviewed")
    assert rec["status"] == "reviewed" and rec["ending"]["dropped"][0]["security"] == "yes"
    assert "- La-1 · problem La-1 (users.py:3) · security" in section(rec)


def test_a_dropped_finding_keeps_its_reason(tmp_path):
    # axis: the drop's reason; a dropped finding shown with no reason
    rec = record(tmp_path, found(became="dropped", why="line 3 is never reached"), ending="reviewed")
    assert "(users.py:3): line 3 is never reached" in section(rec)


def test_a_secret_in_the_block_is_hidden(tmp_path):
    # axis: redaction; a credential in the block's own text reaching the posted comment
    value = "q" * 14
    leak = "pass" + "word: " + value
    rec = record(tmp_path, found(why=leak, proof=leak, tried=leak))
    text = rr.render(rec)
    assert value not in text and "[REDACTED FIELD]" in section(rec)


def test_the_block_survives_a_round_trip(tmp_path):
    # axis: the record; the block lost between the account, the posted comment and the read back
    fake = Fake()
    d = data(tmp_path, found(), found("La-2", "dropped"), found("La-3", "leftover", "Nit"))
    out = post(tmp_path, fake, d)
    assert out["ok"], out
    got = rr.read(7, readers=readers(fake))
    assert got["ending"] == rl.account(d)["ending"]
    assert got["ending"]["leftovers"] == ["La-3 · problem La-3 (users.py:3)"]


def test_every_raw_answer_is_posted_and_linked(tmp_path):
    # axis: the raw answers; a look's full answer not posted or not linked from the record
    paths = []
    for n in (1, 2):
        path = tmp_path / f"answer-{n}.txt"
        path.write_text(f"answer number {n}")
        paths.append(str(path))
    fake = Fake()
    assert post(tmp_path, fake, data(tmp_path, ending="reviewed", raw=paths))["ok"]
    links = rr.read(7, readers=readers(fake))["rawOutputs"]
    assert [x["file"] for x in links] == ["answer-1.txt", "answer-2.txt"]
    assert [x["id"] for x in links] == [c["id"] for c in fake.raws()] and len(fake.raws()) == 2


def test_only_a_ruling_on_record_is_accepted(tmp_path):
    # axis: the ruling check; a ruling its cited comment does not hold being acted on
    ctx = data(tmp_path)["ctx"]
    good = {"id": "La-1", "ruling": "out-of-scope", "link": LINK, "by": "advisor", "note": WORDS}
    other = dict(good, note="drop the whole feature")
    bare = dict(good, link="")
    accepted, turned = rl.verify_rulings(ctx, [good, other, bare], [found()], readers=readers())
    assert accepted == [good]
    assert [x["why"] for x in turned] == ["the ruling's comment does not hold the owner's words",
                                          "a ruling needs a finding id, a link and the words"]
    critical = [found(severity="Critical")]
    accepted, turned = rl.verify_rulings(ctx, [good, dict(good, id="La-9"), dict(good, ruling="x")], critical,
                                         readers=readers())
    assert accepted == [] and "Critical" in turned[0]["why"]
    assert [x["why"] for x in turned[1:]] == ["no finding has that id", "unknown kind of ruling"]


def test_a_finding_ruled_out_of_scope_before_any_fix_reads_reviewed(tmp_path):
    # axis: the ruled mapping; a ruling before any fix leaving the finding open or with the owner
    ruled = found(became="ruled", why=None, tried=None,
                  ruling={"ruling": "out-of-scope", "link": LINK, "by": "advisor", "note": WORDS})
    rec = record(tmp_path, ruled, ending="reviewed")
    assert rec["ending"]["ending"] == "reviewed" and rec["status"] == "reviewed", rec["whatIsMissing"]
    assert rec["findings"][0]["outcome"] == "ruling"


def test_a_new_record_cannot_leave_out_an_earlier_open_finding(tmp_path):
    # axis: relist; an earlier open finding missing from the next record
    fake = Fake()
    assert post(tmp_path, fake, data(tmp_path, found(), session="s1"))["ok"]
    earlier = rr.read(7, readers=readers(fake))
    assert post(tmp_path, fake, data(tmp_path, ending="reviewed"))["reason"] == "review-record-unaccounted"
    out = post(tmp_path, fake, data(tmp_path, *rl.relist(earlier, [])))
    assert out["ok"], out
    assert [x["id"] for x in rr.read(7, readers=readers(fake))["ending"]["open"]] == ["E-La-1"]


def test_an_abandoned_review_still_posts_its_findings(tmp_path):
    # axis: the abandoned mark; an abandoned review losing its findings or reading reviewed
    fake = Fake()
    d = data(tmp_path, found(), ending="not reviewed", blk={"notRun": ["the last look did not run"]},
             abandoned="the session was closed", seats=[])
    out = post(tmp_path, fake, d)
    assert out["ok"] and out["status"] == "not-reviewed", out
    assert any(m.startswith("session abandoned") for m in out["whatIsMissing"])
    assert [f["id"] for f in rr.read(7, readers=readers(fake))["findings"]] == ["La-1"]


def test_what_comes_back_splits_unsettled_from_settled(tmp_path):
    # axis: from_record; a settled finding raised again, or an unsettled one listed as settled
    fake = Fake()
    d = data(tmp_path, found(), found("La-2", "held"), found("La-3", "dropped"), ending="waiting for the owner")
    assert post(tmp_path, fake, d)["ok"]
    rec = rr.read(7, readers=readers(fake))
    back = rl.from_record(rec)
    assert [(x["id"], x["why"], x["key"]) for x in back["open"]] == [
        ("E-La-1", "the fix left one caller", rec["findings"][0]["findingKey"]),
        ("E-La-2", "the fix left one caller", rec["findings"][1]["findingKey"])]
    assert [(x["id"], x["outcome"], x["link"]) for x in back["earlier"]] == [("E-La-3", "shown-wrong", rec["url"])]
    old = {"url": "u", "findings": [{"id": "E-La-1", "title": "old one", "outcome": None, "findingKey": "rr1:1"},
                                    {"id": "b", "title": "old two", "outcome": "left-for-owner", "findingKey": "rr1:2"},
                                    {"id": "c", "title": "done", "outcome": "fixed", "findingKey": "rr1:3"}]}
    back = rl.from_record(old)
    assert [(x["id"], x["effect"], x["proof"], x["key"]) for x in back["open"]] == [
        ("E-La-1", "old one", "", "rr1:1"), ("E-b", "old two", "", "rr1:2")]
    assert [x["id"] for x in back["earlier"]] == ["E-c"]


def test_two_earlier_findings_never_come_back_under_one_id():
    # axis: carried ids; a bare id renamed onto an id the same earlier record already holds
    rows = [{"id": i, "title": i, "outcome": outcome, "findingKey": "rr1:%d" % n} for n, (i, outcome) in enumerate(
        [("LA1-1", None), ("E-LA1-1", None), ("E-E-LA1-1", "fixed")])]
    old = {"url": "u", "findings": rows}
    back = rl.from_record(old)
    assert [x["id"] for x in back["open"]] == ["E-E-E-LA1-1", "E-LA1-1"]
    assert [x["id"] for x in back["earlier"]] == ["E-E-LA1-1"]
    assert [x["id"] for x in rl.relist(old, [])] == ["E-E-E-LA1-1", "E-LA1-1", "E-E-LA1-1"]


@pytest.mark.parametrize("severity", ["Minor", "Nit"])
def test_no_unsettled_security_finding_may_be_left_out_of_the_block(tmp_path, severity):
    # axis: the cross-check; a small security finding with no outcome absent from `open` and `held`
    acct = rl.account(data(tmp_path, found(severity=severity, security="yes")))
    acct["ending"] = dict(acct["ending"], ending="reviewed", open=[])
    assert "leaves out" in refused(acct)


def test_every_kind_of_outcome_is_written(tmp_path):
    # axis: the mapping; a merged, inherited or left-over finding the writer will not take
    fake = Fake()
    d = data(tmp_path, found(), found("La-2", "merged", into="La-1"),
             found("La-3", "fixed", confirmedAt=HEAD), found("La-4", "merged", into="La-5"), found("La-5", "dropped"),
             found("La-6", "inherited", inherited={"id": "La-0", "outcome": "shown-wrong", "link": LINK}),
             found("La-7", "leftover", "Minor"),
             outside=[{"kind": "unchecked name", "hits": [{"file": "users.py", "line": 9}], "from": "La-1"}])
    out = post(tmp_path, fake, d)
    assert out["ok"], out
    rec = rr.read(7, readers=readers(fake))
    assert [f["outcome"] for f in rec["findings"]] == [
        None, None, "fixed", "shown-wrong", "shown-wrong", "shown-wrong", "craft"]
    assert merged_into(rec["findings"][1]["reason"]) == "La-1"
    assert rec["findings"][2]["reason"] == "fixed, confirmed at " + HEAD and "commit" not in rec["findings"][2]
    assert [x["id"] for x in rec["ending"]["open"]] == ["La-1", "La-2"]
    assert [h["id"] for x in rec["outsideThisPR"] for h in x["hits"]] == ["La-1.1"]


def test_a_block_with_the_removed_old_list_is_refused(tmp_path):
    # axis: the block's keys; the removed `old` list taken and posted
    acct = rl.account(data(tmp_path, ending="reviewed"))
    acct["ending"] = dict(acct["ending"], old=[])
    assert refused(acct) == "ending"


@pytest.mark.parametrize("over", [{"why": " "}, {"security": "maybe"}, {"tried": None}, {"extra": 1}])
def test_a_malformed_item_is_refused(tmp_path, over):
    # axis: the block's shape; a malformed open item posted
    acct = rl.account(data(tmp_path, found()))
    acct["ending"]["open"][0].update(over)
    assert refused(acct).startswith("ending.open[0]")


def test_an_item_no_finding_backs_is_refused(tmp_path):
    # axis: the block against the findings; an open id the account has no finding for
    acct = rl.account(data(tmp_path, found()))
    acct["ending"]["open"].append(dict(acct["ending"]["open"][0], id="La-9"))
    assert "exactly one finding" in refused(acct)


def test_a_write_that_fails_is_returned_not_raised(tmp_path):
    # axis: write; a finding with no lawful outcome, or a writer's refusal, raised or read as posted
    out = rl.write(data(tmp_path, found(became="vanished")), str(tmp_path))
    assert out["ok"] is False and out["reason"] == "review-account-invalid"
    no = {"ok": False, "reason": "review-record-gh-failed", "detail": "d"}
    assert rl.write(data(tmp_path, found()), str(tmp_path), writer=lambda path, root: no) == no
