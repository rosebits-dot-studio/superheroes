# plugins/superheroes/lib/tests/test_review_loop_looks.py
"""The plan of the new review loop: how much is read, by whom, and what a returning change reads."""
import hashlib
import os
import sys

import pytest

_LIB = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if _LIB not in sys.path:
    sys.path.insert(0, _LIB)

import liveness_cache  # noqa: E402
import model_registry  # noqa: E402
import preflight_probe  # noqa: E402
import returning_review as R  # noqa: E402
import review_loop_looks as P  # noqa: E402
from test_returning_review_c1l11 import (  # noqa: E402,F401
    CUSTOMER_DATA, PAYMENTS, Repo, _isolated_git, earlier_record, numbered)

ALL_LIVE = (["claude", "codex", "cursor"], None)


def stored(*areas):
    """A ``core_md.read_risk_areas`` answer holding ``areas``."""
    return {"declared": True, "areas": list(areas), "malformed": [], "reason": None, "detail": None, "behind": False}


UNREADABLE = dict(stored(), declared=False, areas=None, reason="risk-areas-unreadable")


def changed(*files, counted=1):
    return {"files": list(files), "proven": [], "counted": counted, "testFiles": [], "delta": None}


def names(count):
    return ["f%03d.py" % i for i in range(count)]


def model(tier, vendor="codex"):
    return model_registry.matrix_config(tier, vendor)[0]


def seats(makers, looks=None, checks=None, live=ALL_LIVE):
    return P.seats("/path/to/repo", makers, {"looks": looks, "checks": checks}, live=live, prefs={})


# --------------------------------------------------------------------------------------------
# change
# --------------------------------------------------------------------------------------------

def test_change_lists_deleted_binary_and_test_files(tmp_path):
    # axis: a deleted or binary file is still a changed file, and test files are named
    repo = Repo(tmp_path)
    base = repo.git("rev-parse", "main")
    os.remove(os.path.join(repo.root, "README.md"))
    repo.write("tests/test_users.py", "assert True\n")
    repo.write("blob.bin", "a\x00b\n")
    head = repo.commit("leg")
    got = P.change(repo.root, base, head)
    assert sorted(got["files"]) == ["README.md", "blob.bin", "tests/test_users.py"]
    assert got["testFiles"] == ["tests/test_users.py"]
    assert (got["proven"], got["counted"], got["delta"]) == ([], 1, None)


def test_change_refuses_a_diff_git_cannot_produce(tmp_path):
    # axis: a diff git cannot produce is an error, never an empty change
    repo = Repo(tmp_path)
    with pytest.raises(P.PlanError) as err:
        P.change(repo.root, "f" * 40, repo.git("rev-parse", "HEAD"))
    assert err.value.reason == "diff-unreadable"


def test_an_unreadable_section_header_raises(tmp_path, monkeypatch):
    # axis: a section whose header cannot be read is an error, never a file left out
    repo = Repo(tmp_path)
    head = repo.git("rev-parse", "HEAD")
    monkeypatch.setattr(P.returning_review, "production_git", lambda root: lambda argv: (0, "diff --git nonsense\n"))
    with pytest.raises(P.PlanError) as err:
        P.change(repo.root, head, head)
    assert err.value.reason == "diff-unreadable"


def test_a_proven_copy_is_left_out_and_an_unproven_one_is_not(tmp_path):
    # axis: only a copy git proves leaves the files a reviewer reads
    repo = Repo(tmp_path)
    base = repo.git("rev-parse", "main")
    text = numbered("copied", 5)
    repo.write("copy.py", text)
    repo.write("users.py", numbered("users", 4))
    head = repo.commit("leg")
    proof = {"schema": "copy-proof/1", "copies": [
        {"file": "copy.py", "source": "lib/copy.py", "sha256": hashlib.sha256(text.encode()).hexdigest()},
        {"file": "users.py", "source": "lib/users.py", "sha256": "0" * 64}]}
    got = P.change(repo.root, base, head, proof)
    assert got["files"] == ["users.py"]
    assert got["proven"] == [proof["copies"][0]]
    assert got["counted"] == 4


