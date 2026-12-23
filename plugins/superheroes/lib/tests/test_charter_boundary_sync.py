"""Drift guard for the charters' boundary lines (CONVENTIONS §11).

The two charters share no line. The showrunner charter states its boundary once, as the whole line
pinned in ``_SHOWRUNNER_BOUNDARY`` (label, rule and micro exception); the workhorse charter states the builder's side as one hard line (never
merge, release, bump a version, force-push, or push to ``main``). The guard **fails closed** unless
each appears exactly once. The charter-vs-ruling precedence line is held by the showrunner charter
alone.

This file also guards **asymmetric** rubric→charter cross-lane invariants as **clause-presence**
sentinels anchored to ``rubric/review-discipline.md``. The charter deliberately paraphrases for
its audience; a byte-equality assertion would fail today, so each row asserts that load-bearing
clauses appear in the copy-holder's declared section — presence, not equality.

Per §11.3 anti-tautology: shared clause strings are hand-typed, so each is first asserted against
the authoritative home section that owns it before it is used as the right-hand side for the
copies — re-wording the home breaks CI. ``holder_clauses`` are exempt from the home check by
construction: they are holder-specific pins using that file's own wording where the home states
the same bound in different words — a deliberate, narrower guarantee than the home-verified shared
clauses.

**Limitations (residual blind spots):**

1. the home gaining a new qualifier / scope / exception that the copies do not mirror;
2. a copy that keeps every clause verbatim while adding a contradicting exception nearby
   (substring presence cannot detect an added "unless …");
3. matches that span a boundary after ``*``-stripping and whitespace collapse;
4. ``holder_clauses`` being holder-specific, not home-derived;
5. same-section, different-paragraph satisfaction — a clause is pinned to a section, not to a
   paragraph or sentence (e.g. ``resolve upward to the full lane or park`` occurs 3× inside
   ``### What never changes in any lane``, so deleting the probe rule's own post-retry
   consequence leaves the clause satisfied by other paragraphs and the guard stays green);
   closing this needs paragraph/sentence anchoring (marker-delimited spans), which is out of this
   issue's ratified scope and is being handed to the advisor as a follow-up;
6. the spine's own waiver sentence (``owner-only, risk stated, never a standing grant``) is not
   separately pinned — it uses different wording from every copy paraphrase.
7. ``_file_section`` is deliberately **fence-blind** — fence-awareness was implemented and
   **reverted** (PR #727, advisor-adjudicated) because it introduced a **worse** silent-pass
   path: an unclosed fence, or an even-count pair of indented ````` ``` ````` lines, suppressed
   the section terminator so a later section's content could satisfy a clause. Fence-blindness
   has **two** latent failure shapes, and they are **not both fail-closed**:
   - **fail-closed:** a fenced block inside a guarded section whose heading-looking line is at
     the **same or higher** level truncates the section (or, if it repeats the target heading,
     is counted as a duplicate) → a loud, recoverable CI break;
   - **fail-open:** a target heading appearing **only inside a fenced example** is matched, and
     that example's body is returned — so if the real section were removed, clause checks could
     pass against the example text.
   **Latency evidence:** both guarded files carry **zero** ````` ``` ````` lines today.
   **Revisit trigger:** if a guarded doctrine file ever legitimately needs a fenced block, this
   must be reconsidered — the choice then is a real fence parser, not either naive scan.

Copy-holder disposition (§11.2 caveat — adding a copy means extending the table):

- **``rubric/review-discipline.md``** — authoritative home for the cross-lane invariants.
- **``skills/showrunner/SKILL.md``** — resolve-upward and waiver-bounds invariant rows.
- **``skills/detective/SKILL.md``** — the diagnosis/fix boundary
  (§ ``## The boundary — both ways``): the detective's half of the fact plus the no-flag clause,
  pinned as clause-presence sentinels; there is no rubric home for this seam.
"""
import copy
import os
import re

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_PLUGIN_ROOT = os.path.normpath(os.path.join(_HERE, "..", ".."))
_HOME = "rubric/review-discipline.md"
# The label's stem, so an indented or reworded second label is still found.
_BOUNDARY_LABEL = "**The boundary"
_BOUNDARY_ACTS = {"Workhorse": ("merg", "releas"), "Showrunner": ("build",)}
_BUILDER_HARD_LINE = (
    "**Never merge, release, bump a version, force-push, or push to `main`.**"
)
_PRECEDENCE_MARKER = (
    "**When charter text and a newer owner ruling disagree in-session,"
)
_EXPECTED_PRECEDENCE_LINE = (
    "**When charter text and a newer owner ruling disagree in-session, park the disputed "
    "action with both sources cited — never resolve silently toward either.** This is an "
    "interim rule pending the text catching up."
)

