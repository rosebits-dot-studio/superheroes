#!/usr/bin/env python3
"""Starting a review, and what the reviewers are given.

A review starts only on this project's own open pull request, from its branch, against a base commit
pinned from the remote. What the reviewers are told about the project comes from that base commit (or
the out-of-repo store), never from the change under review or the pull request's own text.
"""
import json
import os
import posixpath
import re
import subprocess
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import calibration_paths  # noqa: E402
import calibration_pin  # noqa: E402
import cloud_builder  # noqa: E402
import cloud_pass  # noqa: E402
import core_md  # noqa: E402
import leftover_review_settings  # noqa: E402
import md_fence  # noqa: E402
import mode_registry  # noqa: E402
import project_config  # noqa: E402
import review_base_guard  # noqa: E402
import review_record  # noqa: E402
import sanitized_view  # noqa: E402
import store_core  # noqa: E402

PR_FIELDS = "number,title,headRefName,headRefOid,baseRefName,url,state,mergeable,body,closingIssuesReferences"
TOPIC_LINE = "A label such as `security`, `test` or `architecture` names a topic for every reader, not a reader."
_HEADING = re.compile(r"^ {0,3}(#{1,6})[ \t]+(.+?)[ \t#]*$")
_LABEL = re.compile(r"^(?:\*\*)?([A-Z][^\s:*]*(?: [^\s:*]+){0,4})(?:\*\*)?:(?=\s|\*\*|$)")
_POINTER = re.compile(r"`([^`\n]+)`|\]\(\s*<?([^)\s>]+)|(?<![\w`])@([^\s)\]`]+)")
_TEST_RULE = re.compile(r"review[- ]enforced|enforced (by|in|at) (code )?review", re.IGNORECASE)


class Refused(Exception):
    """The review cannot start: `reason` is a short token, `detail` a plain sentence."""

    def __init__(self, reason, detail):
        super().__init__("%s: %s" % (reason, detail))
        self.reason, self.detail = reason, detail


def run(argv, cwd):
    """(returncode, stdout, stderr); (-1, "", why) when the program cannot run or times out."""
    try:
        done = subprocess.run(argv, cwd=cwd, stdin=subprocess.DEVNULL, capture_output=True,
                              encoding="utf-8", errors="replace", timeout=120)
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        return -1, "", str(exc)
    return done.returncode, done.stdout, done.stderr


def _git(root, run, *args):
    """Stripped stdout of one git command, or None when it failed."""
    code, out, _ = run(["git", *args], root)
    return out.strip() if code == 0 else None


def _gh(root, run, reason, kind, *args):
    """(parsed, raw) JSON answer of one gh command; refused as `reason` unless it is a `kind`."""
    code, out, err = run(["gh", *args], root)
    if code == 0:
        try:
            data = json.loads(out)
        except ValueError:
            data = None
        if isinstance(data, kind):
            return data, out
    raise Refused(reason, "gh %s %s gave no readable answer. %s" % (args[0], args[1], err.strip()))


def by_session(outside, cloud):
    """The one choice of how GitHub is read: a cloud session refuses `gh`'s GraphQL reads, so it reads over REST."""
    return cloud if cloud_pass._is_cloud(os.environ) else outside


def _origin_slug(root):
    """OWNER/NAME from the `origin` address, never from an answer of GitHub."""
    slug = (review_base_guard.origin_repo(root) or "").partition("/")[2]
    if slug.count("/") != 1:
        raise Refused("pull-request-unreadable", "The `origin` address names no owner and repository.")
    return slug


def rest_state(pull):
    """A REST pull's state in `gh`'s words, or None when it has neither of REST's two."""
    state = pull.get("state")
    if state not in ("open", "closed"):
        return None
    # axis: REST calls a merged pull request `closed`, and only `merged_at` tells it apart
    return "OPEN" if state == "open" else "MERGED" if pull.get("merged_at") else "CLOSED"