# --------------------------------------------------------------------------------------------
# look_plan and second_look_due
# --------------------------------------------------------------------------------------------

@pytest.mark.parametrize("reason,plan_args", [
    ("risk-area", (changed("src/payments/charge.py"), stored(PAYMENTS), "no")),
    ("risk-unclear", (changed("users.py"), UNREADABLE, "no")),
    ("size", (changed("users.py", counted=600), stored(PAYMENTS), "no")),
    ("groups", (changed(*names(61)), stored(PAYMENTS), "no")),
    ("replay-yes", (changed("users.py"), stored(PAYMENTS), "yes")),
    ("replay-no-answer", (changed("users.py"), stored(PAYMENTS), "maybe")),
], ids=["risk-area", "risk-unclear", "size", "groups", "replay-yes", "replay-no-answer"])
def test_each_reason_alone_gives_two_looks(reason, plan_args):
    # axis: each of the six reasons for two looks works on its own
    got = P.look_plan(*plan_args)
    assert (got["looks"], got["why"]) == (2, [reason])


@pytest.mark.parametrize("risk", [
    None, stored(), dict(stored(), declared=False, areas=None), UNREADABLE,
    dict(stored(), areas=None, reason="risk-areas-malformed"),
], ids=["no-read", "empty", "missing", "unreadable", "malformed"])
def test_every_unread_risk_store_is_unclear(risk, monkeypatch):
    # axis: risk areas that are not set or not read are unclear, and never read live
    monkeypatch.setattr(P.lane_call.risk_areas.core_md, "read_risk_areas",
                        lambda *a, **k: pytest.fail("risk areas were read live"))
    got = P.look_plan(changed("users.py"), risk, "no")
    assert (got["why"], got["riskClear"]) == (["risk-unclear"], False)


def test_a_path_that_cannot_be_matched_is_unclear():
    # axis: an unmatchable path makes the risk unclear
    got = P.look_plan(changed("../users.py"), stored(PAYMENTS), "no")
    assert got["why"] == ["risk-unclear"]


def test_no_answer_and_counted_under_the_bar():
    # axis: no replay answer is two looks, and 599 counted lines is not size
    assert P.look_plan(changed("users.py", counted=599), stored(PAYMENTS))["why"] == ["replay-no-answer"]


def test_a_stack_layer_or_shared_code_alone_gives_one_look(tmp_path):
    # axis: a base other than the default and a shared file are no reason for a second look
    repo = Repo(tmp_path)
    repo.write("users.py", numbered("users", 3))
    layer = repo.commit("layer below")
    repo.git("checkout", "-q", "-b", "layer-two")
    repo.write("src/shared.py", numbered("shared", 31))
    head = repo.commit("layer two")
    got = P.look_plan(P.change(repo.root, layer, head), stored(PAYMENTS), "no")
    assert got == {"looks": 1, "why": [], "groups": [["src/shared.py"]], "areas": [], "riskClear": True}


@pytest.mark.parametrize("count,sizes", [(60, [60]), (61, [31, 30]), (81, [27, 27, 27])])
def test_every_file_is_in_exactly_one_group(count, sizes):
    # axis: no file is dropped or repeated when the files are cut into groups
    groups = P.look_plan(changed(*reversed(names(count))), stored(PAYMENTS), "no")["groups"]
    assert [f for group in groups for f in group] == names(count)
    assert [len(group) for group in groups] == sizes


def test_the_second_look_is_due_on_a_new_risk_area_only():
    # axis: an area the plan already held does not ask for the second look again, a new one does
    plan = {"looks": 1, "areas": ["Payments"], "riskClear": True}
    risk = stored(PAYMENTS, CUSTOMER_DATA)
    assert P.second_look_due(plan, changed("src/payments/charge.py"), risk) is False
    assert P.second_look_due(plan, changed("migrations/1.sql"), risk) is True


