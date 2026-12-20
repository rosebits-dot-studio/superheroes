# Order C (issue 2692) bite-proof: the project's CI-verify setting makes CI on the exact pushed head the verify gate

**Provenance:** claude / sonnet-5.5 (implementer, work order C, re-dispatch), maker family anthropic. Production under proof: `plugins/superheroes/lib/round_driver.py` (`_run_verify_ci` and its helpers `_ci_wait`, `_ci_decide`, `_ci_rerun_waited`, `_ci_push_argv`, `_VerifyCi`; `_ci_setting_verify_refusal` in `cmd_submit`; the `_VERIFY_SKIP` branch of `_fold_verify`). Tests: `plugins/superheroes/lib/tests/test_review_ci_verify_2692.py`.

Declared guarded-element set (from the order): **H1** the head-and-name filter, **H2** "every run success" (not any), **H3** a non-empty kept set is required, **H4** the deadline never passes, **H5** the re-run attempt requirement, **H6** `ci-verify-setting-local-pass`, **H7** `ci-verify-setting-not-driver-written`, **H8** `_VERIFY_SKIP` halts under the setting, **H9** the no-force push argv.

Method, the same for each element: one targeted edit of `plugins/superheroes/lib/round_driver.py` with the Edit tool (exact text), the proving nodes run by exact node id with `scripts/pinned-python -B -X pycache_prefix=/tmp/claude-0/s/973192219153/pyc-C -m pytest <node ids> -q -n 4` (red), the inverse edit with the Edit tool, the same command again (green). No `git checkout`, `git restore`, `git reset` or `git stash` was used. Every pytest output below is the full output of the run unless a `[... N lines elided ...]` marker says otherwise; the elisions are traceback bodies that repeat per parametrized case. No capture reached 32 KiB, so none went to scratch outside the repository (the file tools in this session could not write outside the worktree, and a shell redirect is not allowed, so the captures are quoted here and are not on disk elsewhere). Redaction: none needed; the `/tmp/claude-0/...` paths are test temp dirs, and no secret, token or private URL appears. The sha shown in H1's output (`9169fcdb...`) is a throwaway test checkout's commit.

Restore receipt for all elements: after the last restore the restored lines were read back from the file (quoted per element), and `git status --porcelain -- plugins/superheroes/lib plugins/superheroes/skills` listed only the intended deliverables (`decision_kinds.py`, `round_adapters.py`, `round_driver.py`, the two `.md` files, and the new test file); a search of `round_driver.py` for `if False`, `elif False`, `any(entry["conclusion"]` and `"--force"` found nothing.

## H1 — the head-and-name filter (`_ci_wait`, the `kept = [...]` line)

- **Axis:** only runs of the declared workflow on exactly the pushed head decide the gate; another workflow's run or another head's run never fails it and never passes it.
- **Neutralization:** `kept = [run for run in answer if isinstance(run, dict) and run.get("name") == name and run.get("head_sha") == sha]` became `kept = [run for run in answer if isinstance(run, dict)]`.
- **Nodes:** `test_review_ci_verify_2692.py::test_t3_other_workflows_and_other_heads_are_ignored`, `::test_t3_a_newer_success_on_another_head_or_workflow_never_passes_the_gate`.
- **Raw red** (exit 1; traceback bodies shown in part):

```
FF                                                                       [100%]
_____________ test_t3_other_workflows_and_other_heads_are_ignored ______________
>       assert payload["result"] == "pass", payload
E       AssertionError: {'ciRuns': [{'attempt': 1, 'conclusion': 'success', 'id': 11}, {'attempt': 1, 'conclusion': 'failure', 'id': 12}, {'at...}], 'ciWaitSeconds': 0, 'command': 'CI workflow CI on 9169fcdbe7ad55a0a700503ba066a616ea4c6908', 'exitCode': None, ...}
E       assert 'fail' == 'pass'
__ test_t3_a_newer_success_on_another_head_or_workflow_never_passes_the_gate ___
>       assert payload["result"] == "unverified" and "ciRuns" not in payload and "via" not in payload
E       AssertionError: assert ('pass' == 'unverified'
E         - unverified
E         + pass
FAILED ...::test_t3_other_workflows_and_other_heads_are_ignored
FAILED ...::test_t3_a_newer_success_on_another_head_or_workflow_never_passes_the_gate
2 failed in 1.32s
```

