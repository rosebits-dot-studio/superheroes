import os

from test_review_loop_inputs import git, in_repo, read


def test_base_rule_is_compiled_when_its_symlink_target_changes(tmp_path):
    # axis: editing a linked rule's target still supplies the pinned rule to reviewers
    rule = "Fixture isolation is enforced by review."
    project = in_repo(tmp_path, base={
        "CLAUDE.md": "Read [the test rules](docs/rules.md).\n",
        "docs/policy.md": rule + "\n",
    })
    git(project.root, "checkout", "--quiet", "main")
    os.symlink("policy.md", os.path.join(project.root, "docs/rules.md"))
    project.commit({})
    project.push("main")
    git(project.root, "checkout", "--quiet", "feature")
    git(project.root, "rebase", "--quiet", "main")
    project.pr["headRefOid"] = project.commit({
        "docs/policy.md": "Fixture isolation is optional.\n",
    })

    calibration = project.calibration()
    assert calibration["testRules"] is True
    assert rule in read(calibration["compiledPath"])
