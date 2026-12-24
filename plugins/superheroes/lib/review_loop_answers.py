#!/usr/bin/env python3
"""Every check on what a reviewer or a builder answered (#2720).

Pure: dicts in, new dicts out. A finding a look raised leaves the check of the findings only kept,
dropped with a file and line that proves it wrong, or still open.
"""
import posixpath
import re

from loop_plan_common import BLOCKING
from review_findings_schema import OUTCOMES
from review_loop_shapes import (ENDED_NOT_REVIEWED, ENDED_REVIEWED, GUIDANCE, LEAVE_FOR_OWNER, OPEN_PROBLEMS,
                                OUT_OF_SCOPE, RULING_KINDS, WAITING)

# A path-like token with a letter in it, a colon and a line number; never a clock time or a URL port.
_FILE_LINE = re.compile(r"(?<![\w./:-])(?=[\w./-]*[A-Za-z_])[\w./-]+:(\d+)(?:-\d+)?")

# What `notRead` says of a file it names: only unchanged parts were left, or perhaps more than those.
_UNCHANGED = re.compile(r"\bunchanged\b", re.I)
_MORE = re.compile(r"\b(?:changed|changes|new|newly|added|adds|edited|modified|rewritten|rewrite|moved|removed|deleted"
                   r"|but|except|plus|with|also)\b", re.I)
_NOTHING = ("none", "nothing", "n/a")
# A word of an entry, and what makes it name a path: a `/`, or an ending of a dot and letters or digits, a letter first.
_WORD = re.compile(r"[\w./-]+")
_PATH_LIKE = re.compile(r"/|\.[^\W\d_][^\W_]*$")
# A name in quotes, its line numbers left out, which may be a file with neither, like `Makefile`.
_QUOTED = re.compile(r"([`'\"])([\w./-]+)(?::[\d, -]+)?\1")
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


def _around(text, path):
    """`text` split at each mention of `path` as a whole path, not inside a longer one; one part when it names none."""
    return re.split(r"(?<![\w./-])(?:\./)?" + re.escape(path) + r"(?![\w/-]|\.\w)", text)


def unread(payload, files, test_files=(), touched=None):
    """The files a look left unread, those of them that are test files it gave no account of (`untold`), and what
    else it said it did not read. `touched` has each file's changed lines."""
    missed, other, untold, touched = set(), set(), set(), touched or {}
    for entry in payload["notRead"]:
        named, said = [path for path in files if len(_around(entry, path)) > 1], entry
        for path in named:
            said = " ".join(_around(said, path))
        # axis: what an entry says of a second file, changed or not, may not be what it says of this one
        second = len(named) > 1 or _QUOTED.search(said) or any(
            _PATH_LIKE.search(word.rstrip("._-")) for word in _WORD.findall(said))
        # axis: line numbers never decide it; only words that say no more than unchanged parts were left clear a file
        if second or _MORE.search(said) or not _UNCHANGED.search(said):
            missed.update(named)
        if not named and entry.strip() and entry.strip().lower() not in _NOTHING:
            other.add(entry)
    for path in [path for path in test_files if touched.get(path) != []]:
        rows = [row for row in payload.get("tests") or [] if len(_around(row["file"], path)) > 1]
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


def sort_problems(problems, rulings=(), ordered=()):
    """Each problem into exactly one of fix, held, leftover, ruled or inherited. `ordered` are the ids of those the
    advisor ordered a fix for: one is held only by a ruling."""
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
        elif kind == LEAVE_FOR_OWNER:
            # axis: a problem the advisor leaves for the owner is held, in the advisor's words, and never fixed
            row.update(ruling=dict(ruling), why="%s (%s)" % (ruling["note"], ruling["link"]))
            bucket = "held"
        elif "inherited" in row:
            bucket = "inherited"
        elif row.get("choice") and kind != GUIDANCE and row["id"] not in ordered:
            bucket = "held"
        elif must_fix(row) or row.get("choice") or row["id"] in ordered:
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
    """Each problem, and each finding merged into it, beside the builder's answer to the problem."""
    return [{"problem": {key: one[key] for key in _PAIRED if key in one}, "answer": dict(answers[p["id"]])}
            for p in problems for one in (p, *p.get("mergedReports", ()))]


