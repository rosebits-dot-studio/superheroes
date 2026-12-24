"""The record of a review by the new program: its account, its write and what a later review reads back.

The record itself, its status and its posting stay with `review_record`, the one record writer.
"""
from __future__ import annotations

import json
import os
import sys

_LIB_DIR = os.path.dirname(os.path.abspath(__file__))
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)

import finding_outcomes  # noqa: E402
import review_findings_schema as rfs  # noqa: E402
import review_loop_shapes  # noqa: E402
import review_record as rr  # noqa: E402
from review_record_session import MERGED_INTO_FORMAT  # noqa: E402

FIXED, SHOWN_WRONG, CRAFT, HELD, RULING = rfs.OUTCOMES
DECIDED_BY = {"advisor": finding_outcomes.SCOPE_RULING, "owner": finding_outcomes.OWNER_RULING}
LEFTOVER_REASON = "small, listed and not fixed in this review"
CARRIED = "E-"
NARROWER_FIX = "narrower-fix"  # the cap choice that orders one more fix
_ITEM_TEXTS = ("situation", "effect", "proof", "fix")
_WRITER_STAMPS = ("sheetPart", "inRiskArea", rr.HELD_FIELD, rr.NOT_ON_RECORD_FIELD)


def _bad(detail):
    return rr.Refusal("review-account-invalid", detail)


def _carried(fid, taken):
    """An earlier record's finding id as this review shows it; `taken` are the ids that record holds."""
    if fid.startswith(CARRIED):
        return fid
    fid = CARRIED + fid
    while fid in taken:
        fid = CARRIED + fid
    return fid


def _ids(record):
    return {f.get("id") for f in record.get("findings") or []}


def _identity(f):
    """The account fields that name a finding, with its stored key when an earlier record gave it one."""
    row = {k: f.get(k) for k in ("id", "title", "severity", "file", "line")}
    return dict(row, findingKey=f["key"]) if f.get("key") else row


def _wrong(reason):
    return {"outcome": SHOWN_WRONG, "reason": reason, "grade": {"verdict": "wrong", "reason": reason}}


def _decision(ruling):
    """The `decidedBy` a ruling cites: the advisor's is a scope ruling, the owner's an owner ruling."""
    if ruling.get("by") not in DECIDED_BY:
        raise _bad(f"a ruling by {ruling.get('by')!r}")
    return {"kind": DECIDED_BY[ruling["by"]], "ref": {"url": ruling.get("link"), "words": ruling.get("note")}}


def merged_reason(into):
    """The reason of a finding merged into `into`."""
    return MERGED_INTO_FORMAT.format(into).lstrip()


def _outcome(f, by_id, seen=()):
    """The record's outcome fields for what became of one finding. No lawful outcome is a refusal."""
    became, why = f.get("became"), f.get("why")
    if became == "fixed" and f.get("confirmedAt"):
        return {"outcome": FIXED, "reason": f"fixed, confirmed at {f['confirmedAt']}"}
    if became == "dropped":
        return _wrong(why)
    if became == "leftover":
        return {"outcome": CRAFT, "reason": f"{LEFTOVER_REASON}: {why}" if why else LEFTOVER_REASON}
    if became == "open":
        return {"outcome": None, "reason": why}
    if became == "held":
        return {"outcome": HELD, "reason": why or "waits for the owner's answer"}
    if became == "ruled":
        ruling = f.get("ruling") or {}
        return {"outcome": RULING, "reason": why or f"ruled {ruling.get('ruling')}", "decidedBy": _decision(ruling)}
    if became == "inherited":
        earlier = f.get("inherited") or {}
        outcome = earlier.get("outcome")
        reason = f"settled in an earlier review as {earlier.get('id')} ({earlier.get('link')})"
        if outcome == SHOWN_WRONG:
            return _wrong(reason)
        if outcome in (FIXED, CRAFT, RULING):
            cited = {"decidedBy": earlier["decidedBy"]} if outcome == RULING and earlier.get("decidedBy") else {}
            return {"outcome": outcome, "reason": reason, **cited}
    into = f.get("into")
    if became == "merged" and into in by_id and into not in seen:
        # axis: the mark `merged_into` reads, at the end of a merged finding's reason
        return dict(_outcome(by_id[into], by_id, (*seen, f["id"])), reason=merged_reason(into))
    raise _bad(f"finding {f.get('id')}: no record outcome for {became!r} as given")