_EXPECTED_NO_FLAG_CLAUSE = (
    "No flag, option, or mode turns one role into the other"
)

_DIAGNOSIS_FIX_BOUNDARY_SECTIONS = {
    "skills/detective/SKILL.md": "## The boundary — both ways",
}

_DIAGNOSIS_FIX_HOLDER_CLAUSES = {
    "skills/detective/SKILL.md": "You never produce a fix",
}

_FENCE_GUARDED_FILES = (
    _HOME,
    "skills/showrunner/SKILL.md",
)

_EXPECTED_INVARIANT_NAMES = frozenset({
    "resolve-upward",
    "waiver-bounds",
})

_EXPECTED_COPY_HOLDERS = {
    "resolve-upward": frozenset({
        "skills/showrunner/SKILL.md",
    }),
    "waiver-bounds": frozenset({
        "skills/showrunner/SKILL.md",
    }),
}

_EXPECTED_SHARED_CLAUSE_COUNTS = {
    "resolve-upward": 5,
    "waiver-bounds": 3,
}

_EXPECTED_HOLDER_CLAUSE_COUNTS = {
    "waiver-bounds": {
        "skills/showrunner/SKILL.md": 1,
    },
}

_EXPECTED_HOME_SECTIONS = {
    "resolve-upward": {
        "Default to the full lane; anything unclear resolves upward": "### The spine",
        "moving down a lane is never": "### The spine",
        "it requires the owner, per change": "### The spine",
        "Disclosure alone never authorizes a downgrade": "### The spine",
        "the full lane at any size": "### The spine",
    },
    "waiver-bounds": {
        "owner-only, per change, never a standing grant": "### Micro — owner authorization",
        "quiet-failure question": "### Micro — owner authorization",
        "single named exception": "### Micro — owner authorization",
    },
}

_EXPECTED_HOLDER_SECTIONS = {
    "resolve-upward": {
        "skills/showrunner/SKILL.md": "## Your duties",
    },
    "waiver-bounds": {
        "skills/showrunner/SKILL.md": "## Micro — hard-line edit",
    },
}

_INVARIANT_TABLE = [
    {
        "name": "resolve-upward",
        "clauses": [
            {
                "text": "Default to the full lane; anything unclear resolves upward",
                "home_section": "### The spine",
            },
            {
                "text": "moving down a lane is never",
                "home_section": "### The spine",
            },
            {
                "text": "it requires the owner, per change",
                "home_section": "### The spine",
            },
            {
                "text": "Disclosure alone never authorizes a downgrade",
                "home_section": "### The spine",
            },
            {
                "text": "the full lane at any size",
                "home_section": "### The spine",
            },
        ],
        "copy_holder_sections": {
            "skills/showrunner/SKILL.md": "## Your duties",
        },
    },
    {
        "name": "waiver-bounds",
        "clauses": [
            {
                "text": "owner-only, per change, never a standing grant",
                "home_section": "### Micro — owner authorization",
            },
            {
                "text": "quiet-failure question",
                "home_section": "### Micro — owner authorization",
            },
            {
                "text": "single named exception",
                "home_section": "### Micro — owner authorization",
            },
        ],
        "copy_holder_sections": {
            "skills/showrunner/SKILL.md": "## Micro — hard-line edit",
        },
        "holder_clauses": {
            "skills/showrunner/SKILL.md": [
                "owner-only, per change, never a standing grant; "
                "the risk must be stated explicitly",
            ],
        },
    },
]

# Import-time snapshot: the invariance test compares against this, NOT against a copy taken
# inside the test body. pytest runs tests in declaration order, so a baseline captured in the
# test body is already polluted by every test declared above it (measured: mutations from
# earlier-declared tests went undetected).
_INVARIANT_TABLE_AT_IMPORT = copy.deepcopy(_INVARIANT_TABLE)


def _read_plugin(rel):
    path = os.path.join(_PLUGIN_ROOT, rel)
    with open(path, encoding="utf-8") as fh:
        return fh.read()


def _normalized(text):
    return re.sub(r"\s+", " ", text.replace("*", "")).strip()


def _heading_level(line):
    stripped = line.strip()
    if not stripped.startswith("#"):
        return None
    match = re.match(r"^(#+)\s", stripped)
    if not match:
        return None
    return len(match.group(1))


