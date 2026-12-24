"""FR-7 (half a): the page that dispatches specialists is wired to the model-tier knob
with overrides — the old loop's setup page — and no skill page dispatches specialists
itself. The workhorse half of FR-7 lives in plugins/superheroes/lib/tests/ (separate
process)."""
import os

HERE = os.path.dirname(os.path.abspath(__file__))
SKILLS = os.path.normpath(os.path.join(HERE, "..", "..", "skills"))
OLD_LOOP_SETUP = os.path.join(SKILLS, "review-code", "reference", "setup.md")

# Skill pages that dispatch specialists themselves: none. A full-lane review's program seats its reviewers.
WIRED = ()

# A skill that dispatches specialists carries this section heading.
DISPATCH_MARKER = "Dispatch Specialists"

RESOLVE_MARKERS = ("model_tier_resolve.py", "model_tier_overrides.py", "--overrides")
APPLY_MARKER = "model: $DEEP_MODEL"


def test_wired_page_resolves_and_applies():
    with open(OLD_LOOP_SETUP, encoding="utf-8") as fh:
        t = fh.read()
    for marker in RESOLVE_MARKERS:
        assert marker in t, f"setup.md: missing resolve marker {marker!r}"
    assert APPLY_MARKER in t, f"setup.md: missing apply marker {APPLY_MARKER!r}"


def test_dispatchers_are_exactly_the_wired_set():
    """The skills carrying the dispatch marker must be EXACTLY the wired set, so a skill page
    that starts dispatching specialists fails until it is wired."""
    dispatchers = set()
    for name in sorted(os.listdir(SKILLS)):
        skill_md = os.path.join(SKILLS, name, "SKILL.md")
        if not os.path.isfile(skill_md):
            continue
        with open(skill_md, encoding="utf-8") as fh:
            if DISPATCH_MARKER in fh.read():
                dispatchers.add(name)
    assert dispatchers == set(WIRED), (
        "skills carrying the dispatch marker must be exactly the wired set; "
        f"unwired/new: {sorted(dispatchers - set(WIRED))}; "
        f"wired-but-marker-missing: {sorted(set(WIRED) - dispatchers)}"
    )