def _row(f, by_id):
    """One account finding: this review's mapped to its outcome, or a relisted one as it stands."""
    if "became" not in f:
        return dict(f)
    return dict(_identity(f), **{k: f.get(k) or "" for k in _ITEM_TEXTS}, consequence=f.get("effect") or "",
                security=f.get("security"), tried=f.get("tried"), why=f.get("why"), **_raised_by(f),
                # axis: a problem no check answered is marked, so whoever reads the record holds for it at any severity
                **({"unanswered": True} if f["became"] == "open" and f.get("unanswered") else {}),
                **_outcome(f, by_id))


def _raised_by(f):
    """The reviewer that raised `f`, as a field; no field when none is known."""
    return {"raisedBy": f["raisedBy"]} if f.get("raisedBy") else {}


def _item(row):
    """The `open` or `held` item of an unsettled account finding, with its severity as the code stands now."""
    tried = row.get("tried") if row.get("outcome") == HELD else row.get("tried") or ""
    return dict({k: row.get(k) or "" for k in _ITEM_TEXTS}, id=row["id"], severity=row.get("severity"),
                title=row.get("title"), file=row.get("file") or "", line=row.get("line"),
                security=row.get("security"), tried=tried, why=row.get("why"),
                **({"unanswered": True} if row.get("unanswered") and row.get("outcome") is None else {}))


def sweep_candidates(problems):
    """The searches the project's setting turned off, one for each of `problems`, as the record keeps them."""
    return [dict({k: p.get(k) for k in ("id", "severity", "title", "file", "line")}, searchDescription=p["search"],
                 findingKey=rr._key(_identity(p)), round=1, sweepId=f"search-{n}") for n, p in enumerate(problems, 1)]


def _outside(outside):
    """One `outsideThisPR` entry per kind of mistake the searches found elsewhere."""
    kinds = {}
    for x in outside:
        for h in x["hits"]:
            hits = kinds.setdefault(x["kind"], [])
            hits.append({"id": f"{x['from']}.{len(hits) + 1}", "title": x["kind"], "file": h["file"],
                         "line": h.get("line")})
    return [{"source": {"kind": "sweep", "name": "search", "sweepId": kind}, "hits": hits}
            for kind, hits in kinds.items()]


def account(data):
    """Today's account of this review, its `ending` block's finding lists filled from the findings."""
    ctx, findings = data["ctx"], data["findings"]
    by_id = {f["id"]: f for f in findings}
    rows = [_row(f, by_id) for f in findings]
    mine = [row for f, row in zip(findings, rows) if "became" in f]
    opened = [_item(r) for r in rows if r.get("outcome") is None]
    held = [_item(r) for r in rows if r.get("outcome") == HELD]
    dropped = [{"id": r["id"], "title": r["title"], "file": r["file"] or "", "line": r["line"], "why": r["reason"],
                "security": r["security"]} for r in mine if r["outcome"] == SHOWN_WRONG]
    leftovers = [f"{r['id']} · {r['title']} ({r['file']}:{r['line']})" for r in mine if r["outcome"] == CRAFT]
    # the record counts rounds; `cap` counts the fix-and-check turns after the first round
    rounds, cap = data["rounds"], data["cap"] + 1
    settings = {k: True for k, v in (data.get("settings") or {}).items() if k in rr.REVIEW_SETTING_NAMES and v is True}
    return {
        "schema": rr.ACCOUNT_SCHEMA, "pr": ctx["pr"], "repo": ctx.get("repo"), "sessionId": data["session"],
        "lane": data.get("lane"), "finalCommit": ctx["head"], "reviewBase": ctx["baseRef"], "baseRef": ctx["baseRef"],
        "makers": data["makers"],
        "rounds": {"count": rounds, "cap": cap, "stoppedAtCap": rounds >= cap and bool(opened)},
        "pinnedRiskAreas": data.get("riskAreas"), "pinnedResiduals": data.get("residuals"),
        "reviewers": [dict({k: s.get(k) for k in ("name", "vendor", "model", "ran", "runDir", "commit", "step")}, planned=True)
                      for s in data["seats"]],
        # axis: every look's and check's full answer is posted with the record and linked from it
        "rawFindingsFiles": list(data["raw"]),
        "findings": rows,
        "refused": [{"title": x["title"], "reason": x["refusedWhy"]} for x in data.get("refused") or []],
        "goAheads": data.get("goAheads") or [],
        "outsideThisPR": _outside(data.get("outside") or []),
        "ending": dict(data["ending"], open=opened, held=held, dropped=dropped, leftovers=leftovers),
        **({"reviewSettings": settings} if settings else {}),
        **({"provenCopies": data["proven"]} if data.get("proven") else {}),
        **({"sweepCandidates": data["candidates"]} if data.get("candidates") is not None else {}),
        **({"sessionCost": data["cost"]} if data.get("cost") else {}),
        **({"abandoned": {"reason": data["abandoned"]}} if data.get("abandoned") else {}),
    }


