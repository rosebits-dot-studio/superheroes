"""Stand-ins for the tests of the new review program: a throwaway project, a fake `gh` and a fake engine.

No test here starts a real engine, reaches the network or sleeps."""
import json
import os
import subprocess

import canon
import model_registry
import review_loop
import review_record as rr
from test_review_loop_inputs import CORE, Project, core, git, put
from test_review_record import Fake

FAILS = "the run fails"
LINK = "https://github.com/owner/name/issues/7#issuecomment-555"
WORDS = "go on without that"
CALM = {"riskAreas": [{"name": "money", "covers": ["pay.py"], "why": "w", "undo": "u"}]}


def look(*findings, **over):
    return dict({"findings": list(findings), "notRead": [], "tests": None, "missingTest": None,
                 "needsProof": None}, **over)


def finding(title="name unchecked", severity="Important", file="users.py", line=1, **over):
    return dict({"severity": severity, "title": title, "file": file, "line": line, "situation": "a blank name",
                 "effect": "the page fails", "proof": "users.py:1", "fix": "check the name"}, **over)


def entry(row, **over):
    """A check's kept entry for one raised finding."""
    keys = ("severity", "title", "file", "line", "situation", "effect", "proof", "fix")
    return dict({k: row.get(k) for k in keys}, **dict(
        {"sure": True, "from": [row["id"]], "places": [], "security": "no", "choice": False, "kind": "",
         "search": "", "repeats": None}, **over))


def kept(**over):
    """A check that keeps every finding it is asked about, marked as `over` says."""
    return lambda prompt: {"findings": [entry(row, **over) for row in listed(prompt, "The findings:\n")],
                           "dropped": []}


def settled(ok=True, severity=None, findings=(), unasked=()):
    """A fixes check that answers for every problem it was given."""
    def answer(prompt):
        pairs = listed(prompt, "`git diff refs/heads/before HEAD`.\n\n")
        return {"settled": [{"id": p["problem"]["id"], "settled": ok, "why": "users.py:1 holds",
                             "severityNow": severity, "tried": None if ok else "a guard",
                             "wouldFail": "none"} for p in pairs],
                "unasked": list(unasked), "findings": list(findings)}
    return answer


def listed(prompt, after):
    """The JSON list a prompt carries after the words `after`."""
    text = prompt.split(after, 1)[1]
    return [] if text.startswith("none") else json.JSONDecoder().raw_decode(text)[0]


DEFAULTS = {"look": look(), "findings-check": kept(), "fixes-check": settled(), "search": {"hits": []}}


class Engine:
    """A dispatch that answers by job key and keeps every job and prompt it was given.

    `answers[key]` is a payload, a function of the prompt giving one, or FAILS."""

    def __init__(self):
        self.answers, self.calls, self.runs, self.done = {}, [], {}, {}
        self.after_open = None

    def __call__(self, **job):
        folder, kind = job["run_dir"], job["expected_result_kind"]
        key = job["order_id"].split("-", 2)[2].rsplit("-", 1)[0]
        if folder not in self.done:
            os.makedirs(folder, exist_ok=True)
            put(folder, "journal", "opened\n")
            with open(job["prompt_path"], encoding="utf-8") as fh:
                prompt = fh.read()
            self.calls.append(dict(job, key=key, prompt=prompt))
            head = git(job["repo_root"], "rev-parse", "HEAD")
            answer = self.answers.get(key, DEFAULTS[kind])
            if answer == FAILS:
                self.done[folder] = {"ok": False, "terminal": True, "attempts": 1, "reason": "forfeit",
                                     "detail": "boom"}
            else:
                payload = answer(prompt) if callable(answer) else answer
                self.done[folder] = {"ok": True, "terminal": True, "attempts": 1, "resultKind": kind,
                                     kind: payload, "engagement": {"read": "engaged"},
                                     "sanitizedView": {"headSha": head}}
                self.runs[folder] = {"source": job["seat"]["vendor"], "engineModel": job["seat"]["model"],
                                     "viewHeadSha": head, "graded": True, "runKind": "review",
                                     "observation": {"tokens": 1, "wallSeconds": 1, "read": "engaged"}}
            if self.after_open:
                self.after_open(folder)
        return self.done[folder]

    def keys(self):
        return [call["key"] for call in self.calls]

    def call(self, key):
        return next(call for call in self.calls if call["key"] == key)


