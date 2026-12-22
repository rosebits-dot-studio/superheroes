"""#2712: every folded Claude dispatch says whether the served model matches its label.

Invariant: ``servedModelCheck`` claims ``match`` only when every part of the run that was read named
a model and every named model carries the label the run was opened under. It reports and changes no
outcome. The native closes are covered in ``test_native_engine_1947.py``."""
import json
import os

import pytest

import engine_adapter as EA
import model_registry as MR

# The write-dispatch suite's helpers and its autouse tmp-base/journal-root/uv-absent fixture.
from test_engine_dispatch_write import (  # noqa: F401
    ED,
    FakeRunner,
    _ClaudeStdoutWriteFakeRunner,
    _build_ok_stdout,
    _dispatch_write,
    _ensure_claude_config_dir,
    _implementer_claude_seat,
    _linked_worktree,
    _pin_temp_base_to_tmp_path,
    _valid_claude_write_structured,
)
from test_engine_dispatch import (
    _ClaudeStdoutFakeRunner,
    _codex_seat as _codex_review_seat,
    _fake_build_view,
    _native_review_branch,
    _repo,
    _reviewer_claude_seat,
    _valid_prompt,
    _wrap_native_review_result,
)

_LABEL = MR.parse_dispatch_token("claude", "sonnet")[0]
_SONNET = MR.CLAUDE_ALIAS_RESOLUTION["resolved"]["sonnet"]
_NEWER = "claude-sonnet-99-9"
_OPUS = MR.CLAUDE_ALIAS_RESOLUTION["resolved"]["opus"]
_DATED = _SONNET + "-20261001"
_UNREADABLE_ID = "gpt-6.2-sol"
_NO_OUTPUT = None  # the attempt has no stdout file
_DIRECTORY = object()  # a stdout path that exists and cannot be read (tests may run as root)
_OUTCOME_KEYS = ("ok", "terminal", "reason", "detail", "forfeited", "attempts", "signal", "report",
                 "evidence", "resultKind", "verdicts", "mode")


def _event(model, *, parent=None, text="ok"):
    message = {"content": [{"type": "text", "text": text},
                           {"type": "tool_use", "id": "t-%s" % model, "name": "Glob", "input": {}}]}
    if model is not None:
        message["model"] = model
    return json.dumps({"type": "assistant", "parent_tool_use_id": parent, "message": message},
                      ensure_ascii=False)


def _stream(*events, structured=None, usage=None):
    result = {"type": "result", "subtype": "success", "is_error": False, "session_id": "sess-1"}
    if structured is not None:
        result["structured_output"] = structured
    if usage is not None:
        result["modelUsage"] = {model: {"outputTokens": 1} for model in usage}
    return "\n".join([*events, json.dumps(result)]) + "\n"


def _checked(stdout, label=_LABEL):
    return MR.served_model_check(label, *EA.claude_served_models(stdout))


def _check(status, *served, label=_LABEL):
    return {"status": status, "label": label, "servedModels": list(served)}


def _folded(run_dir):
    records, _ = ED._journal_read(run_dir)
    return next(r for r in records if r.get("kind") == "run-folded")["result"]


# --- the status function ---------------------------------------------------------------------


# axis: each status, and the order between them, over one table.
@pytest.mark.parametrize("label, models, complete, status", [
    pytest.param(_LABEL, [_SONNET], True, "match", id="match"),
    pytest.param(_LABEL, [_DATED], True, "match", id="e6-dated"),
    pytest.param(_LABEL, [_NEWER], True, "differs", id="e3-other-version"),
    pytest.param(_LABEL, [_OPUS], True, "differs", id="e4-other-tier"),
    pytest.param(_LABEL, [_UNREADABLE_ID], True, "differs", id="e5-unreadable-id"),
    pytest.param(_LABEL, [_NEWER], False, "differs", id="differs-before-incomplete"),
    pytest.param(_LABEL, [_SONNET, None, _OPUS], True, "differs", id="differs-before-unnamed"),
    pytest.param(None, [_UNREADABLE_ID], True, "differs", id="differs-without-label"),
    pytest.param(_LABEL, [], True, "not-reported", id="e1-nothing"),
    pytest.param(_LABEL, [None], True, "not-reported", id="only-unnamed"),
    pytest.param(None, [], True, "not-reported", id="nothing-without-label"),
    pytest.param(_LABEL, [], False, "incomplete", id="nothing-in-a-lost-capture"),
    pytest.param(_LABEL, [_SONNET, None], True, "incomplete", id="e2-one-unnamed"),
    pytest.param(_LABEL, [_SONNET], False, "incomplete", id="lost-capture"),
    pytest.param(None, [_SONNET], True, "incomplete", id="e13-no-label"),
])
def test_status_table(label, models, complete, status):
    assert MR.served_model_check(label, models, complete)["status"] == status