def write(data, session_dir, writer=rr.write):
    """Write `account.json` in the session folder and post it with the one record writer. A refusal is returned."""
    def go():
        acct = account(data)
        path = os.path.join(session_dir, "account.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump(acct, fh)
        # as the session writer does: name the findings closed as wrong, which the writer still needs a grade for
        closed = {rr._key(r) for r in acct["findings"] if r.get("outcome") == SHOWN_WRONG}
        return writer(path, data["ctx"]["repoRoot"], **({"verifier_closed": closed} if closed else {}))
    return rr._guarded(go)


def _ruling_fault(ctx, ruling, findings, residuals, rd):
    """Why one ruling cannot be acted on, or None when the record write will find it on record."""
    if not all(isinstance(ruling.get(k), str) and ruling[k].strip() for k in ("id", "link", "note")):
        return "a ruling needs a finding id, a link and the words"
    if ruling.get("ruling") not in review_loop_shapes.RULING_KINDS or ruling.get("by") not in DECIDED_BY:
        return "unknown kind of ruling"
    finding = next((f for f in findings if f.get("id") == ruling["id"]), None)
    if finding is None:
        return "no finding has that id"
    # axis: a ruling settles every finding merged into the one it names, so it must hold for each of them
    merged = [f for f in findings if f.get("became") == "merged" and f.get("into") == ruling["id"]]
    if ruling["ruling"] == review_loop_shapes.LEAVE_FOR_OWNER:
        # axis: only the advisor leaves a problem for the owner
        if ruling["by"] != "advisor":
            return "only the advisor leaves a problem for the owner"
        critical = "a Critical is never left for the owner"
        # axis: the finding the ruling names is no Critical
        if finding.get("severity") == "Critical":
            return critical
        # axis: no finding merged into it is a Critical
        if any(f.get("severity") == "Critical" for f in merged):
            return critical
    faults = (_on_record_fault(ctx, _decision(ruling), _identity(f), residuals, rd) for f in [finding, *merged])
    return next((why for why in faults if why), None)


def inherited_fault(ctx, finding, residuals=None, readers=None):
    """Why the earlier ruling `finding` inherits does not settle it as it stands now, or None. Never raises."""
    earlier = finding["inherited"]
    if earlier.get("outcome") != RULING:
        return None
    try:
        return _on_record_fault(ctx, earlier.get("decidedBy"), _identity(finding), residuals, rr._readers(readers))
    except Exception as e:  # noqa: BLE001 — fail closed: a ruling that cannot be checked settles nothing
        return f"the earlier ruling could not be checked ({type(e).__name__})"


def _on_record_fault(ctx, decided_by, finding, residuals, rd):
    """Why the decision `decided_by` cites is not on record for `finding`, or None when it is."""
    a = {"repoRoot": ctx.get("repoRoot"), "repo": ctx.get("repo") or rd["repo_name"](ctx.get("repoRoot")),
         "pr": ctx["pr"], "baseRef": ctx.get("baseRef"), "pinnedResiduals": residuals,
         "rounds": {"count": ctx.get("rounds", 0)}}
    sources = rr.decision_source_reader(a, rd, lambda: [{"decidedBy": decided_by, "outcome": RULING}])
    ok, text = finding_outcomes.on_record(decided_by, rr._finding_sources(sources(), finding))
    return None if ok else text


def verify_go_ahead(ctx, entry, residuals=None, readers=None):
    """None when the owner's word to go on without one run is on record, else why not. Never raises."""
    try:
        if not all(isinstance(entry.get(k), str) and entry[k].strip() for k in ("goAhead", "words", "where")):
            return "a go-ahead needs a job, the owner's words and a link"
        # axis: only the owner's word lets a review go on without a run
        if entry.get("kind") != "owner-words" or entry.get("by", "owner") != "owner":
            return "only the owner's words let a review go on"
        ruling = {"by": "owner", "link": entry["where"], "note": entry["words"]}
        return _on_record_fault(ctx, _decision(ruling), {"title": entry["goAhead"]}, residuals, rr._readers(readers))
    except Exception as e:  # noqa: BLE001 — fail closed: a word that cannot be checked lets nothing on
        return f"the go-ahead could not be checked ({type(e).__name__})"


def one_fix_keys(ctx, earlier, readers=None):
    """(the stored keys the vet orders one fix for, what of the order cannot be used), the keys empty when it orders none. The order is in the pull
    request's own comments; `earlier` is what reading its latest review record returned."""
    if earlier.get("ok") is not True:
        return None, "the pull request has no review record that can be read"
    last = {}
    for comment in rr._readers(readers)["list_comments"](ctx["pr"], ctx["repo"]) or []:
        lines = comment["body"].splitlines()
        # axis: only a vet receipt orders a fix, and only from someone who works on the project
        if (not lines or lines[0].rstrip() != finding_outcomes.VET_RECEIPT_MARKER
                or comment.get("association") not in ("OWNER", "MEMBER", "COLLABORATOR")):
            continue
        for mark in (finding_outcomes.CAP_CHOICE_MARKER.fullmatch(line.strip()) for line in lines):
            # axis: an order names the latest review record, so it never buys a second fix after that review posts one
            if mark and mark["record"] == earlier.get("url"):
                last[mark["key"]] = mark["choice"]
    # axis: the last choice for a finding is the one that counts
    keys = [key for key, choice in last.items() if choice == NARROWER_FIX]
    if not keys:
        return None, "no vet receipt that can be read orders one against the latest review record"
    # axis: a key that names no finding the record leaves open or held is said, and stops no other finding's order
    left = {row["key"] for row in from_record(earlier)["open"]}
    lost = ", ".join(key for key in keys if key not in left)
    return [key for key in keys if key in left], lost and "the latest record leaves open or held no finding %s" % lost


def verify_rulings(ctx, rulings, findings, residuals=None, readers=None):
    """(accepted, refused): each ruling checked as the record write checks it. Never raises."""
    accepted, refused = [], []
    for ruling in rulings or []:
        try:
            why = _ruling_fault(ctx, ruling, findings, residuals, rr._readers(readers))
        except Exception as e:  # noqa: BLE001 — fail closed: a ruling that cannot be checked is refused
            why = f"the ruling could not be checked ({type(e).__name__})"
        # axis: only a ruling on record is accepted
        if why is None:
            accepted.append(ruling)
        else:
            refused.append(dict(ruling if isinstance(ruling, dict) else {"ruling": ruling}, why=why))
    return accepted, refused


def _relisted(f, taken):
    """An earlier record's finding as an account finding: what it stored, less the writer's own stamps."""
    row = {k: v for k, v in f.items() if k not in _WRITER_STAMPS}
    return dict(row, id=_carried(f.get("id") or rr._key(f), taken), findingKey=rr._key(f), outcome=f.get("outcome"),
                title=f.get("title") or "(no title)", severity=f.get("severity") or "unknown",
                security=f.get("security") or "no",
                why=f.get("why") or f.get("reason") or "open since an earlier review")


def from_record(record):
    """What a change that came back starts from: the unsettled findings to raise again, and the settled ones."""
    block = record.get("ending") or {}
    items = {x["id"]: x for x in [*block.get("open", []), *block.get("held", [])]}
    opened, earlier, taken = [], [], _ids(record)
    for f in record.get("findings") or []:
        item = items.get(f.get("id"))
        # axis: only a settled finding is listed as earlier; every unsettled one is raised again
        if item is None and f.get("outcome") not in (None, HELD):
            earlier.append({"id": _carried(str(f.get("id")), taken), "title": f.get("title"), "file": f.get("file"),
                            "outcome": f["outcome"], "link": record.get("url"),
                            **({"decidedBy": f["decidedBy"]} if f.get("decidedBy") else {})})
            continue
        if item is None:
            item = dict(_item(_relisted(f, taken)), tried=f.get("tried") or "",
                        why=f.get("why") or f.get("reason") or "", effect=f.get("effect") or f.get("title") or "")
        # axis: a finding raised again keeps the reviewer that first raised it
        opened.append(dict(item, id=_carried(item["id"], taken), key=rr._key(f), **_raised_by(f)))
    return {"open": opened, "earlier": earlier}


def relist(record, findings):
    """The earlier record's findings `findings` does not name by `key`, to add to them, so none is left out."""
    named, taken = {f.get("key") for f in findings}, _ids(record)
    return [_relisted(f, taken) for f in record.get("findings") or [] if rr._key(f) not in named]
