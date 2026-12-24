import review_loop_answers as answers
from test_review_loop_answers import _checked


def test_search_scope_accepts_a_dot_prefixed_repo_relative_path():
    # axis: a leading dot-slash neither hides a changed hit nor puts an unchanged hit in scope
    problem = _checked(file="app.py", line=3)
    payload = {"hits": [
        {"file": "./app.py", "line": 4, "what": "new use"},
        {"file": "./app.py", "line": 1, "what": "pre-existing use"},
    ]}

    result = answers.take_hits(problem, payload, {"app.py": [3, 4]}, 1)

    assert [(row["file"], row["line"]) for row in result["raised"]] == [("app.py", 4)]
    assert [hit["line"] for hit in result["outside"]["hits"]] == [1]