- **Restore:** inverse Edit. **Restore receipt (quoted back):** `18345:            kept = [run for run in answer if isinstance(run, dict) and run.get("name") == name` / `18346:                    and run.get("head_sha") == sha]`.
- **Raw green:** `..   [100%]` / `2 passed in 2.93s`.

## H2 — every run must succeed (`_ci_decide`, the final `return`)

- **Axis:** one failed or cancelled run among successes fails the gate.
- **Neutralization:** `all(entry["conclusion"] == "success" for entry in entries)` became `any(entry["conclusion"] == "success" for entry in entries)`.
- **Node:** `::test_t4_one_failed_run_among_successes_fails_and_the_runs_ride_to_the_rerun` (four cases: bare and seat route, `failure` and `cancelled`).
- **Raw red** (exit 1):

```
FFFF                                                                     [100%]
_ test_t4_one_failed_run_among_successes_fails_and_the_runs_ride_to_the_rerun[bare-failure] _
>       assert out["result"] == "fail", out
E       AssertionError: {'ok': True, 'result': 'pass', 'round': 1, 'attempt': 0, ...}
E       assert 'pass' == 'fail'
[... the same assertion, 3 more times, for [seat-failure], [bare-cancelled], [seat-cancelled]: about 60 lines elided ...]
4 failed in 6.41s
```

- **Restore:** inverse Edit. **Receipt:** `18265:    return "pass" if all(entry["conclusion"] == "success" for entry in entries) else "fail"`.
- **Raw green:** `....` / `4 passed in 1.32s`.

## H3 — a non-empty kept set is required (`_ci_decide`, `if not entries: return None`)

- **Axis:** no run of the declared workflow on the head is never a pass (an empty set would otherwise satisfy "all success").
- **Neutralization:** the two lines `if not entries:` / `return None` removed.
- **Node:** `::test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command`.
- **Raw red** (exit 1). **Disclosure:** the red is a crash on the axis, not a wrong token: with the check gone the empty set decides `pass`, and building the pass payload then fails on `min()` of the empty set. The test fails on the exception; it asserts `unverified`.

```
F                                                                        [100%]
___ test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command ____
>       out = w.verb(ci, timeout=100)
[... the call chain through cmd_run_verify, _run_verify_run_and_publish, _run_verify_execute and the source of _run_verify_ci, about 55 lines elided ...]
>           payload["ci"] = {"workflow": name, "runId": min(e["id"] for e in entries), "headSha": sha,
E           ValueError: min() iterable argument is empty
FAILED ...::test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command
1 failed in 2.03s
```

- **Restore:** inverse Edit. **Receipt:** `18260:    if not entries:`.
- **Raw green:** `.` / `1 passed in 1.19s`.

## H4 — the deadline never passes (`_ci_wait`, the bound)

- **Axis:** runs still pending when the wait ends are a `timeout`, never a pass.
- **Neutralization:** `return "timeout" if found["runs"] else "unverified"` became `return "pass" if found["runs"] else "unverified"`.
- **Node:** `::test_t6_runs_still_pending_at_the_bound_are_a_timeout_and_halt`.
- **Raw red** (exit 1):

```
F                                                                        [100%]
________ test_t6_runs_still_pending_at_the_bound_are_a_timeout_and_halt ________
>       assert out["result"] == "timeout", out
E       AssertionError: {'ok': True, 'result': 'pass', 'round': 1, 'attempt': 0, ...}
E       assert 'pass' == 'timeout'
1 failed in 1.24s
```

- **Restore:** inverse Edit. **Receipt:** `18361:            return "timeout" if found["runs"] else "unverified"`.
- **Raw green:** `.` / `1 passed in 1.32s`.

## H5 — the re-run attempt requirement (`_ci_rerun_waited`)

- **Axis:** on the re-run, a run that had not succeeded counts only once it shows a later attempt; the old completed attempt never decides.
- **Neutralization:** `elif now["attempt"] <= prior["attempt"]:` became `elif False:`.
- **Nodes:** `::test_t5_the_rerun_asks_for_the_failed_run_only_and_waits_for_its_second_attempt`, `::test_t5_a_second_attempt_that_fails_halts`.
- **Raw red** (exit 1):

