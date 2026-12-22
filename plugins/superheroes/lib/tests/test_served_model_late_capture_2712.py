import json
from pathlib import Path

from test_engine_dispatch_write import _pin_temp_base_to_tmp_path  # noqa: F401
from test_served_model_check_2712 import ED, _OPUS, _SONNET, _check, _event, _write_run


# axis: bytes lost at the fold make the check incomplete even when an earlier
# authoritative size was under budget and the retained model matches the label.
def test_late_stdout_growth_cannot_turn_a_difference_into_a_match(tmp_path, monkeypatch):
    monkeypatch.setattr(ED, "MAX_STDOUT_CAPTURE", 4096)
    fold = ED._fold_run

    def fold_after_capture_grows(run_dir, state, result):
        stdout = Path(run_dir) / "attempt-1.stdout"
        ended = state["attempts"][1]["ended"]
        ended["stdoutBytes"] = stdout.stat().st_size
        ended["stdoutBytesPreCap"] = True
        assert ended["stdoutBytes"] < ED.MAX_STDOUT_CAPTURE
        with stdout.open("a", encoding="utf-8") as capture:
            capture.write(json.dumps({"type": "system", "pad": "x" * 8192}) + "\n")
            capture.write(_event(_SONNET) + "\n")
        return fold(run_dir, state, result)

    monkeypatch.setattr(ED, "_fold_run", fold_after_capture_grows)
    result = _write_run(tmp_path / "late", monkeypatch, _OPUS)
    assert result["ok"] is True, result
    assert result["servedModelCheck"] == _check("incomplete", _SONNET)
