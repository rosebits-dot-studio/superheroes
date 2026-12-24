"""The new review program's four answer kinds in the shared engine dispatch.

Grade cases drive the real grader `ED._grade_review_attempt` over a really opened review run; only
the engine's result file and event stream are staged.
"""
import hashlib
import json
import os
import sys
import time

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
for _p in (_HERE, _LIB):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from bite_support import _stamp_ended_from_native_result  # noqa: E402
from test_engine_dispatch import (  # noqa: E402
    ED,
    FakeRunner,
    _codex_event_stream,
    _codex_seat,
    _fake_build_view,
    _fed_prompt,
    _repo,
    _valid_prompt,
)
from test_engine_dispatch import _pin_temp_base_to_tmp_path  # noqa: E402,F401  autouse: keeps views and journals under tmp_path

ERC = ED.engine_result_channel
EA = ED.engine_adapter
KINDS = EA.LOOP_RESULT_KINDS
VACUOUS = EA.REVIEW_FORFEIT_VACUOUS
FORFEITED = ED.dispatch_outcome.REASON_FORFEITED

_FINDING = {"severity": "Minor", "title": "off by one", "file": "users.py", "line": 3,
            "situation": "a last page", "effect": "one row is lost", "proof": "read users.py",
            "fix": "use <="}

FULL = {
    "look": {"findings": [_FINDING], "notRead": [], "tests": None,
             "missingTest": None, "needsProof": None},
    "findings-check": {
        "findings": [dict(_FINDING, sure=True, places=["users.py"], security="no", choice=False,
                          kind="bounds", search="range(", repeats=None, **{"from": ["f1"]})],
        "dropped": [{"id": "f2", "why": "the guard holds", "security": "no"}]},
    "fixes-check": {
        "settled": [{"id": "f1", "settled": True, "why": "the loop is bounded", "severityNow": None,
                     "tried": None, "wouldFail": None}],
        "unasked": [], "findings": [dict(_FINDING, security="test or comment only")]},
    "search": {"hits": [{"file": "users.py", "line": 3, "what": "the same loop"}]},
}

EMPTY = {
    "look": dict(FULL["look"], findings=[], notRead=["users.py"]),
    "findings-check": {"findings": [], "dropped": []},
    "fixes-check": {"settled": [], "unasked": ["a change nobody asked for"], "findings": []},
    "search": {"hits": []},
}


def _branch(kind, payload=None):
    return {"resultKind": kind, kind: FULL[kind] if payload is None else payload}


def _open_run(tmp_path, run_dir, kind, may_omit=None):
    """Open a real review run (no process spawned) expecting `kind`, or no kind when None."""
    repo_root = os.path.realpath(_repo(tmp_path))
    view = _fake_build_view(tmp_path)(repo_root)
    cwd = os.path.realpath(view["path"])
    seat = _codex_seat()
    built = EA.build_argv_result(seat, "review", {"model": "sonnet", "cwd": cwd})
    prompt_path = _valid_prompt(tmp_path)
    with open(prompt_path, encoding="utf-8") as fh:
        base = fh.read()
    os.makedirs(run_dir, exist_ok=True)
    progress_path = os.path.join(run_dir, "progress.jsonl")
    resolved_inputs = ED._build_resolved_inputs(
        seat=seat, role_kind="review", repo_root=repo_root, run_dir_real=run_dir,
        run_dir_source="caller", staged_prompt_path=os.path.join(run_dir, ED.PROMPT_NAME),
        timeout=ED.RETRY_MIN_TIMEOUT, timeout_source="default",
        retry_timeout=ED.RETRY_MIN_TIMEOUT, retry_timeout_source="default",
        max_wait=None, max_wait_source="default", preflight_timeout=None,
        preflight_timeout_source="declared-none", mode="review", mode_source="default",
        expected_result_kind=kind,
        expected_result_kind_source="caller" if kind else "declared-none",
        base_sha=None, base_sha_source="declared-none", diff_base=None,
        diff_base_source="declared-none", progress_path=progress_path,
        progress_path_source="resolved", engine_model_opts={"cwd": cwd}, nothing_to_group=False,
    )
    ok, detail = ED._open_review_run(
        run_dir, engine="codex", argv=built["argv"], cwd=cwd,
        timeout=ED.RETRY_MIN_TIMEOUT, retry_timeout=ED.RETRY_MIN_TIMEOUT,
        prompt_path=prompt_path, view_path=view["path"], view_meta=view,
        fed_prompt=_fed_prompt(base, view_meta=view), order_id="test-order",
        progress_path=progress_path, repo_root=repo_root, resolved_inputs=resolved_inputs,
        expected_result_kind=kind, echo_nonce="nonce-loop", may_omit=may_omit,
    )
    assert ok, detail


