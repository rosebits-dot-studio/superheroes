#!/usr/bin/env python3
"""The plan of the new review loop: how much is read, by whom, and what a returning change reads.
Stdlib and sibling lib modules only.

Every changed file is read by a reviewer from outside every maker's family, unless git proves it an exact copy;
whatever makes the risk or the size unclear means more reading, never less. The risk areas are always the read
taken when the review started (``stored_risk``), never a live one."""
import fnmatch
import math
import os
import subprocess
import sys
import time

_LIB_DIR = os.path.dirname(os.path.abspath(__file__))
if _LIB_DIR not in sys.path:
    sys.path.insert(0, _LIB_DIR)

import core_md  # noqa: E402
import countable_lines  # noqa: E402
import diff_scope  # noqa: E402
import engine_pref  # noqa: E402
import head_coverage  # noqa: E402
import lane_call  # noqa: E402
import liveness_cache  # noqa: E402
import model_registry  # noqa: E402
import preflight_probe  # noqa: E402
import returning_review  # noqa: E402
import review_loop_record  # noqa: E402
import review_loop_shapes  # noqa: E402
import seat_map  # noqa: E402
import size_count  # noqa: E402

MANY_FILES = 60
GROUP_FILES = 40
MANY_LINES = 600
# The counter's reasons for a file whose lines it could not count.
_UNSIZED = ("binary", "content-unreadable")

# (result key, seat_map seat, tier)
_SEATS = (("looks", "code-reviewer", "reviewer-deep"), ("checks", "test-role", "reviewer"))


class PlanError(Exception):
    """A plan that cannot be made: ``reason`` is a token, ``detail`` says more."""

    def __init__(self, reason, detail=""):
        super().__init__(reason, detail)
        self.reason = reason
        self.detail = detail


def touched_lines(sections):
    """{file: the head lines its diff section touched}, for ``{file: section}``; none when no text changed."""
    out = {}
    for name, section in sections.items():
        at = section.find("\n@@ ")
        # axis: the file is named by its section and all after the first hunk is content, however git writes the
        # path in the header and whatever an added line starts with
        text = "+++ b/f" + section[at:].replace("\n+++ ", "\n+ ") if at >= 0 else ""
        out[name] = sorted(diff_scope.parse_touched_lines(text).get("f", ()))
    return out


def binary(sections):
    """The files whose diff section says git shows no text for them, for ``{file: section}``."""
    return [name for name, section in sections.items()
            if any(line.startswith(returning_review._BINARY_MARKERS) for line in section.splitlines())]


def owes_test_account(path):
    """Whether a look must account for `path` test by test: its own name marks it as a test."""
    name = path.replace("\\", "/").split("/")[-1]
    # axis: the file's own name decides and never its folder; `conftest.py` holds setup and no test
    return (name != "conftest.py"
            and any(fnmatch.fnmatchcase(name, pattern) for pattern in size_count.TEST_FILE_GLOBS))


def change(repo_root, base, head, proof=None):
    """The change from the merge base ``base`` to ``head``: its files without proven copies, the proven
    copies, the counted lines, the test files, the old paths of renamed files and each file's touched lines
    (none when no text changed), the binary files, and the files of unknown size.
    Raises ``PlanError("diff-unreadable")``."""
    code, text = returning_review.production_git(repo_root)(["diff", *returning_review._DIFF_ARGS, base, head])
    if code != 0:
        raise PlanError("diff-unreadable", "git could not produce the diff")
    sources = {}
    by_file = returning_review._sections_by_file(text, sources)
    if by_file is None:
        raise PlanError("diff-unreadable", "a section header cannot be read")
    proven = countable_lines.proven_copies(text, repo_root, proof, head=head)[0]
    copied = {entry["file"] for entry in proven}
    files = [f for f in by_file if f not in copied]
    counted = countable_lines.count(text, repo_root, proven, head=head)
    touched = touched_lines({f: by_file[f] for f in files})
    bins = binary({f: by_file[f] for f in files})
    unsettled = sum(row["lines"] for row in counted["files"] if row["why"] == "unsettled")
    return {"files": files, "proven": proven, "counted": counted["countable"] + unsettled,
            "testFiles": sorted(f for f in files if owes_test_account(f)), "delta": None,
            "movedFrom": sorted(set().union(*sources.values())), "touched": touched,
            # axis: a binary file has no known size, deleted or not, whatever else its section shows
            # and a file that could not be read has none either, unless it is a link, whose text git shows
            "unsized": bins + [row["file"] for row in counted["unsettled"] if row["file"] not in bins and row["reason"]
                               in _UNSIZED and " 120000\n" not in by_file.get(row["file"], "").split("\n@@ ")[0] + "\n"],
            "binary": bins}


def _pinned(stored_risk):
    """``stored_risk``, or an unreadable read when there is none, so nothing downstream reads live."""
    if isinstance(stored_risk, dict):
        return stored_risk
    return {"reason": core_md.RISK_AREAS_REASON_UNREADABLE}


