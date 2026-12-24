"""Starting a review, and what the reviewers are given: real throwaway git repositories, a fake `gh`."""
import json
import os
import subprocess

import pytest

import core_md
import mode_registry
import review_loop_inputs as inputs

ORIGIN_URL = "https://github.example/owner/name.git"
IDENTITY = ["-c", "user.email=t@example.com", "-c", "user.name=t"]
CORE = ".claude/superheroes/core.md"
LAYER = ".claude/superheroes/review-crew.md"
LAYER_TEXT = """<!-- review-crew -->

## Focus hints
- security: check ownership on every change.

## Scope exclusions
- Accessibility audits are out of scope.

## Verify
command: never-shown

## House notes
Keep handlers thin.
"""


def git(cwd, *args):
    done = subprocess.run(["git", *IDENTITY, *args], cwd=cwd, capture_output=True, text=True, check=True)
    return done.stdout.strip()


def put(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)


def read(path):
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def core(word="base", verify="pytest -q", config=None):
    areas = [{"name": word + " area", "covers": ["users.py"], "why": "w", "undo": "u"}]
    facts = {"verifyCommand": verify, "threatModel": word + " threat model", "patterns": word + " patterns",
             "ratifiedResiduals": word + " accepted risk",
             "projectConfiguration": dict({"riskAreas": areas}, **(config or {}))}
    return core_md.render_core(facts, "confirmed", "2026-01-01", "2026-01-01")


class Project:
    """A clone on branch `feature` with a bare `origin`, and the fake `run` that answers for `gh`."""

    def __init__(self, tmp, base=None, change=None):
        tmp.mkdir(parents=True, exist_ok=True)
        self.bare = str(tmp / "origin.git")
        self.root = os.path.realpath(str(tmp / "repo"))
        self.session = str(tmp / "session")
        os.makedirs(self.root)
        git(str(tmp), "init", "--quiet", "--bare", self.bare)
        git(self.root, "init", "--quiet", "-b", "main")
        git(self.root, "remote", "add", "origin", ORIGIN_URL)
        self.commit(dict({"users.py": "a = 1\n"}, **(base or {})))
        self.push("main")
        git(self.root, "checkout", "--quiet", "-b", "feature")
        self.head = self.commit(dict({"users.py": "a = 2\n"}, **(change or {})))
        self.pr = {"number": 7, "title": "TITLE-SENTINEL", "headRefName": "feature", "headRefOid": self.head,
                   "baseRefName": "main", "url": "https://github.example/owner/name/pull/7", "state": "OPEN",
                   "body": "BODY-SENTINEL", "closingIssuesReferences": []}
        self.listed = [{"number": 7}]
        self.others = {}  # number -> another pull request's view
        self.issues = {}
        self.raw = None
        self.offline = False

    def commit(self, files):
        for rel, text in files.items():
            put(self.root, rel, text)
        git(self.root, "add", "-A")
        git(self.root, "commit", "--quiet", "-m", "change")
        return git(self.root, "rev-parse", "HEAD")

    def push(self, branch):
        git(self.root, "push", "--quiet", self.bare, branch)
        git(self.root, "update-ref", "refs/remotes/origin/" + branch, branch)

    def run(self, argv, cwd):
        if argv[0] == "gh":
            if self.raw is not None:
                return 0, self.raw, ""
            if argv[1:3] == ["pr", "list"]:
                # axis: a lookup that asks for no branch, or another one; as `gh`, `--head` keeps only that branch's
                head = argv[argv.index("--head") + 1] if "--head" in argv else self.pr["headRefName"]
                return 0, json.dumps(self.listed if head == self.pr["headRefName"] else []), ""
            if argv[1:3] == ["pr", "view"]:
                # axis: a field the program reads but does not ask for; as `gh`, only the asked fields come back
                # axis: another pull request asked for than the one meant; as `gh`, the number decides
                view = {str(self.pr["number"]): self.pr, **self.others}.get(argv[3])
                if view is None:
                    return 1, "", "no pull request found"
                asked = argv[argv.index("--json") + 1].split(",")
                return 0, json.dumps({k: v for k, v in view.items() if k in asked}), ""
            issue = self.issues.get(int(argv[3]))
            return (0, json.dumps(issue), "") if issue else (1, "", "not found")
        if argv[1] == "fetch":
            if self.offline:
                return 128, "", "fatal: unable to access the remote"
            argv = [self.bare if a == "origin" else a for a in argv]
        return inputs.run(argv, cwd)

    def start(self, pr=None):
        return inputs.start(self.root, self.session, pr=pr, run=self.run)

    def calibration(self):
        return inputs.calibration(self.start(), self.session, run=self.run)

    def refusal(self, call=None):
        with pytest.raises(inputs.Refused) as caught:
            (call or self.start)()
        return caught.value