def _grade(tmp_path, run_kind, branch, *, tool_calls=1, run_name="run", schema_edit=None, may_omit=None):
    """Stage `branch` as attempt 1's result with `tool_calls` completed tool calls (None: no
    tool-call channel) and grade it for real. Returns (grade, run_dir)."""
    run_dir = str(tmp_path / run_name)
    _open_run(tmp_path, run_dir, run_kind, may_omit)
    stdout = "done" if tool_calls is None else _codex_event_stream("done", action_items=tool_calls)
    for name, text in (("attempt-1.stdout", stdout), ("attempt-1.stderr", "")):
        with open(os.path.join(run_dir, name), "w", encoding="utf-8") as fh:
            fh.write(text)
    with open(ED._native_result_path(run_dir, 1), "w", encoding="utf-8") as fh:
        json.dump({"result": branch}, fh)
    ED._journal_append(run_dir, {"kind": "attempt-started", "attempt": 1, "childPid": 1,
                                 "at": time.time()})
    ended = _stamp_ended_from_native_result(run_dir, {
        "exit": 0, "timedOut": False, "signal": None, "refusal": None, "at": time.time(),
        "wallSeconds": 1.0, "stdoutBytes": len(stdout),
    })
    ED._journal_append(run_dir, {"kind": "attempt-ended", "attempt": 1, **ended})
    if schema_edit:
        path = _state(run_dir)["opened"]["nativeSchemaPath"]
        with open(path, encoding="utf-8") as fh:
            schema = json.load(fh)
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(schema_edit(schema), fh)
    return ED._grade_review_attempt(run_dir, _state(run_dir), 1), run_dir


def _state(run_dir):
    records, _ = ED._journal_read(run_dir)
    return ED._journal_state(records)


@pytest.mark.parametrize("kind", KINDS)
def test_a1_every_loop_schema_is_strict_and_holds_only_its_own_payload(kind):
    # axis: a kind's schema passes the far side's strict mode and names one kind, one payload (A1)
    schema = ERC.declared_schema("codex", ERC.RUN_KIND_REVIEW, kind)
    ERC.assert_strict_mode_valid(schema)
    branch = schema["properties"]["result"]
    assert branch["required"] == ["resultKind", kind]
    assert branch["properties"]["resultKind"]["enum"] == [kind]
    assert ERC.validate(schema, {"result": _branch(kind)}) == (True, "")
    assert ERC.prechange_review_schema("codex", ERC.RUN_KIND_REVIEW, kind) is None


