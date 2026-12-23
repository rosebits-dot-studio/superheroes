import re
import shlex
from pathlib import Path

import returning_review


def test_light_handback_recipe_exports_the_scoped_patch(tmp_path, monkeypatch):
    # axis: the documented returning-review command saves the patch the light-lane seats must receive
    handback = Path(__file__).resolve().parents[2] / "skills/workhorse/reference/handback.md"
    page = handback.read_text(encoding="utf-8")
    recipe = re.search(r"`[^`\n]*lib/returning_review\.py (decide [^`]+)`", page)
    assert recipe, "the light-lane returning-review command is missing"

    record = tmp_path / "earlier.json"
    record.write_text("{}", encoding="utf-8")
    patch = tmp_path / "scoped.diff"
    operands = {
        "--repo-root": str(tmp_path),
        "--base": "a" * 40,
        "--earlier-record": str(record),
        "--head": "b" * 40,
        "--delta-out": str(patch),
    }

    def replace_operand(match):
        flag = match.group(1)
        return f"{flag} {shlex.quote(operands[flag])}"

    argv = shlex.split(re.sub(r"(--[\w-]+)\s+<[^>]+>", replace_operand, recipe.group(1)))
    delta = "diff --git a/app.py b/app.py\n--- a/app.py\n+++ b/app.py\n@@ -1 +1 @@\n-old\n+new\n"

    def changed_decision(*args, **kwargs):
        return {"read": "changed", "lastReviewed": "c" * 40, "deltaDiff": delta}

    monkeypatch.setattr(returning_review, "decide", changed_decision)
    assert returning_review.main(argv) == 0
    assert patch.is_file(), "the documented command discarded the scoped patch"
    assert patch.read_bytes() == delta.encode("utf-8")