def test_the_second_look_is_due_when_risk_became_unclear():
    # axis: risk that was clear and is now unclear asks for the second look, and two looks never ask again
    plan = {"looks": 1, "areas": [], "riskClear": True}
    assert P.second_look_due(plan, changed("users.py"), UNREADABLE) is True
    assert P.second_look_due(dict(plan, riskClear=False), changed("users.py"), UNREADABLE) is False
    assert P.second_look_due(dict(plan, looks=2), changed("users.py"), UNREADABLE) is False


def moved(tmp_path, source, target, edit=""):
    """A branch that moves ``source``, present at its base, to ``target``; returns ``(repo, base, head)``."""
    repo = Repo(tmp_path)
    repo.write(source, numbered("moved", 20))
    base = repo.commit("before the move")
    os.remove(os.path.join(repo.root, source))
    repo.write(target, numbered("moved", 20) + edit)
    return repo, base, repo.commit("move")


@pytest.mark.parametrize("edit", ["", "extra = 1\n"], ids=["as-is", "edited"])
def test_a_file_moved_out_of_a_risk_area_gives_two_looks(tmp_path, edit):
    # axis: a rename's source path is matched against the risk areas, edited or not
    repo, base, head = moved(tmp_path, "src/payments/charge.py", "src/charge.py", edit)
    change = P.change(repo.root, base, head)
    assert (change["files"], change["movedFrom"]) == (["src/charge.py"], ["src/payments/charge.py"])
    # axis: a file whose text did not change has no touched line
    assert change["touched"] == {"src/charge.py": [21] if edit else []}
    got = P.look_plan(change, stored(PAYMENTS), "no")
    assert (got["looks"], got["why"], got["areas"]) == (2, ["risk-area"], ["Payments"])
    assert got["groups"] == [["src/charge.py"]]


def test_a_move_inside_one_area_touches_that_area_once(tmp_path):
    # axis: both paths of a move inside one area name that area once
    repo, base, head = moved(tmp_path, "src/payments/charge.py", "src/payments/bill.py")
    got = P.look_plan(P.change(repo.root, base, head), stored(PAYMENTS), "no")
    assert (got["why"], got["areas"]) == (["risk-area"], ["Payments"])


def test_the_second_look_is_due_when_a_fix_moves_a_file_out_of_a_new_area(tmp_path):
    # axis: a fix that moves a file out of an area not touched before asks for the second look
    repo, base, head = moved(tmp_path, "src/payments/charge.py", "src/charge.py")
    plan = {"looks": 1, "areas": [], "riskClear": True}
    assert P.second_look_due(plan, P.change(repo.root, base, head), stored(PAYMENTS)) is True


def test_a_change_with_no_files_has_no_group():
    # axis: no files is no group, never one empty group
    assert P.look_plan(changed(), stored(PAYMENTS), "no")["groups"] == []


# --------------------------------------------------------------------------------------------
# coming_back
# --------------------------------------------------------------------------------------------

def reviewed_repo(tmp_path):
    """A pull request whose first leg was reviewed; returns ``(repo, base, reviewed)``."""
    repo = Repo(tmp_path)
    base = repo.git("rev-parse", "main")
    repo.write("src/app.py", numbered("app", 20))
    return repo, base, repo.commit("first leg")


def context(repo, base, head):
    return {"repoRoot": repo.root, "repo": "owner/name", "pr": 1, "baseRef": base, "main": base, "head": head}


def rebased(repo):
    """Move ``main`` and rebase the reviewed branch cleanly; returns ``(base, head)``."""
    base = repo.main_commit("other.py", "moved = 1\n")
    repo.git("rebase", "-q", "main")
    return base, repo.git("rev-parse", "HEAD")


def test_a_proven_clean_rebase_reads_nothing(tmp_path):
    # axis: a clean rebase reads nothing, though the reviewed commit is no ancestor of the head
    repo, _, reviewed = reviewed_repo(tmp_path)
    base, head = rebased(repo)
    got = P.coming_back(context(repo, base, head), earlier_record(reviewed), stored(PAYMENTS))
    assert (got["read"], got["lastReviewed"], got["delta"], got["files"]) == ("none", reviewed, None, [])


