#!/usr/bin/env python3
"""The settings of the earlier review that a project's core.md still carries (#2721).

`enginePreferences.seatPins` and `breakItInterpreter` are named, each with the command that removes it.
Reads only. Stdlib and sibling lib modules only.
"""
import json
import os
import shlex

import core_md
import seat_map

_CORE_MD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "core_md.py")
LIGHT_LANE_SEATS = ("code-reviewer", seat_map.LIGHT_LANE_TEST_SEAT)
LIGHT_LANE_NOTE = ("Only a light lane build that picks its reviewers with seat_map.py compose still gets this pin; "
                   "its usual step, light-seats, reads none. Keep it if the project composes that way.")
INTERPRETER_NOTE = "The cloud setup text also runs it to fill dependencies; keep it if the project has cloud builds."


def _remove(verb, root, tail):
    return "python3 -B %s %s --cwd %s %s" % (shlex.quote(_CORE_MD), verb, shlex.quote(root), tail)


def found(cwd, path=None):
    """[{"setting", "seat", "remove", "note"}] for each leftover in the core.md at `path` (by default the project's
    own): one per seat under `seatPins`, one for `breakItInterpreter`. The file is read raw, so a pin the loader
    would drop is named too. [] when there is none or the file cannot be read; never raises."""
    try:
        root = os.path.abspath(cwd)
        with open(path or core_md.core_path(root, persist_backfill=False), encoding="utf-8") as fh:
            facts = core_md.parse_core(fh.read())
        pins = facts["enginePreferences"].get("seatPins")
        out = []
        # axis: every seat under `seatPins` is named, whatever its pin holds
        for seat in sorted(pins) if isinstance(pins, dict) else ():
            # axis: a pin on a light lane seat says when to keep it
            light = seat_map.LEGACY_SEAT_ALIASES.get(seat, seat) in LIGHT_LANE_SEATS
            out.append({"setting": "seatPins", "seat": seat, "note": LIGHT_LANE_NOTE if light else None,
                        "remove": _remove("write-engine-pins", root, "--key seatPins with %s on standard input"
                                          % json.dumps({seat: None}))})
        # axis: a stored `breakItInterpreter` is named, and says when to keep it
        if facts.get(core_md.BREAK_IT_INTERPRETER_KEY) is not None:
            out.append({"setting": core_md.BREAK_IT_INTERPRETER_KEY, "seat": None, "note": INTERPRETER_NOTE,
                        "remove": _remove("write-break-it-interpreter", root, "--clear")})
        return out
    except Exception:  # noqa: BLE001 - naming a leftover never stops a review or a view
        return []
