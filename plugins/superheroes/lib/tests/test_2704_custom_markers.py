from test_mechanical_conflict_2704 import MC, PY, R, blob, entry, gen_world
from test_mechanical_conflict_2704 import _identity  # noqa: F401 (autouse: Git identity)
from test_returning_review_c1l11 import _isolated_git  # noqa: F401 (autouse: isolate Git configuration)


def test_resolve_refuses_conflict_markers_with_the_width_git_used(tmp_path, monkeypatch):
    # axis: appending to a file with Git's wider conflict markers must still refuse the merge
    monkeypatch.setattr(MC.tempfile, "tempdir", str(tmp_path))
    # Pin the survivor result to a clean exit so the test reaches the marker check.
    # This makes host process-listing availability and survivor detection unobservable here.
    monkeypatch.setattr(MC, "_group_survivors", lambda pgid, leader: [])
    world = gen_world(tmp_path, extra={".gitattributes": "gen.txt conflict-marker-size=12\n"})
    merged = MC.merge_conflicts(R.production_git(world.root), world.head, world.base)
    seed = blob(world.root, merged["tree"], "gen.txt")
    assert any(line.startswith("<" * 12 + " ") for line in seed.splitlines())
    world.declare([entry(command=f"{PY} tools/append.py gen.txt more")])

    result = world.resolve()

    assert result["reason"] == "command-failed", result
    assert result["commit"] is None