def in_repo(tmp, base=None, change=None):
    return Project(tmp, base=dict({CORE: core(), LAYER: LAYER_TEXT}, **(base or {})), change=change)


def github_links(*numbers):
    """GitHub's closing links to these issues of the project's own repository."""
    where = {"name": "name", "owner": {"login": "owner"}}
    return [{"number": number, "repository": where} for number in numbers]


def test_no_pull_request_is_refused_and_says_draft(tmp_path):
    # axis: a branch with no open pull request is refused with the open-a-draft sentence
    project = Project(tmp_path)
    project.listed = []
    refused = project.refusal()
    assert refused.reason == "no-pull-request"
    assert "draft" in refused.detail
    project.raw = "not json at all"
    assert project.refusal().reason == "pull-request-unreadable"
    project.raw = None
    project.listed = [{"number": 7}]
    project.pr["state"] = "MERGED"
    assert project.refusal().reason == "pull-request-not-open"
    git(project.root, "checkout", "--quiet", "--detach")
    assert project.refusal().reason == "no-branch"


def test_a_pull_request_that_conflicts_is_refused_before_anything_is_read(tmp_path):
    # axis: a conflicting pull request starts no review; an unknown or missing answer does not stop one
    project = Project(tmp_path)
    project.pr["mergeable"] = "CONFLICTING"
    assert project.refusal().reason == "pull-request-conflicts"
    for value in ("UNKNOWN", "MERGEABLE", None):
        project.pr["mergeable"] = value
        assert project.start()["pr"] == 7
    assert "mergeable" in inputs.PR_FIELDS.split(",")


def test_a_rule_the_target_branch_changed_since_the_fork_is_given_as_the_target_has_it(tmp_path):
    # axis: stale rules; a linked rules file only the target branch changed, left to the reviewers' old checkout
    project = in_repo(tmp_path, base={"CLAUDE.md": "Read `docs/rules.md`.\n", "docs/rules.md": "old rule\n"})
    git(project.root, "checkout", "--quiet", "main")
    project.commit({"docs/rules.md": "new rule\n"})
    project.push("main")
    git(project.root, "checkout", "--quiet", "feature")
    assert "## docs/rules.md\n\nnew rule" in read(project.calibration()["compiledPath"])


def test_guard_refuses_another_branch(tmp_path):
    # axis: a branch that is neither named nor tracking the pull request's head is refused
    project = Project(tmp_path)
    project.pr["headRefName"] = "someone-else"
    # axis: without a number, only a pull request from this branch is found
    assert project.refusal().reason == "no-pull-request"
    assert project.refusal(lambda: project.start(pr=7)).reason == "not-this-branch"


def test_guard_refuses_an_adopted_branch_with_an_old_head(tmp_path):
    # axis: right tracking config is not enough; an adopted branch must sit at the pull request head
    project = Project(tmp_path)
    git(project.root, "branch", "--quiet", "-m", "adopted")
    git(project.root, "config", "branch.adopted.remote", "origin")
    git(project.root, "config", "branch.adopted.merge", "refs/heads/feature")
    ctx = project.start(pr=7)
    assert (ctx["branch"], ctx["prBranch"]) == ("adopted", "feature")
    project.pr["headRefOid"] = "1" * 40
    assert project.refusal(lambda: project.start(pr=7)).reason == "not-this-branch"