def _risk(changed, stored_risk, repo_root):
    """``(touched area names, whether the risk is unclear)`` for ``changed``."""
    # axis: a file moved out of a risk area still touches it, so rename sources are matched too
    paths = list(changed["files"]) + list(changed.get("movedFrom", ()))
    got = lane_call.call_pinned(repo_root, paths, _pinned(stored_risk))
    areas = sorted(hit["name"] for hit in got["touched"])
    return areas, got["riskAreas"]["state"] != "set" or bool(got["unmatchable"])


def _groups(files):
    """``files`` as one group, or above ``MANY_FILES`` as consecutive groups of near-equal size."""
    if len(files) <= MANY_FILES:
        return [files] if files else []
    count = math.ceil(len(files) / GROUP_FILES)
    size, extra = divmod(len(files), count)
    groups, start = [], 0
    for index in range(count):
        end = start + size + (index < extra)
        groups.append(files[start:end])
        start = end
    return groups


def look_plan(changed, stored_risk, replay=None, repo_root=None):
    """How many looks ``changed`` gets and why, and the groups its files are read in."""
    files = sorted(changed["files"])
    areas, unclear = _risk(changed, stored_risk, repo_root)
    reasons = (
        ("risk-area", bool(areas)),
        ("risk-unclear", unclear),
        ("size", changed["counted"] >= MANY_LINES),
        # axis: a file whose size cannot be told is never taken for a small change
        ("size-unknown", bool(changed.get("unsized"))),
        ("groups", len(files) > MANY_FILES),
        ("replay-yes", replay == "yes"),
        ("replay-no-answer", replay not in ("yes", "no")),
    )
    why = [token for token, holds in reasons if holds]
    return {"looks": 2 if why else 1, "why": why, "groups": _groups(files), "areas": areas,
            "riskClear": not unclear}


def second_look_due(plan, changed_now, stored_risk, repo_root=None):
    """True when a one-look plan no longer holds: a new area is touched, or clear risk became unclear."""
    if plan["looks"] != 1:
        return False
    areas, unclear = _risk(changed_now, stored_risk, repo_root)
    return bool(set(areas) - set(plan["areas"])) or (unclear and plan["riskClear"])


def _answer(read, token=None, text=None, last_reviewed=None, delta=None, counted=None):
    why = [] if token is None else [returning_review._line(token, text)]
    return {"read": read, "why": why, "lastReviewed": last_reviewed, "delta": delta, "files": [],
            "counted": counted}


def coming_back(ctx, record, stored_risk, proof=None, ci_state=None):
    """What a returning change reads: ``none``, ``changed`` or ``full``. ``record`` is what
    ``review_record.read`` returned, ``proof`` the parsed copy proof or None."""
    sha = head_coverage._certified(record)
    if sha is None or record.get("ok") is not True or record.get("abandoned"):
        return _answer("full", returning_review.WHY_EARLIER_UNUSABLE, "there is no usable earlier record")
    if not returning_review._covers_final_commit(record):
        return _answer("full", returning_review.WHY_NOT_COVERED,
                       "no reviewer of the earlier record covers its final commit", last_reviewed=sha)
    repo_root, base, head = ctx["repoRoot"], ctx["baseRef"], ctx["head"]
    # axis: what the earlier review read is the change from its own base; another base, or one its record does not
    # name, can add to that change
    git = returning_review.production_git(repo_root)
    then, now = (git(["merge-base", tip, sha]) for tip in (record.get("reviewBase") or "", base))
    if then[0] != 0 or then != now:
        return _answer("full", "other-base", "the earlier review was not read against this base", last_reviewed=sha)
    # axis: a review that ended as not reviewed is never built on, whatever of the code it read
    stopped = (record.get("ending") or {}).get("ending") == review_loop_shapes.ENDED_NOT_REVIEWED
    unread = _answer("full", returning_review.WHY_INCOMPLETE, "the earlier review ended as not reviewed",
                     last_reviewed=sha)
    entries = proof["copies"] if proof else []
    covered = head_coverage.check(repo_root, base, record, head, entries)
    if covered["answer"] == head_coverage.PROVEN:
        if (record.get("ending") or {}).get("codeRead") is not True:
            return _answer("full", returning_review.WHY_INCOMPLETE,
                           "the earlier review did not read the code", last_reviewed=sha)
        # axis: an unsettled finding is checked again whichever format the earlier record has
        if review_loop_record.from_record(record)["open"]:
            return _answer("changed", "open-findings", "open findings are checked again",
                           last_reviewed=sha, delta="", counted=0)
        return unread if stopped else dict(_answer("none", last_reviewed=sha), why=covered["why"])
    if stopped:
        return unread
    proven = returning_review._cli_proven(repo_root, base, head, proof)
    got = returning_review.decide(repo_root, base, head, record, proven, ci_state=ci_state,
                                  stored_risk=_pinned(stored_risk))
    out = {"read": got["read"], "why": got["why"], "lastReviewed": got["lastReviewed"],
           "delta": got["deltaDiff"], "files": got["changedFiles"], "counted": got["countable"]}
    if out["read"] == "changed" and len(out["files"]) > MANY_FILES:
        out["read"] = "full"
        out["why"].append(returning_review._line("many-files", "more than %d files changed" % MANY_FILES))
    return out


