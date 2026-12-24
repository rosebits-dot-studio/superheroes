#!/usr/bin/env python3
"""Every check on what a reviewer or a builder answered (#2720).

Pure: dicts in, new dicts out. A finding a look raised leaves the check of the findings only kept,
dropped with a file and line that proves it wrong, or still open.
"""
import posixpath
import re

from loop_plan_common import BLOCKING
from review_findings_schema import OUTCOMES
from review_loop_shapes import (ENDED_NOT_REVIEWED, ENDED_REVIEWED, GUIDANCE, OPEN_PROBLEMS, OUT_OF_SCOPE,
                                RULING_KINDS, WAITING)

# A path-like token with a letter in it, a colon and a line number; never a clock time or a URL port.
_FILE_LINE = re.compile(r"(?<![\w./:-])(?=[\w./-]*[A-Za-z_])[\w./-]+:(\d+)(?:-\d+)?")

# Line ranges right after a path, with nothing but a remark in brackets behind them.
_SPAN = r"\d+(?:\s*[-\u2013]\s*\d+)?"
_SPANS = (r"(?:\s*:\s*|[\s,(]+lines?\s+)(" + _SPAN + r"(?:\s*(?:,|and)\s*" + _SPAN + r")*)"
          r"(?=\s*(?:\)|\([^()\d]*\))?\s*\.?\s*$)")
# An entry that names unchanged parts of a file and nothing else.
_UNCHANGED = re.compile(r"[\s(:,-]*(?:(?:only|just|the|its|all)\s+)*unchanged"
                        r"(?:\s+(?!(?:and|or|but|except|plus|with|also|new|added|changed)\b)[\w-]+){0,4}[\s).]*", re.I)
_NOTHING = ("none", "nothing", "n/a")
_, _SHOWN_WRONG, _CRAFT, _, _RULING = OUTCOMES
_INHERITABLE = (_SHOWN_WRONG, _RULING, _CRAFT)
_PAIRED = ("id", "severity", "title", "file", "line", "situation", "effect", "proof", "places",
           "tried", "why")


def cites(text):
    """Whether `text` names a file and a line from 1, in the digits of any script."""
    return any(int(digit) for line in _FILE_LINE.findall(text) for digit in line)


def _sift(findings, prefix):
    """Number the findings, and set apart each with no line or no consequence."""
    fit, refused = [], []
    for n, finding in enumerate(findings, 1):
        row = dict(finding, id="%s-%d" % (prefix, n))
        if row["line"] is None or row["line"] < 1:
            refused.append(dict(row, refusedWhy="no line"))
        elif not row["effect"].strip():
            refused.append(dict(row, refusedWhy="no consequence"))
        else:
            fit.append(row)
    return fit, refused


def _unmarked(finding, sure, sources, **extra):
    """A finding no check of the findings marked, in a problem's shape."""
    return dict(finding, sure=sure, places=[], choice=False, kind="", search="", repeats=None,
                **{"from": sources}, **extra)


def raise_findings(label, payload):
    """A look's findings, with ids, split into raised and refused."""
    raised, refused = _sift(payload["findings"], "L%s" % label)
    return {"raised": raised, "refused": refused}


def _names(text, path, then=""):
    """The match of `path` in `text` as a whole path, not inside a longer one, with `then` right after it."""
    return re.search(r"(?<![\w./-])(?:\./)?" + re.escape(path) + r"(?![\w/-]|\.\w)" + then, text)


