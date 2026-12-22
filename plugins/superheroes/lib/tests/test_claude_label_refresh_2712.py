"""#2712: the Claude labels name the served models, and an old label answers with its replacement.

Invariant: every Claude label the registry hands out names the model its alias serves today. An old
label is never registered and never translated: every path that refuses one says which label replaces
it. Records already written under an old label still read as they did.

The registry's own values are pinned as literals once, in the two pin tests at the end. Every other
test here reads the pairs from the registry, because it checks what another module does with them.
The refusal text is a literal: it is what a caller reads.
"""
import copy
import json
import os

import pytest

import dispatch_guard as DG
import engine_adapter as EA
import engine_dispatch as ED
import engine_pref
import model_registry as MR
import review_record as rr
import seat_bundle as SB
import seat_map as SM

_EVERY_OLD_LABEL = [
    pytest.param(old, new, id=old) for old, new in MR._RETIRED_MODELS["claude"].items()]
_RETIRED = [pytest.param(vendor, old, new, id=old)
            for vendor, renames in MR._RETIRED_MODELS.items() for old, new in renames.items()]
_SONNET_LABEL = MR.parse_dispatch_token("claude", "sonnet")[0]
_HEAD = "a" * 40
_NONCE = "ab" * 16


def _reason(old, new):
    return "model-retired: %s is retired; use %s" % (old, new)


def _seat(vendor, model, effort="high", role="reviewer"):
    return {"vendor": vendor, "model": model, "effort": effort, "role": role}


@pytest.fixture(autouse=True)
def _private_dispatch_roots(tmp_path, monkeypatch):
    base = str(tmp_path / "temp-base")
    os.makedirs(base, exist_ok=True)
    monkeypatch.setattr(ED.tempfile, "gettempdir", lambda: base)
    monkeypatch.setenv("SUPERHEROES_DISPATCH_JOURNAL_ROOT", str(tmp_path / "journals"))


def _never_run(*_args, **_kwargs):
    raise AssertionError("no engine may run for a refused seat")


def _snapshot(vendor, model, effort="high", role="reviewer"):
    return {"engine": vendor, "engineModel": model, "model": model, "effort": effort, "role": role}


def _journal(tmp_path, vendor, model, *extra, **opened_over):
    """A run directory whose run-opened record journals `model`, plus any `extra` records."""
    run_dir = str(tmp_path / "run")
    os.makedirs(run_dir, exist_ok=True)
    prompt = os.path.join(run_dir, "prompt.txt")
    with open(prompt, "w", encoding="utf-8") as fh:
        fh.write("Review this.\n")
    opened = {
        "kind": "run-opened", "runKind": ED.RUN_KIND_REVIEW, "engine": vendor,
        "roleKind": ED.RUN_KIND_REVIEW, "orderId": "order-2712", "mode": "review",
        "argv": [vendor], "cwd": str(tmp_path), "timeout": ED.RETRY_MIN_TIMEOUT,
        "retryTimeout": ED.RETRY_MIN_TIMEOUT, "promptPath": prompt, "echoNonce": _NONCE,
        "resolvedInputs": _snapshot(vendor, model), "at": 1.0,
    }
    opened.update(opened_over)
    for record in (opened,) + extra:
        assert ED._journal_append(run_dir, record)
    return run_dir


def _attempt(exit_code):
    return (
        {"kind": "attempt-started", "attempt": 1, "childPid": 1, "at": 2.0},
        {"kind": "attempt-ended", "attempt": 1, "exit": exit_code, "timedOut": False,
         "signal": None, "refusal": None, "at": 3.0},
    )