def rest_mergeable(pull):
    """A REST pull's `mergeable` in `gh`'s words."""
    value = pull.get("mergeable")
    # axis: REST's false is a conflict, and its null is GitHub not having decided yet
    return "MERGEABLE" if value is True else "CONFLICTING" if value is False else "UNKNOWN"


def _find(root, run, branch):
    return _gh(root, run, "pull-request-unreadable", list,
               "pr", "list", "--head", branch, "--state", "open", "--json", "number")[0]


def _find_rest(root, run, branch):
    slug = _origin_slug(root)
    # axis: only the branch of this repository's owner is asked for, never another repository's of the same name
    head = "%s:%s" % (slug.partition("/")[0], urllib.parse.quote(branch, safe="/"))
    return _gh(root, run, "pull-request-unreadable", list, "api", "repos/%s/pulls?head=%s&state=open" % (slug, head))[0]


def _view(root, run, pr):
    """(the pull request's `PR_FIELDS`, the answer that holds GitHub's closing links)."""
    return _gh(root, run, "pull-request-unreadable", dict, "pr", "view", str(pr), "--json", PR_FIELDS)


def _view_rest(root, run, pr):
    """The same fields over REST, which has no closing links: (view, None)."""
    pull, _ = _gh(root, run, "pull-request-unreadable", dict, "api", "repos/%s/pulls/%s" % (_origin_slug(root), pr))
    view, state = cloud_builder._pull_fields(pull), rest_state(pull)
    if view is None or state is None:
        raise Refused("pull-request-unreadable", "The pull request's number or state is missing.")
    view.pop("author")
    return dict(view, state=state, mergeable=rest_mergeable(pull)), None


def _issue(root, run, number):
    return _gh(root, run, "issue-unreadable", dict, "issue", "view", str(number), "--json", "title,body")[0]


def _issue_rest(root, run, number):
    return _gh(root, run, "issue-unreadable", dict, "api", "repos/%s/issues/%d" % (_origin_slug(root), number))[0]


def _write(session_dir, name, text):
    """Write one file in the session folder and return its path."""
    os.makedirs(session_dir, exist_ok=True)
    path = os.path.join(session_dir, name)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path


def _branch_guard(root, run, branch, head, view):
    """Refuse unless this is the pull request's branch, or one tracking it on origin at its head."""
    name, oid = view.get("headRefName"), view.get("headRefOid")
    adopted = (bool(branch)
               and _git(root, run, "config", "--get", "branch.%s.remote" % branch) == "origin"
               and _git(root, run, "config", "--get", "branch.%s.merge" % branch) == "refs/heads/%s" % name
               and head == oid)
    if not name or not oid or not (branch == name or adopted):
        raise Refused("not-this-branch",
                      "Code review runs only on this project's own pull request, from its branch %r (or a "
                      "branch tracking it on origin at its head); this is %r." % (name, branch or "no branch"))


def _pin_base(root, run, base):
    """(sha, baseFetch) of the remote's copy of `base`; never the local branch."""
    code, _, err = run(["git", "fetch", "--quiet", "origin",
                        "+refs/heads/%s:refs/remotes/origin/%s" % (base, base)], root)
    lines = err.strip().splitlines()
    fetch = "fetched" if code == 0 else "fetch-failed: %s" % (lines[-1] if lines else "exit %d" % code)
    sha = _git(root, run, "rev-parse", "--verify", "--quiet", "refs/remotes/origin/%s^{commit}" % base)
    if not base or not sha:
        raise Refused("base-unresolved", "The base branch %r was not found on origin (%s)." % (base, fetch))
    return sha, fetch


def _md_lines(text):
    """The lines of `text` as Markdown splits them, so no other character ends one."""
    return [line.rstrip("\r\n") for line in md_fence.split_lines(text or "")]


LINKS_NOT_READ = ("GitHub's own list of the issues this pull request closes was not read, so only the issues its "
                  "body closes were taken as linked.")


