"""Structural guard: the old loop's reviewer roster stays in sync with the bundled agents.

The roster re-typed in code (`round_driver` DIMENSIONS and AGENT_SUFFIX) matches the
agents/ home — a CONVENTIONS §11 single-source-of-truth drift guard, fail-closed
so a renamed literal cannot pass vacuously.
"""
import ast
import os
import re

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
PLUGIN = os.path.abspath(os.path.join(HERE, "..", ".."))

# The sanctioned-subset invariant (#515): the panel of `*-reviewer` agents is the sanctioned
# universe. `grounding-reviewer` is a SPEC-ONLY seat (doc provenance) — it is deliberately
# absent from the review-code code roster.
SPEC_ONLY = {"grounding-reviewer"}

# The test role is the one panel seat not named `-reviewer`; it is the exception to the
# `*-reviewer` roster discovery and to the slug-minus-suffix findings-stem derivation. Its stem
# is not derivable from the slug, so `round_driver.AGENT_SUFFIX` is its one home — read, never
# restated here.
TEST_ROLE_SEAT = "test-role"


def _read(rel):
    with open(os.path.join(PLUGIN, rel)) as f:
        return f.read()


def _agent_slugs():
    # The roster copies enumerate the review SPECIALISTS — the panel of
    # `*-reviewer` agents plus the test role. Internal non-reviewer leaf agents (e.g. `courier`)
    # live in agents/ too but are never a review dimension, so scope this to the panel.
    adir = os.path.join(PLUGIN, "agents")
    return {fn[:-3] for fn in os.listdir(adir)
            if fn.endswith(".md") and (fn[:-3].endswith("-reviewer") or fn[:-3] == TEST_ROLE_SEAT)}


def _findings_stem(slug):
    """The findings filename stem for a panel seat slug."""
    if slug == TEST_ROLE_SEAT:
        import round_driver
        return round_driver.AGENT_SUFFIX[TEST_ROLE_SEAT]
    assert slug.endswith(_REVIEWER_SUFFIX), "unexpected seat slug %r" % slug
    return slug[:-len(_REVIEWER_SUFFIX)]


def _parse_js_const_str_list(text, name, label):
    """Fail-closed core of `_js_const_str_list` (CONVENTIONS §11.2).

    A hand-maintained copy of a cross-boundary fact is only safe if its drift test
    *fails closed* — parsing nothing must raise, never return an empty list that
    makes the downstream equality assertion vacuously pass. So this asserts exactly
    one match and a non-empty string list before returning. A reformat the regex
    cannot read (an inline comment inside the brackets, a `new Set([...])` / `.concat`
    wrapper, a nested array) also raises here — a hard, honest CI failure, never a
    false clean.
    """
    matches = re.findall(r"^const\s+%s\s*=\s*(\[[^\]]+\])" % re.escape(name), text, re.M)
    assert len(matches) == 1, (
        "%s: expected exactly one plain `const %s = [...]` string-array literal, found "
        "%d (a rename, or a reformat the drift parser can't read — inline comment, "
        "Set/concat wrapper)" % (label, name, len(matches)))
    value = ast.literal_eval(matches[0])
    assert isinstance(value, list) and value and all(
        isinstance(x, str) and x for x in value), (
        "%s: `%s` must be a non-empty list of strings" % (label, name))
    return value


def _js_const_str_list(rel, name):
    """Fail-closed read of `const NAME = [ ... ]` from a JS source file (§11.2)."""
    return _parse_js_const_str_list(_read(rel), name, rel)


def test_code_reviewer_rosters_match_bundled_agents():
    """CONVENTIONS §11 + the sanctioned-subset invariant (#515): the reviewer roster is a
    cross-boundary fact re-typed as a hand-maintained copy in Python (`round_driver`
    DIMENSIONS, and the same roster re-keyed as AGENT_SUFFIX). The authoritative home is the
    set of `agents/*-reviewer` files (the sanctioned universe), and the code leg runs the FIVE
    shared reviewers (`CODE_ROSTER = universe − SPEC_ONLY`) because `grounding-reviewer` is a
    spec-only doc-provenance seat. Each copy must equal the code roster EXACTLY (not a union
    check that could mask a dropped reviewer), so adding/removing/renaming a reviewer breaks CI
    in the copy-holder rather than letting them silently diverge (the PR #205 class). A NEW
    copy must be added here (§11.2).
    """
    universe = _agent_slugs()
    code_roster = universe - SPEC_ONLY
    # secondary guard: pin the actual partition — the universe is EXACTLY the code roster
    # plus the spec-only seat(s), so a missing grounding-reviewer file or a spec-only slug
    # leaking into the code roster fails here.
    assert universe - code_roster == SPEC_ONLY

    # #507: the code-leg roster homes in round_driver (the ONE entrypoint that absorbed
    # code_loop_plan's plan/record/decide).
    import round_driver
    rosters = {
        "round_driver.DIMENSIONS": list(round_driver.DIMENSIONS),
        # AGENT_SUFFIX is the same roster re-keyed — its keys are a copy too.
        "round_driver.AGENT_SUFFIX": list(round_driver.AGENT_SUFFIX),
    }
    for label, roster in rosters.items():
        # duplicate-sensitive: set() alone would let a copy that duplicates one slug
        # while dropping another pass (sizes coincide once the set collapses the dup).
        assert len(roster) == len(set(roster)), "%s has a duplicate entry: %r" % (label, roster)
        # exact equality — NOT a union check that could mask a dropped reviewer.
        assert set(roster) == code_roster, "%s drifted from the code roster" % label


@pytest.mark.parametrize("text, name, match", [
    # literal renamed / removed → zero matches
    ("const OTHER = ['a', 'b']\n", "REVIEWERS", "expected exactly one"),
    # literal declared twice → ambiguous, refuse
    ("const R = ['a']\nconst R = ['b']\n", "R", "found 2"),
    # a non-string element → not a plain string-array
    ("const R = ['a', 2]\n", "R", "non-empty list of strings"),
    # an empty-string element → not a non-empty string
    ("const R = ['a', '']\n", "R", "non-empty list of strings"),
])
def test_js_const_str_list_fails_closed(text, name, match):
    """§11.2: the drift reader must RAISE (not return a partial/empty list) on every
    shape that isn't exactly one plain string-array — otherwise the equality assertion
    that guards each roster copy could pass vacuously. Mirrors the canonical Pattern-2
    reference's fail-closed tests (test_acceptance_fixture.py)."""
    with pytest.raises(AssertionError, match=match):
        _parse_js_const_str_list(text, name, "<test>")


_REVIEWER_SUFFIX = "-reviewer"


def test_agent_suffix_values_are_derivable():
    """CONVENTIONS §11: the `AGENT_SUFFIX` values are NOT an independent cross-boundary
    home — each is the reviewer slug minus the `-reviewer` suffix, derivable from the
    roster keys already guarded above. Pin the derivation so a hand-edited value that
    diverges from `slug - '-reviewer'` fails, and the values stay single-homed in the keys.
    """
    import round_driver
    for slug, suffix in round_driver.AGENT_SUFFIX.items():
        assert suffix == _findings_stem(slug), (
            "round_driver.AGENT_SUFFIX[%r] = %r is not the derivable slug-minus-'-reviewer' "
            "(the test role's stem is read from AGENT_SUFFIX itself)" % (slug, suffix))
