import pytest

import test_c1l11e_doctrine as doctrine


def test_catch_up_guard_rejects_mid_review_merge_even_when_rebase_is_forbidden(monkeypatch):
    # axis: the open review loop forbids bringing the layer current by merge as well as by rebase
    read_text = doctrine._text
    original = read_text(doctrine._NATIVE_STACKS)
    rule = "A layer is not brought current, by merge or rebase, while its review loop is open"
    changed_rule = "A layer is brought current by merge, but not by rebase, while its review loop is open"
    assert original.count(rule) == 1
    changed = original.replace(rule, changed_rule, 1)

    def read_with_mid_review_merge(path):
        return changed if path == doctrine._NATIVE_STACKS else read_text(path)

    monkeypatch.setattr(doctrine, "_text", read_with_mid_review_merge)
    with pytest.raises(AssertionError):
        doctrine.test_native_stacks_names_the_catch_up_between_review_sessions()
