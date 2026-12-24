"""The review program's GitHub reads in a cloud session (#2721): REST only, with the same fields as outside it."""
import json
import os
import subprocess

import pytest

import cloud_pass
import round_driver
import review_loop_inputs as inputs
import review_loop_tests as test_line
from test_review_loop_inputs import Project, core, CORE

PULLS = "repos/owner/name/pulls?head=owner:feature&state=open"
PULL = "repos/owner/name/pulls/7"
EVENTS = "repos/owner/name/issues/7/events?per_page=100&page=%d"


class Cloud(Project):
    """A project whose `gh` answers only `gh api ENDPOINT`, as in a cloud session."""

    def __init__(self, tmp, **kwargs):
        super().__init__(tmp, **kwargs)
        self.pull = {"number": 7, "title": "TITLE-SENTINEL", "body": "BODY-SENTINEL", "state": "open",
                     "merged_at": None, "mergeable": True, "html_url": self.pr["url"], "user": {"login": "owner"},
                     "head": {"ref": "feature", "sha": self.head}, "base": {"ref": "main"}}
        self.answers = {PULLS: [{"number": 7}], PULL: self.pull}
        self.asked = []

    def run(self, argv, cwd):
        if argv[0] != "gh":
            return super().run(argv, cwd)
        if argv[1] != "api" or len(argv) != 3 or argv[2] == "graphql":
            return 1, "", "GraphQL: refused in a cloud session"
        self.asked.append(argv[2])
        if argv[2] not in self.answers:
            return 1, "", "HTTP 404"
        return 0, json.dumps(self.answers[argv[2]]), ""


@pytest.fixture(autouse=True)
def cloud_session(monkeypatch):
    monkeypatch.setenv(cloud_pass.CLOUD_ENV, "true")


def started(project, **kwargs):
    return inputs.start(project.root, project.session, run=project.run, **kwargs)


def test_the_pull_request_is_found_over_rest(tmp_path):
    # axis: the branch's pull request is asked of `repos/.../pulls`, for this repository owner's branch only
    project = Cloud(tmp_path)
    assert started(project)["pr"] == 7
    assert project.asked[0] == PULLS


def test_the_pull_request_is_viewed_over_rest_with_the_same_fields(tmp_path, monkeypatch):
    # axis: REST's pull gives the fields `gh pr view` gives
    project = Cloud(tmp_path)
    cloud = started(project, pr=7)
    assert project.asked == [PULL]
    with open(os.path.join(project.session, "pr.json"), encoding="utf-8") as fh:
        written = json.load(fh)
    assert written == {"number": 7, "title": "TITLE-SENTINEL", "headRefName": "feature",
                       "headRefOid": project.head, "baseRefName": "main", "url": project.pr["url"],
                       "state": "OPEN", "mergeable": "MERGEABLE"}
    assert cloud.pop("linksUnread") is True
    monkeypatch.delenv(cloud_pass.CLOUD_ENV)
    assert cloud == inputs.start(project.root, project.session, run=lambda argv, cwd: Project.run(project, argv, cwd))


def test_no_open_pull_request_is_an_empty_list(tmp_path):
    project = Cloud(tmp_path)
    project.answers[PULLS] = []
    assert project.refusal(lambda: started(project)).reason == "no-pull-request"


def test_an_issue_is_read_over_rest(tmp_path):
    # axis: an issue is asked of `repos/.../issues/N`
    project = Cloud(tmp_path)
    project.pull["body"] = "Closes #5"
    project.answers["repos/owner/name/issues/5"] = {"title": "ISSUE-TITLE", "body": "ISSUE-BODY"}
    ctx = started(project)
    with open(inputs.issue_text(ctx, project.session, run=project.run), encoding="utf-8") as fh:
        text = fh.read()
    assert "ISSUE-TITLE" in text and "ISSUE-BODY" in text
    assert ctx["skipped"] == [inputs.LINKS_NOT_READ]


def test_an_issue_the_body_closes_is_linked(tmp_path):
    # axis: with GitHub's list unread, an issue the body closes that cannot be read holds the start back
    project = Cloud(tmp_path)
    project.pull["body"] = "Closes #5"
    ctx = started(project)
    assert ctx["linked"] == ctx["issues"] == [5]
    assert project.refusal(lambda: inputs.issue_text(ctx, project.session, run=project.run)).reason \
        == "issue-unreadable"


def test_a_pull_request_with_no_issue_says_both_things(tmp_path):
    project = Cloud(tmp_path)
    ctx = started(project)
    inputs.issue_text(ctx, project.session, run=project.run)
    assert ctx["skipped"] == [inputs.NO_ISSUE_READ, inputs.LINKS_NOT_READ]


@pytest.mark.parametrize("given, read", [(True, "MERGEABLE"), (False, "CONFLICTING"), (None, "UNKNOWN")])
def test_mergeable_is_given_in_ghs_words(tmp_path, given, read):
    # axis: false is a conflict, and null is not decided
    project = Cloud(tmp_path)
    project.pull["mergeable"] = given
    if read == "CONFLICTING":
        assert project.refusal(lambda: started(project)).reason == "pull-request-conflicts"
    else:
        assert started(project)["pr"] == 7
    assert inputs.rest_mergeable(project.pull) == read


