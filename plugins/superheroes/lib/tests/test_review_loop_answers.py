"""Tests for `review_loop_answers`: no raised finding leaves without a checked answer (#2720)."""
import pytest

import review_loop_answers as answers
import review_loop_shapes as shapes

LINK = "https://example.com/comment/1"


def _finding(**over):
    row = {"severity": "Important", "title": "Lost write", "file": "users.py", "line": 12,
           "situation": "two saves at once", "effect": "one is lost", "proof": "users.py:12",
           "fix": "lock"}
    row.update(over)
    return row


def _checked(*sources, **over):
    row = _finding(sure=True, places=[], security="no", choice=False, kind="unlocked write",
                   search="writes with no lock", repeats=None)
    row["from"] = list(sources)
    row.update(over)
    return row


def _raised(count, **over):
    return answers.raise_findings("1", {"findings": [_finding(**over) for _ in range(count)]})["raised"]


def _drop(why, ident="L1-1", security="no"):
    return {"id": ident, "why": why, "security": security}


def test_finding_with_no_line_or_consequence_is_refused():
    # axis: a finding with no line or no consequence is raised instead of listed as refused
    payload = {"findings": [_finding(), _finding(line=None), _finding(line=0), _finding(effect="  ")]}
    out = answers.raise_findings("2", payload)
    assert [row["id"] for row in out["raised"]] == ["L2-1"]
    assert [(row["id"], row["refusedWhy"]) for row in out["refused"]] == [
        ("L2-2", "no line"), ("L2-3", "no line"), ("L2-4", "no consequence")]
    assert "id" not in payload["findings"][0]


def test_skipped_finding_is_asked_then_stays_open():
    # axis: a finding the check skipped disappears
    raised = _raised(2, severity="Minor")
    payload = {"findings": [_checked("L1-1")], "dropped": []}
    assert answers.check_findings(raised, payload)["ask"] == ["L1-2"]
    last = answers.check_findings(raised, payload, final=True)
    assert last["ask"] == []
    assert [row["id"] for row in last["problems"]] == ["L1-1", "L1-2"]
    skipped = last["problems"][1]
    assert (skipped["unanswered"], skipped["sure"], skipped["security"], skipped["choice"]) == (
        True, False, "no", False)
    assert (skipped["from"], skipped["places"], skipped["kind"], skipped["search"],
            skipped["repeats"]) == (["L1-2"], [], "", "", None)
    assert answers.must_fix(skipped)


def test_drop_without_file_and_line_does_not_count():
    # axis: a finding is dropped with nothing that proves it wrong
    raised = _raised(1)
    for why in ("", "it cannot happen", "seen at 12:30", "see https://host:8080"):
        drops = [_drop(why), _drop("users.py:3 guards", ident="L9-9")]
        out = answers.check_findings(raised, {"findings": [], "dropped": drops})
        assert out["dropped"] == [] and out["ask"] == ["L1-1"], why
    for why in ("guarded at users.py:12", "`a.py:3-9` rejects it", "(Makefile:4)"):
        out = answers.check_findings(raised, {"findings": [], "dropped": [_drop(why)]})
        assert [row["id"] for row in out["dropped"]] == ["L1-1"] and out["ask"] == [], why


def test_kept_wins_over_dropped():
    # axis: an id both kept and dropped is also counted as dropped
    payload = {"findings": [_checked("L1-1")], "dropped": [_drop("users.py:12 guards")]}
    out = answers.check_findings(_raised(1), payload)
    assert [row["id"] for row in out["problems"]] == ["L1-1"]
    assert out["dropped"] == [] and out["ask"] == []


def test_two_kept_entries_never_share_an_id():
    # axis: two kept entries claiming one raised id become two problems with that id
    payload = {"findings": [_checked("L1-1"), _checked("L1-1", "L9-9"), _checked()], "dropped": []}
    out = answers.check_findings(_raised(1), payload)
    assert [(row["id"], row["from"]) for row in out["problems"]] == [
        ("L1-1", ["L1-1"]), ("C-1", ["L1-1"]), ("C-2", [])]


def test_dropped_security_finding_keeps_its_mark():
    # axis: a dropped security finding loses its security mark
    payload = {"findings": [], "dropped": [_drop("users.py:12 checks", security="yes")]}
    dropped = answers.check_findings(_raised(1), payload)["dropped"][0]
    assert (dropped["security"], dropped["why"], dropped["title"]) == (
        "yes", "users.py:12 checks", "Lost write")