# axis: the served ids are the distinct exact ids in order of first appearance.
def test_served_ids_are_distinct_and_ordered():
    got = MR.served_model_check(_LABEL, [_NEWER, _SONNET, None, _NEWER, _DATED], True)
    assert got["servedModels"] == [_NEWER, _SONNET, _DATED]


# --- the reader ------------------------------------------------------------------------------


# axis: E1 a stream with no assistant event at all is never a match.
def test_stream_without_an_assistant_event_is_not_reported():
    assert _checked(_stream()) == _check("not-reported")


# axis: E2 an assistant event with no model among matching ones keeps the run from matching.
def test_event_without_a_model_is_incomplete():
    stream = _stream(_event(_SONNET), _event(None))
    assert _checked(stream) == _check("incomplete", _SONNET)


# axis: a line that cannot be read keeps the run from matching, and never hides a difference.
@pytest.mark.parametrize("lost", [
    pytest.param('{"type":"assistant","message":', id="cut-off"),
    pytest.param('["assistant"]', id="not-an-object"),
    pytest.param("[" * 100000, id="too-deep"),
])
@pytest.mark.parametrize("model, status", [
    pytest.param(_SONNET, "incomplete", id="beside-a-match"),
    pytest.param(_OPUS, "differs", id="beside-a-difference"),
])
def test_a_line_that_cannot_be_read_is_never_a_match(model, status, lost):
    assert _checked(_stream(_event(model), lost)) == _check(status, model)


# axis: a blank line lost nothing.
def test_a_blank_line_is_not_a_lost_record():
    assert _checked(_stream(_event(_SONNET), "", "  \r")) == _check("match", _SONNET)


# axis: E7 a helper's event naming another model is not the run's model.
def test_helper_event_is_skipped():
    stream = _stream(_event(_SONNET), _event("claude-haiku-5-5", parent="toolu_1"))
    assert _checked(stream) == _check("match", _SONNET)


# axis: E8 the CLI's own <synthetic> message is neither a difference nor a model.
@pytest.mark.parametrize("events, expected", [
    pytest.param((_SONNET, "<synthetic>"), _check("match", _SONNET), id="beside-a-match"),
    pytest.param(("<synthetic>",), _check("not-reported"), id="alone"),
])
def test_synthetic_event_is_skipped(events, expected):
    assert _checked(_stream(*[_event(model) for model in events])) == expected


# axis: E14 the result event's modelUsage also names helper models and is never read.
def test_model_usage_of_the_result_event_is_not_read():
    stream = _stream(_event(_SONNET), usage=("claude-haiku-5-5", _SONNET))
    assert _checked(stream) == _check("match", _SONNET)


# axis: E15 a raw U+2028 inside an event's text never hides that event's model.
def test_raw_line_separator_does_not_hide_a_differing_event():
    differing = _event(_OPUS, text="a\u2028b")
    assert "\u2028" in differing
    assert _checked(_stream(_event(_SONNET), differing)) == _check("differs", _SONNET, _OPUS)


# axis: each id of the alias record reads through the reader as a match for its own tier's label.
def test_alias_record_and_labels_agree():
    resolved = MR.CLAUDE_ALIAS_RESOLUTION["resolved"]
    assert resolved
    for tier, served in resolved.items():
        label = MR.parse_dispatch_token("claude", tier)[0]
        assert _checked(_stream(_event(served)), label) == _check("match", served, label=label)


# --- the production open and fold ------------------------------------------------------------


def _write_run(root, monkeypatch, model):
    root.mkdir(exist_ok=True)
    _ensure_claude_config_dir(root, monkeypatch)
    wt, _main = _linked_worktree(root)
    stream = _stream(_event(model), structured=_valid_claude_write_structured())
    seat = _implementer_claude_seat()
    assert seat["model"] == _LABEL
    res = _dispatch_write(root, _ClaudeStdoutWriteFakeRunner([stream]), cwd=wt,
                          run_dir=str(root / "run"), seat=seat)
    return res


