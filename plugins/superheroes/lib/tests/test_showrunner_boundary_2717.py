import re

import pytest

import test_charter_boundary_sync as charter


def test_showrunner_boundary_rejects_full_lane_building():
    # axis: retaining the boundary label cannot hide a reversal of the Showrunner build limit.
    def read_text(rel):
        text = charter._read_plugin(rel)
        if rel == "skills/showrunner/SKILL.md":
            text, count = re.subn(
                r"(?m)^\*\*The boundary:\*\*[^\n]*",
                "**The boundary:** Showrunner also builds full-lane changes.",
                text,
            )
            assert count == 1
        return text

    with pytest.raises(AssertionError, match="showrunner/SKILL"):
        charter._check_boundary_lines(read_text)