# Deliberately fence-blind (blind spot 7): fence-awareness was tried and reverted in PR #727
# because it introduced a silent-pass path — an unclosed or mis-classified fence suppresses the
# section terminator and lets a later section's content satisfy a clause; fence-blindness fails
# closed instead.
def _file_section(rel, heading, read_text=None):
    """Extract a named section from any plugin file.

    Exact stripped-line heading match; section runs to the next heading of same-or-higher
    level. Raises if the heading is absent or appears more than once.
    """
    if read_text is None:
        read_text = _read_plugin
    text = read_text(rel)
    lines = text.splitlines()
    indices = [i for i, line in enumerate(lines) if line.strip() == heading]
    if len(indices) == 0:
        raise RuntimeError(f"{rel}: heading {heading!r} not found")
    if len(indices) > 1:
        raise RuntimeError(
            f"{rel}: heading {heading!r} appears {len(indices)} times"
        )
    start = indices[0]
    start_level = _heading_level(lines[start])
    end = len(lines)
    for i in range(start + 1, len(lines)):
        level = _heading_level(lines[i])
        if level is not None and level <= start_level:
            end = i
            break
    return _normalized("\n".join(lines[start:end]))


def _clause_text(clause_entry):
    return clause_entry["text"]


def _validate_invariant_table(table=None):
    if table is None:
        table = _INVARIANT_TABLE
    if not table:
        raise RuntimeError("INVARIANT_TABLE is empty")

    names = [row.get("name") for row in table]
    if any(not name or not str(name).strip() for name in names):
        raise RuntimeError("INVARIANT_TABLE: invariant name must be non-empty")
    if len(names) != len(set(names)):
        raise RuntimeError("INVARIANT_TABLE: duplicate invariant name")

    actual_names = frozenset(names)
    if actual_names != _EXPECTED_INVARIANT_NAMES:
        missing = _EXPECTED_INVARIANT_NAMES - actual_names
        extra = actual_names - _EXPECTED_INVARIANT_NAMES
        raise RuntimeError(
            "INVARIANT_TABLE roster drift: "
            f"missing={sorted(missing)!r}, extra={sorted(extra)!r}"
        )

    for row in table:
        name = row["name"]
        if not row.get("clauses"):
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: clauses must be non-empty"
            )
        if not row.get("copy_holder_sections"):
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: "
                "copy_holder_sections must be non-empty"
            )

        expected_holders = _EXPECTED_COPY_HOLDERS.get(name)
        if expected_holders is None:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: unexpected invariant name"
            )
        actual_holders = frozenset(row["copy_holder_sections"])
        if _HOME in actual_holders:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: home must not appear as a copy-holder"
            )
        if actual_holders != expected_holders:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: copy-holder set drift — "
                f"expected {sorted(expected_holders)!r}, "
                f"got {sorted(actual_holders)!r}"
            )

        expected_count = _EXPECTED_SHARED_CLAUSE_COUNTS.get(name)
        if expected_count is None:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: unexpected invariant name"
            )
        if len(row["clauses"]) != expected_count:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: shared-clause count drift — "
                f"expected {expected_count}, got {len(row['clauses'])}"
            )

        expected_home_sections = _EXPECTED_HOME_SECTIONS.get(name)
        if expected_home_sections is None:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: unexpected invariant name"
            )
        clause_texts = []
        for clause_entry in row["clauses"]:
            if not isinstance(clause_entry, dict):
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    "each clause must be a dict with text and home_section"
                )
            clause = clause_entry.get("text")
            home_section = clause_entry.get("home_section")
            if not clause or not str(clause).strip():
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    "clause must be non-empty and non-whitespace-only"
                )
            if not home_section or not str(home_section).strip():
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    "home_section must be non-empty and non-whitespace-only"
                )
            expected_section = expected_home_sections.get(clause)
            if expected_section is None:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    f"unexpected shared clause {clause!r}"
                )
            if home_section != expected_section:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: home_section drift for "
                    f"{clause!r} — expected {expected_section!r}, "
                    f"got {home_section!r}"
                )
            clause_texts.append(clause)
        if len(clause_texts) != len(set(clause_texts)):
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: duplicate shared clause"
            )

        expected_holder_sections = _EXPECTED_HOLDER_SECTIONS.get(name)
        if expected_holder_sections is None:
            raise RuntimeError(
                f"INVARIANT_TABLE row {name!r}: unexpected invariant name"
            )
        for rel, section in row["copy_holder_sections"].items():
            if not section or not str(section).strip():
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    f"section for {rel!r} must be non-empty"
                )
            expected_section = expected_holder_sections.get(rel)
            if expected_section is None:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    f"unexpected copy-holder {rel!r}"
                )
            if section != expected_section:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: section drift for "
                    f"{rel!r} — expected {expected_section!r}, got {section!r}"
                )

        holder_clauses = row.get("holder_clauses")
        if holder_clauses is None:
            holder_clauses = {}
        for rel, clauses in holder_clauses.items():
            if rel not in row["copy_holder_sections"]:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: holder_clauses key {rel!r} "
                    "is not a declared copy-holder"
                )
            if not clauses:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    f"holder_clauses[{rel!r}] must be non-empty"
                )
            for clause in clauses:
                if not clause or not clause.strip():
                    raise RuntimeError(
                        f"INVARIANT_TABLE row {name!r}: "
                        "holder clause must be non-empty and non-whitespace-only"
                    )
            if len(clauses) != len(set(clauses)):
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: "
                    f"duplicate holder clause for {rel!r}"
                )
        expected_holder_counts = _EXPECTED_HOLDER_CLAUSE_COUNTS.get(name, {})
        for rel in expected_holders:
            expected_holder_count = expected_holder_counts.get(rel, 0)
            actual_holder_count = len(holder_clauses.get(rel, []))
            if actual_holder_count != expected_holder_count:
                raise RuntimeError(
                    f"INVARIANT_TABLE row {name!r}: holder-clause count drift "
                    f"for {rel!r} — expected {expected_holder_count}, "
                    f"got {actual_holder_count}"
                )