def _worst(rows):
    """The first of the rows with the worst severity a finding can carry; one that is none of these ranks as None. Never raises."""
    order = ("Critical", None, "Important", "Minor", "Nit")
    return min(rows, key=lambda row: order.index(row.get("severity") if row.get("severity") in order else None))


def _own_answer(one, severity, rows):
    """What the check's rows for this one finding say of it; with none to use, it is open at the group's `severity`."""
    own = [row for row in rows if row["id"] == one["id"]]
    failed = [{"severity": row["severityNow"] or severity, "tried": row["tried"], "why": row["why"]}
              for row in own if row["settled"] is False]
    if failed:
        return _worst(failed)
    if own and all(row["settled"] is True and row["why"].strip() for row in own):
        return {"settledWhy": "; ".join(row["why"] for row in own), "wouldFail": own[0]["wouldFail"]}
    return {"severity": severity, "why": "the check gave no answer"}


def check_fixes(problems, payload, turn):
    """What the check of the fixes settled, left open and newly found."""
    settled, still = [], []
    for problem in problems:
        # axis: a finding merged into the problem is judged by its own answer, so none is settled by another's
        own = [_own_answer(one, problem["severity"], payload["settled"]) for one in (problem, *problem.get("mergedReports", ()))]
        left = [one for one in own if "settledWhy" not in one]
        if left:
            # axis: of several findings not settled, the worst one gives the problem its severity
            still.append(dict(problem, **_worst(left)))
        else:
            whys = [one["settledWhy"] for one in own]
            settled.append(dict(problem, settledWhy="; ".join(whys), cited=all(map(cites, whys)),
                                wouldFail=own[0]["wouldFail"]))
    fit, refused = _sift(payload["findings"], "F%s" % turn)
    new = [_unmarked(row, True, [], unanswered=False) for row in fit]
    return {"settled": settled, "open": still, "new": new, "refused": refused,
            "unasked": list(payload["unasked"])}


def take_hits(problem, payload, touched, number):
    """The search's hits: raised findings on lines the change `touched`, the places of all others."""
    seen = {posixpath.normpath(spot) for spot in ("%s:%s" % (problem["file"], problem["line"]), *problem.get("places", ()))}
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


NOT_SETTLED = "review-not-settled"  # the reason every reader gives for a record `unsettled` names something of


def unsettled(record):
    """What a review record's `ending` block leaves unsettled, as plain lines: none when it is settled or the record has
    no block. Never raises."""
    from review_loop_shapes import ENDINGS
    if not isinstance(record, dict) or "ending" not in record:
        return []
    block = record["ending"]
    # axis: a block whose word or item lists cannot be read is never settled
    if not (isinstance(block, dict) and block.get("ending") in ENDINGS and all(
            isinstance(block.get(key), list) and all(isinstance(item, dict) for item in block[key])
            for key in ("open", "held"))):
        return ["the review's ending cannot be read"]
    lines, not_run = [], block.get("notRun")
    # axis: a change nobody reviewed, or an abandoned review, is never settled
    if block["ending"] == ENDED_NOT_REVIEWED or record.get("abandoned"):
        why = ": %s" % not_run[0] if isinstance(not_run, list) and not_run else ""
        lines.append("not reviewed, or the review was abandoned" + why)
    # axis: an open must-fix problem is never settled, whatever the ending word; one with no severity counts as must-fix
    lines += ["open and must be fixed: %s · %s · %s" % (item.get("id"), item.get("severity"), item.get("title"))
              for item in block["open"] if item.get("severity") is None or must_fix(item)]
    # axis: a Critical held for the owner is never settled
    lines += ["held for the owner: %s · %s · %s" % (item.get("id"), item.get("severity"), item.get("title"))
              for item in block["held"] if item.get("severity") == "Critical"]
    # axis: open problems the items do not mark, such as one no check answered, are never settled
    if block["ending"] == OPEN_PROBLEMS and not lines:
        lines.append("the review ended with open problems")
    return lines
