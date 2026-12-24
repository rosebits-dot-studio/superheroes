"""What a look says it did not read: which words leave a changed file unread, by the advisor's ruling (#2720)."""
import pytest

import review_loop_answers as answers

FILES = ["app.py", "pay.py", "new.py", "added/x.py"]


@pytest.mark.parametrize("said, left", [
    ("app.py", ["app.py"]), ("app.py:70-87", ["app.py"]), ("`app.py:70-87`", ["app.py"]),
    ("app.py (lines 10-19) and app.py (lines 30-39)", ["app.py"]),
    ("app.py:10-19, pay.py:30", ["app.py", "pay.py"]), ("pay.py:30 and app.py:10-19", ["app.py", "pay.py"]),
    ("app.py (the unchanged helpers and the new login)", ["app.py"]),
    ("app.py lines 5-9 but not the unchanged rest", ["app.py"]),
    ("app.py (UNCHANGED parts, Also the login)", ["app.py"]), ("app.py (nothing here is unchangedly read)", ["app.py"])])
def test_an_entry_that_names_a_changed_file_leaves_it_unread(said, left):
    # axis: the words around the file's name; a part that may have changed counted as read
    assert answers.unread({"notRead": [said], "tests": None}, FILES) == {"files": left, "other": [], "untold": []}


@pytest.mark.parametrize("said", [
    "app.py (unchanged sections outside the traced paths)", "app.py (some unchanged sections)",
    "Unchanged portions of app.py", "app.py:70-87, 101-240 (unchanged release history)",
    "new.py (unchanged parts)", "unchanged parts of added/x.py and `new.py`"])
def test_an_entry_about_unchanged_parts_alone_counts_for_nothing(said):
    # axis: an entry that says only unchanged parts were left, or a file whose own name holds one of the words that
    # say more; one more look, and the owner asked, for nothing
    assert answers.unread({"notRead": [said], "tests": None}, FILES) == {"files": [], "other": [], "untold": []}


@pytest.mark.parametrize("word", (
    "changed changes new newly added adds edited modified rewritten rewrite moved removed deleted but except plus with "
    "also").split())
def test_each_word_that_may_mean_more_keeps_the_file_unread(word):
    # axis: each word that may say a changed part was left too; an entry with it read as unchanged parts alone
    said = "app.py (unchanged lines, %s rest)" % word.title()
    assert answers.unread({"notRead": [said], "tests": None}, FILES)["files"] == ["app.py"]