```
FF                                                                       [100%]
__________________ test_t5_a_second_attempt_that_fails_halts ___________________
>       assert out["result"] == "fail" and ci.reruns == [12] and ci.polls == 2
E       AssertionError: assert ('fail' == 'fail'
E           fail and [12] == [12]
E         Use -v to get more diff and 1 == 2)
_ test_t5_the_rerun_asks_for_the_failed_run_only_and_waits_for_its_second_attempt _
>       assert out["result"] == "pass", out
E       AssertionError: {'ok': True, 'result': 'fail', 'round': 1, 'attempt': 1, ...}
E       assert 'fail' == 'pass'
2 failed in 1.34s
```

- **Restore:** inverse Edit. **Receipt:** `18251:        elif now["attempt"] <= prior["attempt"]:`.
- **Raw green:** `..` / `2 passed in 1.42s`.

## H6 — `ci-verify-setting-local-pass` (`_ci_setting_verify_refusal`)

- **Axis:** under the setting a pass that does not rest on `via: ci-exact-head` is refused, on both the hand `submit` and the `advance` route, even with a driver row for it.
- **Neutralization:** `if result == "pass" and artifact.get("via") != CI_VERIFY_VIA:` became `if False:`.
- **Nodes:** `::test_t10_a_hand_submitted_local_pass_is_refused_under_the_setting`, `::test_t10_a_hand_written_landing_with_a_driver_row_still_cannot_pass_locally_through_advance`.
- **Raw red** (exit 1):

