# #2717 bite-proof — the tests re-pointed for the slim builder charter

**Provenance:** implementer-typed (claude engine), except element 6, which the build session re-ran during review so that the test stays unedited. Shape and ceilings: `plugins/superheroes/rubric/bite-proof.md`.

**Guarded-element set (declared in the order):** 1 the host family kept off the panel; 2 the recovery text names a real charter; 3 an altered template copy is not masked; 4 an unreadable template masks nothing; 5 template text never asks for the proof format; 6 the builder's hard line; 7 handback's omission-floor row 3.

**Every run below** is `scripts/pinned-python -B -X pycache_prefix=/tmp/t-pyc -m pytest <node> -q`, one node per run. Each neutralization was one targeted edit with the edit tool, undone by its inverse edit (no `git checkout`, `git restore`, `git reset` or `git stash`). The one stderr line every run prints (a `uv` deprecation warning about `UV_NATIVE_TLS`) is left out of each capture. Long red captures are cut to the failing assertion and the summary, and each cut is marked. Nothing needed redaction.

**Restore receipt, all elements:** `git diff --stat` after the last restore lists none of `lib/seat_map.py`, `lib/session_context.py`, `lib/order_lint.py` or `lib/bite_proof_format.py`, so those four are byte-identical to the committed head. `handback.md` carries this order's own changes; its restored line is quoted under element 7. Element 6 was neutralized in a disposable worktree, whose restored charter `git status` shows clean.

**Not proven here:** the other tests this order re-pointed or reworked are outside the declared set and have no neutralization of their own.

## 1 — the host family is kept off the panel

- **guarded element:** `plugins/superheroes/lib/seat_map.py`, `host_maker_family` in the `compose` command; **axis:** the family of the session that typed the code sits on no seat, on every implementation engine.
- **node:** `plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family`
- **neutralization:** added `host_maker_family = None` directly after `host_maker_family = host_fam or claude_host_fam`.