def _review_run(root, monkeypatch, served=None):
    """A claude review run; ``served`` defaults to the alias record's id for the seat's tier."""
    root.mkdir(exist_ok=True)
    _ensure_claude_config_dir(root, monkeypatch)
    seat = _reviewer_claude_seat()
    label = seat["model"]
    served = served or MR.CLAUDE_ALIAS_RESOLUTION["resolved"][label.split("-")[0]]
    structured = _wrap_native_review_result(_native_review_branch("verdicts"))
    stream = _stream(_event(served), structured=structured)
    res = ED.dispatch_review(
        seat=seat, prompt_path=_valid_prompt(root), repo_root=_repo(root),
        run_engine=_ClaudeStdoutFakeRunner([stream]), build_view=_fake_build_view(root),
        run_dir=str(root / "run"))
    return res, label, served


# axis: a write fold carries the check, and a difference changes no outcome field.
def test_write_fold_carries_the_check_and_changes_no_outcome(tmp_path, monkeypatch):
    same = _write_run(tmp_path / "same", monkeypatch, _SONNET)
    other = _write_run(tmp_path / "other", monkeypatch, _OPUS)
    for res, run, expected in ((same, "same", _check("match", _SONNET)),
                               (other, "other", _check("differs", _OPUS))):
        assert res["servedModelCheck"] == expected
        assert _folded(str(tmp_path / run / "run"))["servedModelCheck"] == expected
    assert same["ok"] is True, same
    assert set(same) == set(other)
    assert {k: same.get(k) for k in _OUTCOME_KEYS} == {k: other.get(k) for k in _OUTCOME_KEYS}


# axis: a review fold carries the check, and a difference changes no outcome field.
def test_review_fold_carries_the_check_and_changes_no_outcome(tmp_path, monkeypatch):
    same, label, same_id = _review_run(tmp_path / "same", monkeypatch)
    other, _label, other_id = _review_run(tmp_path / "other", monkeypatch, _UNREADABLE_ID)
    for res, run, expected in ((same, "same", _check("match", same_id, label=label)),
                               (other, "other", _check("differs", other_id, label=label))):
        assert res["servedModelCheck"] == expected
        assert _folded(str(tmp_path / run / "run"))["servedModelCheck"] == expected
    assert same["ok"] is True, same
    assert set(same) == set(other)
    assert {k: same.get(k) for k in _OUTCOME_KEYS} == {k: other.get(k) for k in _OUTCOME_KEYS}


# axis: a codex run carries no key, in the result or in the journal.
def test_codex_run_carries_no_key(tmp_path):
    wt, _main = _linked_worktree(tmp_path)
    run_dir = str(tmp_path / "run")
    res = _dispatch_write(tmp_path, FakeRunner([_build_ok_stdout()]), cwd=wt, run_dir=run_dir)
    assert res["ok"] is True, res
    assert "servedModelCheck" not in res
    assert "servedModelCheck" not in _folded(run_dir)


def _planted_fold(tmp_path, outputs, *, label=_LABEL, ended=None):
    """Fold a claude run whose attempts left ``outputs`` as their stdout files."""
    run_dir = os.path.realpath(str(tmp_path / "planted"))
    os.makedirs(run_dir)
    attempts = {}
    for att, text in enumerate(outputs, 1):
        path = os.path.join(run_dir, "attempt-%d.stdout" % att)
        if text is _DIRECTORY:
            os.mkdir(path)
        elif text is not _NO_OUTPUT:
            with open(path, "wb") as fh:
                fh.write(text if isinstance(text, bytes) else text.encode("utf-8"))
        attempts[att] = {"ended": dict(ended or {})}
    opened = {"engine": "claude", "runKind": ED.RUN_KIND_REVIEW}
    if label is not None:
        opened["resolvedInputs"] = {"engineModel": label}
    result = {"ok": True, "terminal": True, "attempts": len(outputs)}
    res = ED._fold_run(run_dir, {"opened": opened, "attempts": attempts}, result)
    assert res["ok"] is True
    assert _folded(run_dir)["servedModelCheck"] == res["servedModelCheck"]
    return res["servedModelCheck"]