def _check_home_clauses(table, read_text=None):
    """Assert shared clauses appear in their declared home sections.

    holder_clauses are intentionally exempt — they pin holder-specific wording, not
    home-derived shared clauses.
    """
    if read_text is None:
        read_text = _read_plugin
    for row in table:
        for clause_entry in row["clauses"]:
            clause = _clause_text(clause_entry)
            home_section = clause_entry["home_section"]
            home_text = _file_section(_HOME, home_section, read_text)
            if clause not in home_text:
                raise AssertionError(
                    f"INVARIANT_TABLE row {row['name']!r}: clause no longer appears in "
                    f"authoritative home ({_HOME}, section {home_section}) — "
                    f"re-sync the table: {clause!r}"
                )


def _check_copy_holder_clauses(table, read_text=None):
    """Assert shared and holder clauses appear in each copy-holder's declared section."""
    if read_text is None:
        read_text = _read_plugin
    for row in table:
        holder_clauses = row.get("holder_clauses") or {}
        for rel, section in row["copy_holder_sections"].items():
            copy_text = _file_section(rel, section, read_text)
            for clause_entry in row["clauses"]:
                clause = _clause_text(clause_entry)
                if clause not in copy_text:
                    raise AssertionError(
                        f"INVARIANT_TABLE row {row['name']!r}: clause missing from "
                        f"{rel} (section {section}) — "
                        f"re-sync against {_HOME}: {clause!r}"
                    )
            for clause in holder_clauses.get(rel, []):
                if clause not in copy_text:
                    raise AssertionError(
                        f"INVARIANT_TABLE row {row['name']!r}: holder clause missing from "
                        f"{rel} (section {section}): {clause!r}"
                    )


def _check_boundary_lines(read_text=None):
    """Each charter states its own boundary exactly once; zero or two copies both fail.

    The showrunner's one labelled line keeps a "never" for each role and names the one lane it may build in."""
    if read_text is None:
        read_text = _read_plugin
    rel = "skills/showrunner/SKILL.md"
    labelled = [line for line in read_text(rel).splitlines() if line.lstrip().startswith(_BOUNDARY_LABEL)]
    if len(labelled) != 1:
        raise AssertionError(f"{rel}: expected one {_BOUNDARY_LABEL!r} line, found {len(labelled)}")
    # axis: each role's own acts are the ones its "never" governs, with no way round — see bite-proof record wo_2717_slim_builder
    for role, acts in _BOUNDARY_ACTS.items():
        limit = re.search(rf"\b{role} never ((?:{'|'.join(acts)})[^.;]*)", labelled[0])
        if not limit or not all(re.search(rf"\b{act}", limit.group(1)) for act in acts):
            raise AssertionError(f"{rel}: the boundary line no longer limits {role}: {labelled[0]!r}")
        if role == "Workhorse" and re.search(r"\b(except|unless|without|only|but)\b", limit.group(1)):
            raise AssertionError(f"{rel}: the boundary line gives {role} a way round: {labelled[0]!r}")
    # axis: micro is the exception to "never builds", and no other lane is one — see bite-proof record wo_2717_slim_builder
    if not re.search(r"\bnever builds\b[^.;]*\bexcept\b[^.;]*\*\*micro\*\*", labelled[0]):
        raise AssertionError(f"{rel}: the boundary line no longer excepts the micro lane: {labelled[0]!r}")
    if re.search(r"\b(full|light)\b", labelled[0]):
        raise AssertionError(f"{rel}: the boundary line names a second lane: {labelled[0]!r}")
    rel = "skills/workhorse/SKILL.md"
    count = read_text(rel).count(_BUILDER_HARD_LINE)
    if count != 1:
        raise AssertionError(f"{rel}: expected {_BUILDER_HARD_LINE!r} exactly once, found {count}")


