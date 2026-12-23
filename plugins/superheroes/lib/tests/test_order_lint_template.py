"""Order lint over a charter-shaped order: the shipped implementer template inlined verbatim (#1373)."""
import importlib.util
import json
import os
import subprocess
import sys

import pytest

_HERE = os.path.dirname(os.path.abspath(__file__))
_LIB = os.path.dirname(_HERE)
_PLUGIN = os.path.abspath(os.path.join(_HERE, "..", ".."))
_SHIPPED_TEMPLATE = os.path.join(_PLUGIN, "agents", "implementer.md")
_SCRIPT = os.path.join(_LIB, "order_lint.py")

if _LIB not in sys.path:
    sys.path.insert(0, _LIB)


def _load(name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(_LIB, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


OL = _load("order_lint")


def _shipped_body():
    """The shipped template minus its frontmatter, the way a builder inlines it (read, never copied)."""
    with open(_SHIPPED_TEMPLATE, encoding="utf-8") as fh:
        raw = fh.read()
    _, _frontmatter, body = raw.split("---\n", 2)
    return body


def _order(body, authored_target="src/app.py"):
    return (
        "# Work order WO-1\n\n"
        "Budget: at most 4 commands.\n\n"
        + body
        + "\n\n## Your work order\n\n"
        "Edit `%s` so `main()` returns 0.\n" % authored_target
    )


@pytest.fixture
def consumer_repo(tmp_path):
    # A consuming project's repo: none of the template's plugin-relative citations resolve here.
    root = tmp_path / "proj"
    (root / "src").mkdir(parents=True)
    (root / "src" / "app.py").write_text("def main():\n    return 1\n", encoding="utf-8")
    return str(root)


def _cli(order_text, repo, tmp_path):
    order = tmp_path / "order.md"
    order.write_text(order_text, encoding="utf-8")
    run = subprocess.run(
        [sys.executable, "-B", _SCRIPT, "check", "--order", str(order), "--repo-root", repo],
        capture_output=True, text=True, check=False,
    )
    return run.returncode, json.loads(run.stdout)


_CONTROLLED_PATH = "services/__tests__/items.test.ts"
# A controlled template whose own text refuses unless it is masked.
_CONTROLLED_BODY = (
    "# Controlled template\n\n"
    "Fill {{NAME}} before use.\n\n"
    "For example, run `" + _CONTROLLED_PATH + "`.\n\n"
    "## Second section\n\n"
    "Report what happened."
)


@pytest.fixture
def controlled_template(tmp_path, monkeypatch):
    path = tmp_path / "controlled-implementer.md"
    path.write_text("---\nname: implementer\n---\n\n" + _CONTROLLED_BODY + "\n", encoding="utf-8")
    monkeypatch.setattr(OL, "_TEMPLATE_PATH", str(path))
    return path


def test_charter_shaped_order_passes_cli(consumer_repo, tmp_path):
    # axis: a verbatim template copy inside a filled order is not graded as authored text (E1)
    code, out = _cli(_order(_shipped_body()), consumer_repo, tmp_path)
    assert (code, out["ok"], out["findings"]) == (0, True, [])
    assert out["templateCopiesMasked"] == 1


def test_authored_placeholder_refuses_and_names_the_authored_line(consumer_repo, tmp_path):
    # axis: authored text around the template is still graded; the finding names the authored placeholder (E3)
    code, out = _cli(_order(_shipped_body(), authored_target="{{TARGET_FILE}}"), consumer_repo, tmp_path)
    assert code == 1
    assert out["findings"] == [{"token": OL.TOKEN_PLACEHOLDER_UNFILLED, "detail": "TARGET_FILE"}]
    assert out["templateCopiesMasked"] == 1


def test_placeholder_planted_in_an_altered_template_copy_refuses(consumer_repo, controlled_template):
    # axis: only a verbatim copy is masked — an altered copy is authored text, placeholders and all (E2)
    verbatim = OL.check_text(_order(_CONTROLLED_BODY), consumer_repo)
    assert (verbatim["ok"], verbatim["templateCopiesMasked"]) == (True, 1), verbatim["findings"]
    # Planted mid-template, past the first line, so a mask anchored on the template's opening fires.
    altered = _CONTROLLED_BODY.replace("## Second section", "## Second {{COUNT}} section", 1)
    assert altered != _CONTROLLED_BODY and altered.splitlines()[:4] == _CONTROLLED_BODY.splitlines()[:4]
    out = OL.check_text(_order(altered), consumer_repo)
    assert out["ok"] is False
    assert out["templateCopiesMasked"] == 0
    details = [f["detail"] for f in out["findings"] if f["token"] == OL.TOKEN_PLACEHOLDER_UNFILLED]
    assert "COUNT" in details and "NAME" in details


def test_unreadable_template_masks_nothing(consumer_repo, controlled_template):
    # axis: when the template cannot be read, nothing is masked — the order is graded whole (E4)
    controlled_template.write_bytes(b"\xff\xfe not utf-8")
    _assert_graded_whole(consumer_repo)


def test_missing_template_masks_nothing(consumer_repo, controlled_template):
    # axis: an absent template is an unreadable one — the order is graded whole, never a traceback (E4)
    controlled_template.unlink()
    _assert_graded_whole(consumer_repo)


def _assert_graded_whole(consumer_repo):
    out = OL.check_text(_order(_CONTROLLED_BODY), consumer_repo)
    assert out["ok"] is False
    assert out["templateCopiesMasked"] == 0
    assert {"token": OL.TOKEN_PLACEHOLDER_UNFILLED, "detail": "NAME"} in out["findings"]
    assert any(f["token"] == OL.TOKEN_PATH_UNRESOLVED and _CONTROLLED_PATH in f["detail"]
               for f in out["findings"])


@pytest.mark.parametrize("eol", ["\r\n", "\r"], ids=["crlf", "cr"])
def test_crlf_charter_shaped_order_passes_the_cli(consumer_repo, tmp_path, eol):
    # axis: one newline policy — a CRLF or CR order is graded the same through the CLI (E6)
    order = tmp_path / "order.md"
    order.write_bytes(_order(_shipped_body()).replace("\n", eol).encode("utf-8"))
    run = subprocess.run(
        [sys.executable, "-B", _SCRIPT, "check", "--order", str(order), "--repo-root", consumer_repo],
        capture_output=True, text=True, check=False,
    )
    out = json.loads(run.stdout)
    assert (run.returncode, out["ok"], out["templateCopiesMasked"]) == (0, True, 1)