def test_repeat_inherits_only_a_settled_outcome_with_a_link():
    # axis: a repeat of an unsettled or unlinked earlier finding is treated as settled
    def inherited(outcome, link, repeats="E-1"):
        earlier = [{"id": "E-1", "outcome": outcome, "link": link}]
        payload = {"findings": [_checked(repeats=repeats, severity="Minor")], "dropped": []}
        return answers.check_findings([], payload, earlier)["problems"][0].get("inherited")

    for outcome in ("shown-wrong", "ruling", "craft"):
        assert inherited(outcome, LINK) == {"id": "E-1", "outcome": outcome, "link": LINK}
    assert inherited("fixed", LINK) is None
    for link in ("", "  ", None):
        assert inherited("ruling", link) is None
    assert inherited("ruling", LINK, repeats="E-9") is None


def test_critical_craft_repeat_does_not_inherit():
    # axis: a craft outcome settles a finding that is more than a plain Minor
    earlier = [{"id": "E-1", "outcome": "craft", "link": LINK}]

    def problem(**over):
        payload = {"findings": [_checked(repeats="E-1", **over)], "dropped": []}
        return answers.check_findings([], payload, earlier)["problems"][0]

    assert "inherited" not in problem(severity="Critical")
    assert "inherited" not in problem(severity="Important")
    assert "inherited" not in problem(severity="Minor", security="yes")
    assert "inherited" in problem(severity="Minor")


def test_minor_security_finding_must_be_fixed():
    # axis: a Minor security problem may be left open
    problem = _checked(severity="Minor", security="yes")
    assert answers.must_fix(problem)
    assert answers.ending([], [], [problem]) == answers.OPEN_PROBLEMS


def test_minor_test_only_security_finding_is_not_must_fix():
    # axis: "test or comment only" alone blocks a Minor finding
    assert not answers.must_fix(_checked(severity="Minor", security="test or comment only"))
    assert not answers.must_fix(_checked(severity="Minor", security="no"))


def test_product_choice_is_held_until_guidance():
    # axis: a product choice goes to the builder before the owner gives guidance
    guidance = {"id": "L1-1", "ruling": "guidance", "link": LINK, "by": "owner", "note": "keep it"}
    for severity in ("Critical", "Minor"):
        problem = _checked(id="L1-1", choice=True, severity=severity)
        held = answers.sort_problems([problem])
        assert [row["id"] for row in held["held"]] == ["L1-1"] and held["fix"] == []
        guided = answers.sort_problems([problem], [guidance])
        assert guided["fix"][0]["guidance"] == "keep it" and guided["held"] == []
    last = answers.sort_problems([problem], [guidance, dict(guidance, ruling="out-of-scope")])
    assert last["ruled"][0]["ruling"]["ruling"] == "out-of-scope" and last["fix"] == []
    repeat = answers.sort_problems([dict(problem, inherited={"id": "E-1"})])
    assert [row["id"] for row in repeat["inherited"]] == ["L1-1"] and repeat["held"] == []
    small = answers.sort_problems([_checked(id="L1-2", severity="Minor")])
    assert [row["id"] for row in small["leftover"]] == ["L1-2"] and small["fix"] == []
    with pytest.raises(ValueError):
        answers.sort_problems([problem], [dict(guidance, ruling="waived")])


def _row(settled=True, **over):
    row = {"id": "L1-1", "settled": settled, "why": "users.py:12 locks", "severityNow": None,
           "tried": None, "wouldFail": "test_lock"}
    row.update(over)
    return row


def test_builder_answer_never_settles_a_problem():
    # axis: the builder's "not a problem" closes a problem the check says is not settled
    problem = _checked(id="L1-1")
    given = answers.builder_answers(
        {"answers": [{"id": "L1-1", "done": "not a problem", "how": "users.py:12 locks"}]}, ["L1-1"])
    paired = answers.pair([problem], given["answers"])[0]
    assert paired["answer"] == {"done": "not a problem", "how": "users.py:12 locks"}
    assert sorted(paired["problem"]) == ["effect", "file", "id", "line", "places", "proof",
                                         "severity", "situation", "title"]
    check = _row(False, why="users.py:12 does not lock", severityNow="Critical", tried="argued")
    out = answers.check_fixes([problem], {"settled": [check], "unasked": [], "findings": []}, 1)
    assert out["settled"] == []
    still = out["open"][0]
    assert (still["severity"], still["tried"], still["why"]) == (
        "Critical", "argued", "users.py:12 does not lock")
    assert problem["severity"] == "Important"


