import pytest

import test_slim_builder_routes_2717 as routes


def test_guard_rejects_replacing_the_helper_family_with_a_constant(monkeypatch):
    # axis: the compose recipe must pass each helper's actual family to the seat map.
    read = routes._read
    setup = read(routes._SETUP)
    actual_family = 'MAKER_ARGS+=(--maker-family "$F")'
    assert setup.count(actual_family) == 1
    changed = setup.replace(actual_family, 'MAKER_ARGS+=(--maker-family "anthropic")', 1)

    def read_with_constant_family(rel):
        return changed if rel == routes._SETUP else read(rel)

    monkeypatch.setattr(routes, "_read", read_with_constant_family)
    with pytest.raises(AssertionError):
        routes.test_a_helpers_family_reaches_the_seat_map()