def _precedence_line(skill):
    lines = [
        line.strip()
        for line in _read_plugin(f"skills/{skill}/SKILL.md").splitlines()
        if _PRECEDENCE_MARKER in line
    ]
    if len(lines) != 1:
        raise RuntimeError(
            f"{skill}/SKILL.md: expected one precedence line ({_PRECEDENCE_MARKER!r}), "
            f"found {len(lines)}"
        )
    return lines[0]


def _check_diagnosis_fix_boundary(read_text=None):
    """Assert the detective charter's diagnosis/fix half and the no-flag clause.

    There is no rubric home for this seam — presence in the charter's declared boundary
    section, not byte equality.
    """
    if read_text is None:
        read_text = _read_plugin
    for rel, section in _DIAGNOSIS_FIX_BOUNDARY_SECTIONS.items():
        section_text = _file_section(rel, section, read_text)
        if _EXPECTED_NO_FLAG_CLAUSE not in section_text:
            raise AssertionError(
                f"diagnosis/fix boundary: no-flag clause missing from "
                f"{rel} (section {section}) — restore it: "
                f"{_EXPECTED_NO_FLAG_CLAUSE!r}"
            )
        holder_clause = _DIAGNOSIS_FIX_HOLDER_CLAUSES[rel]
        if holder_clause not in section_text:
            raise AssertionError(
                f"diagnosis/fix boundary: holder clause missing from "
                f"{rel} (section {section}): {holder_clause!r}"
            )


def test_each_charter_states_its_boundary_once():
    _check_boundary_lines()


def test_negative_second_conflicting_boundary_line_raises():
    # axis: the approved line does not hide a second labelled line, indented or not, that says the opposite
    for indent in ("", " "):
        def read_text(rel):
            text = _read_plugin(rel)
            if rel == "skills/showrunner/SKILL.md":
                return text + "\n" + indent + "**The boundary:** Showrunner also builds full-lane changes.\n"
            return text

        with pytest.raises(AssertionError, match="found 2"):
            _check_boundary_lines(read_text)


def test_negative_boundary_line_that_limits_the_wrong_act_raises():
    # axis: a "never" beside each role's name is not enough; it must govern what that role may not do
    for line in (
        "Workhorse never writes a spec, and merges and releases; Showrunner never builds, except the **micro** lane.",
        "Workhorse never merges unless CI is green, or releases; Showrunner never builds, except the **micro** lane.",
        "Workhorse never builds; Showrunner never merges or releases, and never builds, except the **micro** lane.",
        "Workhorse never merges or releases; Showrunner never idles, and never builds, except the **micro** lane.",
    ):
        def read_text(rel, line=line):
            text = _read_plugin(rel)
            if rel == "skills/showrunner/SKILL.md":
                return re.sub(r"(?m)^\*\*The boundary.*$", lambda m: "**The boundary:** " + line, text)
            return text

        with pytest.raises(AssertionError, match="no longer limits|a way round"):
            _check_boundary_lines(read_text)


def test_negative_builder_hard_line_removed_raises():
    def read_text(rel):
        text = _read_plugin(rel)
        if rel == "skills/workhorse/SKILL.md":
            return text.replace(_BUILDER_HARD_LINE, "")
        return text

    with pytest.raises(AssertionError, match=r"workhorse/SKILL\.md: expected .* found 0"):
        _check_boundary_lines(read_text)


def test_precedence_line_held_once_by_the_showrunner():
    showrunner = _precedence_line("showrunner")
    # No home carries this line — the showrunner charter is its one holder (§11.3).
    assert showrunner == _EXPECTED_PRECEDENCE_LINE, (
        "The charter-vs-ruling precedence line no longer matches the pinned content.\n"
        f"  found:    {showrunner}\n  expected: {_EXPECTED_PRECEDENCE_LINE}"
    )


def test_diagnosis_fix_boundary_clauses_present():
    _check_diagnosis_fix_boundary()


def test_no_fence_lines():
    # The section reader is fence-blind; all guarded files must carry zero ``` lines so
    # that premise stays true (see blind spot 7 in this module's docstring).
    for rel in _FENCE_GUARDED_FILES:
        count = _read_plugin(rel).count("```")
        assert count == 0, f"{rel}: expected 0 triple-backtick lines, found {count}"


def test_invariant_clauses_present_in_home():
    _validate_invariant_table()
    _check_home_clauses(_INVARIANT_TABLE)