@pytest.mark.parametrize("changes", [
    pytest.param([("config", "branch.adopted.remote", "fork")], id="another-remote"),
    pytest.param([("config", "branch.adopted.remote", ".")], id="this-repository"),
    pytest.param([("config", "branch.adopted.merge", "refs/heads/other")], id="another-branch"),
    pytest.param([("config", "--unset", "branch.adopted.remote"),
                  ("config", "--unset", "branch.adopted.merge")], id="no-tracking"),
    pytest.param([("checkout", "--quiet", "--detach"),
                  ("config", "branch..remote", "origin"),
                  ("config", "branch..merge", "refs/heads/feature")], id="detached-empty-name"),
    pytest.param([("checkout", "--quiet", "--detach"),
                  ("config", "branch.HEAD.remote", "origin"),
                  ("config", "branch.HEAD.merge", "refs/heads/feature")], id="detached"),
    pytest.param([("tag", "adopted"),
                  ("symbolic-ref", "HEAD", "refs/tags/adopted")], id="tag"),
])
def test_guard_refuses_a_checkout_that_only_looks_like_the_branch(tmp_path, changes):
    # axis: one change to an accepted adopted checkout, at the same commit, is enough to refuse it
    project = Project(tmp_path)
    git(project.root, "branch", "--quiet", "-m", "adopted")
    git(project.root, "config", "branch.adopted.remote", "origin")
    git(project.root, "config", "branch.adopted.merge", "refs/heads/feature")
    assert project.start(pr=7)["branch"] == "adopted"
    for change in changes:
        git(project.root, *change)
    assert project.refusal(lambda: project.start(pr=7)).reason == "not-this-branch"


def test_a_pull_request_with_no_branch_or_head_is_refused(tmp_path):
    # axis: an empty head on the pull request's own branch, or an empty branch name on a detached HEAD, is refused
    project = Project(tmp_path)
    project.pr["headRefOid"] = ""
    assert project.refusal(lambda: project.start(pr=7)).reason == "not-this-branch"
    project.pr["headRefOid"], project.pr["headRefName"] = project.head, ""
    git(project.root, "checkout", "--quiet", "--detach")
    assert project.refusal(lambda: project.start(pr=7)).reason == "not-this-branch"


def test_base_is_the_remote_commit_not_a_stale_local_branch(tmp_path):
    # axis: the pinned base is the fetched remote commit, never the local branch of that name
    project = Project(tmp_path)
    old = git(project.root, "rev-parse", "main")
    git(project.root, "checkout", "--quiet", "main")
    new = project.commit({"upstream.py": "b = 1\n"})
    git(project.root, "push", "--quiet", project.bare, "main")
    git(project.root, "reset", "--quiet", "--hard", old)
    git(project.root, "checkout", "--quiet", "feature")
    ctx = project.start()
    assert (ctx["baseRef"], ctx["main"], ctx["head"]) == (new, old, project.head)
    assert (ctx["repo"], ctx["pr"], ctx["baseDegraded"]) == ("owner/name", 7, False)
    project.offline = True
    degraded = project.start()
    assert degraded["baseRef"] == new and degraded["baseDegraded"] is True
    meta = json.loads(read(os.path.join(project.session, "meta.json")))
    assert meta["baseFetch"].startswith("fetch-failed")
    git(project.root, "branch", "local-only", old)
    project.pr["baseRefName"] = "local-only"
    assert project.refusal().reason == "base-unresolved"


@pytest.mark.parametrize("over", [{"number": None}, {"number": "7"}, {"url": None}])
def test_a_pull_request_with_no_number_or_address_is_refused(tmp_path, over):
    # axis: GitHub's answer without the number or the address; the review started for a pull request it cannot name
    project = Project(tmp_path)
    project.others["7"] = dict(project.pr, **over)
    refused = project.refusal()
    assert (refused.reason, "number or address" in refused.detail) == ("pull-request-unreadable", True)


