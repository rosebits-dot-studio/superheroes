"""What a look says it did not read: which words leave a changed file unread, by the advisor's ruling (#2720)."""
import pytest

import review_loop_answers as answers

FILES = ["app.py", "pay.py", "new.py", "added/x.py"]
TREE = {"Makefile", "LICENSE", "tools", "app.py"}


@pytest.mark.parametrize("said, left", [
    ("app.py", ["app.py"]), ("app.py:70-87", ["app.py"]), ("`app.py:70-87`", ["app.py"]),
    ("app.py (lines 10-19) and app.py (lines 30-39)", ["app.py"]),
    ("app.py:10-19, pay.py:30", ["app.py", "pay.py"]), ("pay.py:30 and app.py:10-19", ["app.py", "pay.py"]),
    ("app.py (the unchanged helpers and the new login)", ["app.py"]),
    ("app.py lines 5-9 but not the unchanged rest", ["app.py"]),
    ("app.py (UNCHANGED parts, Also the login)", ["app.py"]), ("app.py (nothing here is unchangedly read)", ["app.py"]),
    pytest.param("unchanged parts of added/x.py and `new.py`", ["added/x.py", "new.py"], id="two-changed")])
def test_an_entry_that_names_a_changed_file_leaves_it_unread(said, left):
    # axis: the words around the file's name; a part that may have changed counted as read
    assert answers.unread({"notRead": [said], "tests": None}, FILES) == {"files": left, "other": [], "untold": []}


@pytest.mark.parametrize("said", [
    "app.py (unchanged sections outside the traced paths)", "app.py (some unchanged sections)",
    "Unchanged portions of app.py", "app.py:70-87, 101-240 (unchanged release history)",
    "new.py (unchanged parts)", "unchanged parts of added/x.py", "`app.py` (unchanged parts)",
    "'app.py:70-87' (unchanged)",
    "app.py (unchanged since 0.54.0).", "app.py (unchanged helpers) and app.py:40 (unchanged tail)",
    "app.py (unchanged `parse_name` helper)", "app.py (unchanged 'parse' and \"load\" helpers)"])
def test_an_entry_about_unchanged_parts_alone_counts_for_nothing(said):
    # axis: an entry that says only unchanged parts were left, a version number or the same file again taken for a
    # second file, a function's quoted name taken for one, or a file whose own name holds a word that says more; one
    # more look, and the owner asked, for nothing
    assert answers.unread({"notRead": [said], "tests": None}, FILES, tree=TREE) == {"files": [], "other": [], "untold": []}


@pytest.mark.parametrize("second", [
    "old.py", "docs/", ".gitignore", "lib/helpers", "`README.md`.", "old.py:10-20", "`Makefile`", "'LICENSE'", '"Makefile"',
    "`Makefile:10-20`", "`tools`"])
def test_an_entry_that_names_a_second_file_leaves_the_changed_one_unread(second):
    # axis: a second file, one the change never touched; what is said of it taken as said of the changed one
    said = "app.py (unchanged parts) as %s" % second
    assert answers.unread({"notRead": [said], "tests": None}, FILES, tree=TREE) == {"files": ["app.py"], "other": [], "untold": []}


def test_an_entry_that_names_no_changed_file_is_kept_as_it_is():
    # axis: a second file counted where no changed file is named; the entry lost, or a file held as unread
    said = "old.py and docs/ (unchanged)"
    assert answers.unread({"notRead": [said], "tests": None}, FILES) == {"files": [], "other": [said], "untold": []}


@pytest.mark.parametrize("word", (
    "changed changes new newly added adds edited modified rewritten rewrite moved removed deleted but except plus with "
    "also").split())
def test_each_word_that_may_mean_more_keeps_the_file_unread(word):
    # axis: each word that may say a changed part was left too; an entry with it read as unchanged parts alone
    said = "app.py (unchanged lines, %s rest)" % word.title()
    assert answers.unread({"notRead": [said], "tests": None}, FILES)["files"] == ["app.py"]
