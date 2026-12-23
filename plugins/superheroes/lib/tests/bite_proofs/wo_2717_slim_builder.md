# #2717 bite-proof — the tests re-pointed for the slim builder charter

**Provenance:** implementer-typed (claude engine), except elements 6 and 8 to 40 and the re-run of element 1, which the build session ran during review in a disposable worktree with every test unedited. The edits for elements 9 and 10 were in place together, in separate files that neither node shares. The edits for elements 8 and 11 to 15 were in place together, in six separate files; element 8's node also reads the file element 12 edits, and its red names the rule element 8 removes. The edits for elements 24 to 32 were in place together, in seven files; the three in `handback.md` are in separate sentences, each read by its own node. A later review round changed the checks of elements 9, 14, 19, 22 and 26 to 29, so their captures here are from a second run, made with elements 33 to 40 in the same worktree; edits in place together there were never read by the same node. Shape and ceilings: `plugins/superheroes/rubric/bite-proof.md`.

**Guarded-element set (declared in the order):** 1 the host family kept off the panel; 2 the recovery text names a real charter; 3 an altered template copy is not masked; 4 an unreadable template masks nothing; 5 template text never asks for the proof format; 6 the builder's hard line; 7 handback's omission-floor row 3. Added in review: 8 the rules printed for a plain helper; 9 the author read from the session's own engine; 10 an empty change found without flags; 11 a missing template; 12 a runner's own helper rule; 13 a second showrunner boundary line; 14 the way back from a plan-check park; 15 the decide command's CI reader; 16 the preflight page's pointer to the build record; 17 the standalone advisor-vet marker; 18 the stamp command in the launcher's own check; 19 no comma-delimited exception to the draft rule; 20 micro as the exception to never building; 21 no second lane on the boundary line; 22 the helper families reach compose; 23 the reminder below the standalone marker; 24 the enroll command in the launch message; 25 a relative-diff setting; 26 a catch-up by merge mid-review; 27 each helper's own family; 28 the flag for the last reviewed commit; 29 the route of each decider answer; 30 the saved scoped patch; 31 the session read in the recovery launch; 32 the picked plan-check reviewer; 33 a run folder spelled like a placeholder; 34 an exception to the mid-review ban; 35 a stacked layer outside the draft rule; 36 an act the boundary line no longer forbids; 37 every earlier session in the recovery launch; 38 the launcher's own refusal of a missing read; 39 the build session's refusals; 40 the family trailer read back at a takeover.

**Every run below** is `scripts/pinned-python -B -X pycache_prefix=/tmp/t-pyc -m pytest <node> -q`, one node per run. Each neutralization was one targeted edit with the edit tool, undone by its inverse edit (no `git checkout`, `git restore`, `git reset` or `git stash`). The one stderr line every run prints (a `uv` deprecation warning about `UV_NATIVE_TLS`) is left out of each capture. Long red captures are cut to the failing assertion and the summary, and each cut is marked. Nothing needed redaction.

**Restore receipt, all elements:** `git diff --stat` after the last restore lists none of `lib/seat_map.py`, `lib/session_context.py`, `lib/order_lint.py` or `lib/bite_proof_format.py`, so those four are byte-identical to the committed head. `handback.md` carries this order's own changes; its restored line is quoted under element 7. The elements run in the disposable worktree were restored there, and `git status` shows it clean.

**Not proven here:** the other tests this order re-pointed or reworked are outside the declared set and have no neutralization of their own.

## 1 — the host family is kept off the panel

- **guarded element:** `plugins/superheroes/lib/seat_map.py`, `host_maker_family` in the `compose` command; **axis:** the family of the session that typed the code sits on no seat, on every implementation engine.
- **node:** `plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family`
- **neutralization:** added `host_maker_family = None` directly after `host_maker_family = host_fam or claude_host_fam`.