# axis: E9 a capture the producer measured as over the cap never reads as complete.
@pytest.mark.parametrize("models, expected", [
    pytest.param((_SONNET,), _check("incomplete", _SONNET), id="matching"),
    pytest.param((_OPUS,), _check("differs", _OPUS), id="differing"),
    pytest.param((), _check("incomplete"), id="none"),
])
def test_capture_stamped_over_the_cap_is_incomplete(tmp_path, models, expected):
    ended = {"stdoutBytes": ED.MAX_STDOUT_CAPTURE + 1, "stdoutBytesPreCap": True}
    stream = _stream(*[_event(model) for model in models])
    assert _planted_fold(tmp_path, [stream], ended=ended) == expected


# axis: E9 a capture the fold itself has to cap never reads as complete.
@pytest.mark.parametrize("models, expected", [
    pytest.param((_SONNET,), _check("incomplete", _SONNET), id="matching"),
    pytest.param((_OPUS,), _check("differs", _OPUS), id="differing"),
    pytest.param((), _check("incomplete"), id="none"),
])
def test_capture_over_the_cap_at_fold_is_incomplete(tmp_path, monkeypatch, models, expected):
    monkeypatch.setattr(ED, "MAX_STDOUT_CAPTURE", 4096)
    lost = json.dumps({"type": "system", "pad": "x" * 8192})
    stream = _stream(lost, *[_event(model) for model in models])
    assert _planted_fold(tmp_path, [stream]) == expected


# axis: E10 every attempt is read, and a silent one beside a named one is not a match.
@pytest.mark.parametrize("first, last, expected", [
    pytest.param((_SONNET,), (_SONNET,), _check("match", _SONNET), id="both-matching"),
    pytest.param((_OPUS,), (_SONNET,), _check("differs", _OPUS, _SONNET), id="first-differs"),
    pytest.param((), (_SONNET,), _check("incomplete", _SONNET), id="first-silent"),
])
def test_every_attempt_is_read(tmp_path, first, last, expected):
    outputs = [_stream(*[_event(model) for model in models]) for models in (first, last)]
    assert _planted_fold(tmp_path, outputs) == expected


# axis: a record cut off by the first attempt's end is not covered by a matching retry.
def test_a_record_cut_off_before_a_matching_retry_is_incomplete(tmp_path):
    first = _event(_SONNET) + '\n{"type":"assistant","message":'
    assert _planted_fold(tmp_path, [first, _stream(_event(_SONNET))]) == _check(
        "incomplete", _SONNET)


# axis: an invalid byte inside a served id is never dropped to leave a matching one.
def test_an_invalid_byte_in_a_served_id_is_not_a_match(tmp_path):
    raw = _stream(_event(_SONNET)).encode("utf-8").replace(b"claude-", b"claude-\xff")
    assert _planted_fold(tmp_path, [raw]) == _check(
        "differs", _SONNET.replace("claude-", "claude-\ufffd", 1))


# axis: an event hidden by an invalid byte is lost output, though its line still parses.
def test_an_invalid_byte_that_hides_an_event_is_incomplete(tmp_path):
    hidden = _event(_OPUS).encode("utf-8").replace(b'"assistant"', b'"assist\xffant"')
    raw = hidden + b"\n" + _stream(_event(_SONNET)).encode("utf-8")
    assert _planted_fold(tmp_path, [raw]) == _check("incomplete", _SONNET)


# axis: E11 a missing stdout file names no model; one that cannot be read is lost output.
@pytest.mark.parametrize("outputs, expected", [
    pytest.param((_NO_OUTPUT,), _check("not-reported"), id="missing"),
    pytest.param((_DIRECTORY,), _check("incomplete"), id="unreadable"),
    pytest.param((_NO_OUTPUT, _SONNET), _check("incomplete", _SONNET), id="missing-beside-named"),
    pytest.param((_DIRECTORY, _SONNET), _check("incomplete", _SONNET), id="unreadable-beside-named"),
])
def test_missing_and_unreadable_stdout(tmp_path, outputs, expected):
    built = [_stream(_event(out)) if isinstance(out, str) else out for out in outputs]
    assert _planted_fold(tmp_path, built) == expected


