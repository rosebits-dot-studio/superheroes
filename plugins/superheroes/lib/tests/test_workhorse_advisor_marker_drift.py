import pytest

import test_ssot_drift as drift
from pr_body_regions import REGION_MARKERS


def test_skeleton_guard_rejects_a_duplicate_advisor_vet_marker(monkeypatch):
    # axis: the charter skeleton rejects a second standalone advisor-vet marker
    read = drift._read
    marker = REGION_MARKERS["advisor-vet"] + "\n"

    def read_with_duplicate(rel):
        text = read(rel)
        if rel == "skills/workhorse/SKILL.md":
            assert text.count(marker) == 1
            return text.replace(marker, marker + marker, 1)
        return text

    monkeypatch.setattr(drift, "_read", read_with_duplicate)
    with pytest.raises(AssertionError):
        drift.test_stamp_instructions_name_the_body_marker_specifically()
