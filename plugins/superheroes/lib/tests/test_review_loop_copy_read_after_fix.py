import hashlib
import json

from review_loop_fakes import World, finding, look


def test_a_former_copy_read_on_the_fixed_head_does_not_stop_verification(tmp_path):
    # axis: a former proven copy is covered by the second look after its contents change
    original = "value = 1\n"
    world = World(tmp_path / "world", base={"source.py": original}, change={"pay.py": original})
    world.engine.answers["look-A-1"] = look(finding())
    proof = tmp_path / "proof.json"
    proof.write_text(json.dumps({"schema": "copy-proof/1", "copies": [{
        "file": "pay.py",
        "source": "source.py",
        "sha256": hashlib.sha256(original.encode("utf-8")).hexdigest(),
    }]}), encoding="utf-8")

    action = world.run("--proof", str(proof))
    assert action["action"] == "fix"
    assert world.engine.call("look-A-1")["leave_out_file"]
    commit = world.project.commit({"users.py": "a = 3\n", "pay.py": "value = 2\n"})
    result = world.fix(action, commits=[commit])

    assert "leave_out_file" not in world.engine.call("look-B-1")
    assert (result["ending"], result["testsPassed"]) == ("reviewed", True), result