def test_a_proven_clean_rebase_with_an_open_problem_reads_changed(tmp_path):
    # axis: an open or held finding is checked again even when the code is proven unchanged
    repo, _, reviewed = reviewed_repo(tmp_path)
    base, head = rebased(repo)
    item = {"id": "f1", "title": "a problem"}
    for name, outcome in (("open", None), ("held", "left-for-owner")):
        record = dict(earlier_record(reviewed), findings=[dict(item, outcome=outcome)],
                      ending=dict({"codeRead": True, "open": [], "held": []}, **{name: [item]}))
        got = P.coming_back(context(repo, base, head), record, stored(PAYMENTS))
        assert (got["read"], got["delta"], got["files"]) == ("changed", "", [])


def test_a_proven_head_whose_code_was_not_read_reads_full(tmp_path):
    # axis: a proven head never covers an ending whose code was not read
    repo, base, reviewed = reviewed_repo(tmp_path)
    record = dict(earlier_record(reviewed), ending={"codeRead": False})
    got = P.coming_back(context(repo, base, reviewed), record, stored(PAYMENTS))
    assert got["read"] == "full"
    assert got["why"][0].startswith(R.WHY_INCOMPLETE)


def test_a_proven_head_with_an_unfinished_record_does_not_read_nothing(tmp_path):
    # axis: an old-shape record that never finished is not covered by an unchanged head
    repo, base, reviewed = reviewed_repo(tmp_path)
    ctx = context(repo, base, reviewed)
    unfinished = dict(earlier_record(reviewed), status="not-reviewed")
    pending = dict(unfinished, ci={"state": "pending", "sha": reviewed},
                   whatIsMissing=["CI is pending on %s" % reviewed[:7]])
    for record in (unfinished, pending):
        got = P.coming_back(ctx, record, stored(PAYMENTS))
        assert got["read"] == "full", record
        assert got["why"][0].startswith(R.WHY_INCOMPLETE)
    # axis: an old-shape record with a finding left for the owner; the unchanged head read as finished
    waiting = dict(earlier_record(reviewed), status="awaits-owner", findings=[
        {"id": "f1", "title": "a choice", "severity": "Important", "file": "src/app.py", "line": 1,
         "outcome": "left-for-owner"}])
    assert P.coming_back(ctx, waiting, stored(PAYMENTS))["read"] == "changed"
    settled = P.coming_back(ctx, pending, stored(PAYMENTS), ci_state=lambda sha: "green")
    assert (settled["read"], settled["files"], settled["delta"]) == ("changed", [], "")
    for status in ("reviewed", "awaits-owner"):
        assert P.coming_back(ctx, dict(earlier_record(reviewed), status=status), stored(PAYMENTS))["read"] == "none"


def _over_bar(repo, record):
    repo.write("src/app.py", numbered("grown", 1100))


def _new_area(repo, record):
    repo.write("src/payments/charge.py", "amount = 1\n")


def _small(repo, record):
    repo.write("src/app.py", numbered("app", 21))


def _binary(repo, record):
    repo.write("blob.bin", "a\x00b\n")


def _unusable(repo, record):
    record.update(ok=False)


def _abandoned(repo, record):
    record.update(abandoned={"reason": "stopped"})


def _no_reviewer(repo, record):
    record.update(reviewers=[{"seat": "panel-1", "coversFinalCommit": False}])


def _gone(repo, record):
    record.update(finalCommit={"sha": "f" * 40})


