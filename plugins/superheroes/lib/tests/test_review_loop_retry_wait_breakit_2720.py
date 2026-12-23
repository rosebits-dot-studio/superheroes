import dispatch_outcome
import review_loop_state


def test_refused_launch_cannot_spend_the_same_wait_twice(tmp_path):
    # axis: a refusal that spends the caller's wait leaves zero wait for a fresh run
    # The fake clock charges dispatch time and omits time spent on local file I/O.
    elapsed = 0
    waits = []
    commit = 'a' * 40
    job = {
        'key': 'look-1', 'kind': 'look', 'prompt': 'Read the changed file.',
        'seat': {'vendor': 'codex', 'model': 'm', 'effort': 'high', 'role': 'reviewer'},
        'commit': commit, 'repoRoot': str(tmp_path), 'diffBase': 'b' * 40,
        'named': None, 'extra': None,
    }

    def dispatch(**kwargs):
        nonlocal elapsed
        wait = kwargs['max_wait']
        waits.append(wait)
        elapsed += wait
        if len(waits) == 1:
            return {'ok': False, 'terminal': True, 'attempts': 0,
                    'reason': dispatch_outcome.REASON_UNRUNNABLE,
                    'detail': 'sanitized-view-export-timeout'}
        return {'ok': False, 'terminal': False, 'reason': dispatch_outcome.REASON_RUNNING}

    assert review_loop_state.ask_all(
        str(tmp_path), review_loop_state.new({}), [job], max_wait=20,
        dispatch=dispatch, head=lambda _root: commit, clock=lambda: elapsed,
    ) is None
    assert waits[0] == 20
    assert sum(waits) <= 20, waits
