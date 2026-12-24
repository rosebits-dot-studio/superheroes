"""The one home of the new review program's four answer shapes and of the words it shares with the record writer.

Plain data. The severities come from their own home, the shipped findings schema.
"""
import copy

import review_findings_schema

# How a review ends; `review_record` checks an account's `ending` block against these and `SECURITY_WORDS`.
ENDED_REVIEWED = "reviewed"
OPEN_PROBLEMS = "reviewed, with these open problems"
WAITING = "waiting for the owner"
ENDED_NOT_REVIEWED = "not reviewed"
ENDINGS = (ENDED_REVIEWED, OPEN_PROBLEMS, WAITING, ENDED_NOT_REVIEWED)
SECURITY_WORDS = ("yes", "test or comment only", "no")
RULING_KINDS = OUT_OF_SCOPE, GUIDANCE, LEAVE_FOR_OWNER = ("out-of-scope", "guidance", "leave-for-owner")

KINDS = ("look", "findings-check", "fixes-check", "search")


def _enum(*values):
    return {"type": "string", "enum": list(values)}


def _list(items):
    return {"type": "array", "items": items}


def _nullable_list(items):
    return {"type": ["array", "null"], "items": items}


def _object(properties):
    return {
        "type": "object",
        "additionalProperties": False,
        "required": list(properties),
        "properties": properties,
    }


_S = {"type": "string"}
_SN = {"type": ["string", "null"]}
_B = {"type": "boolean"}
_I = {"type": "integer"}
_IN = {"type": ["integer", "null"]}
_SEVERITIES = tuple(tier for tier in review_findings_schema.FINDING_PROPERTY_SCHEMAS["severity"]["enum"]
                    if tier != "Nit")
_SEV = _enum(*_SEVERITIES)
_SEV_OR_NULL = {"type": ["string", "null"], "enum": list(_SEVERITIES) + [None]}
_SECM = _enum(*SECURITY_WORDS)

_FINDING = {
    "severity": _SEV, "title": _S, "file": _S, "line": _IN,
    "situation": _S, "effect": _S, "proof": _S, "fix": _S,
}

TEST_FIELDS = {"tests": _nullable_list(_object({"file": _S, "catches": _S})), "missingTest": _SN,
               "needsProof": _nullable_list(_S)}  # answered only where the look's text asks
_PAYLOADS = {
    "look": _object({
        "findings": _list(_object(_FINDING)),
        "notRead": _list(_S),
        **TEST_FIELDS,
    }),
    "findings-check": _object({
        "findings": _list(_object(dict(
            _FINDING, sure=_B, **{"from": _list(_S)}, places=_list(_S), security=_SECM,
            choice=_B, kind=_S, search=_S, repeats=_SN))),
        "dropped": _list(_object({"id": _S, "why": _S, "security": _SECM})),
    }),
    "fixes-check": _object({
        "settled": _list(_object({
            "id": _S, "settled": _B, "why": _S, "severityNow": _SEV_OR_NULL,
            "tried": _SN, "wouldFail": _SN,
        })),
        "unasked": _list(_S),
        "findings": _list(_object(dict(_FINDING, security=_SECM))),
    }),
    "search": _object({
        "hits": _list(_object({"file": _S, "line": _I, "what": _S})),
    }),
}

# Each kind's lists of objects; the text lists (`notRead`, ...) are not answers on their own.
_ITEM_LISTS = {
    "look": ("findings",),
    "findings-check": ("findings", "dropped"),
    "fixes-check": ("settled", "findings"),
    "search": ("hits",),
}


def payload_schema(kind):
    """The JSON Schema of `kind`'s payload object, as a fresh copy."""
    return copy.deepcopy(_PAYLOADS[kind])


def has_items(kind, payload):
    """True when any of the kind's lists of objects is non-empty."""
    if not isinstance(payload, dict):
        return False
    return any(isinstance(payload.get(name), list) and bool(payload[name])
               for name in _ITEM_LISTS.get(kind, ()))


def placeholder(payload):
    """True when a listed object echoes the prompt's example: a blank or dots-only naming field."""
    if not isinstance(payload, dict):
        return False
    for name in {name for names in _ITEM_LISTS.values() for name in names}:
        items = payload.get(name)
        for item in items if isinstance(items, list) else ():
            if not isinstance(item, dict):
                continue
            for field in ("title", "id", "why", "what"):
                value = item.get(field)
                if isinstance(value, str) and not value.strip().strip("."):
                    return True
    return False