**raw red** (exit 1; the eight traceback blocks are cut to the first one's assertion):
```
.FF.F.FFFF.F                                                             [100%]
>       assert set(receipt["makerFamilies"]) == makers
E       AssertionError: assert {'anthropic'} == {'anthropic', 'openai'}
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[claude-gpt-5.6-sol]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[claude-composer-2.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[codex-haiku-5.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[codex-composer-2.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[codex-unknown-host]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[cursor-haiku-5.5]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[cursor-gpt-5.6-sol]
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_a_session_that_typed_the_code_never_gets_a_reviewer_of_its_family[cursor-unknown-host]
8 failed, 4 passed in 0.70s
```

- **restore:** removed the added line. The restored lines: `host_maker_family = host_fam or claude_host_fam` followed by `if host_fam is None:`.

**raw green:**
```
............                                                             [100%]
12 passed in 0.66s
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

## 8 — the rules printed for a plain helper

- **guarded element:** `plugins/superheroes/lib/command_refusals.py`, `helper_rules`; **axis:** the printed set holds every rule a runner adds to a prompt.
- **node:** `plugins/superheroes/lib/tests/test_command_refusals.py::test_a_plain_helpers_brief_takes_its_rules_from_the_printed_set`
- **neutralization:** `(ORDER_TEXT,) + HELPER_LIMITS` → `HELPER_LIMITS`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>           assert rule in out
E           assert "A refused or denied command is a stop. Report it in your result's refusals list and do not retry it in another form: ...m you re-issued after a form-only refusal, else null), and n
FAILED plugins/superheroes/lib/tests/test_command_refusals.py::test_a_plain_helpers_brief_takes_its_rules_from_the_printed_set
1 failed in 1.37s
```

- **restore:** `(ORDER_TEXT,) + HELPER_LIMITS` is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 1.29s
```

## 9 — the author read from the session's own engine

- **guarded element:** `plugins/superheroes/skills/review-code/reference/setup.md`, the compose command; **axis:** a build that typed all its code can name its own engine as the author, so a configured engine that wrote nothing can review it.
- **node:** `plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_an_unused_implementation_engine_can_review_code_the_session_typed`
- **neutralization:** `--implementation-engine "${AUTHOR_ENGINE:-$IMPL_ENGINE}"` → `--implementation-engine "$IMPL_ENGINE"`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>           assert passed(compose_argv(IMPL_ENGINE="codex", **env), "--implementation-engine") == [engine]
E           AssertionError: assert ['codex'] == ['claude']
E             At index 0 diff: 'codex' != 'claude'
FAILED plugins/superheroes/lib/tests/test_seat_map_c1l5.py::test_an_unused_implementation_engine_can_review_code_the_session_typed
1 failed in 0.50s
```

- **restore:** `--implementation-engine "${AUTHOR_ENGINE:-$IMPL_ENGINE}"` is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.62s
```

## 10 — an empty change found without flags

- **guarded element:** `plugins/superheroes/lib/seat_map.py`, the empty-change branch of `light-seats`; **axis:** an empty change read from a revision the caller did not name seats `test-role`.
- **node:** `plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_bare_command_that_cannot_find_the_change_seats_the_test_reviewer`
- **neutralization:** `if derived and paths == []:` → `if False and derived and paths == []:`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert empty["seats"] == [REVIEWER, TEST_SEAT]
E       AssertionError: assert ['independent-reviewer'] == ['independent..., 'test-role']
FAILED plugins/superheroes/lib/tests/test_light_lane_test_seat_2700.py::test_a_bare_command_that_cannot_find_the_change_seats_the_test_reviewer
1 failed in 0.35s
```

- **restore:** `if derived and paths == []:` is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.28s
```

## 11 — a missing template masks nothing

- **guarded element:** `plugins/superheroes/lib/order_lint.py`, the `OSError` half of `_template_body`'s handler; **axis:** an absent template grades the order whole, with no traceback.
- **node:** `plugins/superheroes/lib/tests/test_order_lint_template.py::test_missing_template_masks_nothing`
- **neutralization:** `except (OSError, UnicodeDecodeError):` → `except UnicodeDecodeError:`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _assert_graded_whole(consumer_repo)
>           with open(_TEMPLATE_PATH, encoding="utf-8", errors="strict") as fh:
E           FileNotFoundError: [Errno 2] No such file or directory: '<tmp>/test_missing_template_masks_no0/controlled-implementer.md'
FAILED plugins/superheroes/lib/tests/test_order_lint_template.py::test_missing_template_masks_nothing
1 failed in 0.25s
```

- **restore:** `except (OSError, UnicodeDecodeError):` is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.19s
```

## 12 — a runner's own helper rule

- **guarded element:** `plugins/superheroes/lib/native_engine.py`, the helper limits in `NATIVE_PREAMBLE`; **axis:** a rule added to one runner beside the shared set is caught. The `engine_dispatch.py` case has no red of its own.
- **node:** `plugins/superheroes/lib/tests/test_command_refusals.py::test_a_runner_takes_its_helper_limits_from_the_shared_set[native_engine.py]`
- **neutralization:** `command_refusals.HELPER_LIMITS` → `command_refusals.HELPER_LIMITS + (command_refusals.FILE_WRITE_RULE,)`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert named <= allowed, named
E       AssertionError: {'FILE_WRITE_RULE'}
E       assert {'FILE_WRITE_RULE'} <= set()
E         
E         Extra items in the left set:
E         'FILE_WRITE_RULE'
FAILED plugins/superheroes/lib/tests/test_command_refusals.py::test_a_runner_takes_its_helper_limits_from_the_shared_set[native_engine.py]
1 failed in 92.91s (0:01:32)
```

- **restore:** the added tuple is gone.

**raw green:**
```
.                                                                        [100%]
1 passed in 1.85s
```

## 13 — a second showrunner boundary line

- **guarded element:** `_check_boundary_lines`, the label count; **axis:** a second labelled line is refused, indented or not.
- **node:** `plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_negative_second_conflicting_boundary_line_raises`
- **neutralization:** `if len(labelled) != 1:` → `if len(labelled) < 1:`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>           with pytest.raises(AssertionError, match="found 2"):
E           Failed: DID NOT RAISE AssertionError
FAILED plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_negative_second_conflicting_boundary_line_raises
1 failed in 0.34s
```

- **restore:** `if len(labelled) != 1:` is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.25s
```

## 14 — a plan-check park has a way back

- **guarded element:** `plugins/superheroes/skills/showrunner/reference/orchestration.md` § Lapsed-pass parks and the send-back; **axis:** the advisor's side names the relaunch. The other tokens in the test have no red of their own.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_plan_check_park_has_an_advisor_side`
- **neutralization:** step 3's launch command → `the launcher`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       launch = shlex.split(re.search(r"`launcher\.py launch ([^`]+)`", entry).group(1))
E       AttributeError: 'NoneType' object has no attribute 'group'
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_plan_check_park_has_an_advisor_side
1 failed in 0.38s
```

- **restore:** the launch command is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.36s
```

## 15 — the decide command reads CI

- **guarded element:** `plugins/superheroes/lib/returning_review.py`, `_decide_cli`; **axis:** the command line passes the CI reader the review loop uses.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_decide_command_reads_ci_as_the_review_loop_does`
- **neutralization:** removed `ci_state=production_ci_state(repo_root)`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert seen["ci_state"] == ("reader", str(tmp_path))
E       KeyError: 'ci_state'
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_decide_command_reads_ci_as_the_review_loop_does
1 failed in 0.47s
```

- **restore:** the argument is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.40s
```

## 16 — configured roles are not what ran

- **guarded element:** `plugins/superheroes/skills/configure/reference/preflight.md` § B; **axis:** the readout of configured roles names the section filled from the runs.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_preflight_readout_sends_provenance_to_the_build_record`
- **neutralization:** `` (`skills/workhorse/reference/handback.md` § The build record) `` → `(the handback page)`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert "`%s` § The build record" % _HANDBACK in readout
E       assert ('`%s` § The build record' % 'skills/workhorse/reference/handback.md') in 'Separate from "is the CLI authenticated" (A.2): this check is "are the configured engines + model tiers **rea
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_preflight_readout_sends_provenance_to_the_build_record
1 failed in 0.32s
```

- **restore:** the citation is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.38s
```

## 17 — the standalone advisor-vet marker

- **guarded element:** `plugins/superheroes/skills/workhorse/SKILL.md`, the skeleton's advisor-vet marker line; **axis:** a marker that shares its line with other text is refused, as the handback check refuses it.
- **node:** `plugins/superheroes/lib/tests/test_ssot_drift.py::test_stamp_instructions_name_the_body_marker_specifically`
- **neutralization:** `<!-- superheroes:advisor-vet -->` → `The slot: <!-- superheroes:advisor-vet -->`.

**raw red** (exit 1; the traceback is cut to the assertion, and the worktree's path is shortened):
```
F                                                                        [100%]
>       assert len(vet_slot._find_live_standalone_markers(skeleton, body_marker)) == 1
E       assert 0 == 1
E        +  where 0 = len([])
E        +    where [] = <function _find_live_standalone_markers at 0x7f90a6d5e8e0>("Closes #<issue>.\n\n## What's changing, and why\n## What we're accepting\n## How to see it\n## Advisor vet\nThe slo
E        +      where <function _find_live_standalone_markers at 0x7f90a6d5e8e0> = <module 'vet_slot' from '<worktree>/plugins/superheroes/lib/vet_slot.py'>._fin
FAILED plugins/superheroes/lib/tests/test_ssot_drift.py::test_stamp_instructions_name_the_body_marker_specifically
1 failed in 0.66s
```

- **restore:** the marker is alone on its line again.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.47s
```

## 18 — the stamp command in the launcher's own check

- **guarded element:** `plugins/superheroes/rubric/launch-doctrine.md` § Heartbeat stamps; **axis:** the launcher test also refuses a command the CLI rejects.
- **node:** `plugins/superheroes/lib/tests/test_launcher_detective_1097.py::test_every_launchable_charter_carries_the_heartbeat_stamp_duty[workhorse]`
- **neutralization:** `--phase <phase>` removed from the stamp command.

**raw red** (exit 1; the traceback is cut to the assertion, and the worktree's path is shortened):
```
F                                                                        [100%]
>               namespace, args = self._parse_known_args(args, namespace, intermixed)
>           raise ArgumentError(None, _('the following arguments are required: %s') %
E           argparse.ArgumentError: the following arguments are required: --phase
>               hb.main(shlex.split(filled))
>       _sys.exit(status)
E       SystemExit: 2
>       _assert_stamp_recipe_runs(stamps)
>               raise AssertionError("the CLI refuses the documented command: %s" % filled) from exc
E               AssertionError: the CLI refuses the documented command: stamp --repo-root /path/to/repo --state working --issue 7
FAILED plugins/superheroes/lib/tests/test_launcher_detective_1097.py::test_every_launchable_charter_carries_the_heartbeat_stamp_duty[workhorse]
1 failed in 2.03s
```

- **restore:** the flag is back.

**raw green:**
```
.                                                                        [100%]
1 passed in 1.67s
```

## 19 — no comma-delimited exception to the draft rule

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md` § Follow-ups for the advisor; **axis:** an exception written after a comma narrows the category too.
- **node:** `plugins/superheroes/lib/tests/test_c1l11f_wo_f_light_ready.py::test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft`
- **neutralization:** `any lane, and` → `any lane, except the full lane, and`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _assert_a_stacked_layer_waits_as_a_draft(_before_ready_paragraph())
>       assert not re.search(r"\b(except|excluding|unless|other than|but not|ready)\b", listed), listed
E       AssertionError:  a stacked layer on any lane, except the full lane, and a light-lane pull request whose review left a finding for the owner.
E       assert not <re.Match object; span=(30, 36), match='except'>
FAILED plugins/superheroes/lib/tests/test_c1l11f_wo_f_light_ready.py::test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft
1 failed in 0.22s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.21s
```

## 20 — micro is the exception to never building

- **guarded element:** `plugins/superheroes/skills/showrunner/SKILL.md`, the boundary line; **axis:** the line forbids building and excepts micro, not the reverse.
- **node:** `plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once`
- **neutralization:** `never builds — except the **micro** lane` → `never builds in the **micro** lane`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _check_boundary_lines()
>           raise AssertionError(f"{rel}: the boundary line no longer excepts the micro lane: {labelled[0]!r}")
E           AssertionError: skills/showrunner/SKILL.md: the boundary line no longer excepts the micro lane: '**The boundary:** Workhorse never merges, releases, bumps versions, wires the board, or re-
FAILED plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once
1 failed in 5.91s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.17s
```

## 21 — no second lane on the boundary line

- **guarded element:** `plugins/superheroes/skills/showrunner/SKILL.md`, the boundary line; **axis:** no lane but micro is named as one the advisor may build in.
- **node:** `plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once`
- **neutralization:** `the **micro** lane,` → `the **micro** lane or the full lane,`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _check_boundary_lines()
>           raise AssertionError(f"{rel}: the boundary line names a second lane: {labelled[0]!r}")
E           AssertionError: skills/showrunner/SKILL.md: the boundary line names a second lane: '**The boundary:** Workhorse never merges, releases, bumps versions, wires the board, or re-scopes silent
FAILED plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once
1 failed in 0.21s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.17s
```

## 22 — the helper families reach compose

- **guarded element:** `plugins/superheroes/skills/review-code/reference/setup.md`, the compose command; **axis:** compose is run with the flags built from `MAKER_FAMILIES`.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_helpers_family_reaches_the_seat_map`
- **neutralization:** `"${MAKER_ARGS[@]}"` in the compose command → `"${MAKER_ARGS[@]:0:0}"`, which passes nothing.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert passed(argv, "--maker-family") == ["openai", "cursor"]
E       AssertionError: assert [] == ['openai', 'cursor']
E         Right contains 2 more items, first extra item: 'openai'
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_helpers_family_reaches_the_seat_map
1 failed in 0.38s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.35s
```

## 23 — the reminder sits below the standalone marker

- **guarded element:** `plugins/superheroes/skills/workhorse/SKILL.md`, the skeleton's advisor slot; **axis:** an inline mention of the marker does not stand in for its line.
- **node:** `plugins/superheroes/lib/tests/test_ssot_drift.py::test_pr_body_skeleton_stamps_the_marker_and_seeds_the_advisor_reminder`
- **neutralization:** an inline mention put above the reminder, and the marker line moved below it.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert skeleton.index("\n%s\n" % body_marker) < skeleton.index(reminder.group(0)), (
E       AssertionError: the reminder must sit BELOW the marker, not above it
E       assert 297 < 150
FAILED plugins/superheroes/lib/tests/test_ssot_drift.py::test_pr_body_skeleton_stamps_the_marker_and_seeds_the_advisor_reminder
1 failed in 0.40s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.34s
```

## 24 — the launch message carries the enroll command

- **guarded element:** `plugins/superheroes/lib/native_engine.py`, the `launch_prompt` that `open` prints; **axis:** a helper reads its first command and its result path in the message itself, not only in the file.
- **node:** `plugins/superheroes/lib/tests/test_native_engine_1947.py::test_open_records_the_run_and_writes_the_prompt`
- **neutralization:** the enroll command in `LAUNCH_PROMPT` replaced with "the one in the file".

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert out == {
E       AssertionError: assert {'ok': True, ...:01:01Z', ...} == {'ok': True, ...:01:01Z', ...}
E         Differing items:
E         {'agent': {'subagent_type': 'superheroes:implementer', 'model': 'sonnet', 'isolation': 'worktree', 'run_in_background': True, ...}} != {'agent': {'subagent_type': 'superheroes:implementer',
FAILED plugins/superheroes/lib/tests/test_native_engine_1947.py::test_open_records_the_run_and_writes_the_prompt
1 failed in 8.38s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.72s
```

## 25 — the flagless read ignores a relative-diff setting

- **guarded element:** `plugins/superheroes/lib/seat_map.py`, the shared diff flags of the changed-path read; **axis:** a repo-local `diff.relative` cannot hide a changed test from a checkout subdirectory.
- **node:** `plugins/superheroes/lib/tests/test_light_seats_subdirectory_2717.py::test_flagless_light_seats_reads_tests_outside_the_current_directory`
- **neutralization:** `--no-relative` removed from the flags.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert result["testPaths"] == ["tests/cases.json"]
E       AssertionError: assert [] == ['tests/cases.json']
E         Right contains one more item: 'tests/cases.json'
FAILED plugins/superheroes/lib/tests/test_light_seats_subdirectory_2717.py::test_flagless_light_seats_reads_tests_outside_the_current_directory
1 failed in 19.42s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.32s
```

## 26 — no catch-up by merge while a review loop is open

- **guarded element:** `plugins/superheroes/rubric/native-stacks.md`, the sentence about an open review loop; **axis:** the prohibition covers a merge, not only a rebase.
- **node:** `plugins/superheroes/lib/tests/test_c1l11e_doctrine.py::test_native_stacks_keeps_never_bring_current_mid_review`
- **neutralization:** "is not brought current, by merge or rebase," changed to "is brought current by merge, but not by rebase,".

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _assert_mid_review_catch_up_is_refused(section)
>       assert not re.search(r"(?<!\bnot )(?<!\bnever )(?<!\bnot be )(?<!\bnever be )\bbrought current\b", rule), rule
E       AssertionError: A layer is brought current by merge, but not by rebase, while its review loop is open:
E       assert not <re.Match object; span=(11, 26), match='brought current'>
FAILED plugins/superheroes/lib/tests/test_c1l11e_doctrine.py::test_native_stacks_keeps_never_bring_current_mid_review
1 failed in 0.27s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.24s
```

## 27 — compose gets each helper's own family

- **guarded element:** `plugins/superheroes/skills/review-code/reference/setup.md`, the loop that fills `MAKER_ARGS`; **axis:** the loop, run in bash over two families, yields those two flags.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_helpers_family_reaches_the_seat_map`
- **neutralization:** `"$F"` replaced with `anthropic`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert passed(argv, "--maker-family") == ["openai", "cursor"]
E       AssertionError: assert ['anthropic', 'anthropic'] == ['openai', 'cursor']
E         At index 0 diff: 'anthropic' != 'openai'
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_helpers_family_reaches_the_seat_map
1 failed in 83.37s (0:01:23)
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.35s
```

## 28 — the last reviewed commit goes to its own flag

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md`, the light lane's seat command; **axis:** `lastReviewed` is passed as `--last-reviewed`.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_handback_page_asks_the_decider_with_a_command_it_accepts`
- **neutralization:** `--last-reviewed` replaced with `--head-sha`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert [set(re.findall(r"`(--[\w-]+)`", s)) for s in carried] == [{"--last-reviewed"}], carried
E       AssertionError: ["Pass `--head-sha` with the decider's `lastReviewed`."]
E       assert [{'--head-sha'}] == [{'--last-reviewed'}]
E         At index 0 diff: {'--head-sha'} != {'--last-reviewed'}
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_handback_page_asks_the_decider_with_a_command_it_accepts
1 failed in 4.98s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.34s
```

## 29 — each decider answer has its own route

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md`, the `full` and `changed` routes; **axis:** a `full` answer runs the full review.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_each_decider_answer_has_its_own_route`
- **neutralization:** `review-code` in the `full` route replaced with `light-seats`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert _MOVES_UP in " ".join(routes["full"].split()) and "`review-code`" in routes["full"]
E       AssertionError: assert ('A build that moves up a lane' in 'the build moves up a lane (`rubric/review-discipline.md` § A build that moves up a lane) and runs `light-seats`.' and '`review-code`' in 'the build moves up a lane
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_each_decider_answer_has_its_own_route
1 failed in 0.37s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.33s
```

## 30 — the scoped patch is saved for the seats

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md`, the decide command; **axis:** the documented command writes the scoped patch.
- **node:** `plugins/superheroes/lib/tests/test_handback_returning_delta_2717.py::test_light_handback_recipe_exports_the_scoped_patch`
- **neutralization:** `--delta-out <scratch patch>` removed from the command.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert patch.is_file(), "the documented command discarded the scoped patch"
E       AssertionError: the documented command discarded the scoped patch
E       assert False
E        +  where False = is_file()
FAILED plugins/superheroes/lib/tests/test_handback_returning_delta_2717.py::test_light_handback_recipe_exports_the_scoped_patch
1 failed in 0.27s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.23s
```

## 31 — the recovery launch names the archived session's read

- **guarded element:** `plugins/superheroes/skills/showrunner/reference/orchestration.md`, step 4 of the plan-check park; **axis:** the documented launch passes the launcher's adoption check for a pushed branch.
- **node:** `plugins/superheroes/lib/tests/test_plan_check_recovery_listing_2717.py::test_documented_plan_check_recovery_can_adopt_a_pushed_branch`
- **neutralization:** `--cloud-sessions-file <file>` removed from the launch command.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert result["ok"] is True, result
E       AssertionError: {'ok': False, 'reason': 'adopt-original-session-unread', 'launchId': 'launch-10739fb498ef9a70', 'warnings': [], ...}
E       assert False is True
FAILED plugins/superheroes/lib/tests/test_plan_check_recovery_listing_2717.py::test_documented_plan_check_recovery_can_adopt_a_pushed_branch
1 failed in 2.29s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 1.82s
```

## 32 — the plan-check seat is the reviewer that was picked

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/dispatch-mechanics.md`, the brief-check recipe's resolver; **axis:** `BRIEF_REVIEWER` replaces the calibrated engine, and unset keeps it.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_plan_check_recipe_seats_the_reviewer_the_family_check_picked`
- **neutralization:** `sys.argv[2] or` removed from the resolver.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>           assert run.stdout.split() == [engine, model, *([effort] if effort else [])]
E           AssertionError: assert ['codex', 'gp...sol', 'xhigh'] == ['claude', 'o...5.6', 'xhigh']
E             At index 0 diff: 'codex' != 'claude'
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_plan_check_recipe_seats_the_reviewer_the_family_check_picked
1 failed in 2.31s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 3.49s
```

## 33 — each placeholder is filled once

- **guarded element:** `plugins/superheroes/lib/native_engine.py`, the fill step of `open`; **axis:** a run folder whose name holds a placeholder reaches the helper unchanged.
- **node:** `plugins/superheroes/lib/tests/test_native_engine_1947.py::test_a_run_folder_named_like_a_placeholder_reaches_the_helper_unchanged`
- **neutralization:** the single pass replaced with three chained `replace` calls.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert shlex.split(command)[-1] == run
E       AssertionError: assert '/tmp/pytest-...}/result.json' == '/tmp/pytest-...{RESULT_PATH}'
E         - ike_a0/run{PROMPT_PATH}{RESULT_PATH}
FAILED plugins/superheroes/lib/tests/test_native_engine_1947.py::test_a_run_folder_named_like_a_placeholder_reaches_the_helper_unchanged
1 failed in 0.97s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.64s
```

## 34 — no exception to the mid-review ban

- **guarded element:** `plugins/superheroes/rubric/native-stacks.md`, the sentence about an open review loop; **axis:** an exception written into the sentence permits the catch-up it bans.
- **node:** `plugins/superheroes/lib/tests/test_c1l11e_doctrine.py::test_native_stacks_keeps_never_bring_current_mid_review`
- **neutralization:** " unless the base moved" added after "while its review loop is open".

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _assert_mid_review_catch_up_is_refused(section)
>       assert not re.search(r"\b(but|except|unless|only)\b", rule), rule
E       AssertionError: A layer is not brought current, by merge or rebase, while its review loop is open unless the base moved:
E       assert not <re.Match object; span=(82, 88), match='unless'>
FAILED plugins/superheroes/lib/tests/test_c1l11e_doctrine.py::test_native_stacks_keeps_never_bring_current_mid_review
1 failed in 0.26s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.23s
```

## 35 — the draft rule governs the stacked layer

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md` § Follow-ups for the advisor; **axis:** the rule before the colon applies to the stacked layer in the list after it.
- **node:** `plugins/superheroes/lib/tests/test_c1l11f_wo_f_light_ready.py::test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft`
- **neutralization:** the list changed to "a light-lane pull request whose review left a finding for the owner, while a stacked layer on any lane opens ready".

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _assert_a_stacked_layer_waits_as_a_draft(_before_ready_paragraph())
>       assert category and not category.group(1).strip(" ."), about[0]
E       AssertionError: Two kinds of pull request open as drafts and are marked ready only after that PR-mode check passes: a light-lane pull request whose review left a finding for the owner, while a stacked layer on any lane ope
E       assert (<re.Match object; span=(76, 116), match='a stacked layer on any lane opens ready.'> and not 'opens ready')
FAILED plugins/superheroes/lib/tests/test_c1l11f_wo_f_light_ready.py::test_handback_reference_opens_a_stacked_layer_on_any_lane_as_a_draft
1 failed in 0.25s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.21s
```

## 36 — the boundary line forbids each role's own acts

- **guarded element:** `plugins/superheroes/skills/showrunner/SKILL.md`, the boundary line; **axis:** "never" governs merging and releasing for the builder.
- **node:** `plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once`
- **neutralization:** "Workhorse never merges, releases," → "Workhorse never idles, merges, releases,".

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       _check_boundary_lines()
>               raise AssertionError(f"{rel}: the boundary line no longer limits {role}: {labelled[0]!r}")
E               AssertionError: skills/showrunner/SKILL.md: the boundary line no longer limits Workhorse: '**The boundary:** Workhorse never idles, merges, releases, bumps versions, wires the board, or re-scopes silently; Showrunn
FAILED plugins/superheroes/lib/tests/test_charter_boundary_sync.py::test_each_charter_states_its_boundary_once
1 failed in 0.26s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.24s
```

## 37 — the recovery launch carries every earlier session

- **guarded element:** `plugins/superheroes/skills/showrunner/reference/orchestration.md`, step 4 of the plan-check park; **axis:** the file holds a read for each earlier session, not only the one just archived.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_plan_check_park_has_an_advisor_side`
- **neutralization:** "every earlier cloud session on the issue, step 3's included" → "the session step 3 archived".

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert len(reads) == 1 and re.search(r"\b(every|each|all)\b", reads[0]), reads
E       AssertionError: ["When the premise carries `adoptsBranch`, the file is one JSON array of the cloud helper's `get_session` reads, one for the session step 3 archived (§ Adoption mechanics, step 4); with no head pushed, leav
E       assert (1 == 1 and None)
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_plan_check_park_has_an_advisor_side
1 failed in 0.35s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.34s
```

## 38 — a missing session read refuses the adoption

- **guarded element:** `plugins/superheroes/lib/launcher.py`, the last check of the earlier sessions; **axis:** two archived lanes need two reads.
- **node:** `plugins/superheroes/lib/tests/test_adopt_original_session.py::test_every_earlier_session_the_launcher_counts_needs_its_own_read`
- **neutralization:** `if unproven:` → `if False and unproven:`.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert result["reason"] == TOKEN_UNREAD and calls == [], result
E       AssertionError: {'ok': True, 'reason': None, 'launchId': 'launch-46b79285615c96cf', 'place': 'cloud', ...}
E       assert (None == 'adopt-original-session-unread')
FAILED plugins/superheroes/lib/tests/test_adopt_original_session.py::test_every_earlier_session_the_launcher_counts_needs_its_own_read
1 failed in 2.22s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 1.87s
```

## 39 — the build session's refusals have a row

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/handback.md` § The build record; **axis:** the provenance section asks for the refusals the session met itself.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_builders_own_refusals_have_a_row`
- **neutralization:** the sentence about the build session's row removed.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert [s for s in said if "build session" in s and re.search(r"\brow\b", s) and re.search(r"\brefus", s)], said
E       AssertionError: [': each helper, engine run and review seat with its engine and model, validated against the registry allowlist, so th...hat wrote no order owes neither.', 'The lint result is optional.', 'Each row also car
E       assert []
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_the_builders_own_refusals_have_a_row
1 failed in 0.37s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.33s
```

## 40 — a takeover reads the family back

- **guarded element:** `plugins/superheroes/skills/workhorse/reference/dispatch-mechanics.md` § Supervised write dispatch; **axis:** the documented command finds the trailer the page puts on a helper's commit.
- **node:** `plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_session_that_takes_over_a_branch_can_name_who_wrote_it`
- **neutralization:** `key=Maker-Family` → `key=Maker` in the read-back command.

**raw red** (exit 1; the traceback is cut to the assertion):
```
F                                                                        [100%]
>       assert found.split() == ["openai"]
E       AssertionError: assert [] == ['openai']
E         Right contains one more item: 'openai'
FAILED plugins/superheroes/lib/tests/test_slim_builder_routes_2717.py::test_a_session_that_takes_over_a_branch_can_name_who_wrote_it
1 failed in 0.39s
```

- **restore:** the inverse edit; `git status` shows the file clean.

**raw green:**
```
.                                                                        [100%]
1 passed in 0.40s
```