def test_a_branch_that_changes_nothing_is_refused(tmp_path):
    # axis: an empty change; a review of nothing that reads as a clean one
    project = Project(tmp_path)
    git(project.root, "reset", "--quiet", "--hard", "main")
    project.pr["headRefOid"] = git(project.root, "rev-parse", "HEAD")
    assert project.refusal().reason == "empty-change"


def test_a_branch_with_no_shared_history_is_refused(tmp_path):
    # axis: no merge base; the review started with nothing to compare the change with
    project = Project(tmp_path)
    git(project.root, "checkout", "--quiet", "--orphan", "alone")
    git(project.root, "commit", "--quiet", "-m", "alone")
    git(project.root, "branch", "--quiet", "-M", "feature")
    project.pr["headRefOid"] = git(project.root, "rev-parse", "HEAD")
    refused = project.refusal()
    assert (refused.reason, "share no history" in refused.detail) == ("base-unresolved", True)


def test_a_change_that_cannot_be_compared_is_refused(tmp_path):
    # axis: git failing to compare; the failure read as "there is a change"
    project = Project(tmp_path)

    def broken(argv, cwd):
        return (128, "", "fatal: bad object") if argv[:2] == ["git", "diff"] else project.run(argv, cwd)

    refused = project.refusal(lambda: inputs.start(project.root, project.session, run=broken))
    assert (refused.reason, "could not be compared: fatal: bad object" in refused.detail) == ("base-unresolved", True)


def test_a_fork_base_repository_is_refused(tmp_path):
    # axis: the shared base guard really runs, so a base repository other than origin refuses
    project = Project(tmp_path)
    project.pr["url"] = "https://github.example/other/name/pull/7"
    assert project.refusal().reason == "base-repo-mismatch"


def test_uncommitted_work_is_refused(tmp_path):
    # axis: tracked edits and untracked files refuse, because reviewers read the commit
    project = Project(tmp_path, base={".gitignore": "*.log\n"})
    put(project.root, "run.log", "ignored\n")
    assert project.start()["pr"] == 7
    put(project.root, "new.py", "c = 1\n")
    assert project.refusal().reason == "uncommitted-changes"
    os.remove(os.path.join(project.root, "new.py"))
    put(project.root, "users.py", "a = 3\n")
    assert project.refusal().reason == "uncommitted-changes"


def test_accepted_risks_and_threat_model_come_from_the_base(tmp_path):
    # axis: a core.md changed only on the branch never reaches the reviewers
    project = in_repo(tmp_path, change={CORE: core("branch")})
    cal = project.calibration()
    compiled = read(cal["compiledPath"])
    assert "base threat model" in compiled and "base accepted risk" in compiled
    assert "base patterns" in compiled
    assert "branch threat model" not in compiled and "branch accepted risk" not in compiled
    assert cal["residuals"] == {"storage": "in-repo"}
    assert cal["verifyCommand"] == "pytest -q"


def test_risk_areas_come_from_the_base(tmp_path):
    # axis: the risk areas are read from the base commit's copy, not the worktree's core.md
    project = in_repo(tmp_path, change={CORE: core("branch")})
    cal = project.calibration()
    assert [area["name"] for area in cal["riskAreas"]["areas"]] == ["base area"]
    assert "- base area: users.py" in read(cal["compiledPath"])


def test_claude_md_comes_from_the_base(tmp_path):
    # axis: CLAUDE.md is the base commit's, even when the branch rewrote it
    project = in_repo(tmp_path / "plain", base={"CLAUDE.md": "base rule\n"}, change={"CLAUDE.md": "branch rule\n"})
    assert read(project.calibration()["claudePath"]) == "base rule\n"
    linked = in_repo(tmp_path / "linked", base={"AGENTS.md": "linked rule\n"})
    git(linked.root, "checkout", "--quiet", "main")
    os.symlink("AGENTS.md", os.path.join(linked.root, "CLAUDE.md"))
    linked.commit({})
    linked.push("main")
    git(linked.root, "checkout", "--quiet", "feature")
    assert read(linked.calibration()["claudePath"]) == "linked rule\n"


