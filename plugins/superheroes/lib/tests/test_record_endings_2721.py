"""#2721: every reader of a review record reads the four endings the same way. One function, `unsettled`, says what a
record's `ending` block leaves unsettled; the vet's handback and READY write, the coverage command, the cloud
let-through and the merge sheet all ask it. No real gh and no real git: every call is faked or never reached."""
import json
from types import SimpleNamespace

import pytest

import cloud_parked as CP
import head_coverage as HC
import pr_sheet
import review_loop_answers as answers
import review_record as rr
import test_cloud_parked as CT
import test_pr_sheet as PT
import test_vet_slot_leftovers_2280 as VT
import vet_slot as vs
from review_loop_answers import NOT_SETTLED
from review_loop_shapes import ENDED_NOT_REVIEWED, ENDED_REVIEWED, ENDINGS, OPEN_PROBLEMS, WAITING

NOT_RUN = "the fixes check did not run"
SHA, BASE = "a" * 40, "b" * 40


def item(severity="Important", security="no"):
    return {"id": "La-1", "severity": severity, "title": "problem La-1", "file": "users.py", "line": 3,
            "situation": "a user with no name", "effect": "the page fails", "proof": "the call on line 3",
            "fix": "check the name", "security": security, "tried": "one fix", "why": "one caller is left"}


def block(word, opened=(), held=(), not_run=()):
    return {"ending": word, "notRun": list(not_run), "codeRead": True, "unread": [], "unasked": [], "missingTest": None,
            "needsProof": [], "fixCommits": [], "tests": "passed", "open": list(opened), "held": list(held),
            "dropped": [], "leftovers": []}


# name: (the record's own keys for the ending, whether it is settled)
CASES = {
    "reviewed": ({"ending": block(ENDED_REVIEWED)}, True),
    "open": ({"ending": block(OPEN_PROBLEMS, opened=[item()])}, False),
    "unanswered": ({"ending": block(OPEN_PROBLEMS, opened=[item("Minor")])}, False),
    "waiting": ({"ending": block(WAITING, held=[item()])}, True),
    "not-reviewed": ({"ending": block(ENDED_NOT_REVIEWED, not_run=[NOT_RUN])}, False),
    "abandoned": ({"ending": block(ENDED_REVIEWED), "abandoned": {"reason": "closed early"}}, False),
    "held-critical": ({"ending": block(WAITING, held=[item("Critical")])}, False),
    "no-block": ({}, True),
}
each_case = pytest.mark.parametrize("name", list(CASES))


@pytest.fixture(autouse=True)
def _gh_on_path(monkeypatch):
    monkeypatch.setattr(vs.shutil, "which", lambda name: "/usr/bin/gh" if name == "gh" else None)


def test_the_cases_cover_every_ending_in_the_writers_own_shape():
    blocks = [keys["ending"] for keys, _settled in CASES.values() if keys]
    assert {b["ending"] for b in blocks} == set(ENDINGS)
    assert [rr._ending_shape_fault(b) for b in blocks] == [None] * len(blocks)


# --- the one function ------------------------------------------------------------------------------

@each_case
def test_unsettled(name):
    keys, settled = CASES[name]
    lines = answers.unsettled(dict(keys))
    assert len(lines) == (0 if settled else 1)


@pytest.mark.parametrize("name", ["open", "held-critical"])
def test_an_unsettled_item_is_named_by_id_severity_and_title(name):
    keys = CASES[name][0]
    listed = (keys["ending"]["open"] + keys["ending"]["held"])[0]
    line, = answers.unsettled(keys)
    assert all(listed[k] in line for k in ("id", "severity", "title"))


def test_the_not_reviewed_line_gives_the_first_reason():
    line, = answers.unsettled({"ending": block(ENDED_NOT_REVIEWED, not_run=[NOT_RUN, "a later reason"])})
    assert NOT_RUN in line and "a later reason" not in line


@pytest.mark.parametrize("record", [None, "text", [], {}, {"abandoned": {"reason": "closed early"}}])
def test_a_record_that_is_no_object_or_has_no_block_is_settled(record):
    assert answers.unsettled(record) == []


@pytest.mark.parametrize("ending", [
    None,
    "reviewed",
    ["reviewed"],
    block("reviewed, mostly"),
    block([ENDED_REVIEWED]),
    {k: v for k, v in block(ENDED_REVIEWED).items() if k != "open"},
    {k: v for k, v in block(ENDED_REVIEWED).items() if k != "held"},
    dict(block(ENDED_REVIEWED), open=None),
    dict(block(ENDED_REVIEWED), held=None),
    dict(block(ENDED_REVIEWED), open=["La-1"]),
    dict(block(ENDED_REVIEWED), held=[None]),
], ids=["null", "string", "list", "unknown-word", "word-not-text", "no-open", "no-held", "open-null", "held-null",
        "open-holds-text", "held-holds-null"])
def test_an_ending_that_cannot_be_read_is_not_settled(ending):
    assert len(answers.unsettled({"ending": ending})) == 1


def test_an_open_item_with_no_severity_is_must_fix():
    bare = {k: v for k, v in item().items() if k != "severity"}
    line, = answers.unsettled({"ending": block(ENDED_REVIEWED, opened=[bare])})
    assert bare["id"] in line


@pytest.mark.parametrize("opened", [item(), item("Minor", security="yes")], ids=["important", "minor-security"])
def test_a_must_fix_item_left_open_is_not_settled_whatever_the_word(opened):
    for word in (ENDED_REVIEWED, WAITING, OPEN_PROBLEMS):
        line, = answers.unsettled({"ending": block(word, opened=[opened])})
        assert opened["id"] in line


