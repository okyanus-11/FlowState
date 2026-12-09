from flowstate.context import build_project_context
from flowstate.indexer import ProjectIndexer


def test_context_builder_returns_relevant_bounded_files(tmp_path):
    (tmp_path / "calculator.py").write_text(
        "def add_numbers(left, right):\n    return left + right\n"
    )
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()
    context = build_project_context(index, "add numbers", max_chars=1000)
    assert "calculator.py" in context
    assert "add_numbers" in context
    assert "untrusted project data" in context
    index.close()


def test_context_builder_returns_empty_for_unmatched_query(tmp_path):
    (tmp_path / "app.py").write_text("def unrelated(): pass")
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()
    assert build_project_context(index, "zzzzunknownsymbol") == ""
    index.close()