# axis: a missing stdout file whose bytes were journaled is lost output, never absent output.
@pytest.mark.parametrize("counted, status", [
    pytest.param(12, "incomplete", id="bytes-counted"),
    pytest.param(0, "not-reported", id="none-counted"),
])
def test_missing_stdout_with_a_byte_count(tmp_path, counted, status):
    ended = {"stdoutBytes": counted, "stdoutBytesPreCap": True}
    assert _planted_fold(tmp_path, [_NO_OUTPUT], ended=ended) == _check(status)


# axis: a read error after the file opened is lost output.
def test_a_read_error_part_way_is_incomplete(tmp_path, monkeypatch):
    monkeypatch.setattr(ED, "_bounded_stdout_cap_from_file", lambda *a: (None, False, 0))
    assert _planted_fold(tmp_path, [_stream(_event(_SONNET))]) == _check("incomplete")


# axis: E12 the run is checked against the label it opened under, not the tier's current one.
@pytest.mark.parametrize("served, status", [
    pytest.param(_SONNET, "differs", id="served-the-new-version"),
    pytest.param("claude-sonnet-5-5", "match", id="served-its-own-version"),
])
def test_run_opened_under_an_old_label(tmp_path, served, status):
    got = _planted_fold(tmp_path, [_stream(_event(served))], label="sonnet-5.5")
    assert got == _check(status, served, label="sonnet-5.5")


# axis: E13 a run record with no label never claims a match.
def test_run_record_without_a_label_is_incomplete(tmp_path):
    got = _planted_fold(tmp_path, [_stream(_event(_SONNET))], label=None)
    assert got == _check("incomplete", _SONNET, label=None)


# axis: the review open failure that folds without _fold_run carries the check too.
def test_review_open_failure_fold_carries_the_check(tmp_path, monkeypatch):
    _ensure_claude_config_dir(tmp_path, monkeypatch)
    monkeypatch.setattr(ED, "_open_review_run", lambda *a, **k: (False, "journal-append-failed"))
    run_dir = str(tmp_path / "run")
    os.makedirs(run_dir)
    res = ED.dispatch_review(
        seat=_reviewer_claude_seat(), prompt_path=_valid_prompt(tmp_path), repo_root=_repo(tmp_path),
        run_engine=_ClaudeStdoutFakeRunner([]), build_view=_fake_build_view(tmp_path),
        run_dir=run_dir)
    assert res["detail"] == "journal-append-failed", res
    expected = _check("not-reported", label=None)
    assert res["servedModelCheck"] == expected
    assert _folded(run_dir)["servedModelCheck"] == expected


# axis: the same open failure on codex carries no key.
def test_review_open_failure_fold_on_codex_carries_no_key(tmp_path, monkeypatch):
    monkeypatch.setattr(ED, "_open_review_run", lambda *a, **k: (False, "journal-append-failed"))
    run_dir = str(tmp_path / "run")
    os.makedirs(run_dir)
    res = ED.dispatch_review(
        seat=_codex_review_seat(), prompt_path=_valid_prompt(tmp_path), repo_root=_repo(tmp_path),
        run_engine=_ClaudeStdoutFakeRunner([]), build_view=_fake_build_view(tmp_path),
        run_dir=run_dir)
    assert res["detail"] == "journal-append-failed", res
    assert "servedModelCheck" not in res


# --- the execution record --------------------------------------------------------------------


# axis: the execution record copies the folded check and never reads the capture again.
def test_execution_record_carries_the_check(tmp_path, monkeypatch):
    res = _write_run(tmp_path / "w", monkeypatch, _OPUS)
    assert res["ok"] is True, res
    capture = tmp_path / "w" / "run" / "attempt-1.stdout"
    assert _OPUS in capture.read_text(encoding="utf-8")
    capture.write_text(_stream(_event(_SONNET)), encoding="utf-8")
    record, error = ED.run_execution_record(str(tmp_path / "w" / "run"))
    assert error is None
    assert record["servedModelCheck"] == _check("differs", _OPUS)


# axis: a fold written without the check gives a record without the key.
def test_execution_record_of_a_fold_without_the_check_has_no_key(tmp_path, monkeypatch):
    monkeypatch.setattr(ED, "_fold_served_model_check", lambda *a, **k: None)
    res = _write_run(tmp_path / "w", monkeypatch, _SONNET)
    assert res["ok"] is True, res
    record, error = ED.run_execution_record(str(tmp_path / "w" / "run"))
    assert error is None
    assert "servedModelCheck" not in record
