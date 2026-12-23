import pytest

import test_heartbeat_docs_drift as drift


def test_heartbeat_recipe_guard_rejects_a_missing_phase(monkeypatch):
    # axis: the builder's stamp recipe must supply the CLI's required phase argument
    read = drift._read_plugin

    def read_without_phase(rel):
        text = read(rel)
        if rel == "rubric/launch-doctrine.md":
            assert " --phase <phase>" in text
            return text.replace(" --phase <phase>", "", 1)
        return text

    monkeypatch.setattr(drift, "_read_plugin", read_without_phase)
    with pytest.raises(AssertionError):
        drift.test_workhorse_charter_matches_heartbeat_constants()
