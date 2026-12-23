import pytest

import test_slim_builder_routes_2717 as routes


def test_guard_rejects_passing_the_prior_reviewed_commit_as_the_current_head(monkeypatch):
    # axis: the handback instruction binds the decider's prior commit to the seat command's prior-commit flag.
    read = routes._read
    page = read(routes._HANDBACK)
    instruction = 'Pass `--last-reviewed` with the decider\'s'
    assert page.count(instruction) == 1
    changed = page.replace(instruction, 'Pass `--head-sha` with the decider\'s', 1)

    def read_with_wrong_flag(rel):
        return changed if rel == routes._HANDBACK else read(rel)

    monkeypatch.setattr(routes, "_read", read_with_wrong_flag)
    with pytest.raises(AssertionError):
        routes.test_the_handback_page_asks_the_decider_with_a_command_it_accepts()