# --- the refusals -------------------------------------------------------------------------------


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_a_stored_project_pin_naming_a_retired_label_names_the_replacement(vendor, old, new):
    # axis: E1/E8 — the stored-pin check covers every vendor and keeps no pin for a retired label
    got = engine_pref.normalize_seat_pin_map({"code-reviewer": {"vendor": vendor, "model": old}})
    assert got == {"pins": {}, "invalid": {"code-reviewer": _reason(old, new)}}


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_a_pins_override_naming_a_retired_label_is_dropped_by_name(vendor, old, new):
    # axis: E2/E8 — the override chokepoint drops the pin and its error names the replacement
    got = SM.normalize_pins({"code-reviewer": {"vendor": vendor, "model": old}})
    assert got == ({}, ["pins-invalid:code-reviewer: %s" % _reason(old, new)])


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_compose_and_build_say_which_label_replaces_a_retired_pin(capsys, vendor, old, new):
    # axis: E2/E8 — `compose --pins` refuses by name and a library `build` records the same degradation
    pins = {"code-reviewer": {"vendor": vendor, "model": old}}
    token = "pins-invalid:code-reviewer: %s" % _reason(old, new)
    rc = SM.main(["x", "compose", "--live-vendors", "claude,codex,cursor", "--pins", json.dumps(pins)])
    captured = capsys.readouterr()
    assert (rc, captured.out, captured.err.strip()) == (1, "", token)
    built = SM.build(SM.PANEL_ROSTER, ("claude", "codex", "cursor"), "xai", 0, pins=pins)
    assert {"constraint": "pin", "reason": token} in built["degradations"]
    assert built["seats"]["code-reviewer"]["source"] != "pinned"


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_a_callers_explicit_seat_naming_a_retired_label_names_the_replacement(capsys, vendor, old, new):
    # axis: E3/E8 — resolve_entry and `dispatch_guard.py check --seat` carry the registry's reason
    resolved = SB.resolve_entry(_seat(vendor, old), verb="guard-check")
    assert resolved["ok"] is False and resolved["entryReason"] == "allowlist-refused"
    assert resolved["detail"].startswith(_reason(old, new) + " — ")
    assert DG.main(["check", "--seat", json.dumps(_seat(vendor, old))]) != 0
    out = json.loads(capsys.readouterr().out)
    assert out["ok"] is False and out["reason"] == resolved["detail"]


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_a_current_seat_continuing_a_run_journaled_under_a_retired_label_names_it(
        tmp_path, vendor, old, new):
    # axis: E4/E8 — the continuation still refuses, and its detail says which label replaces the old one
    run_dir = _journal(tmp_path, vendor, old)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").write_text("gitdir: /fake/worktree\n", encoding="utf-8")
    # A reviewer seat can name no haiku or fable model, so those two runs are continued with its default.
    allowed = {model for model, _effort in MR.allowlist("reviewer", vendor)}
    current = new if new in allowed else MR.matrix_config("reviewer", vendor)[0]
    res = ED.dispatch_review(
        seat=_seat(vendor, current), prompt_path=os.path.join(run_dir, "prompt.txt"),
        repo_root=str(repo), run_engine=_never_run, run_dir=run_dir, max_wait=0,
        order_id="order-2712",
    )
    assert res["detail"] == "run-dir-seat-mismatch: %s" % _reason(old, new)
    assert res["ok"] is False and res["attempts"] == 0


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_continuation_never_compares_a_retired_label_equal_to_its_replacement(vendor, old, new):
    # axis: E4/E8 — no translation at continuation: the replacement is still a different seat
    opened = {"resolvedInputs": _snapshot(vendor, old)}
    got = ED._continuation_seat_mismatch(opened, _seat(vendor, new))
    assert got == "run-dir-seat-mismatch: %s" % _reason(old, new)


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_a_retry_from_a_journal_holding_a_retired_label_is_refused_at_the_spawn_gate(
        tmp_path, vendor, old, new):
    # axis: E5/E8 — the retry's spawn gate refuses the journaled seat and names the replacement
    run_dir = _journal(tmp_path, vendor, old, *_attempt(1))
    records, _ = ED._journal_read(run_dir)
    ok, detail = ED._spawn_attempt(run_dir, ED._journal_state(records), 2, run_engine=_never_run)
    assert ok is False
    assert detail.startswith(_reason(old, new) + " — ")


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_the_adapter_refuses_a_retired_label_and_names_the_replacement(vendor, old, new):
    # axis: E6/E8 — the existing refusal token, with the retired reason as its detail
    res = EA.build_argv_result(_seat(vendor, old), "review", {})
    assert res == {"argv": [], "reason": "unregistered-engine-model", "detail": _reason(old, new)}


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_the_build_argv_cli_answer_carries_the_replacement(capsys, vendor, old, new):
    # axis: E6/E8 — the CLI's answer carries the retired text
    rc = EA.main(["build-argv", "--seat", json.dumps(_seat(vendor, old)),
                  "--run-kind", "review", "--cwd", os.getcwd()])
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert rc != 0 and out["ok"] is False
    assert out["seat_detail"].startswith(_reason(old, new))