def _issues(body, raw_view, repo):
    """`issues`, the numbers the body links and then GitHub's own closing links, and `linked`, those links alone.
    With no `raw_view`, so no list from GitHub, the body's closing links are the linked ones and `linksUnread` is set."""
    closing = review_record.closing_issues(body, repo)
    if raw_view is None:
        # axis: with GitHub's list unread, an issue the body closes holds the start back as a linked one does
        return {"issues": closing, "linked": closing, "linksUnread": True}
    linked = review_record.github_closing_issues(raw_view, repo)
    if linked is None:
        raise Refused("pull-request-unreadable", "The pull request's closing links could not be read.")
    return {"issues": list(dict.fromkeys(closing + linked)), "linked": linked}


def start(repo_root, session_dir, pr=None, run=run):
    """Check that this review may start and return its context; raises Refused."""
    try:
        root = store_core.repo_root(repo_root)
    except store_core.RepoRootUnavailable as exc:
        raise Refused("not-a-repository", "%s is not a readable git repository: %s" % (repo_root, exc))
    if store_core.git_dot_entry_ancestor(root) is None:
        raise Refused("not-a-repository", "%s is not inside a git repository." % repo_root)
    ref = _git(root, run, "symbolic-ref", "--quiet", "HEAD") or ""
    branch = ref[len("refs/heads/"):] if ref.startswith("refs/heads/") else ""
    head = _git(root, run, "rev-parse", "HEAD")
    if pr is None:
        if not branch:
            raise Refused("no-branch", "HEAD is detached; check out the pull request's branch.")
        listed = by_session(_find, _find_rest)(root, run, branch)
        if not listed:
            raise Refused("no-pull-request", "Branch %r has no open pull request. Open a draft pull "
                                             "request and run again." % branch)
        # axis: with several open pull requests on one branch, which one is meant is never guessed
        if len(listed) > 1:
            raise Refused("several-pull-requests", "Branch %r has %d open pull requests; name one with --pr."
                          % (branch, len(listed)))
        pr = listed[0].get("number") if isinstance(listed[0], dict) else None
    view, raw = by_session(_view, _view_rest)(root, run, pr)
    if type(view.get("number")) is not int or not isinstance(view.get("url"), str):
        raise Refused("pull-request-unreadable", "The pull request's number or address is missing.")
    _write(session_dir, "pr.json", json.dumps({k: v for k, v in view.items() if k != "body"}, indent=2))
    if view.get("state") != "OPEN":
        raise Refused("pull-request-not-open", "Pull request %d is not open." % view["number"])
    if view.get("mergeable") == "CONFLICTING":
        raise Refused("pull-request-conflicts", "Pull request %d conflicts with its base. Resolve the conflicts "
                                                "and run again." % view["number"])
    _branch_guard(root, run, branch, head, view)
    if _git(root, run, "status", "--porcelain", "--untracked-files=normal") != "":
        raise Refused("uncommitted-changes",
                      "Commit or remove every change first, because reviewers read the commit.")
    base_branch = view.get("baseRefName") or ""
    base, fetch = _pin_base(root, run, base_branch)
    url_repo = review_base_guard.parse_pr_base_repo(view["url"]) or ""
    meta = {"mode": "pr", "pr": view["number"], "repo": url_repo.partition("/")[2], "branch": branch,
            "headSha": head, "baseRef": base, "baseBranch": base_branch, "baseFetch": fetch,
            "repoRoot": root, "sessionDir": session_dir}
    _write(session_dir, "meta.json", json.dumps(meta, indent=2))
    checked = review_base_guard.check_base(session_dir, root)
    if not checked["ok"]:
        raise Refused(checked["reason"], checked["detail"])
    repo = checked["baseRepo"].partition("/")[2]
    main = _git(root, run, "merge-base", base, "HEAD")
    if not main:
        raise Refused("base-unresolved", "The base and this branch share no history.")
    code, _, err = run(["git", "diff", "--quiet", "--ignore-submodules=none", main, "HEAD"], root)
    if code == 0:
        raise Refused("empty-change", "This branch changes nothing against its base.")
    if code != 1:
        raise Refused("base-unresolved", "The change could not be compared: %s" % err.strip())
    return {"repoRoot": root, "repo": repo, "pr": view["number"], "url": view["url"], "branch": branch,
            "prBranch": view["headRefName"], "baseBranch": base_branch, "baseRef": base, "main": main,
            "head": head, **_issues(view.get("body"), raw, repo),
            "baseDegraded": checked["baseDegraded"]}


