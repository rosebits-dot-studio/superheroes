import json
from pathlib import Path

from test_served_model_check_2712 import (  # noqa: F401 - import the autouse dispatch-isolation fixture
    ED,
    _pin_temp_base_to_tmp_path,
    _review_run,
)


def test_fold_reports_loss_when_capture_grows_after_the_byte_stamp(tmp_path, monkeypatch):
    # axis: a cap applied during the fold makes its model evidence incomplete even with an earlier under-cap stamp
    fold = ED._fold_run

    def fold_after_capture_grew(run_dir, state, result):
        path = Path(run_dir) / "attempt-1.stdout"
        retained = path.read_bytes()
        cap = len(retained) + 4096
        state["attempts"][1]["ended"].update(
            stdoutBytes=len(retained), stdoutBytesPreCap=True
        )
        earlier = {"type": "assistant", "message": {"model": "claude-opus-5-6"}}
        padding = {"type": "system", "pad": "x" * (2 * cap)}
        added = "\n".join(json.dumps(event) for event in (earlier, padding)) + "\n"
        path.write_bytes(added.encode("utf-8") + retained)
        with monkeypatch.context() as patch:
            patch.setattr(ED, "MAX_STDOUT_CAPTURE", cap)
            return fold(run_dir, state, result)

    monkeypatch.setattr(ED, "_fold_run", fold_after_capture_grew)
    result, _, _ = _review_run(tmp_path, monkeypatch, served="claude-sonnet-5-6")
    assert result["ok"] is True, result
    assert result["servedModelCheck"] == {
        "status": "incomplete",
        "label": "sonnet-5.6",
        "servedModels": ["claude-sonnet-5-6"],
    }
