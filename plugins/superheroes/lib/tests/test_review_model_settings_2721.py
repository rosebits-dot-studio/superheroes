"""The two review model settings and the model a project can choose for either (issue 2721)."""
import pytest

import core_md
import model_registry as MR
import project_config as PC
import review_loop_looks

NEW = "gpt-6.3-astra"


@pytest.fixture
def repo(tmp_path):
    folder, store = str(tmp_path), str(tmp_path / "store")
    core_md.write(folder, {"verifyCommand": "npm test", "stackTags": ["node"], "threatModel": "single-user",
                           "patterns": "- x: a.ts:1"}, "confirmed", root=store, now="2026-06-26")
    return folder, store


@pytest.mark.parametrize("number, slug", [(24, "reviewLooksModel"), (25, "reviewChecksModel")])
def test_each_model_setting_is_registered_with_no_default(repo, number, slug):
    item = next(i for i in PC.ITEMS if i["slug"] == slug)
    assert (item["number"], item["plugin_default"], item["home"]) == (number, None, PC.HOME_PROJECT_CONFIGURATION)
    got = PC.get_item(repo[0], slug, root=repo[1])
    assert got["effective"] is None and got["source"] == "unset"


@pytest.mark.parametrize("slug, role, listed", [
    ("reviewLooksModel", "reviewer-deep", ("opus-5.6", "gpt-6-astra", NEW, " %s " % NEW, "cursor-grok-4.6")),
    ("reviewChecksModel", "reviewer", ("sonnet-5.6", "gpt-6.2-sol", NEW, "cursor-grok-4.6")),
])
def test_a_model_a_vendor_lists_for_the_role_is_saved(repo, slug, role, listed):
    for name in listed:
        res = PC.set_item(repo[0], slug, name, root=repo[1])
        assert res["action"] in ("written", "noop"), (name, res)
        assert PC.get_item(repo[0], slug, root=repo[1])["effective"] == name
        assert review_loop_looks._vendor_of(role, name.strip()) in MR.vendors()


@pytest.mark.parametrize("slug, other_role_only", [
    ("reviewLooksModel", "sonnet-5.6"),
    ("reviewChecksModel", "gpt-6-astra"),
])
def test_a_model_no_vendor_lists_for_the_role_is_refused(repo, slug, other_role_only):
    for value in (other_role_only, "model-a", "", "   ", None, 3, [NEW]):
        res = PC.set_item(repo[0], slug, value, root=repo[1])
        assert res == {"action": "refused", "reason": PC.REASON_MALFORMED_VALUE}, value
    assert PC.get_item(repo[0], slug, root=repo[1])["source"] == "unset"


@pytest.mark.parametrize("role", ["reviewer-deep", "reviewer"])
def test_the_new_model_may_be_chosen_for_the_role(role):
    assert (NEW, "high") in MR.allowlist(role, "codex")
    assert MR.codex_pin_verdict(role, NEW) == (True, None)


def test_nothing_uses_the_new_model_by_default():
    assert NEW in MR.pin_only_models("codex")
    assert all(row.get("codex") is None or row["codex"][0] != NEW for row in MR._MATRIX.values())
    holders = {role for role in MR.roles() if any(m == NEW for m, _ in MR.allowlist(role, "codex"))}
    assert holders == {"reviewer-deep", "reviewer"}
    assert "min_cli" not in MR._MODELS["codex"][NEW]