@pytest.mark.parametrize("vendor, old, new", _RETIRED)
def test_the_spawn_argv_join_names_the_replacement(vendor, old, new):
    # axis: join — the spawn argv reconstruction keeps the adapter's retired detail
    opened = {"runKind": ED.RUN_KIND_REVIEW, "resolvedInputs": _snapshot(vendor, old)}
    argv, err = ED._canonical_spawn_argv(opened)
    assert argv is None
    assert err == "engine-config:unregistered-engine-model: %s" % _reason(old, new)


def _pass_entry_with(monkeypatch, model):
    """Entry resolution refuses a retired label first, so hand the open a resolved seat naming one."""
    real = SB.resolve_entry

    def resolve(seat_raw, **kwargs):
        return dict(real(seat_raw, **kwargs), model=model)

    monkeypatch.setattr(ED.seat_bundle, "resolve_entry", resolve)


@pytest.mark.parametrize("old, new", _EVERY_OLD_LABEL)
def test_the_review_open_join_names_the_replacement(tmp_path, monkeypatch, old, new):
    # axis: join — the review open keeps the adapter's retired detail
    _pass_entry_with(monkeypatch, old)
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / ".git").write_text("gitdir: /fake/worktree\n", encoding="utf-8")
    view = tmp_path / "view"
    view.mkdir()
    prompt = tmp_path / "prompt.txt"
    prompt.write_text("Review this.\n", encoding="utf-8")

    def build_view(repo_real, **_kwargs):
        return {"path": str(view), "headSha": _HEAD, "stripped": [], "strippedCount": 0,
                "sourceDirty": False, "strategy": "git-archive-export",
                "buildSeconds": 0.01, "bytes": 1, "fileCount": 1}

    res = ED.dispatch_review(
        seat=_seat("claude", _SONNET_LABEL), prompt_path=str(prompt), repo_root=str(repo),
        run_engine=_never_run, build_view=build_view, run_dir=str(tmp_path / "run"), max_wait=0,
    )
    assert res["detail"] == "engine-config:unregistered-engine-model: %s" % _reason(old, new)


@pytest.mark.parametrize("old, new", _EVERY_OLD_LABEL)
def test_the_write_open_join_names_the_replacement(tmp_path, monkeypatch, old, new):
    # axis: join — the write open keeps the adapter's retired detail
    _pass_entry_with(monkeypatch, old)
    sandbox = {"writeRoots": ["/work/wt"], "denyWrite": ["/work/main/.git/hooks"], "uvCacheDir": None}
    monkeypatch.setattr(ED, "_resolve_claude_write_sandbox", lambda *a, **k: (sandbox, None))
    main = str(tmp_path / "main")
    os.makedirs(main)
    wt = str(tmp_path / "wt")

    def git(*args):
        ED.subprocess.run(
            ["git", "-C", main, "-c", "user.name=t", "-c", "user.email=t@invalid",
             "-c", "commit.gpgsign=false", *args], check=True, capture_output=True, timeout=60)

    git("init", "-q")
    git("commit", "-q", "--allow-empty", "-m", "init")
    git("worktree", "add", "-q", wt)
    prompt = tmp_path / "prompt.txt"
    prompt.write_text("Build this.\n", encoding="utf-8")
    res = ED.dispatch_write(
        seat=_seat("claude", _SONNET_LABEL, role="implementer"), prompt_path=str(prompt), cwd=wt,
        run_dir=str(tmp_path / "run"), order_id="order-2712", run_engine=_never_run, max_wait=0,
    )
    assert res["detail"] == "engine-config:unregistered-engine-model: %s" % _reason(old, new)


def test_an_unknown_label_that_is_not_retired_answers_as_before(tmp_path, capsys):
    # axis: E7 — no retirement text for a label the registry never knew
    pin = {"vendor": "claude", "model": "sonnet-9.9"}
    assert engine_pref.normalize_seat_pin_map({"code-reviewer": dict(pin)}) == {
        "pins": {"code-reviewer": pin}, "invalid": {}}
    assert SM.normalize_pins({"code-reviewer": dict(pin)}) == ({"code-reviewer": pin}, [])
    seat = _seat("claude", "sonnet-9.9")
    resolved = SB.resolve_entry(seat, verb="guard-check")
    assert resolved["detail"].startswith("model 'sonnet-9.9' is not on the reviewer/claude allowlist")
    assert "retired" not in resolved["detail"]
    res = EA.build_argv_result(seat, "review", {})
    assert res == {"argv": [], "reason": "unregistered-engine-model",
                   "detail": EA._registered_engine_models_detail("claude")}
    opened = {"runKind": ED.RUN_KIND_REVIEW, "resolvedInputs": _snapshot("claude", "sonnet-9.9")}
    assert ED._canonical_spawn_argv(opened) == (None, "engine-config:unregistered-engine-model")
    assert ED._continuation_seat_mismatch(opened, _seat("claude", _SONNET_LABEL)) == "run-dir-seat-mismatch"