def test_invariant_clauses_present_in_copy_holders():
    _validate_invariant_table()
    _check_copy_holder_clauses(_INVARIANT_TABLE)


def test_invariant_table_is_well_formed():
    _validate_invariant_table()


# --- Negative tests (synthetic in-memory inputs; no repo mutation) ---


def _table_without_row(name):
    return [row for row in _INVARIANT_TABLE if row["name"] != name]


def _table_with_duplicate_row(name):
    duplicate = next(row for row in _INVARIANT_TABLE if row["name"] == name)
    return _INVARIANT_TABLE + [duplicate]


def _table_with_clause_removed(row_name):
    table = []
    for row in _INVARIANT_TABLE:
        if row["name"] != row_name:
            table.append(row)
            continue
        updated = dict(row)
        updated["clauses"] = row["clauses"][:-1]
        table.append(updated)
    return table


def _table_with_home_as_copy_holder():
    table = []
    for row in _INVARIANT_TABLE:
        updated = dict(row)
        updated["copy_holder_sections"] = dict(row["copy_holder_sections"])
        updated["copy_holder_sections"][_HOME] = row["clauses"][0]["home_section"]
        table.append(updated)
    return table


def test_negative_roster_missing_waiver_bounds_row():
    with pytest.raises(RuntimeError, match="roster drift"):
        _validate_invariant_table(_table_without_row("waiver-bounds"))


def test_negative_roster_duplicate_resolve_upward():
    with pytest.raises(RuntimeError, match="duplicate invariant name"):
        _validate_invariant_table(_table_with_duplicate_row("resolve-upward"))


def test_negative_roster_holder_swapped():
    table = []
    for row in _INVARIANT_TABLE:
        updated = dict(row)
        if row["name"] == "resolve-upward":
            updated["copy_holder_sections"] = {"synthetic/other.md": "## Your duties"}
        table.append(updated)
    with pytest.raises(RuntimeError, match="copy-holder set drift"):
        _validate_invariant_table(table)


def test_negative_roster_clause_deleted():
    with pytest.raises(RuntimeError, match="shared-clause count drift"):
        _validate_invariant_table(_table_with_clause_removed("resolve-upward"))


def test_negative_roster_home_as_copy_holder():
    with pytest.raises(RuntimeError, match="home must not appear as a copy-holder"):
        _validate_invariant_table(_table_with_home_as_copy_holder())


def test_negative_roster_holder_clauses_removed():
    table = []
    for row in _INVARIANT_TABLE:
        if row["name"] != "waiver-bounds":
            table.append(row)
            continue
        updated = dict(row)
        del updated["holder_clauses"]
        table.append(updated)
    with pytest.raises(RuntimeError, match="holder-clause count drift"):
        _validate_invariant_table(table)


def test_negative_roster_holder_clauses_key_typo():
    table = []
    for row in _INVARIANT_TABLE:
        if row["name"] != "waiver-bounds":
            table.append(row)
            continue
        updated = dict(row)
        updated["holder_clauses"] = {
            "skills/showrunner/SKILL.md.typo": updated["holder_clauses"][
                "skills/showrunner/SKILL.md"
            ],
        }
        table.append(updated)
    with pytest.raises(RuntimeError, match="is not a declared copy-holder"):
        _validate_invariant_table(table)


def test_negative_roster_widened_holder_section():
    table = []
    for row in _INVARIANT_TABLE:
        if row["name"] != "waiver-bounds":
            table.append(row)
            continue
        updated = dict(row)
        updated["copy_holder_sections"] = dict(row["copy_holder_sections"])
        updated["copy_holder_sections"]["skills/showrunner/SKILL.md"] = (
            "## When you're tempted"
        )
        table.append(updated)
    with pytest.raises(RuntimeError, match="section drift"):
        _validate_invariant_table(table)