def _leaves(entry, path, lines, final):
    """Whether a `notRead` entry says the look left a changed part of `path`; `lines` are its changed lines."""
    entry = entry if "`" in path else entry.replace("`", "")
    # axis: a second range that names the file again is one more range of it
    entry = re.sub(r"(\d)\s*(?:,|;|,?\s+and)\s+(?:\./)?" + re.escape(path) + r"(?:\s*:\s*|\s+lines?\s+)(?=\d)", r"\1, ", entry)
    named = _names(entry, path)
    if not named:
        return False
    # axis: ranges stand for the whole entry only when it names the file once
    spans = _names(entry, path, _SPANS) if not _names(entry[named.end():], path) else None
    if spans and lines is not None:
        # axis: line ranges that hold no changed line leave nothing of the change unread
        ends = [re.findall(r"\d+", span) for span in re.split(r",|and", spans.group(1))]
        return any(int(end[0]) <= line <= int(end[-1]) for end in ends for line in lines)
    # axis: a second try that names only unchanged parts has read what changed
    return not (final and _UNCHANGED.fullmatch(entry[:named.start()] + " " + entry[named.end():]))


def unread(payload, files, test_files=(), touched=None, final=False):
    """The files a look left unread, those of them that are test files it gave no account of (`untold`), and what
    else it said it did not read. `touched` has each file's changed
    lines; `final` is for the second try."""
    missed, other, untold, touched = set(), set(), set(), touched or {}
    for entry in payload["notRead"]:
        left = [path for path in files if _leaves(entry, path, touched.get(path), final)]
        missed.update(left)
        if not left and entry.strip() and entry.strip().lower() not in _NOTHING:
            other.add(entry)
    for path in [path for path in test_files if touched.get(path) != []]:
        rows = [row for row in payload.get("tests") or [] if _names(row["file"], path)]
        if not rows or any(not row["catches"].strip() for row in rows):
            untold.add(path)
    return {"files": sorted(missed | untold), "other": sorted(other), "untold": sorted(untold)}


def _inherits(problem, entry):
    """Whether an earlier outcome settles this repeat of it."""
    if not entry or entry.get("outcome") not in _INHERITABLE or not str(entry.get("link") or "").strip():
        return False
    return entry["outcome"] != _CRAFT or (problem["severity"] == "Minor" and problem["security"] != "yes")


def check_findings(raised, payload, earlier=(), final=False, prefix="C"):
    """Account for every raised finding: a problem, a drop with its proof, or still to ask.
    `prefix` numbers the entries that name no raised finding."""
    by_id = {row["id"]: row for row in raised}
    past = {entry["id"]: entry for entry in earlier}
    problems, used, own = [], set(), 0
    for entry in payload["findings"]:
        sources = [i for i in entry["from"] if i in by_id]
        ident = next((i for i in sources if i not in used), None)
        if ident is None:
            own += 1
            ident = "%s-%d" % (prefix, own)
        used.add(ident)
        problem = dict(entry, id=ident, unanswered=False, **{"from": sources})
        before = past.get(entry["repeats"])
        if _inherits(problem, before):
            problem["inherited"] = dict(before)
        problems.append(problem)
    kept = {i for problem in problems for i in problem["from"]}
    dropped = {}
    for drop in payload["dropped"]:
        ident = drop["id"]
        if ident in by_id and ident not in kept and ident not in dropped and cites(drop["why"]):
            dropped[ident] = dict(by_id[ident], why=drop["why"], security=drop["security"])
    ask = [i for i in by_id if i not in kept and i not in dropped]
    if final:
        problems += [_unmarked(by_id[i], False, [i], security="no", unanswered=True) for i in ask]
        ask = []
    return {"problems": problems, "dropped": list(dropped.values()), "ask": ask}


def must_fix(problem):
    """Whether a problem may not be left open."""
    return (problem["severity"] in BLOCKING or problem.get("security") == "yes"
            or problem.get("unanswered") is True)


def sort_problems(problems, rulings=()):
    """Each problem into exactly one of fix, held, leftover, ruled or inherited."""
    latest = {}
    for ruling in rulings:
        if ruling["ruling"] not in RULING_KINDS:
            raise ValueError("unknown ruling %r" % ruling["ruling"])
        latest[ruling["id"]] = ruling
    out = {key: [] for key in ("fix", "held", "leftover", "ruled", "inherited")}
    for problem in problems:
        row, ruling = dict(problem), latest.get(problem["id"])
        kind = ruling["ruling"] if ruling else None
        if kind == OUT_OF_SCOPE:
            row["ruling"] = dict(ruling)
            bucket = "ruled"
        elif "inherited" in row:
            bucket = "inherited"
        elif row.get("choice") and kind != GUIDANCE:
            bucket = "held"
        elif must_fix(row) or row.get("choice"):
            bucket = "fix"
            if kind == GUIDANCE:
                row["guidance"] = ruling["note"]
        else:
            bucket = "leftover"
        out[bucket].append(row)
    return out