def test_unusable_builder_answer_is_a_fault():
    # axis: a missing, doubled, unknown or blank builder answer passes as an answer
    good = {"id": "L1-1", "done": "fixed", "how": "users.py:12 locks"}
    other = dict(good, id="L1-2")
    for payload in (None, {"answers": "x"}, {"answers": [1]}, {"answers": [good]},
                    {"answers": [good, dict(other, done="settled")]},
                    {"answers": [good, dict(other, how=" ")]},
                    {"answers": [good, other, other]}):
        out = answers.builder_answers(payload, ["L1-1", "L1-2"])
        assert out["answers"] == {} and "L1-2" in (out["fault"] or ""), payload
    out = answers.builder_answers({"answers": [good, other]}, ["L1-1"])
    assert out == {"answers": {"L1-1": {"done": "fixed", "how": "users.py:12 locks"}}, "fault": None}


def test_missing_or_doubled_check_row_leaves_the_problem_open():
    # axis: a problem is settled without one clear, reasoned "settled" from the check
    def run(*rows):
        findings = [_finding(security="no"), _finding(line=None, security="no")]
        payload = {"settled": list(rows), "unasked": ["a.py:3 renamed"], "findings": findings}
        return answers.check_fixes([_checked(id="L1-1")], payload, 2)

    for rows in ((), (_row(why=" "),)):
        out = run(*rows)
        assert out["settled"] == []
        assert (out["open"][0]["why"], out["open"][0]["severity"]) == (
            "the check gave no answer", "Important")
    no = _row(False, why="users.py:30 still writes", tried="locked one path")
    for rows in ((_row(), no), (no, _row())):
        doubled = run(*rows)
        assert doubled["settled"] == []
        assert (doubled["open"][0]["why"], doubled["open"][0]["tried"]) == (
            "users.py:30 still writes", "locked one path")
    done = run(_row())
    assert done["open"] == []
    assert (done["settled"][0]["settledWhy"], done["settled"][0]["wouldFail"]) == (
        "users.py:12 locks", "test_lock")
    new = done["new"][0]
    assert (new["id"], new["sure"], new["choice"], new["from"], new["places"], new["unanswered"]) == (
        "F2-1", True, False, [], [], False)
    assert [(row["id"], row["refusedWhy"]) for row in done["refused"]] == [("F2-2", "no line")]
    assert done["unasked"] == ["a.py:3 renamed"]


def test_unread_file_is_found_by_whole_path():
    # axis: an unread file is missed, or a longer path counts as naming it
    near = ["lib/users.py", "old-users.py", "users.pyc"]
    assert answers.unread({"notRead": near, "tests": None}, ["users.py"]) == {
        "files": [], "other": near, "untold": []}
    entries = ["the end of users.py.", "./accounts.py:3-9", "users.py", "None", "N/A", "nothing",
               " ", "the generated client"]
    assert answers.unread({"notRead": entries, "tests": None}, ["users.py", "accounts.py"]) == {
        "files": ["accounts.py", "users.py"], "other": ["the generated client"], "untold": []}


def test_changed_test_file_with_no_row_counts_as_unread():
    # axis: a changed test file the look said nothing about counts as read
    rows = [{"file": "tests/test_a.py", "catches": "a lost write"},
            {"file": "tests/test_b.py", "catches": " "}]
    changed = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"]
    out = answers.unread({"notRead": [], "tests": rows}, [], changed)
    lost = ["tests/test_b.py", "tests/test_c.py"]
    assert out == {"files": lost, "other": [], "untold": lost}


def test_ending_order():
    # axis: a review that was not run, or is waiting, ends as reviewed
    open_now = [_checked()]
    assert answers.ending(["users.py"], [_checked()], open_now) == "not reviewed"
    assert answers.ending([], [_checked()], open_now) == "waiting for the owner"
    assert answers.ending([], [], open_now) == "reviewed, with these open problems"
    assert answers.ending([], [], [_checked(severity="Minor")]) == "reviewed"
    assert tuple(reversed(shapes.ENDINGS)) == ("not reviewed", "waiting for the owner",
                               "reviewed, with these open problems", "reviewed")


def test_hits_become_a_raised_finding_inside_and_one_line_outside():
    # axis: a search hit is lost, doubled, or raised outside the change
    problem = _checked(id="L1-1", places=["users.py:40"])
    spots = [("users.py", 12), ("users.py", 40), ("accounts.py", 5), ("accounts.py", 5),
             ("a, b.md", 9), ("c.py", 7)]
    hits = {"hits": [{"file": f, "line": n, "what": "writes unlocked"} for f, n in spots]}
    out = answers.take_hits(problem, hits, {"users.py": [12, 40], "accounts.py": [5]}, 3)
    assert out["raised"] == [_finding(
        id="S3-1", title="Same mistake: unlocked write", file="accounts.py", line=5,
        proof="writes unlocked")]
    assert out["outside"] == {"kind": "unlocked write",
                              "hits": [{"file": "a, b.md", "line": 9}, {"file": "c.py", "line": 7}]}
    assert answers.take_hits(problem, {"hits": []}, {}, 3) == {"raised": [], "outside": None}