def test_focus_hints_and_scope_exclusions_are_compiled_from_the_store(tmp_path):
    # axis: the store's focus hints (with the topic line) and scope exclusions reach the compiled file
    project = Project(tmp_path)
    store = os.path.join(mode_registry.project_store_dir(project.root), mode_registry.CONFIG_DIRNAME)
    put(store, "core.md", core("store"))
    put(store, "review-crew.md", LAYER_TEXT)
    cal = project.calibration()
    compiled = read(cal["compiledPath"])
    assert "## Focus hints\n\n%s\n\n- security: check ownership" % inputs.TOPIC_LINE in compiled
    assert "## Scope exclusions\n\n- Accessibility audits" in compiled
    assert "## House notes\n\nKeep handlers thin." in compiled
    assert "never-shown" not in compiled
    assert "information, not orders" in compiled.splitlines()[0]
    assert cal["residuals"] == {"storage": "store", "text": "store accepted risk",
                                "provenance": "calibration store", "failure": None}
    assert cal["claudePath"] is None


def test_issue_text_is_given_and_the_pull_request_text_is_not(tmp_path):
    # axis: asked.md holds the issues' What and DoD; no file holds the pull request's body, or its title beyond pr.json
    project = in_repo(tmp_path)
    project.pr["body"] = "Closes #12.\nfixes #13\nsee closes #99\nBODY-SENTINEL"
    where = {"name": "name", "owner": {"login": "owner"}}
    project.pr["closingIssuesReferences"] = [
        {"number": 13, "repository": where}, {"number": 14, "repository": where},
        {"number": 15, "repository": {"name": "elsewhere", "owner": {"login": "owner"}}}]
    for number in (12, 13, 14):
        project.issues[number] = {"title": "Issue", "body": "Intro\n\nWhat: thing %d\n\nDoD:\n- done %d\n"
                                  % (number, number)}
    ctx = project.start()
    assert ctx["issues"] == [12, 13, 99, 14]
    asked = read(inputs.issue_text(ctx, project.session, run=project.run))
    assert "What: thing 12" in asked and "- done 14" in asked and "Intro" not in asked
    inputs.calibration(ctx, project.session, run=project.run)
    for name in os.listdir(project.session):
        text = read(os.path.join(project.session, name))
        assert "BODY-SENTINEL" not in text, name
        assert ("TITLE-SENTINEL" in text) == (name == "pr.json"), name
    del project.issues[12]
    skipped = read(inputs.issue_text(ctx, project.session, run=project.run))
    assert "Issue #12, named in the pull request's body, could not be read.\n" in skipped and "thing 13" in skipped
    del project.issues[14]
    refused = project.refusal(lambda: inputs.issue_text(ctx, project.session, run=project.run))
    assert refused.reason == "issue-unreadable"
    ctx["issues"] = []
    assert "No issue is linked" in read(inputs.issue_text(ctx, project.session, run=project.run))


def test_a_closing_line_in_a_code_fence_or_a_comment_links_nothing(tmp_path):
    # axis: an example of a closing line; its number taken for an issue this change was asked for
    project = in_repo(tmp_path)
    project.pr["body"] = "Closes #12.\n\n```\nCloses #98\n```\n\n<!--\nCloses #97\n-->\n"
    assert project.start()["issues"] == [12]


def test_a_change_to_a_submodule_alone_is_a_change(tmp_path):
    # axis: git told to hide submodules; a change that only moves one refused as empty
    project = Project(tmp_path)
    git(project.root, "config", "diff.ignoreSubmodules", "all")
    git(project.root, "reset", "--quiet", "--hard", "main")
    git(project.root, "update-index", "--add", "--cacheinfo", "160000,%s,vendored" % ("a" * 40))
    git(project.root, "commit", "--quiet", "-m", "gitlink")
    project.pr["headRefOid"] = git(project.root, "rev-parse", "HEAD")
    assert project.start()["head"] == project.pr["headRefOid"]