_SCHEMA_SHA = {
    None: "5a2490b6bb0f181a9fc408a857d2b46fcd2eccea00b638de4b7a2ceb43f33ee7",
    "findings": "84b3c36176265451d5119a7e23a246261ef5e819ed85ea85911407f1f61b4f94",
    "verdicts": "2b21e46c2debf54d2f3f1b2bbc44dac2f712e275954bc31c4b19c8a73a9d6c12",
    "grouping": "b6a68801d32c87aba911498c37ad4a2720a2c035daace8498209b0ff9d4dd542",
    "ruling": "09a0d1216a51a9e3bd1ef374e3729cc4f022265d6d8a863055af65154dca542e",
}
_CONTRACT_SHA = {
    ("codex", "argv"): {
        None: "abb18808da5d1e8350176fd91ed32f9642cafc479c98daec69e2f0e91b835f06",
        "findings": "d11daa454d19176bc8c9660f3c0618cbb6d1f21eed393d4f8206eafa0480f398",
        "verdicts": "26989c60df625258714140dcff63993d12c72648a1826278de84ddebfa139e2f",
        "grouping": "86fcbfcf3f51162489d1b6b6b6ec7a1408d51422c964000fd7d3fcd6f90f2d29",
        "ruling": "00a20756167b7b26d07768eff7e5ce83a48c32535e0c9506679e389e4a5998d1",
    },
    ("cursor", "prompt"): {
        None: "79feb73fef6cc63b4f722b0e37714ea5bb8fe5bab732a20e1f04c7d49334f92b",
        "findings": "b1b5ec78a6a8780c9882c524aeda7b438313ea814cf38508432d210b9650bf4c",
        "verdicts": "ac400e6d3232ff38df452e0d970cf2036bff1f6ade0f48cbc7bfa014ce47f4f1",
        "grouping": "1e0ebecad51badf0d60f159042a4605c689e9c9e44da33b9e1872c3a983579a9",
        "ruling": "546445b54c82101fe4d98bbc768cd2eb1afd12b8d82dd3772292522495c13847",
    },
    ("claude", "stdout"): {
        None: "b98d80a95fa4edc3ca51ea084568d02f68aabc173e5b3ff45acadbe38777b974",
        "findings": "5d3e1991a819f19e7a615664c48ce72feea7d5ca4c0d96f8ce1b4c877f78a774",
        "verdicts": "09e20b25f58ae3d8b50c8f6cf6744a657ce2b7152e71210859ece5fecef57d8b",
        "grouping": "f77ad698f862e9879834ff4a8c5bcc4c2e53c4b4a4ca9bee187015a7c9075b67",
        "ruling": "612fd92c4f41412fb5c9c9820cb24984535ea033be8c10aa0f0474252a1944b6",
    },
}


def _sha(text):
    return hashlib.sha256(text.encode()).hexdigest()


def test_a2_todays_schemas_and_contracts_are_byte_identical():
    # axis: a run with one of today's kinds, or none, declares and is prompted exactly as before (A2)
    for (engine, delivery), pinned in _CONTRACT_SHA.items():
        for kind, contract_sha in pinned.items():
            schema = ERC.declared_schema(engine, ERC.RUN_KIND_REVIEW, kind)
            assert _sha(json.dumps(schema, sort_keys=True)) == _SCHEMA_SHA[kind], (engine, kind)
            text = ERC.review_result_contract_from_schema(schema, delivery=delivery)
            assert _sha(text) == contract_sha, (delivery, kind)


@pytest.mark.parametrize("tool_calls", [None, 0, 1])
@pytest.mark.parametrize("kind", KINDS)
def test_a3_an_empty_answer_needs_a_seen_tool_call(tmp_path, kind, tool_calls):
    # axis: the engagement floor — an empty answer is ok only from a seat seen using a tool (A3)
    grade, _ = _grade(tmp_path, kind, _branch(kind, EMPTY[kind]), tool_calls=tool_calls)
    if tool_calls:
        assert grade.get("ok") is True and grade[kind] == EMPTY[kind], grade
        assert grade["engagement"]["read"] == "engaged"
    else:
        assert grade.get("forfeit") is True and grade["reason"] == VACUOUS, grade


@pytest.mark.parametrize("kind, name", [
    ("look", "findings"), ("findings-check", "findings"), ("findings-check", "dropped"),
    ("fixes-check", "settled"), ("fixes-check", "findings"), ("search", "hits")])
def test_a11_listed_items_are_themselves_evidence_of_acting(tmp_path, kind, name):
    # axis: each list of objects, filled alone, grades ok with no tool-call channel, as today's payloads do (A11)
    payload = dict(EMPTY[kind], **{name: FULL[kind][name]})
    grade, _ = _grade(tmp_path, kind, _branch(kind, payload), tool_calls=None)
    assert grade.get("ok") is True, grade
    assert grade["resultKind"] == kind and grade[kind] == payload
    assert grade["engagement"]["read"] == "engaged"


