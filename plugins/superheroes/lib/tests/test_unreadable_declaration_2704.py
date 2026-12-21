from pathlib import Path

from test_mechanical_conflict_2704 import CM, GENERATOR, MC, gen_world
from test_returning_review_c1l11 import _isolated_git  # noqa: F401 (autouse: isolate Git configuration)


def test_corrupt_core_reports_an_unreadable_mechanical_declaration(tmp_path):
    # axis: a profile that cannot be parsed must be distinguishable from an absent declaration
    world = gen_world(tmp_path)
    world.declare([GENERATOR])
    path = Path(CM.core_path(world.decl, persist_backfill=False))
    path.write_text("corrupt calibration\n", encoding="utf-8")

    result = MC.read_entries(world.decl)

    assert result["reason"] == "declaration-unreadable", result
    assert result["entries"] == []