@pytest.mark.parametrize("state, merged_at, read", [
    ("open", None, "OPEN"), ("closed", None, "CLOSED"), ("closed", "2026-01-02T00:00:00Z", "MERGED")])
def test_state_is_given_in_ghs_words(tmp_path, state, merged_at, read):
    # axis: a closed and a merged pull request are told apart, and neither starts a review
    project = Cloud(tmp_path)
    project.pull.update(state=state, merged_at=merged_at)
    if read != "OPEN":
        assert project.refusal(lambda: started(project)).reason == "pull-request-not-open"
    assert inputs.rest_state(project.pull) == read


def test_a_state_rest_does_not_have_is_unreadable(tmp_path):
    project = Cloud(tmp_path)
    project.pull["state"] = None
    assert project.refusal(lambda: started(project)).reason == "pull-request-unreadable"


CTX = {"repo": "owner/name", "pr": 7, "repoRoot": "."}
LIVE = {"state": "open", "merged_at": None, "mergeable": None, "head": {"sha": "abc"}, "base": {"ref": "main"}}


def changed(when):
    return {"event": "base_ref_changed", "created_at": when}


def live(monkeypatch, answers):
    """The five values, with `gh api` answering from `answers` and every other `gh` call refused."""
    asked = []

    def run(self, argv, cwd, timeout=None):
        endpoint = argv[2] if argv[:2] == ["gh", "api"] and len(argv) == 3 else None
        asked.append(endpoint)
        if endpoint not in answers:
            return subprocess.CompletedProcess(argv, 1, b"", b"refused")
        return subprocess.CompletedProcess(argv, 0, json.dumps(answers[endpoint]).encode(), b"")

    monkeypatch.setattr(round_driver._VerifyCi, "_run", run)
    return test_line._read_pull_request(CTX), asked


def test_the_live_read_is_over_rest(monkeypatch):
    # axis: the pull and every page of its events, and the last base change among them
    first = [changed("2026-01-01T00:00:00Z")] + [{"event": "labeled"}] * 99
    second = [changed("2026-01-03T00:00:00Z"), {"event": "closed", "created_at": "2026-01-09T00:00:00Z"}]
    got, asked = live(monkeypatch, {PULL: LIVE, EVENTS % 1: first, EVENTS % 2: second})
    assert got == {"state": "OPEN", "mergeable": "UNKNOWN", "headRefOid": "abc", "baseRefName": "main",
                   "baseChangedAt": "2026-01-03T00:00:00Z"}
    assert asked == [PULL, EVENTS % 1, EVENTS % 2]


def test_no_events_is_no_base_change(monkeypatch):
    # axis: a page that was read and is empty; taken for one that was not read
    got, _ = live(monkeypatch, {PULL: LIVE, EVENTS % 1: []})
    assert got["baseChangedAt"] is None and "eventsUnread" not in got


@pytest.mark.parametrize("events", [{}, {EVENTS % 1: [changed("2026-01-03T00:00:00Z")] * 100}])
def test_a_page_of_events_not_read_is_said_and_the_base_still_known(monkeypatch, events):
    # axis: a page that cannot be read; what the other pages held given as the last base change, or the base lost
    got, _ = live(monkeypatch, {PULL: LIVE, **events})
    assert (got["eventsUnread"], got["baseChangedAt"], got["baseRefName"]) == (True, None, "main")


@pytest.mark.parametrize("answers", [
    {EVENTS % 1: []},
    {PULL: dict(LIVE, state="?"), EVENTS % 1: []},
])
def test_a_read_that_is_not_whole_is_no_answer(monkeypatch, answers):
    # axis: a pull request that cannot be read, or in a state nobody knows, gives nothing
    assert live(monkeypatch, answers)[0] is None


def test_outside_a_cloud_session_the_live_read_is_the_one_query(monkeypatch):
    # axis: one GraphQL query, for this pull request of this repository, and its answer read into the five values
    monkeypatch.delenv(cloud_pass.CLOUD_ENV)
    pull = {"state": "OPEN", "mergeable": "MERGEABLE", "headRefOid": "abc", "baseRefName": "main"}
    held = dict(pull, timelineItems={"nodes": [{"createdAt": "2026-01-04T00:00:00Z"}]})
    asked = []

    def run(self, argv, cwd, timeout=None):
        asked.append(argv)
        given = dict(word.split("=", 1) for word in argv[4::2])
        right = argv[:3] == ["gh", "api", "graphql"] and (
            given["owner"], given["name"], given["number"]) == ("owner", "name", "7")
        answer = {"data": {"repository": {"pullRequest": held}}}
        return subprocess.CompletedProcess(argv, 0 if right else 1, json.dumps(answer).encode() if right else b"", b"")

    monkeypatch.setattr(round_driver._VerifyCi, "_run", run)
    assert test_line._read_pull_request(CTX) == dict(pull, baseChangedAt="2026-01-04T00:00:00Z")
    assert len(asked) == 1
