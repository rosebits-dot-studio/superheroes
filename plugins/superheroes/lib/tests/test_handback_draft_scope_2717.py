import pytest

import test_c1l11f_wo_f_light_ready as handback


def test_draft_guard_rejects_exempting_full_lane_stack_layers(monkeypatch):
    # axis: the handback guard rejects a full-lane exception to the stacked-layer draft requirement.
    read_text = handback._text
    original = read_text(handback._HANDBACK)
    category = "a stacked layer on any lane,"
    assert original.count(category) == 1
    changed = original.replace(category, "a stacked layer on any lane except the full lane,", 1)

    def text_with_full_lane_exception(path):
        return changed if path == handback._HANDBACK else read_text(path)

    monkeypatch.setattr(handback, "_text", text_with_full_lane_exception)
    with pytest.raises(AssertionError):
        handback.test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft()