def test_a_retired_name_under_another_vendor_is_not_a_retirement_answer():
    # axis: E9 — retirement is per vendor: codex never retired sonnet-5.5
    pin = {"vendor": "codex", "model": "sonnet-5.5"}
    assert engine_pref.normalize_seat_pin_map({"code-reviewer": dict(pin)}) == {
        "pins": {"code-reviewer": pin}, "invalid": {}}
    assert SM.normalize_pins({"code-reviewer": dict(pin)}) == ({"code-reviewer": pin}, [])
    seat = _seat("codex", "sonnet-5.5")
    resolved = SB.resolve_entry(seat, verb="guard-check")
    assert resolved["ok"] is False and "retired" not in resolved["detail"]
    res = EA.build_argv_result(seat, "review", {})
    assert res == {"argv": [], "reason": "unregistered-engine-model",
                   "detail": EA._registered_engine_models_detail("codex")}
    assert MR.model_family("codex", "sonnet-5.5") is None


# --- records written under old labels still read ------------------------------------------------


class _Readers:
    """The review record's injected readers over one engine run record."""

    def __init__(self, run):
        self.run = run

    def readers(self):
        return {
            "pr_meta": lambda pr, repo: {"head": _HEAD, "body": "", "issues": []},
            "issue_body": lambda n, repo: None,
            "check_data": lambda sha, repo: None,
            "ci_workflow": lambda root: ("absent", None),
            "lane_marker": lambda root: None,
            "engine_run": lambda run_dir: (copy.deepcopy(self.run), None),
            "repo_name": lambda root: "o/r",
            "list_comments": lambda pr, repo: [],
            "create_comment": lambda pr, repo, body: None,
            "changed_paths": lambda pr, repo: ["README.md"],
        }


def _reviewer_row(vendor, row_model, run_model):
    run = {"source": vendor, "engineModel": run_model, "viewHeadSha": _HEAD, "graded": True,
           "runKind": "review",
           "observation": {"tokens": 100, "wallSeconds": 120, "read": "engaged"}}
    account = {
        "schema": "review-account/1", "pr": 7, "sessionId": "s1", "lane": "full", "laneReason": "big",
        "finalCommit": _HEAD, "ci": "green", "findings": [], "rawFindingsFiles": [],
        "rounds": {"count": 1, "cap": 3, "stoppedAtCap": False}, "goAheads": [],
        "checked": ["read the diff"], "makers": [{"family": "someone-else"}],
        "reviewers": [{"name": "code-reviewer", "vendor": vendor, "model": row_model,
                       "planned": True, "ran": True, "runDir": "/run/code-reviewer"}],
    }
    return rr.build_record(account, _Readers(run).readers())["reviewers"][0]


@pytest.mark.parametrize("old, new", _EVERY_OLD_LABEL)
def test_a_row_and_a_run_both_under_an_old_label_are_credited(old, new):
    # axis: preservation — a record written under an old label reads as it did, label unchanged
    row = _reviewer_row("claude", old, old)
    assert (row["ran"], row["model"], row["family"]) == ("engine-record", old, "anthropic")
    assert "runNote" not in row


@pytest.mark.parametrize("token, old", [
    pytest.param("haiku", "haiku-4.5", id="haiku-4.5"),
    pytest.param("sonnet", "sonnet-5.5", id="sonnet-5.5"),
    pytest.param("opus", "opus-5.5", id="opus-5.5"),
    pytest.param("fable", "fable-5.1", id="fable-5.1"),
])
def test_an_alias_row_over_a_run_under_an_old_label_is_credited(token, old):
    # axis: the run-identity check — a dispatch-token row still names a run recorded before the rename
    row = _reviewer_row("claude", token, old)
    assert (row["ran"], row["model"], row["family"]) == ("engine-record", token, "anthropic")
    assert "runNote" not in row


@pytest.mark.parametrize("token, old", [
    pytest.param("opus", "sonnet-5.5", id="opus-over-sonnet"),
    pytest.param("sonnet", "opus-5.5", id="sonnet-over-opus"),
])
def test_an_alias_row_never_names_another_tiers_run_under_an_old_label(token, old):
    # axis: the run-identity check — the exception admits only the replacement's own dispatch token
    row = _reviewer_row("claude", token, old)
    assert row["ran"] == "not-run"
    assert row["runNote"] == "the run record names a different reviewer than the account row"
    assert "observation" not in row