@pytest.mark.parametrize("trigger,risk,token", [
    (_over_bar, stored(PAYMENTS), R.WHY_OVER_BAR),
    (_new_area, stored(PAYMENTS), R.WHY_NEW_AREA),
    (_small, UNREADABLE, R.WHY_RISK_UNCLEAR),
    (_binary, stored(PAYMENTS), R.WHY_DIFF_UNREADABLE),
    (_unusable, stored(PAYMENTS), R.WHY_EARLIER_UNUSABLE),
    (_abandoned, stored(PAYMENTS), R.WHY_EARLIER_UNUSABLE),
    (_no_reviewer, stored(PAYMENTS), R.WHY_NOT_COVERED),
    (_gone, stored(PAYMENTS), R.WHY_NOT_ANCESTOR),
], ids=["over-bar", "new-area", "unclear-risk", "binary", "no-usable-record", "abandoned",
        "no-covering-reviewer", "commit-gone"])
def test_each_full_read_trigger_reads_full(tmp_path, trigger, risk, token):
    # axis: each trigger for a full read holds on its own
    repo, base, reviewed = reviewed_repo(tmp_path)
    record = earlier_record(reviewed)
    trigger(repo, record)
    head = repo.commit("next leg") if repo.git("status", "--porcelain") else reviewed
    got = P.coming_back(context(repo, base, head), record, risk)
    assert got["read"] == "full"
    assert any(line.startswith(token) for line in got["why"]), got["why"]


def test_a_small_change_reads_the_delta(tmp_path):
    # axis: a returning change under every bar reads only what changed
    repo, base, reviewed = reviewed_repo(tmp_path)
    _small(repo, {})
    head = repo.commit("fix")
    got = P.coming_back(context(repo, base, head), earlier_record(reviewed), stored(PAYMENTS))
    assert (got["read"], got["files"], got["counted"]) == ("changed", ["src/app.py"], 1)
    assert "value_app_20" in got["delta"]


def test_more_changed_files_than_one_reader_takes_reads_full(tmp_path):
    # axis: more than sixty changed files is never handed to one returning reader
    repo, base, reviewed = reviewed_repo(tmp_path)
    for name in names(61):
        repo.write(name, "x = 1\n")
    head = repo.commit("many")
    got = P.coming_back(context(repo, base, head), earlier_record(reviewed), stored(PAYMENTS))
    assert got["read"] == "full"
    assert any(line.startswith("many-files") for line in got["why"])


def test_an_ending_block_decides_whether_the_earlier_session_finished(tmp_path):
    # axis: codeRead exactly true finishes a session; anything else in an ending block does not
    repo, base, reviewed = reviewed_repo(tmp_path)
    _small(repo, {})
    head = repo.commit("fix")
    unfinished = dict(earlier_record(reviewed), status="not-reviewed")
    read = R.decide(repo.root, base, head, dict(unfinished, ending={"codeRead": True}), stored_risk=stored(PAYMENTS))
    assert read["read"] == "changed", read["why"]
    for record in (dict(unfinished, ending={"codeRead": False}),
                   dict(earlier_record(reviewed), ending={"codeRead": 1}),
                   dict(earlier_record(reviewed), ending={"codeRead": True}, abandoned=None),
                   unfinished):
        got = R.decide(repo.root, base, head, record, stored_risk=stored(PAYMENTS))
        assert got["read"] == "full", record
        assert got["why"][0].startswith(R.WHY_INCOMPLETE)


def test_stored_risk_is_used_and_the_live_file_is_not(tmp_path):
    # axis: the risk areas stored when the review started decide, whatever core.md says now
    repo, base, reviewed = reviewed_repo(tmp_path)
    repo.set_areas([CUSTOMER_DATA])
    _new_area(repo, {})
    head = repo.commit("charge")
    assert R.decide(repo.root, base, head, earlier_record(reviewed))["read"] == "changed"
    got = P.coming_back(context(repo, base, head), earlier_record(reviewed), stored(PAYMENTS))
    assert got["read"] == "full"
    assert any(line.startswith(R.WHY_NEW_AREA) for line in got["why"]), got["why"]


# --------------------------------------------------------------------------------------------
# seats
# --------------------------------------------------------------------------------------------