@pytest.mark.parametrize("run_kind", ["findings", None], ids=["findings", "no-kind"])
def test_a4_a_loop_answer_is_refused_by_a_run_of_todays_kinds(tmp_path, run_kind):
    # axis: a run opened with an old kind, or none, never admits a new kind's answer (A4)
    for kind in KINDS:
        grade, _ = _grade(tmp_path, run_kind, _branch(kind), run_name=kind)
        assert grade.get("forfeit") is True, (kind, grade)
        assert grade["detail"] == "native-result-schema-invalid", (kind, grade)


@pytest.mark.parametrize("answer", [_branch("search"), {"resultKind": "grouping", "grouping": []}],
                         ids=["another-loop-kind", "a-todays-kind"])
def test_a5_another_kinds_answer_is_a_mismatch_in_a_loop_run(tmp_path, answer):
    # axis: a run opened with a new kind names a different kind's answer as the mismatch it is (A5)
    grade, _ = _grade(tmp_path, "look", answer)
    assert grade.get("forfeit") is True, grade
    assert grade["detail"] == ED.RESULT_KIND_MISMATCH_DETAIL, grade


@pytest.mark.parametrize("branch", [
    {"look": FULL["look"]},
    {"resultKind": "look", "look": None},
    {"resultKind": "look", "look": []},
    _branch("look", {k: v for k, v in FULL["look"].items() if k != "notRead"}),
    _branch("look", dict(FULL["look"], extra="x")),
    _branch("look", dict(FULL["look"], findings=[dict(_FINDING, severity="Blocker")])),
    _branch("look", dict(FULL["look"], old=[])),
], ids=["no-kind", "null", "list", "missing-field", "extra-field", "bad-enum", "removed-field"])
def test_a_malformed_loop_answer_is_a_plain_forfeit(tmp_path, branch):
    # axis: every malformed shape ends as a forfeit, never an exception or an ok
    grade, _ = _grade(tmp_path, "look", branch)
    assert grade.get("forfeit") is True and grade["reason"] == FORFEITED, grade
    assert grade["detail"] == "native-result-schema-invalid", grade


def test_a_saved_schema_that_differs_is_unreadable(tmp_path):
    # axis: the saved schema of a new kind must equal the declared one
    def edit(schema):
        schema["properties"]["result"]["required"] = ["resultKind"]
        return schema

    grade, _ = _grade(tmp_path, "look", _branch("look"), schema_edit=edit)
    assert grade.get("forfeit") is True and grade["detail"] == "native-schema-unreadable", grade


@pytest.mark.parametrize("kind, payload", [
    ("look", dict(FULL["look"], findings=[dict(_FINDING, title="...")])),
    ("findings-check", {"findings": [], "dropped": [{"id": " ", "why": "x", "security": "no"}]}),
    ("findings-check", {"findings": [], "dropped": [{"id": "f1", "why": "...", "security": "no"}]}),
    ("search", {"hits": [{"file": "users.py", "line": 1, "what": ""}]}),
], ids=["title", "id", "why", "what"])
def test_a6_an_echoed_example_is_no_answer(tmp_path, kind, payload):
    # axis: a blank or dots-only naming field forfeits, even from a seat seen acting (A6)
    grade, _ = _grade(tmp_path, kind, _branch(kind, payload))
    assert grade.get("forfeit") is True and grade["detail"] == "native-result-malformed", grade


def test_a7_the_parser_scrubs_free_text_and_leaves_files_and_enums():
    # axis: every free-text string of a loop payload, however nested, is scrubbed at the parser (A7)
    secret = "sk-" + "a" * 48
    payload = dict(FULL["look"], notRead=[secret], findings=[dict(_FINDING, title=secret)],
                   tests=[{"file": secret, "catches": secret}], needsProof=[secret])
    out = EA.parse_loop_answer("look", _branch("look", payload))["look"]
    assert out["tests"][0].pop("file") == secret  # a `file` is a path, left alone
    assert secret not in json.dumps(out)
    assert out["findings"][0]["severity"] == "Minor" and out["findings"][0]["file"] == "users.py"