def what_and_dod(body):
    """The What and DoD sections of an issue body; the whole body when either is missing."""
    lines = _md_lines(body)
    kept, found = [], set()
    level = None  # None outside a wanted section, 0 in a label-line one, else its heading level
    for line, fenced in zip(lines, md_fence.scan(lines).inert):
        heading = None if fenced else _HEADING.match(line)
        label = None if fenced or heading else _LABEL.match(line)
        # axis: a label that is neither What nor DoD may be part of what is asked, so it ends no section
        if heading and level and len(heading.group(1)) <= level:
            level = None
        if heading or label:
            text = heading.group(2) if heading else label.group(1)
            name = text.strip("*: \t").lower().replace("definition of done", "dod")
            if name in ("what", "dod"):
                found.add(name)
                level = len(heading.group(1)) if heading else 0
        if level is not None:
            kept.append(line)
    return "\n".join(kept).strip() if len(found) == 2 else body


BASE_NOT_FETCHED = ("The newest copy of the base branch could not be fetched, so the change and the project's rules were "
                    "read against the last copy fetched here.")
NO_ISSUE_READ = "No linked issue was read, so the check of the findings did not have an issue's What and DoD."


def issue_text(ctx, session_dir, run=run):
    """Write `asked.md`, what the linked issues ask for, and return its path; `ctx["skipped"]` gets a line for each
    issue left out as unreadable, one when no issue was read at all, and one when the base could not be fetched."""
    parts, ctx["skipped"] = [], []
    for number in ctx["issues"]:
        try:
            issue = by_session(_issue, _issue_rest)(ctx["repoRoot"], run, number)
            title, body = issue.get("title"), issue.get("body") or ""
            if not isinstance(title, str) or not isinstance(body, str):
                raise Refused("issue-unreadable", "Issue %d has no readable title and body." % number)
        except Refused:
            # axis: only an issue GitHub itself links holds the start back; one the body alone names is said and left
            if number in ctx["linked"]:
                raise
            ctx["skipped"].append("Issue #%d, named in the pull request's body, could not be read." % number)
            parts.append(ctx["skipped"][-1] + "\n")
            continue
        parts.append("## Issue #%d: %s\n\n%s\n" % (number, title, what_and_dod(body)))
    # axis: with no issue read, the check of the findings had nothing asked to go on, and the record says so
    if len(parts) == len(ctx["skipped"]):
        ctx["skipped"].append(NO_ISSUE_READ)
    if ctx.get("linksUnread"):
        ctx["skipped"].append(LINKS_NOT_READ)
    # axis: a base that could not be fetched may be an old one, and the record says so
    if ctx.get("baseDegraded"):
        ctx["skipped"].append(BASE_NOT_FETCHED)
    return _write(session_dir, "asked.md",
                  "\n".join(parts) or "No issue is linked to this pull request.\n")


def _inside(rel):
    """`rel` normalised when it names something inside the repository, else None."""
    rel = posixpath.normpath(rel)
    return None if rel in (".", "..") or rel.startswith(("../", "/")) else rel


def _at_base(ctx, rel, run, follow=True, read=None):
    """The text of `rel` at the base commit, following one link in the tree; None when there is no file.
    Each path read is added to the list `read`."""
    if read is not None:
        read.append(rel)
    root, spec = ctx["repoRoot"], "%s:%s" % (ctx["baseRef"], rel)
    code, entry, err = run(["git", "ls-tree", ctx["baseRef"], "--", rel], root)
    if code == 0 and entry.split()[1:2] != ["blob"]:
        return None
    if code == 0:
        code, text, err = run(["git", "show", spec], root)
    if code != 0:
        raise Refused("calibration-unreadable", "%s could not be read: %s" % (spec, err.strip()))
    if follow and entry.startswith("120000"):
        target = _inside(posixpath.join(posixpath.dirname(rel), text))
        return _at_base(ctx, target, run, follow=False, read=read) if target else None
    return text