def _vendor_of(tier, name):
    """The vendor that lists model ``name`` for ``tier``; ``PlanError("review-model-unknown")``."""
    for vendor in model_registry.vendors():
        if any(model == name for model, _effort in model_registry.allowlist(tier, vendor)):
            return vendor
    raise PlanError("review-model-unknown", "%r is not listed for %s" % (name, tier))


def _live(repo_root, pins, roster, tiers, role_pins, prefs):
    """``(live_vendors, live_cells)``: one composition liveness pass over the rotation and pinned cells."""
    engines = preflight_probe.review_cross_vendor_engines(prefs)
    needed = preflight_probe._union_needed(
        seat_map.reachable_configs(engines, pins, roster, tiers, role_pins),
        seat_map.reachable_configs(engines, None, roster, tiers, role_pins))
    return preflight_probe.live_vendors_for_composition(
        engines, needed_override=needed, cache_path=liveness_cache.receipt_path(repo_root), now=time.time())[:2]


def seats(repo_root, makers, models, live=None, prefs=None):
    """The looks seat and the checks seat, both outside every maker's family, and why a named model was
    not used. ``live`` is the test seam ``(live_vendors, live_cells)``. Raises ``PlanError``."""
    known = {model_registry.family_for(role, vendor)
             for role in model_registry.roles() for vendor in model_registry.vendors()}
    makers = set(makers or ())
    if not makers or not all(isinstance(m, str) and m in known for m in makers):
        raise PlanError("makers-unknown", "the families that wrote the change are not all known")
    pins, why = {}, []
    for key, seat, tier in _SEATS:
        name = models.get(key)
        if name is None:
            continue
        vendor = _vendor_of(tier, name)
        if model_registry.model_family(vendor, name) in makers:
            why.append("model-is-a-maker")
        else:
            pins[seat] = {"vendor": vendor, "model": name}
    prefs = engine_pref.load_engine_prefs(repo_root) if prefs is None else prefs
    role_pins = seat_map._panel_codex_role_pins(prefs.get("codexModels")) or None
    tiers = {seat: tier for _key, seat, tier in _SEATS}
    roster = tuple(tiers)
    live_vendors, live_cells = live if live is not None else _live(repo_root, pins, roster, tiers, role_pins, prefs)
    ordered = sorted(makers)
    built = seat_map.build(
        roster, live_vendors, ordered[0], 0, tier_by_seat=tiers, pins=pins, liveness_pin_scoped=bool(pins),
        live_cells=live_cells, codex_role_pins=role_pins, extra_maker_families=frozenset(ordered[1:]))
    out = {}
    for key, seat, _tier in _SEATS:
        cfg = built["seats"][seat]
        if seat_map.is_unfilled(cfg) or cfg["family"] in makers:
            raise PlanError("no-independent-reviewer", "no live reviewer outside the makers for %s" % key)
        if seat in pins and cfg["source"] != "pinned":
            why.append("model-not-live")
        out[key] = {"vendor": cfg["vendor"], "model": cfg["model"], "effort": cfg["effort"], "role": cfg["tier"],
                    "family": cfg["family"]}
    out["why"] = list(dict.fromkeys(why))
    return out


def search_parts(repo_root, head, parts):
    """The head's tracked files as at most ``parts`` size-balanced lists; ``PlanError("no-file-list")``."""
    import round_driver

    try:
        done = subprocess.run(["git", "-C", repo_root, "ls-tree", "-r", "-l", "-z", head],
                              capture_output=True, timeout=returning_review.GIT_TIMEOUT,
                              env=countable_lines._git_env())
    except (OSError, subprocess.SubprocessError, ValueError) as exc:
        raise PlanError("no-file-list", str(exc))
    entries = []
    for record in done.stdout.decode("utf-8", errors="replace").split("\0"):
        meta, _tab, path = record.partition("\t")
        fields = meta.split()
        # a regular or executable file only: a submodule has no size and a symlink is no file to read
        if len(fields) == 4 and fields[1] == "blob" and fields[0] != "120000" and fields[3].isdigit() and path:
            entries.append((path, int(fields[3])))
    if done.returncode != 0 or not entries:
        raise PlanError("no-file-list", "the head's tracked files could not be listed")
    return [part["files"] for part in round_driver._sweep_split_files(entries, parts)]
