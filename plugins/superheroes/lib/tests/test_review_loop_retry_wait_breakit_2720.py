import pytest

import dispatch_outcome
import review_loop_state


@pytest.mark.parametrize('share', [1, 4], ids=['all-spent', 'part-spent'])
@pytest.mark.parametrize('detail', ['sanitized-view-export-timeout', dispatch_outcome.DETAIL_RUN_DIR_NOT_EMPTY_UNOPENED],
                         ids=['refused', 'unopened'])
def test_refused_launch_cannot_spend_the_same_wait_twice(tmp_path, detail, share):
    # axis: the fresh run after a refusal waits for what the refused one left of the caller's wait, no more, no less
    # The fake clock charges dispatch time and omits time spent on local file I/O.
    budget = review_loop_state.LAUNCH_SLICE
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
        if len(waits) == 1:
            elapsed += wait // share
            return {'ok': False, 'terminal': True, 'attempts': 0,
                    'reason': dispatch_outcome.REASON_UNRUNNABLE,
                    'detail': detail}
        elapsed += wait
        return {'ok': False, 'terminal': False, 'reason': dispatch_outcome.REASON_RUNNING}

    assert review_loop_state.ask_all(
        str(tmp_path), review_loop_state.new({}), [job], max_wait=budget,
        dispatch=dispatch, head=lambda _root: commit, clock=lambda: elapsed,
    ) is None
    assert waits == [budget, budget - budget // share], waits