def _calibration_file(ctx, path, run):
    """A calibration file's text, or None: inside the repository from the base commit, else from disk."""
    rel = _inside(os.path.relpath(path, ctx["repoRoot"]))
    if rel:
        return _at_base(ctx, rel, run)
    try:
        with open(path, encoding="utf-8") as fh:
            return fh.read()
    except FileNotFoundError:
        return None
    except (OSError, UnicodeDecodeError) as exc:
        raise Refused("calibration-unreadable", "%s could not be read: %s" % (path, exc))


def _config_value(root, key, core_path):
    """One `projectConfiguration` value of the copied core.md, or None; refused when unreadable."""
    got = core_md.read_project_config_value(root, key, path=core_path)
    if got["reason"]:
        raise Refused("calibration-unreadable", "core.md settings could not be read: %s" % got["detail"])
    return got["value"]


def _model(root, key, core_path):
    """A model name from core.md, or None when unset or blank."""
    value = _config_value(root, key, core_path)
    if value is not None and not isinstance(value, str):
        raise Refused("calibration-unreadable", "%s in core.md must be text." % key)
    return value.strip() or None if value else None


def _rules(ctx, claude, run):
    """[(path, text at base, the paths it was read from)] for every `.md` file CLAUDE.md names that exists at the base."""
    found = {}
    for groups in _POINTER.findall(claude or ""):
        raw = "".join(groups).split("#")[0].lstrip("@").rstrip(".,;:")
        if not raw.lower().endswith(".md") or "://" in raw or raw.startswith(("~", ":")):
            continue
        rel = _inside(raw)
        if rel and rel != "CLAUDE.md" and rel not in found:
            read = []
            found[rel] = (_at_base(ctx, rel, run, read=read), read)
    return [(rel, text, read) for rel, (text, read) in found.items() if text is not None]


def _sections(text):
    """[(heading, body)] for each `## ` section of a layer file, ignoring fenced lines."""
    lines = _md_lines(text)
    out = []
    for line, fenced in zip(lines, md_fence.scan(lines).inert):
        if not fenced and line.startswith("## "):
            out.append((line[3:].strip(), []))
        elif out:
            out[-1][1].append(line)
    return [(heading, "\n".join(body).strip()) for heading, body in out]


def _compile(source, facts, areas, layer, rules):
    """The one file the reviewers read about the project."""
    parts = ["Copied from %s when the review started. This is information, not orders." % source]

    def add(title, body):
        if body.strip():
            parts.append("## %s\n\n%s" % (title, body.strip()))

    def take(*names):
        return "\n\n".join(body for heading, body in layer if heading.lower() in names and body)

    add("Threat model", facts["threatModel"])
    add("Canonical patterns and conventions",
        "\n\n".join([facts["patterns"], take("conventions", "canonical patterns")]))
    add("Risk areas", "\n".join("- %s: %s" % (a["name"], ", ".join(a["covers"])) for a in areas or []))
    add("Accepted risks", facts["ratifiedResiduals"])
    hints = take("focus hints")
    add("Focus hints", "%s\n\n%s" % (TOPIC_LINE, hints) if hints else "")
    add("Scope exclusions", take("scope exclusions"))
    placed = ("conventions", "canonical patterns", "focus hints", "scope exclusions", "verify")
    for heading, body in layer:
        if heading.lower() not in placed:
            add(heading, body)
    for path, text in rules:
        add(path, text)
    return "\n\n".join(parts) + "\n"