@pytest.mark.parametrize("vendor, row_model, run_model", [
    pytest.param("claude", _SONNET_LABEL, "sonnet-5.5", id="claude-concrete"),
    pytest.param("codex", "gpt-6.2-sol", "gpt-5.6-terra", id="codex-concrete"),
])
def test_a_concrete_label_never_names_a_run_under_the_label_it_replaced(vendor, row_model, run_model):
    # axis: the run-identity check stays exact between two concrete labels
    row = _reviewer_row(vendor, row_model, run_model)
    assert row["ran"] == "not-run"
    assert row["runNote"] == "the run record names a different reviewer than the account row"


@pytest.mark.parametrize("old, new", _EVERY_OLD_LABEL)
def test_an_old_label_keeps_its_model_family(old, new):
    # axis: model_family answers a retired label with its replacement's family, and keeps it unregistered
    assert MR.model_family("claude", old) == "anthropic"
    assert MR.is_registered("claude", old) is False


@pytest.mark.parametrize("old, new", _EVERY_OLD_LABEL)
def test_an_old_label_keeps_its_host_family(old, new):
    # axis: host_family answers a retired label, bracket suffix included
    assert MR.host_family(old) == "anthropic"
    assert MR.host_family(old + "[1m]") == "anthropic"


def test_a_run_journaled_under_an_old_label_reads_back(tmp_path):
    # axis: preservation — the runner's record of an old run names the label it journaled
    run_dir = _journal(tmp_path, "claude", "sonnet-5.5", *_attempt(0))
    record, err = ED.run_execution_record(run_dir)
    assert err is None
    assert (record["source"], record["engineModel"], record["model"]) == (
        "claude", "sonnet-5.5", "sonnet-5.5")


# --- the defaults and the stamp -----------------------------------------------------------------

# (dispatch token, effort) per role and per ladder rung, as the released registry (0.54.0) had them.
_RELEASED_CLAUDE_CELLS = {
    "implementer": ("sonnet", "high"),
    "doc-reviser": ("opus", "high"),
    "reviewer": ("sonnet", "high"),
    "reviewer-deep": ("opus", "xhigh"),
    "verifier": ("opus", "high"),
    "brief-check": ("opus", "xhigh"),
    "synthesis": ("opus", "high"),
    "mechanical": ("haiku", "medium"),
    "pilot": ("sonnet", "high"),
    "registration-probe": None,
    "scoped-finder": ("opus", "xhigh"),
    "auditor": ("opus", "high"),
}
_RELEASED_CLAUDE_LADDER = (
    ("haiku", "medium"), ("sonnet", "high"), ("opus", "high"), ("opus", "xhigh"))


def _as_token(cell):
    if cell is None:
        return None
    model_id, effort = cell
    return (MR.dispatch_token("claude", model_id), effort)


def test_the_claude_defaults_kept_their_tier_and_effort():
    # axis: the rename moved no role and no rung to another tier or effort
    assert {role: _as_token(MR.matrix_config(role, "claude")) for role in MR.roles()} == (
        _RELEASED_CLAUDE_CELLS)
    assert tuple(_as_token(rung) for rung in MR.ladder("claude")) == _RELEASED_CLAUDE_LADDER


def test_the_registry_pairs_each_retired_label_with_its_replacement():
    # axis: the literal pin of the retirement pairs every other test here reads from the registry
    assert MR._RETIRED_MODELS == {
        "claude": {
            "haiku-4.5": "haiku-5.5",
            "sonnet-5.5": "sonnet-5.6",
            "opus-5.5": "opus-5.6",
            "fable-5.1": "fable-5.2",
        },
        "codex": {"gpt-5.6-terra": "gpt-6.2-sol"},
    }


def test_the_alias_record_carries_the_probed_ids_harness_and_date():
    # axis: the stamp of the live check, as literals
    assert MR.CLAUDE_ALIAS_RESOLUTION == {
        "harness": "claude-code/2.1.354",
        "verified": "2026-12-22",
        "resolved": {
            "haiku": "claude-haiku-5-5",
            "sonnet": "claude-sonnet-5-6",
            "opus": "claude-opus-5-6",
            "fable": "claude-fable-5-2",
        },
    }