# --- the vet: handback and the READY write ---------------------------------------------------------

def vet_comment(keys):
    """A record comment whose findings match the block's items; the body below accepts every held one."""
    ending = keys.get("ending") or {}
    findings = [{"id": x["id"], "title": x["title"], "severity": x["severity"], "outcome": outcome}
                for outcome, listed in ((None, ending.get("open", [])), ("left-for-owner", ending.get("held", [])))
                for x in listed]
    rec = {"schema": rr.RECORD_SCHEMA, "findings": findings,
           "leftForOwner": [f["id"] for f in findings if f["outcome"]], **keys}
    return VT.comment(rr.MARKER + "\n\n<details><summary>Record</summary>\n\n```json\n" + json.dumps(rec)
                      + "\n```\n</details>\n", cid=900, login="builder")


VET_BODY = VT.body("- La-1 problem La-1: merging accepts it.\n")


def assert_refused(result, keys):
    assert result["ok"] is False and result["reason"] == NOT_SETTLED
    assert result["detail"].startswith("; ".join(answers.unsettled(keys))) and "https://x/c/900" in result["detail"]


@each_case
def test_handback(name):
    keys, settled = CASES[name]
    result = VT.handback(VET_BODY, [vet_comment(keys)])
    if settled:
        assert result["ok"] is True
    else:
        assert_refused(result, keys)


@each_case
def test_ready_write(name, tmp_path):
    keys, settled = CASES[name]
    result, fake = VT.write(VET_BODY, [VT.RECEIPT, vet_comment(keys)], tmp_path)
    if settled:
        assert result["ok"] is True and len(fake.edited) == 1
    else:
        assert_refused(result, keys)
        assert fake.edited == []


@pytest.mark.parametrize("name", [n for n, (_keys, settled) in CASES.items() if not settled])
def test_a_not_ready_write_is_never_held_up(name, tmp_path):
    result, fake = VT.write(VET_BODY, [VT.RECEIPT, vet_comment(CASES[name][0])], tmp_path, verdict="NOT-READY")
    assert result["ok"] is True and len(fake.edited) == 1


def test_a_record_with_no_block_hands_back_and_writes_as_it_did(monkeypatch, tmp_path):
    comments = [VT.RECEIPT, vet_comment({})]

    def both():
        written, fake = VT.write(VET_BODY, comments, tmp_path)
        return VT.handback(VET_BODY, comments), written, fake.edited

    asked = both()
    monkeypatch.setattr(vs, "check_settled", lambda *a: None)
    assert asked == both()


# --- the coverage command --------------------------------------------------------------------------

@each_case
def test_coverage_command(name, tmp_path, capsys):
    keys, settled = CASES[name]
    record = {"ok": True, "finalCommit": {"sha": SHA}, **keys}
    path = tmp_path / "record.json"
    path.write_text(json.dumps(record), encoding="utf-8")
    checked = HC.check(str(tmp_path), BASE, record, SHA)
    assert HC.main(["check", "--repo-root", str(tmp_path), "--base", BASE, "--record", str(path), "--head", SHA]) == 0
    got = json.loads(capsys.readouterr().out)
    if settled:
        assert got == checked and got["answer"] == HC.PROVEN
    else:
        first, rest = got["why"][0], got["why"][1:]
        assert first == "%s: %s" % (NOT_SETTLED, "; ".join(answers.unsettled(keys)))
        assert got["answer"] == HC.NEEDS_REVIEW and rest == checked["why"]
        assert dict(got, answer=None, why=None) == dict(checked, answer=None, why=None)
    assert HC.WHY_REVIEW_NOT_SETTLED == NOT_SETTLED and NOT_SETTLED in HC.WHY_TOKENS


# --- the cloud let-through -------------------------------------------------------------------------

@each_case
def test_let_through(name):
    keys, settled = CASES[name]
    rec = {"schema": rr.RECORD_SCHEMA, "pr": 7, "findings": [], "missingReviews": [], "parked": False,
           "finalCommit": {"sha": "h1"}, **keys}
    gh = CT.Gh()
    gh.comments[7] = [{"id": 507, "body": rr.MARKER + "\n<details>\n\n```json\n" + json.dumps(rec)
                                          + "\n```\n</details>\n"}]
    assert CP._let_through(CT.REPO, 7, {}, gh, "h1") is settled


# --- the merge sheet -------------------------------------------------------------------------------

@each_case
def test_sheet_build(name):
    keys, settled = CASES[name]
    records, advisor = PT.bundle(PT.SMALL)
    records[0].update(keys)
    if settled:
        assert PT.build(records, advisor) == PT.built(PT.SMALL)
    else:
        assert PT.problems_of(records, advisor) == [
            "record for PR #%d: %s" % (records[0]["pr"], line) for line in answers.unsettled(keys)]


# --- the listed-for-merge rule ---------------------------------------------------------------------

@pytest.mark.parametrize("severity", ["Minor", "Nit"])
@pytest.mark.parametrize("security, listed", [("yes", False), ("test or comment only", True), ("no", True), (None, True)])
def test_a_security_finding_is_never_listed_away(severity, security, listed):
    finding = {"severity": severity, "inRiskArea": False, "outcome": None,
               **({"security": security} if security else {})}
    assert rr.listed_for_merge(finding) is listed