def test_a8_the_result_digest_covers_the_loop_payload(tmp_path):
    # axis: the digest the review record compares covers each field of a look's payload, changed alone (A8)
    changes = [{}, {"findings": [dict(_FINDING, title="lost row")]}, {"notRead": ["users.py"]},
               {"tests": [{"file": "test_users.py", "catches": "a lost last page"}]},
               {"missingTest": "a last-page test"}, {"needsProof": ["a rule"]}]
    digests = []
    for i, change in enumerate(changes):
        payload = dict(FULL["look"], **change)
        _, run_dir = _grade(tmp_path, "look", _branch("look", payload), run_name="run-%d" % i)
        parsed = ED._parse_review_attempt(run_dir, _state(run_dir), 1)
        digest, kind = ED._result_digest_and_kind_from_parse(parsed)
        assert kind == "look" and digest, parsed
        digests.append(digest)
    assert len(set(digests)) == len(changes), digests


def _dispatch(tmp_path, run_dir, **kw):
    """One real `dispatch_review` of a `look` run; only the engine process and the view are fakes."""
    base = _fake_build_view(tmp_path)
    seen = []

    def build_view(repo, **view_kw):
        seen.append(view_kw)
        return base(repo, **{k: view_kw[k] for k in ("diff_base", "pr_body_path", "session_dir")})

    def respond(argv, prompt_bytes, timeout, progress_cb, cwd):
        with open(argv[argv.index("-o") + 1], "w", encoding="utf-8") as fh:
            json.dump({"result": _branch("look")}, fh)
        return _codex_event_stream("done", action_items=1), False, 0, ""

    runner = FakeRunner([respond])
    out = ED.dispatch_review(
        seat=_codex_seat(), prompt_path=_valid_prompt(tmp_path), repo_root=_repo(tmp_path),
        run_engine=runner, build_view=build_view, run_dir=run_dir, order_id="order-loop",
        expected_result_kind="look", **kw)
    return out, seen, runner


def test_a9_the_view_arguments_reach_build_view_only_when_given(tmp_path):
    # axis: `named_commits` and `extra_files` are passed to the view builder exactly when given (A9)
    given_dir = str(tmp_path / "given")
    out, seen, runner = _dispatch(tmp_path, given_dir, named_commits={"fix": "abc"},
                                  extra_files={"notes.md": "text"})
    assert seen[0]["named_commits"] == {"fix": "abc"}
    assert seen[0]["extra_files"] == {"notes.md": "text"}
    assert out["ok"] is True and out["resultKind"] == "look" and out["look"] == FULL["look"], out
    assert _state(given_dir)["opened"]["expectedResultKind"] == "look"
    contract = ERC.review_result_contract_from_schema(
        ERC.declared_schema("codex", ERC.RUN_KIND_REVIEW, "look"),
        delivery=ERC.RESULT_DELIVERY_ARGV)
    assert contract in runner.calls[0]["prompt_bytes"].decode()
    record, err = ED.run_execution_record(given_dir)
    assert err is None and record["resultKind"] == "look" and record["resultDigest"], (record, err)

    _, seen, _ = _dispatch(tmp_path, str(tmp_path / "plain"))
    assert "named_commits" not in seen[0] and "extra_files" not in seen[0]


@pytest.mark.parametrize("delivery", ["argv", "prompt", "stdout"])
@pytest.mark.parametrize("kind", KINDS)
def test_a10_a_loop_contract_asks_only_for_its_own_answer(kind, delivery):
    # axis: a new kind's contract text names its payload key and none of today's fields (A10)
    schema = ERC.declared_schema("codex", ERC.RUN_KIND_REVIEW, kind)
    text = ERC.review_result_contract_from_schema(schema, delivery=delivery)
    assert "under `%s`" % kind in text
    assert "investigated" not in text and "readParts" not in text


def test_a12_the_views_extra_files_are_generated_artifacts():
    # axis: a file the runner staged into the view never counts as something the seat investigated (A12)
    meta = {"diffPath": "a.diff", "extraFiles": ["notes.md", "", None]}
    assert ED._generated_artifacts_from_view_meta(meta) == ("a.diff", "notes.md")
    assert ED._generated_artifacts_from_view_meta({"extraFiles": None}) == ()