```
FF                                                                       [100%]
______ test_t10_a_hand_submitted_local_pass_is_refused_under_the_setting _______
E       AssertionError: {'ok': False, 'reason': 'ci-verify-setting-not-driver-written', 'detail': "no `run-verify` landed row for round 1 atte...carries this payload's hash; run `round_driver.py run-verify` — the driver writes the landing, never the orchestrator"}
E         - ci-verify-setting-local-pass
E         + ci-verify-setting-not-driver-written or 'no `run-veri... orchestrator' == 'ci-verify-setting-local-pass'
_ test_t10_a_hand_written_landing_with_a_driver_row_still_cannot_pass_locally_through_advance _
>       assert out["ok"] is False and out["reason"] == "fold-refused" and out["detail"] == LOCAL_PASS, out
E       AssertionError: {'ok': True, 'folded': {'phase': 'run-verify', 'round': 1, 'attempt': 0}, 'nextAction': {'ok': True, 'action': 'terminal', 'round': 2, 'phase': 'terminal', ...}, 'brokeLock': None, ...}
E       assert (True is False)
2 failed in 1.15s
```

- **Restore:** inverse Edit. **Receipt:** `14002:    if result == "pass" and artifact.get("via") != CI_VERIFY_VIA:`.
- **Raw green:** `..` / `2 passed in 1.25s`.

## H7 — `ci-verify-setting-not-driver-written` (`_ci_setting_verify_refusal`)

- **Axis:** under the setting every verify submission, a hand `submit` included, must match the driver's own landed row; a CI-shaped pass the driver did not land folds nothing.
- **Neutralization:** `if detail is not None:` (the line before `return CI_VERIFY_NOT_DRIVER_WRITTEN, detail`) became `if False:`.
- **Nodes:** `::test_t10_a_hand_submitted_ci_pass_the_driver_did_not_land_is_refused`, `::test_t10_every_hand_submitted_verify_result_must_match_the_drivers_landing` (cases `fail`, `unverified`, `none`), `::test_t10_a_hand_written_landing_is_refused_through_advance`.
- **Raw red** (exit 1):

```
FFFFF                                                                    [100%]
_____ test_t10_a_hand_submitted_ci_pass_the_driver_did_not_land_is_refused _____
E       AssertionError: {'ok': True, 'round': 1, 'phase': 'run-verify', 'nextStep': 'terminal', ...}
E       assert (True is False)
[... the same `{'ok': True, ... 'nextStep': ...}` assertion for the [fail], [unverified] and [none] cases: about 45 lines elided ...]
__________ test_t10_a_hand_written_landing_is_refused_through_advance __________
E       AssertionError: {'ok': True, 'folded': {'phase': 'run-verify', 'round': 1, 'attempt': 0}, 'nextAction': {'ok': True, 'action': 'terminal', 'round': 2, 'phase': 'terminal', ...}, 'brokeLock': None, ...}
E       assert (True is False)
5 failed in 2.04s
```

- **Restore:** inverse Edit. **Receipt:** `14009:    if detail is not None:` (followed by `return CI_VERIFY_NOT_DRIVER_WRITTEN, detail`).
- **Raw green:** `.....` / `5 passed in 1.54s`.

## H8 — a skipped, absent or unverified result halts under the setting (`_fold_verify`)

- **Axis:** with the setting on, `skipped` / `none` / `unverified` halts with `verify-ci-setting-unresolved` instead of advancing unverified, even with no verify command configured.
- **Neutralization:** `if calibration_pin.review_setting(state.get("calibrationPin"), calibration_pin.CI_VERIFY):` (first line of the `_VERIFY_SKIP` branch) became `if False:`.
- **Node:** `::test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command`.
- **Raw red** (exit 1):

```
F                                                                        [100%]
___ test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command ____
>       assert folded["ok"] is True and folded.get("terminal") == "halted", folded
E       AssertionError: {'ok': True, 'folded': {'phase': 'run-verify', 'round': 1, 'attempt': 0}, 'nextAction': {'ok': True, 'action': 'terminal', 'round': 2, 'phase': 'terminal', ...}, 'brokeLock': None, ...}
E       assert (True is True and 'handed-back' == 'halted'
E         - halted
E         + handed-back)
1 failed in 1.37s
```

- **Restore:** inverse Edit. **Receipt:** `8533:        if calibration_pin.review_setting(state.get("calibrationPin"), calibration_pin.CI_VERIFY):`.
- **Raw green:** `.` / `1 passed in 1.25s`.

## H9 — the push argv carries no force flag (`_ci_push_argv`)

- **Axis:** the real seam's push is exactly `git push <remote> <sha>:<merge_ref>`, never forced.
- **Neutralization:** `return ["git", "push", remote, "%s:%s" % (sha, merge_ref)]` became `return ["git", "push", "--force", remote, "%s:%s" % (sha, merge_ref)]`.
- **Node:** `::test_t9_the_real_push_argv_is_exactly_the_plain_refspec`.
- **Raw red** (exit 1):

```
F                                                                        [100%]
___________ test_t9_the_real_push_argv_is_exactly_the_plain_refspec ____________
>       assert seen == [["git", "push", "origin", "%s:refs/heads/feature" % SHA]]
E       AssertionError: assert [['git', 'pus...ads/feature']] == [['git', 'pus...ads/feature']]
E         At index 0 diff: ['git', 'push', '--force', 'origin', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa:refs/heads/feature'] != ['git', 'push', 'origin', 'aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa:refs/heads/feature']
1 failed in 0.75s
```

- **Restore:** inverse Edit. **Receipt:** `18124:    return ["git", "push", remote, "%s:%s" % (sha, merge_ref)]`.
- **Raw green:** `.` / `1 passed in 0.86s`.

## Review round 1 additions (H10-H12)

**Provenance:** orchestrator-typed review fixes at the loop's `apply-fixes` step (layer 2, PR 2698, review round 1), maker family anthropic; fix commit `252a2fff`. Same method as above: one targeted Edit of `plugins/superheroes/lib/round_driver.py`, the nodes run red, the inverse Edit, the nodes run green, with `sh bpL2.sh <node ids>` (a scratch wrapper that runs `scripts/pinned-python -B -X pycache_prefix=<scratch> -m pytest <node ids> -q -n 4 -p no:randomly` from the worktree root). Restore receipt for all three: `git status --porcelain` in the worktree printed nothing after the last restore. Outputs are quoted in part; the elided parts are traceback bodies. Redaction: none needed.

### H10 — under the setting a CI pass folds only for the fold head (`_ci_setting_verify_refusal`)

- **Axis:** a driver-landed CI pass for commit A never folds when the fold resolves commit B.
- **Neutralization:** `if ci_head != verified_head:` became `if False:`.
- **Nodes:** `test_i2692_ci_fold_head.py::test_ci_pass_for_the_previous_head_is_refused_at_fold`, `test_review_ci_verify_different_head_2692.py::test_driver_ci_pass_for_a_different_verified_head_is_refused` (the review's break-it tests).
- **Raw red** (exit 1): `FF` / both fail on `AssertionError: {'ok': True, 'folded': {'phase': 'run-verify', 'round': 1, 'attempt': 0}, 'nextAction': {'ok': True, 'action': 'terminal', 'round': 2, ...}` / `2 failed in 3.69s`.
- **Raw green:** `..` / `2 passed in 1.14s`.

### H11 — the repository check reads the push URLs (`_VerifyCi.remote_repo`)

- **Axis:** a remote whose push URL names another repository than its fetch URL is never matched, so nothing is pushed or polled.
- **Neutralization:** the second argv `["git", "remote", "get-url", "--push", "--all", remote]` became `["git", "remote", "get-url", "--all", remote]` (the fetch URL read twice).
- **Nodes:** `test_i2692_ci_push_destination.py::test_ci_refuses_a_remote_whose_push_repository_differs`, `test_review_ci_verify_push_target_2692.py::test_ci_preflight_rejects_a_different_push_repository` (real git config in the test checkout), `test_review_ci_verify_2692.py::test_the_real_seam_refuses_a_push_destination_that_is_not_the_fetch_repository` (four cases).
- **Raw red** (exit 1): `FFFFFF` / the real-config tests fail on `assert ([('origin', '...ads/feature')] == []` (a push happened) and `assert 'pass' == 'unverified'`; the four stub cases on `assert 'o/r' is None` / `6 failed in 1.79s`.
- **Raw green:** `......` / `6 passed in 1.23s`.

### H12 — a partial or malformed poll never passes on its readable subset (`_ci_read_runs`, `_ci_wait`)

The two fixtures now carry a readable exact-head success beside the unreadable part, so a gate that trusted the readable subset would pass; before this round they held only out-of-scope or broken rows and could not bite.

- **H12a neutralization:** in `_ci_read_runs`, the `return None` after a page raise became `return runs` (the pages read so far). **Node:** `::test_t7_a_page_that_cannot_be_read_makes_the_poll_unreadable`. **Raw red** (exit 1): `F` / `AssertionError: {'ok': True, 'result': 'pass', ...}` / `assert 'pass' == 'unverified'` / `1 failed in 1.19s`. **Raw green:** `.` / `1 passed in 1.08s`.
- **H12b neutralization:** in `_ci_wait`, `entries = [_ci_run_entry(run) for run in kept]` became `entries = [e for e in (_ci_run_entry(run) for run in kept) if e is not None]` (a malformed kept run dropped). **Node:** `::test_t6_a_kept_run_with_no_readable_status_is_an_unreadable_poll`. **Raw red** (exit 1): `F` / `AssertionError: {'ok': True, 'result': 'pass', ...}` / `assert 'pass' == 'unverified'` / `1 failed in 1.04s`. **Raw green:** `.` / `1 passed in 1.06s`.

## Review round 1 additions, second fix batch (H13-H14)

**Provenance:** orchestrator-typed review fixes at the loop's `apply-fixes` step (layer 2, PR 2698, review round 1, second batch), maker family anthropic; fix commit `ec5d74ff`. Same method and wrapper as H10-H12. Restore receipt: `git status --short` in the worktree printed nothing after the last restore. Redaction: none needed.

### H13 — a CI-decided verify attempt is recorded as a run that ran (`_verify_run_row`)

- **Axis:** a completed CI attempt (the driver's CI payload) lands in `rerunChecks` as `ran` with the reason `ci-passed` or `ci-failed`, never as `not-started`.
- **Neutralization:** `if "ciWaitSeconds" in artifact and result in ("pass", "fail"):` became `if False and ...`.
- **Nodes:** `test_review_ci_verify_2692.py -k t5`.
- **Raw red** (exit 1): `.F.F.` / `assert [('not-starte...None, 'pass')] == [('ran', None... 'ci-passed')]` and `assert ['did not sta...id not start'] == ['failed on C...failed on CI']` / `2 failed, 3 passed in 1.60s`.
- **Raw green:** `.....` / `5 passed in 1.56s`.

### H14 — the CI wait never takes an answer past its bound (`_ci_wait`)

- **H14a axis:** a read that finishes after the deadline is not used. **Neutralization:** `if answer is not None and ci.clock() > deadline:` became `if False and ...`. **Nodes:** `test_i2692_ci_deadline.py::test_ci_success_received_after_the_deadline_times_out`, `test_review_ci_verify_late_poll_2692.py::test_success_first_observed_after_the_deadline_times_out` (the review's break-it tests). **Raw red** (exit 1): `FF` / both fail on `AssertionError: {'ok': True, 'result': 'pass', ...}` / `assert 'pass' == 'timeout'` / `2 failed in 9.64s`. **Raw green:** `..` / `2 passed in 3.55s`.
- **H14b axis:** the last sleep is cut to the bound. **Neutralization:** `ci.sleep(min(CI_VERIFY_POLL_SECONDS, deadline - now))` became `ci.sleep(CI_VERIFY_POLL_SECONDS)`. **Nodes:** `test_review_ci_verify_2692.py -k "no_run or no_ci or missing"`. **Raw red** (exit 1): `F.` / `::test_t6_no_run_ever_is_unverified_and_halts_even_with_no_verify_command` fails on `120 == 100` (`ciWaitSeconds`) / `1 failed, 1 passed in 1.78s`. **Raw green:** `..` / `2 passed in 1.05s`.

## Review round 1 additions, third fix batch (H15-H16)

**Provenance:** orchestrator-typed review fixes at the loop's `apply-fixes` step (layer 2, PR 2698, review round 1, third batch), maker family anthropic; fix commit `37757915`. Same method and wrapper as H10-H14. Restore receipt: `git status --short` in the worktree printed nothing after the last restore. Redaction: none needed.

### H15 — an untracked file makes the tree dirty (`_VerifyCi.tree_clean`)

- **Axis:** with tracked files matching HEAD, an untracked file that is not ignored stops the CI push.
- **Neutralization:** `return not others.stdout` became `return True`.
- **Nodes:** `test_review_ci_verify_untracked_2692.py::test_ci_preflight_stops_for_untracked_work` (the review's break-it test, real git), `test_review_ci_verify_2692.py::test_the_real_seam_reads_an_untracked_file_as_a_dirty_tree`.
- **Raw red** (exit 1): `FF` / `assert True is False` and `AssertionError: {'ok': True, 'result': 'pass', ...}` / `assert 'pass' == 'unverified'` / `2 failed in 3.87s`.
- **Raw green:** `..` / `2 passed in 2.39s`.

### H16 — a CI-only project can start a review (`review_code_config.resolve`, Setup's verify block)

- **H16a axis:** with no local command, the setting on and a declared workflow lift the no-command refusal. **Neutralization:** `None if (configured or ci_verify) else {` became `None if (configured or False) else {`. **Node:** `test_review_ci_verify_setup_2692.py`. **Raw red** (exit 1): `....F.......` / `::test_the_setting_with_a_declared_workflow_lifts_the_no_command_refusal` fails on `assert ({'reason': 'verify-command-required', ...} is None)` / `1 failed, 11 passed in 1.95s`. **Raw green:** `12 passed in 0.76s`.
- **H16b axis:** Setup passes `none` on when the resolver reports the CI mode. **Neutralization:** in `skills/review-code/reference/setup.md`, `= "true" ] && [ -z "$NO_VERIFY" ]` became `= "never" ] && ...`. **Node:** same file. **Raw red** (exit 1): `.......F....` / `::test_setup_goes_on_with_none_when_the_resolver_reports_the_ci_mode` fails on `assert 1 == 0` with `review-code: the verify-command resolver did not return a result...` / `1 failed, 11 passed in 0.78s`. **Raw green:** `12 passed in 0.81s`.

## Review round 2 additions, first fix batch (H17-H18)

**Provenance:** orchestrator-typed review fixes at the loop's `apply-fixes` step (layer 2, PR 2698, review round 2), maker family anthropic; fix commit `8431031a`. Same method and wrapper as above. Restore receipt: `git status --short` in the worktree printed nothing after the last restore. Redaction: none needed. H11's fetch-side argv is now `["git", "remote", "get-url", remote]` (the URL git fetches from); its record above names the argv it was proven on.

### H17 — a further fetch URL that no push writes to does not stop the check (`_VerifyCi.remote_repo`)

- **Axis:** with an explicit push URL, a second fetch URL for another repository is not read, so the check still names the one repository; with no push URL every fetch URL is a push URL and is still read.
- **Neutralization:** the fetch argv `["git", "remote", "get-url", remote]` became `["git", "remote", "get-url", "--all", remote]`.
- **Nodes:** `test_review_ci_verify_2692.py -k further_fetch_url` (two real-git cases).
- **Raw red** (exit 1): `.F` / `::test_a_further_fetch_url_kept_out_of_the_push_does_not_stop_the_check` fails on `assert None == 'example/project'` / `1 failed, 1 passed in 54.10s`.
- **Raw green:** `..` / `2 passed in 0.71s`.

### H18 — Setup reads the CI-verify setting through the pin's own reader (`review_code_config._ci_verify_ready`)

- **Axis:** Setup and pin capture share one reading rule; Setup's answer follows `calibration_pin.review_settings_at`.
- **Neutralization:** the shared-reader line became the old inline read (`core_md.read_project_config_value(cwd, "reviewCiVerify", path=path)` and the `present`/`value is True` check).
- **Node:** `test_review_ci_verify_setup_2692.py`.
- **Raw red** (exit 1): `...........F.` / `::test_setup_reads_the_setting_through_the_pins_own_reader` fails on `assert [] == ['/tmp/pytest.../config/core.md']` / `1 failed, 12 passed in 2.32s`.
- **Raw green:** `13 passed in 0.79s`.

## Review round 2 additions, second fix batch (H19-H20)

**Provenance:** orchestrator-typed review fixes at the loop's `apply-fixes` step (layer 2, PR 2698, review round 2, second batch), maker family anthropic; fix commits `30f228ad` and `7f3131dd`. Same method and wrapper as above. Restore receipt: `git status --short` in the worktree printed nothing after the last restore. Redaction: none needed. H14's test of the five-poll wait now counts four polls (no poll starts at the bound); its record above names the count it was proven on.

### H19 — nothing is read at or after the bound (`_ci_wait`, `_ci_read_runs`, `_VerifyCi._read_timeout`)

- **H19a axis:** a wait that reaches the bound ends without another poll. **Neutralization:** the post-sleep `if ci.clock() >= deadline:` became `if False:`. **Node:** `test_review_ci_verify_2692.py -k "first_show_at_the_bound or no_run_ever or retried_until_the_bound"`. **Raw red** (exit 1): `....F.` / `::test_t6_a_success_that_would_first_show_at_the_bound_is_never_read` fails on the log assertion (the log ends `poll 5: the runs could not be read`) / `1 failed, 5 passed in 4.02s`. **Raw green:** `6 passed in 2.59s`.
- **H19b axis:** no page is asked for at or after the bound. **Neutralization:** the per-page `if ci.clock() >= deadline:` in `_ci_read_runs` became `if False:`. **Node:** `-k "no_further_page or second_page"`. **Raw red** (exit 1): `.F` / `::test_t6_no_further_page_is_asked_for_once_the_bound_has_passed` fails on `assert [1, 2] == [1]` / `1 failed, 1 passed in 1.14s`. **Raw green:** `2 passed in 1.11s`.
- **H19c axis:** the real seam gives a page request no more time than is left before the bound. **Neutralization:** `return max(1, min(CI_VERIFY_STEP_SECONDS, int(self.read_deadline - self.clock())))` became `return CI_VERIFY_STEP_SECONDS`. **Node:** `-k page_request_no_more_time`. **Raw red** (exit 1): `..FF` / `[bound-near]` fails on `assert [120] == [7]`, `[bound-passed]` on `assert [120] == [1]` / `2 failed, 2 passed in 0.83s`. **Raw green:** `4 passed in 0.76s`.

### H20 — the CI-wait marker survives the durable seat assembly (`round_adapters._assemble_verify`)

- **Axis:** a CI attempt folded through a seat record keeps `ciWaitSeconds`, so the record reads it as a run that ran.
- **Neutralization:** `"ciWaitSeconds"` was removed from the assembly's field list.
- **Node:** `test_review_ci_verify_2692.py -k waits_for_its_second_attempt` (routes `bare` and `seat`, through the real assembly).
- **Raw red** (exit 1): `.F` / `[seat]` fails on `At index 0 diff: ('not-started', None, 'fail') != ('ran', None, 'ci-failed')` / `1 failed, 1 passed in 1.04s`.
- **Raw green:** `2 passed in 0.92s`.

## Review round 3 additions, the bounded fix (H21-H22)

**Provenance:** orchestrator-typed review fix at the loop's bounded `apply-fixes` step (layer 2, PR 2698, review round 3), maker family anthropic; fix commit `d60e5950`. Same method and wrapper as above. Restore receipt: `git status --short` in the worktree printed nothing after the last restore. Redaction: none needed. H19c's whole-second expectations (`7`, and `1` once the bound had passed) were proven on the earlier rounding; the cap now keeps fractions and refuses a request once no time is left (H21).

### H21 — a page request gets exactly the time left, and none starts once it is gone (`_VerifyCi._read_timeout`)

- **H21a axis:** no page request starts once the bound has passed. **Neutralization:** `if left <= 0:` became `if False:`. **Node:** `test_review_ci_verify_2692.py -k "real_seam_starts_no_page_request or page_request_no_more_time"`. **Raw red** (exit 1): `.....FF` / `::test_the_real_seam_starts_no_page_request_once_the_bound_has_passed[at-the-bound]` and `[past-the-bound]` fail on `Failed: DID NOT RAISE RuntimeError` / `2 failed, 5 passed in 51.34s`.
- **H21b axis:** the time left keeps its fractions. **Neutralization:** `return min(CI_VERIFY_STEP_SECONDS, left)` became `return max(1, min(CI_VERIFY_STEP_SECONDS, int(left)))`. **Node:** same. **Raw red** (exit 1): `.....FF` / `[a-quarter-second-left]` fails on `assert [1] == [0.25 ± 2.5e-07]`, `[one-point-nine-seconds-left]` on `assert [1] == [1.9 ± 1.9e-06]` / `2 failed, 5 passed in 0.84s`.
- **Raw green** (both restored): `7 passed in 1.36s`.

### H22 — the documented recovery after a stale CI pass (`cmd_run_verify`'s occupied-slot refusal, `round-driver.md` § run-verify)

- **Axis:** a stale driver-written CI pass stays in the slot (`run-verify` answers `run-verify-already-landed`) until it is removed; removing it, running `run-verify` for the new head and advancing folds the new head.
- **Neutralization:** `if _store_file_exists(landing_path) or _store_file_exists(record_path):` became `if False:`.
- **Node:** `test_review_ci_verify_2692.py -k documented_recovery`.
- **Raw red** (exit 1): `F` / fails on `'run-verify-slot-moved' == 'run-verify-already-landed'` / `1 failed in 1.07s`.
- **Raw green:** `1 passed in 1.03s`.

## Disclosures

- **Elements with no neutralization of their own (unproven by a red run, and not claimed):** the refspec check in `_ci_push_argv` that refuses a part with a leading `+` or `-` or a `:` (cases in `::test_t8_..._nothing_is_pushed[forcing_ref]`, `[option_remote]` and `::test_t9_a_part_that_would_force_or_break_the_refspec_builds_no_argv`) was not neutralized: the order's declared set has one element for the push, H9, and the run budget (22) is fully spent by H1-H9 and the multi-file runs. H9's neutralization covers the argv shape only. The same holds for the pre-push refusals (dirty tree, undeclared workflow, no upstream, the remote-to-API repository comparison, failed push) and the re-run ask: each has a node in the test file, none has a neutralization run here. The repository check's push-URL read (H11), the pagination read (H12a) and the readability check on a kept run (H12b) were proven in review round 1, above.
- H3's red is a crash on the axis (above), not a wrong token.
- The decision-kind census tests in `test_round_driver.py` and `test_c1l10b_test_restore.py` were run and passed with the new `verify-ci-setting-unresolved` kind unedited.