def builder_answers(payload, ids):
    """One answer for each id, or a fault naming the ids that have none."""
    rows = payload.get("answers") if isinstance(payload, dict) else None
    if not isinstance(rows, list) or not all(isinstance(row, dict) for row in rows):
        return {"answers": {}, "fault": "no answers list for: %s" % ", ".join(ids)}
    answers, bad = {}, []
    for ident in ids:
        found = [row for row in rows if row.get("id") == ident]
        row = found[0] if len(found) == 1 else {}
        how = row.get("how")
        if row.get("done") in ("fixed", "not a problem") and isinstance(how, str) and how.strip():
            answers[ident] = {"done": row["done"], "how": how}
        else:
            bad.append(ident)
    if bad:
        return {"answers": {}, "fault": "no usable answer for: %s" % ", ".join(bad)}
    return {"answers": answers, "fault": None}


def pair(problems, answers):
    """Each problem beside the builder's answer to it."""
    return [{"problem": {key: p[key] for key in _PAIRED if key in p}, "answer": dict(answers[p["id"]])}
            for p in problems]


def check_fixes(problems, payload, turn):
    """What the check of the fixes settled, left open and newly found."""
    settled, still = [], []
    for problem in problems:
        rows = [row for row in payload["settled"] if row["id"] == problem["id"]]
        if rows and all(row["settled"] is True and row["why"].strip() for row in rows):
            settled.append(dict(problem, settledWhy=rows[0]["why"], wouldFail=rows[0]["wouldFail"]))
            continue
        failed = next((row for row in rows if row["settled"] is False), None)
        if failed:
            still.append(dict(problem, severity=failed["severityNow"] or problem["severity"],
                              tried=failed["tried"], why=failed["why"]))
        else:
            still.append(dict(problem, why="the check gave no answer"))
    fit, refused = _sift(payload["findings"], "F%s" % turn)
    new = [_unmarked(row, True, [], unanswered=False) for row in fit]
    return {"settled": settled, "open": still, "new": new, "refused": refused,
            "unasked": list(payload["unasked"])}


def take_hits(problem, payload, touched, number):
    """The search's hits: raised findings on lines the change `touched`, the places of all others."""
    seen = {"%s:%s" % (problem["file"], problem["line"]), *problem.get("places", ())}
    raised, outside = [], []
    for hit in payload["hits"]:
        # axis: a path written another way, such as with a leading ./, is the same file
        hit = dict(hit, file=posixpath.normpath(hit["file"]))
        spot = "%s:%d" % (hit["file"], hit["line"])
        if spot in seen:
            continue
        seen.add(spot)
        # axis: a hit on an unchanged line of a changed file is outside the change
        if hit["line"] not in touched.get(hit["file"], ()):
            outside.append({"file": hit["file"], "line": hit["line"]})
            continue
        raised.append({
            "id": "S%s-%d" % (number, len(raised) + 1), "severity": problem["severity"],
            "title": "Same mistake: %s" % problem["kind"], "file": hit["file"], "line": hit["line"],
            "situation": problem["situation"], "effect": problem["effect"], "proof": hit["what"],
            "fix": problem["fix"]})
    listing = {"kind": problem["kind"], "hits": outside} if outside else None
    return {"raised": raised, "outside": listing}


def ending(not_run, held, still_open):
    """The one of `review_loop_shapes.ENDINGS` the review ends with."""
    if not_run:
        return ENDED_NOT_REVIEWED
    if held:
        return WAITING
    if any(must_fix(problem) for problem in still_open):
        return OPEN_PROBLEMS
    return ENDED_REVIEWED