class World:
    """One project with an open pull request, and everything the program reaches outside itself."""

    def __init__(self, tmp, change=None, base=None, config=None, verify="pytest -q"):
        files = dict({CORE: core(verify=verify, config=dict(CALM, **(config or {})))}, **(base or {}))
        self.project = Project(tmp, base=files, change=change)
        self.root, self.session = self.project.root, self.project.session
        self.engine, self.github = Engine(), Fake()
        self.tests_run, self.test_codes = [], []
        self.comment = {"id": 555, "issue_url": "https://api.github.com/repos/owner/name/issues/7",
                        "body": canon.ruling_record("2026-10-18", "12:00", WORDS, "this change")}
        self.seams = {
            "dispatch": self.engine, "run": self.project.run, "readers": self.readers(),
            "live": (list(model_registry.vendors()), None), "run_command": self.run_command,
            "pull_request": lambda ctx: {"state": "OPEN", "mergeable": "MERGEABLE", "headRefOid": self.head(),
                                         "baseRefName": "main", "baseChangedAt": None},
            "read_record": lambda pr, repo: rr.read(pr, repo, self.readers()),
            "write_record": lambda path, root, **kw: rr.write(path, root, self.readers(), **kw)}

    def readers(self):
        return dict(self.github.readers(), **{
            "pr_meta": lambda pr, repo: {"head": self.head(), "body": "", "issues": []},
            "engine_run": lambda folder: (self.engine.runs.get(folder), None),
            "finding_risk": lambda *args: False,
            "owner_ruling_comment": lambda repo, comment: self.comment})

    def head(self):
        return git(self.root, "rev-parse", "HEAD")

    def run_command(self, argv, **kwargs):
        self.tests_run.append(argv)
        code = self.test_codes.pop(0) if self.test_codes else 0
        return subprocess.CompletedProcess(argv, code)

    def call(self, verb, *args):
        return review_loop.call([verb, "--session-dir", self.session, *args], self.seams)

    def start(self, *args, replay="no"):
        options = ["--repo-root", self.root, "--maker", "anthropic", "--lane", "full"]
        if replay:
            options += ["--replay", replay]
        return self.call("start", *options, *args)

    def drive(self, out):
        """Go on while the program needs nothing but another call or its test run."""
        while out["action"] in ("again", "run-tests"):
            if out["action"] == "run-tests":
                self.call("tests")
            out = self.call("next")
        return out

    def run(self, *args, **kwargs):
        return self.drive(self.start(*args, **kwargs))

    def write(self, name, value):
        put(self.session, name, json.dumps(value))

    def commit(self, text="a = 3\n", file="users.py"):
        return self.project.commit({file: text})

    def answer(self, out, done="fixed", commits=None, how="users.py:1", makers=("anthropic",)):
        """Write `answers.json` for every problem of a `fix`, after a commit when one is said to be fixed."""
        if commits is None:
            commits = [self.commit("a = %d\n" % (out["turn"] + 2))] if done == "fixed" else []
        rows = [{"id": p["id"], "done": done, "how": how} for p in listed(out["prompt"], "The problems:\n")]
        self.write("answers.json", {"answers": rows, "commits": commits,
                                    **({} if makers is None else {"makers": makers})})

    def fix(self, out, **kwargs):
        self.answer(out, **kwargs)
        return self.drive(self.call("next"))

    def record(self):
        return rr.read(7, "owner/name", self.readers())

    def records(self):
        return len(self.github.marked())