def test_seats_carry_the_tier_as_role():
    # axis: each seat names its tier as the role the dispatch accepts
    got = seats({"anthropic"}, looks=model("reviewer-deep"))
    assert got["why"] == []
    assert (got["looks"]["model"], got["looks"]["role"]) == (model("reviewer-deep"), "reviewer-deep")
    assert (got["checks"]["role"], got["checks"]["family"] != "anthropic") == ("reviewer", True)


@pytest.mark.parametrize("key,tier", [("looks", "reviewer-deep"), ("checks", "reviewer")], ids=["looks", "checks"])
def test_the_chosen_models_own_family_gives_way_to_another(key, tier):
    # axis: a chosen model never seats its own family's work
    got = seats({"openai"}, **{key: model(tier)})
    assert got[key]["family"] != "openai"
    assert got["why"] == ["model-is-a-maker"]


def test_a_helpers_family_is_a_maker_too():
    # axis: every family that wrote any part is kept off both seats
    got = seats({"anthropic", "openai"})
    assert {got["looks"]["family"], got["checks"]["family"]} == {"xai"}


def test_no_independent_reviewer_raises():
    # axis: a maker is never seated, even when nobody else is live
    with pytest.raises(P.PlanError) as err:
        seats({"anthropic"}, live=(["claude"], []))
    assert err.value.reason == "no-independent-reviewer"


def test_a_chosen_model_that_is_not_live_is_replaced():
    # axis: a chosen model whose vendor is not live is replaced and said so
    got = seats({"xai"}, looks=model("reviewer-deep"), live=(["claude"], []))
    assert got["looks"]["vendor"] == "claude"
    assert got["why"] == ["model-not-live"]


@pytest.mark.parametrize("makers", [set(), {""}, {"mystery"}, {"openai", None}],
                         ids=["empty", "blank", "unknown", "none"])
def test_unknown_makers_raise(makers):
    # axis: makers that cannot be named never read as nobody to exclude
    with pytest.raises(P.PlanError) as err:
        seats(makers)
    assert err.value.reason == "makers-unknown"


def test_an_unknown_review_model_raises():
    # axis: a named model no vendor lists for the tier is refused
    with pytest.raises(P.PlanError) as err:
        seats({"anthropic"}, checks="no-such-model")
    assert err.value.reason == "review-model-unknown"


def test_live_reviewers_are_probed_for_the_pinned_and_rotation_cells(monkeypatch):
    # axis: the liveness pass covers the chosen model and the cells that would replace it
    seen = {}

    def fake(engines, **kwargs):
        seen.update(kwargs, engines=engines)
        return ["claude", "codex"], [], {}, [], "probed", {}

    monkeypatch.setattr(preflight_probe, "review_cross_vendor_engines", lambda prefs: ["codex", "cursor"])
    monkeypatch.setattr(preflight_probe, "live_vendors_for_composition", fake)
    seats({"openai"}, looks=model("reviewer-deep", "cursor"), live=None)
    assert seen["engines"] == ["codex", "cursor"]
    pinned = model("reviewer-deep", "cursor")
    effort = model_registry.resolve_dispatch("reviewer-deep", "cursor", pinned, None)["effort"]
    assert [pinned, effort] in seen["needed_override"]["cursor"]
    assert seen["needed_override"]["codex"]
    assert seen["cache_path"] == liveness_cache.receipt_path(".")


# --------------------------------------------------------------------------------------------
# search_parts
# --------------------------------------------------------------------------------------------

def test_search_parts_hold_every_tracked_file_once(tmp_path):
    # axis: the head's tracked files are each searched by exactly one part
    repo = Repo(tmp_path)
    repo.write("users.py", numbered("users", 50))
    head = repo.commit("leg")
    parts = P.search_parts(repo.root, head, 2)
    assert len(parts) == 2
    assert sorted(f for part in parts for f in part) == ["README.md", "src/shared.py", "users.py"]
    with pytest.raises(P.PlanError) as err:
        P.search_parts(repo.root, "f" * 40, 2)
    assert err.value.reason == "no-file-list"