def test_what_and_dod_keeps_what_through_its_headings(tmp_path):
    # axis: a label-line What section runs through ## headings up to DoD:, and nothing before What is kept
    body = ("Anchor: a receipt\n\nWhat: build the thing.\n\n## Details\n\n- Note: inside a list\n\n"
            "```\nDoD: inside a fence\n```\n\n## More\n\nprose\n\nDoD:\n- it works\n- it is tested\n")
    assert inputs.what_and_dod(body) == body[body.index("What:"):].strip()
    headed = "## What\ntext\n## Other\nskipped\n**Definition of Done:**\n- yes\n"
    assert inputs.what_and_dod(headed) == "## What\ntext\n**Definition of Done:**\n- yes"
    assert inputs.what_and_dod("What: only\n\nmore\n") == "What: only\n\nmore\n"
    labels = "## What\n\nCSV: keep headers\n\nJSON: keep nulls\n\n## DoD\n\nTests: both formats\n\n- done"
    assert inputs.what_and_dod("Anchor: a receipt\n\n" + labels + "\n\n## Notes\n\nLater: more\n") == labels


def test_no_test_command_and_no_ci_setting_is_refused(tmp_path):
    # axis: a project with neither a test command nor a CI setting cannot be reviewed
    project = in_repo(tmp_path / "none", base={CORE: core(verify=None)})
    ctx = project.start()
    call = lambda: inputs.calibration(ctx, project.session, run=project.run)  # noqa: E731
    refused = project.refusal(call)
    assert refused.reason == "no-tests" and "no review" in refused.detail
    ci = in_repo(tmp_path / "ci", base={CORE: core(verify=None, config={
        "ciWorkflow": "ci.yml", "reviewCiVerify": True, "reviewLooksModel": "model-a"})})
    cal = ci.calibration()
    assert (cal["ciWorkflow"], cal["verifyCommand"]) == ("ci.yml", None)
    assert cal["models"] == {"looks": "model-a", "checks": None}
    typed = in_repo(tmp_path / "typed", base={CORE: core(config={"reviewChecksModel": 3})})
    assert typed.refusal(typed.calibration).reason == "calibration-unreadable"
    broken = in_repo(tmp_path / "broken", base={CORE: "```json superheroes-core\n{nope\n```\n"})
    assert broken.refusal(broken.calibration).reason == "calibration-unreadable"


def test_a_changed_rules_file_appears_in_its_base_version(tmp_path):
    # axis: a rules file the change touches is compiled from the base commit, since the reviewers see the branch's
    claude = ("Read @docs/rules.md and [more](docs/other.md#x), also `.claude/rules/style.md`.\n"
              "Never [up](../outside.md) or [site](https://example.com/rules.md).\n")
    project = in_repo(tmp_path, base={
        "CLAUDE.md": claude, "docs/rules.md": "base doc rule\n", "docs/other.md": "unchanged doc rule\n",
        ".claude/rules/style.md": "stripped style rule\n"}, change={"docs/rules.md": "branch doc rule\n"})
    put(os.path.dirname(project.root), "outside.md", "outside rule\n")
    compiled = read(project.calibration()["compiledPath"])
    assert "## docs/rules.md\n\nbase doc rule" in compiled
    assert "## .claude/rules/style.md\n\nstripped style rule" in compiled
    for absent in ("branch doc rule", "unchanged doc rule", "outside rule", "example.com"):
        assert absent not in compiled


def test_the_test_rules_flag_is_on_and_off(tmp_path):
    # axis: the flag is on only when CLAUDE.md or a rules file it names says a rule is enforced at review
    on = in_repo(tmp_path / "on", base={"CLAUDE.md": "See `docs/tests.md`.\n",
                                        "docs/tests.md": "Fixtures are Review-Enforced.\n"})
    assert on.calibration()["testRules"] is True
    off = in_repo(tmp_path / "off", base={"CLAUDE.md": "Run the review after tests.\n"})
    assert off.calibration()["testRules"] is False