**raw red** (exit 1; the eight traceback blocks are cut to the first one's assertion):
```
.FF.F.FFFF.F                                                             [100%]
>       assert host in receipt["makerFamilies"]
E       AssertionError: assert 'openai' in ['anthropic']
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[claude-gpt-5.6-sol]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[claude-composer-2.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[codex-haiku-5.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[codex-composer-2.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[codex-unknown-host]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[cursor-haiku-5.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[cursor-gpt-5.6-sol]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[cursor-unknown-host]
8 failed, 4 passed in 0.67s
```

- **restore:** removed the added line. The restored lines: `host_maker_family = host_fam or claude_host_fam` followed by `if host_fam is None:`.

**raw green:**
```
............                                                             [100%]
12 passed in 1.53s
```

## 2 — the recovery text names a real builder charter

- **guarded element:** `plugins/superheroes/lib/session_context.py`, `skill_path` in `_charter_recovery_parts`; **axis:** the path named after a compaction opens as the shipped builder charter.
- **node:** `plugins/superheroes/lib/tests/test_session_context.py::test_compact_workhorse_transcript_injects_charter_recovery`
- **neutralization:** added `skill_path = skill_path.replace("/skills/workhorse/", "/skills/detective/")` after `skill_path = _charter_skill_path(plugin_root, charter)`.
- **placement note:** the new file assertions run before the older path-spelling assertion, so the red is on what the named file is and not on its spelling.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert "name: workhorse" in charter
E       assert 'name: workhorse' in ['---', 'name: detective', 'description: "Use when a failure needs its cause demonstrated before a fix is scoped (why ...leading variable is this plugin's root directory) — `claude-tools.md` on Claude Code, `codex-tools.md` on Codex.", ...]
FAILED plugins/superheroes/lib/tests/test_session_context.py::test_compact_workhorse_transcript_injects_charter_recovery
1 failed in 0.42s
```

- **restore:** removed the added line. The restored lines: `skill_path = _charter_skill_path(plugin_root, charter)` followed by `text = (`.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.31s
```

## 3 — an altered template copy is not masked

- **guarded element:** `plugins/superheroes/lib/order_lint.py`, `mask_template`; **axis:** only a verbatim copy is masked.
- **node:** `plugins/superheroes/lib/tests/test_order_lint_template.py::test_placeholder_planted_in_an_altered_template_copy_refuses`
- **neutralization:** added `text = text.replace(" {{COUNT}}", "")` after `body = _template_body()`, so masking ignores the one altered line.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert out["ok"] is False
E       assert True is False
FAILED plugins/superheroes/lib/tests/test_order_lint_template.py::test_placeholder_planted_in_an_altered_template_copy_refuses
1 failed in 0.19s
```

- **restore:** removed the added line. The restored lines: `body = _template_body()` followed by `n = text.count(body) if body else 0`.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.18s
```

## 4 — an unreadable template masks nothing

- **guarded element:** `plugins/superheroes/lib/order_lint.py`, the read-failure path of `mask_template`; **axis:** an order is graded whole when the template cannot be read.
- **node:** `plugins/superheroes/lib/tests/test_order_lint_template.py::test_unreadable_template_masks_nothing`
- **neutralization:** added `if body is None:` / `return "", 0` after `body = _template_body()`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert {"token": OL.TOKEN_PLACEHOLDER_UNFILLED, "detail": "NAME"} in out["findings"]
E       AssertionError: assert {'token': 'order-placeholder-unfilled', 'detail': 'NAME'} in [{'token': 'order-budget-missing', 'detail': ''}]
FAILED plugins/superheroes/lib/tests/test_order_lint_template.py::test_unreadable_template_masks_nothing
1 failed in 0.18s
```

- **restore:** removed the two added lines. The restored lines: `body = _template_body()` followed by `n = text.count(body) if body else 0`.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.19s
```

## 5 — template text never asks for the proof format

- **guarded element:** `plugins/superheroes/lib/bite_proof_format.py`, the masking call in `asks_for_record`; **axis:** a verbatim template copy alone asks for no record.
- **node:** `plugins/superheroes/lib/tests/test_bite_proof_format_2082.py::test_template_copy_alone_never_asks`
- **neutralization:** `masked, _ = order_lint.mask_template(order_text)` → `masked = order_text`

**raw red** (exit 1; the long returned block is cut by pytest and here):
```
F                                                                        [100%]
>       assert BPF.block_for("# Order\nChange a.txt.\n\n" + body + "\n") == ("", None)
E       AssertionError: assert ('## Bite-pro...ipt**.', None) == ('', None)
FAILED plugins/superheroes/lib/tests/test_bite_proof_format_2082.py::test_template_copy_alone_never_asks
1 failed in 0.18s
```

- **restore:** `masked = order_text` → `masked, _ = order_lint.mask_template(order_text)`.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.19s
```

## 6 — the builder's hard line

- **guarded element:** `_check_boundary_lines` over `skills/workhorse/SKILL.md`; **axis:** the charter holds the never-merge hard line exactly once.
- **node:** `plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once`
- **neutralization:** in a disposable worktree, the charter's whole hard-line bullet (`- **Never merge, release, bump a version, force-push, or push to `main`.** Merging is the owner's word, carried out by the advisor.`) was deleted. The test was not touched.

**raw red** (exit 1; the traceback is cut to the raised error):
```
F                                                                        [100%]
E               AssertionError: skills/workhorse/SKILL.md: expected '**Never merge, release, bump a version, force-push, or push to `main`.**' exactly once, found 0
FAILED plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once
1 failed in 4.72s
```

- **restore:** the bullet is back, and `git status` shows the charter clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 5.11s
```

## 7 — handback's omission-floor row 3

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md` § The owner half; **axis:** the floor's third row names the costly class.
- **node:** `plugins/superheroes/lib/tests/test_ssot_drift.py::test_omission_floor_matches_conventions_10_7`
- **neutralization:** in row 3, `every **costly disclosed degradation**` → `every **disclosed degradation**`.

**raw red** (exit 1; the traceback is cut to the message):
```
F                                                                        [100%]
E       AssertionError: skills/workhorse/reference/handback.md § The owner half: three-row omission-floor enumeration drifted
FAILED plugins/superheroes/lib/tests/test_ssot_drift.py::test_omission_floor_matches_conventions_10_7
1 failed in 0.51s
```

- **restore:** the row reads `**not fixed**, whatever its disposition is called; (3) every **costly disclosed degradation**` again.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.40s
```