def test_negative_holder_clause_missing_from_declared_section():
    """Holder-clause branch must run after shared clauses pass in the declared section."""
    # Mutant killed: neuter the holder-clause loop
    # (`for clause in holder_clauses.get(rel, [])` -> `for clause in []`) and this test must fail.
    synthetic_path = "synthetic/showrunner.md"
    holder_clause = (
        "owner-only, per change, never a standing grant; "
        "the risk must be stated explicitly"
    )
    synthetic_text = "\n".join([
        "## Micro — hard-line edit",
        (
            "owner-only, per change, never a standing grant; quiet-failure question; "
            "single named exception"
        ),
        "## When you're tempted",
        f"{holder_clause} — only here, not in declared section",
    ])
    texts = {synthetic_path: synthetic_text}

    def read_text(rel):
        if rel not in texts:
            raise FileNotFoundError(rel)
        return texts[rel]

    table = [{
        "name": "waiver-bounds",
        "clauses": [
            {
                "text": "owner-only, per change, never a standing grant",
                "home_section": "### Micro — owner authorization",
            },
            {
                "text": "quiet-failure question",
                "home_section": "### Micro — owner authorization",
            },
            {
                "text": "single named exception",
                "home_section": "### Micro — owner authorization",
            },
        ],
        "copy_holder_sections": {
            synthetic_path: "## Micro — hard-line edit",
        },
        "holder_clauses": {
            synthetic_path: [holder_clause],
        },
    }]
    with pytest.raises(
        AssertionError,
        match=r"holder clause missing from",
    ):
        _check_copy_holder_clauses(table, read_text)


def test_negative_home_section_drift():
    # Mutant killed: neuter the home_section drift comparison
    # (`if home_section != expected_section: raise ...` -> `if False: pass`) and this test must fail.
    table = []
    for row in _INVARIANT_TABLE:
        if row["name"] != "resolve-upward":
            table.append(row)
            continue
        updated = dict(row)
        clauses = []
        for i, clause_entry in enumerate(row["clauses"]):
            if i == 0:
                clauses.append({
                    "text": clause_entry["text"],
                    "home_section": "### What never changes in any lane",
                })
            else:
                clauses.append(dict(clause_entry))
        updated["clauses"] = clauses
        table.append(updated)
    with pytest.raises(RuntimeError, match="home_section drift"):
        _validate_invariant_table(table)


def test_negative_home_per_clause_not_row_union():
    # Mutant killed: home check uses row-union of all clause sections
    # (`home_text = _file_section(_HOME, home_section, read_text)` ->
    #  `" ".join(_file_section(_HOME, sec, read_text)
    #            for sec in sorted({c['home_section'] for c in row['clauses']}))`)
    # and this test must fail.
    synthetic_text = "\n".join([
        "### Section One",
        "Content without clause A here.",
        "### Section Two",
        "Clause A text lives here: PROBE_CLAUSE_A only in section two.",
        "Clause B text: PROBE_CLAUSE_B correctly here.",
    ])

    def read_text(rel):
        if rel == _HOME:
            return synthetic_text
        return _read_plugin(rel)

    table = [{
        "name": "synthetic-row-union-probe",
        "clauses": [
            {
                "text": "PROBE_CLAUSE_A only in section two",
                "home_section": "### Section One",
            },
            {
                "text": "PROBE_CLAUSE_B correctly here",
                "home_section": "### Section Two",
            },
        ],
        "copy_holder_sections": {
            "skills/showrunner/SKILL.md": "## Your duties",
        },
    }]
    with pytest.raises(
        AssertionError,
        match=(
            r"clause no longer appears in authoritative home "
            r"\(rubric/review-discipline\.md, section ### Section One\)"
        ),
    ):
        _check_home_clauses(table, read_text)


def test_invariant_table_not_mutated_by_test_run():
    """Detect persistent in-place mutation of _INVARIANT_TABLE across the test run.

    Verified to catch mutations from earlier-declared tests and nested mutations inside a
    row. Limits: cannot observe a mutation fully restored within an invocation, an even
    number of self-cancelling mutations, or a test that also mutates the import-time
    snapshot (_INVARIANT_TABLE_AT_IMPORT).
    """
    current_module = globals()
    test_names = sorted(
        name for name in current_module
        if name.startswith("test_") and name != "test_invariant_table_not_mutated_by_test_run"
    )
    for order in (test_names, list(reversed(test_names))):
        for name in order:
            try:
                current_module[name]()
            except BaseException as exc:
                if isinstance(exc, (KeyboardInterrupt, SystemExit)):
                    raise
                raise RuntimeError(
                    f"called test '{name}' failed; this is NOT a table-mutation failure"
                ) from exc
    if _INVARIANT_TABLE != _INVARIANT_TABLE_AT_IMPORT:
        raise AssertionError(
            "_INVARIANT_TABLE was mutated during test run — live table differs from "
            f"import-time snapshot: live={_INVARIANT_TABLE!r}, "
            f"snapshot={_INVARIANT_TABLE_AT_IMPORT!r}"
        )