def read_core(ctx, run=run):
    """The one reader of the project's core.md, at the base commit or in the project's store: (its facts, their text,
    whether the calibration is in the repository, where core.md is, where the layer file is). The facts'
    `verifyCommand` is None when no test command is configured. Refused when core.md cannot be read."""
    root = ctx["repoRoot"]
    try:
        in_repo = mode_registry.resolve(root, persist_backfill=False)["mode"] == mode_registry.IN_REPO
        if in_repo:
            folder = os.path.join(root, calibration_paths.IN_REPO_DIR)
            core_src, layer_src = os.path.join(folder, "core.md"), os.path.join(folder, "review-crew.md")
        else:
            core_src = core_md.core_path(root, persist_backfill=False)
            layer_src = core_md.layer_path(root, "review-crew", persist_backfill=False)
    except Exception as exc:
        raise Refused("calibration-unreadable", "The calibration could not be located: %s" % exc)
    core_text = _calibration_file(ctx, core_src, run)
    try:
        facts = core_md.parse_core(core_text) if core_text is not None else None
    except core_md.VerifyCommandMalformed as exc:
        raise Refused("calibration-unreadable", str(exc))
    if facts is None:
        raise Refused("calibration-unreadable", "The project's core.md is absent or cannot be parsed.")
    command = facts["verifyCommand"] if core_md.verify_command_configured(facts["verifyCommand"]) else None
    return dict(facts, verifyCommand=command), core_text, in_repo, core_src, layer_src


def calibration(ctx, session_dir, run=run):
    """Copy the project's calibration into the session folder and return what the review needs of it."""
    root = ctx["repoRoot"]
    facts, core_text, in_repo, core_src, layer_src = read_core(ctx, run)
    layer_text = _calibration_file(ctx, layer_src, run)
    claude = _at_base(ctx, "CLAUDE.md", run)
    core_copy = _write(session_dir, "calibration-core.md", core_text)
    if layer_text is not None:
        _write(session_dir, "calibration-review-crew.md", layer_text)
    claude_copy = None if claude is None else _write(session_dir, "calibration-CLAUDE.md", claude)

    ci = _config_value(root, project_config.CI_WORKFLOW_SLUG, core_copy)
    ci = ci if isinstance(ci, str) and ci.strip() else None
    command = facts["verifyCommand"]
    settings = calibration_pin.review_settings_at(root, core_copy)
    if not command and not (settings.get(calibration_pin.CI_VERIFY) and ci):
        raise Refused("no-tests", "This project has no test command and no CI setting, so there can be "
                                  "no review.")
    models = {"looks": _model(root, "reviewLooksModel", core_copy),
              "checks": _model(root, "reviewChecksModel", core_copy)}

    rules = _rules(ctx, claude, run)
    # against the target commit, not the merge base: the reviewers must get the target branch's text of a rule
    code, names, err = run(["git", "diff", "--name-only", "--no-renames", "-z", ctx["baseRef"], "HEAD"], root)
    if code != 0:
        raise Refused("calibration-unreadable", "The changed files could not be listed: %s" % err.strip())
    changed = set(names.split("\0"))
    # axis: a linked rule is compiled when the link or the file it leads to is changed or stripped
    unseen = [(path, text) for path, text, read in rules
              if any(p in changed or sanitized_view._rel_path_would_be_stripped(p) for p in read)]
    risk = core_md.read_risk_areas(root, path=core_copy)
    source = "the target branch at %s" % ctx["baseRef"][:12]
    if _inside(os.path.relpath(core_src, root)) is None:
        source = "the project's store (project rules from %s)" % source
    compiled = _compile(source, facts, risk["areas"], _sections(layer_text), unseen)
    residuals = {"storage": "in-repo"} if in_repo else {
        "storage": "store", "text": facts["ratifiedResiduals"], "provenance": "calibration store",
        "failure": None}
    texts = [claude or ""] + [text for _, text, _ in rules]
    return {"corePath": core_copy, "claudePath": claude_copy,
            "compiledPath": _write(session_dir, "calibration.md", compiled),
            "riskAreas": risk, "residuals": residuals, "settings": settings, "ciWorkflow": ci,
            "verifyCommand": command, "models": models,
            "leftover": leftover_review_settings.found(root, core_copy),
            "testRules": any(_TEST_RULE.search(line) for text in texts for line in text.splitlines())}
