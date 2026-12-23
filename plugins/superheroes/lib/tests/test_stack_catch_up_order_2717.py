import pytest

import test_c1l11e_doctrine as doctrine


def test_catch_up_guard_rejects_bringing_a_layer_current_during_review(monkeypatch):
    # axis: the doctrine guard rejects allowing a stack catch-up during an open review.
    read_text = doctrine._text
    original = read_text(doctrine._NATIVE_STACKS)
    restriction = "A layer is not brought current, by merge or rebase, while its review loop is open"
    assert original.count(restriction) == 1
    changed = original.replace(restriction, restriction.replace("is not", "is"), 1)

    def text_with_inverted_rule(path):
        return changed if path == doctrine._NATIVE_STACKS else read_text(path)

    monkeypatch.setattr(doctrine, "_text", text_with_inverted_rule)
    with pytest.raises(AssertionError):
        doctrine.test_native_stacks_names_the_catch_up_between_review_sessions()