def test_negative_section_scoped_copy_check_rejects_out_of_section_match():
    """Regression: FAQ prose must not satisfy doctrine-section bounds."""
    # Mutant killed: revert _check_copy_holder_clauses to whole-file
    # _normalized(read_text(rel)) and this test must fail.
    synthetic_path = "synthetic/showrunner.md"
    holder_clause = (
        "owner-only, per change, never a standing grant; "
        "the risk must be stated explicitly"
    )
    synthetic_text = "\n".join([
        "## Micro — hard-line edit",
        "Micro is a named hard-line edit lane.",
        "## When you're tempted",
        (
            "owner-only, per change, never a standing grant; quiet-failure question; "
            f"single named exception; {holder_clause}"
        ),
    ])
    texts = {synthetic_path: synthetic_text}

    def read_text(rel):
        if rel not in texts:
            raise FileNotFoundError(rel)
        return texts[rel]

    table = [{
        "name": "waiver-bounds",
        "clauses": [
            {
                "text": "owner-only, per change, never a standing grant",
                "home_section": "### Micro — owner authorization",
            },
            {
                "text": "quiet-failure question",
                "home_section": "### Micro — owner authorization",
            },
            {
                "text": "single named exception",
                "home_section": "### Micro — owner authorization",
            },
        ],
        "copy_holder_sections": {
            synthetic_path: "## Micro — hard-line edit",
        },
        "holder_clauses": {
            synthetic_path: [holder_clause],
        },
    }]
    with pytest.raises(
        AssertionError,
        match=r"clause missing from .+ \(section ## Micro — hard-line edit\)",
    ):
        _check_copy_holder_clauses(table, read_text)


def test_negative_home_clause_absent_from_section_but_present_elsewhere():
    # Mutant killed: replace _check_home_clauses' _file_section with whole-file
    # _normalized(read_text(_HOME)) and this test must fail.
    synthetic_text = "\n".join([
        "### The spine",
        "Other spine content.",
        "### What never changes in any lane",
        "Lane rules without the probe clause here.",
        "## Appendix",
        "means that review did not happen — but only in this appendix.",
    ])

    def read_text(rel):
        if rel == _HOME:
            return synthetic_text
        return _read_plugin(rel)

    table = [{
        "name": "synthetic-row",
        "clauses": [
            {
                "text": "means that review did not happen",
                "home_section": "### What never changes in any lane",
            },
        ],
        "copy_holder_sections": {
            "skills/showrunner/SKILL.md": "## Your duties",
        },
    }]
    with pytest.raises(
        AssertionError,
        match=(
            r"clause no longer appears in authoritative home "
            r"\(rubric/review-discipline\.md, section ### What never changes in any lane\)"
        ),
    ):
        _check_home_clauses(table, read_text)


def test_negative_home_clause_absent_entirely():
    # Mutant killed: delete _check_home_clauses' raise AssertionError block and
    # this test must fail.
    synthetic_text = "\n".join([
        "### What never changes in any lane",
        "Content with no matching clauses.",
    ])

    def read_text(rel):
        if rel == _HOME:
            return synthetic_text
        return _read_plugin(rel)

    table = [{
        "name": "synthetic-row",
        "clauses": [
            {
                "text": "never a pass",
                "home_section": "### What never changes in any lane",
            },
        ],
        "copy_holder_sections": {
            "skills/showrunner/SKILL.md": "## Your duties",
        },
    }]
    with pytest.raises(
        AssertionError,
        match=(
            r"clause no longer appears in authoritative home "
            r"\(rubric/review-discipline\.md, section ### What never changes in any lane\)"
        ),
    ):
        _check_home_clauses(table, read_text)


def test_negative_missing_section_heading_raises():
    def read_text(_rel):
        return "## Other section\nSome text.\n"

    with pytest.raises(RuntimeError, match="heading '## Your duties' not found"):
        _file_section("synthetic.md", "## Your duties", read_text)


def test_negative_duplicate_section_heading_raises():
    def read_text(_rel):
        return "\n".join([
            "## Your duties",
            "First copy.",
            "## Your duties",
            "Second copy.",
        ])

    with pytest.raises(RuntimeError, match="appears 2 times"):
        _file_section("synthetic.md", "## Your duties", read_text)


def test_negative_empty_section_body_fails_clause_check():
    synthetic_path = "synthetic/empty.md"
    synthetic_text = "\n".join([
        "## Build lanes",
        "",
        "## Next",
        "Later content with moving down a lane is never mentioned elsewhere.",
    ])

    def read_text(rel):
        if rel == synthetic_path:
            return synthetic_text
        return _read_plugin(rel)

    table = [{
        "name": "resolve-upward",
        "clauses": [
            {
                "text": "moving down a lane is never",
                "home_section": "### The spine",
            },
        ],
        "copy_holder_sections": {
            synthetic_path: "## Build lanes",
        },
    }]
    with pytest.raises(AssertionError, match=r"clause missing from .+ \(section ## Build lanes\)"):
        _check_copy_holder_clauses(table, read_text)
