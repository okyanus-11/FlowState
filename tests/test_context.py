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
    assert len(context) <= 1000
    index.close()


def test_context_builder_uses_match_location_in_large_file(tmp_path):
    padding = "# unrelated preamble\n" * 500
    (tmp_path / "large_module.py").write_text(
        padding + "\ndef distinctive_handler():\n    return 'found near the end'\n"
    )
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()

    context = build_project_context(index, "distinctive handler", max_chars=1200)

    assert "large_module.py" in context
    assert "distinctive_handler" in context
    assert "found near the end" in context
    assert len(context) <= 1200
    index.close()


def test_context_builder_returns_empty_for_unmatched_query(tmp_path):
    (tmp_path / "app.py").write_text("def unrelated(): pass")
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()
    assert build_project_context(index, "zzzzunknownsymbol") == ""
    index.close()


def test_context_builder_honours_tiny_budget(tmp_path):
    (tmp_path / "app.py").write_text("def add_numbers(left, right): return left + right")
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()

    context = build_project_context(index, "add numbers", max_chars=256)

    assert len(context) <= 256
    index.close()
