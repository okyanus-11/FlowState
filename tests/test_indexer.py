from flowstate.indexer import ProjectIndexer


def test_indexer_indexes_source_and_searches(tmp_path):
    (tmp_path / "main.py").write_text("def calculate_total(items):\n    return sum(items)\n")
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    assert index.index() == 1
    results = index.search("calculate total")
    assert results
    assert results[0]["path"] == "main.py"
    index.close()


def test_indexer_skips_secrets_and_generated_directories(tmp_path):
    (tmp_path / ".env").write_text("TOKEN=do-not-index")
    (tmp_path / "secrets.json").write_text('{"key":"do-not-index"}')
    generated = tmp_path / "node_modules"
    generated.mkdir()
    (generated / "library.js").write_text("function should_not_appear() {}")
    (tmp_path / "app.py").write_text("def visible_function(): pass")
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()
    assert index.read_document("app.py")
    assert index.read_document(".env") is None
    assert index.read_document("secrets.json") is None
    assert index.read_document("node_modules/library.js") is None
    index.close()


def test_indexer_removes_deleted_files(tmp_path):
    source = tmp_path / "old.py"
    source.write_text("def old_symbol(): pass")
    index = ProjectIndexer(tmp_path, tmp_path / "index.sqlite3")
    index.index()
    source.unlink()
    index.index()
    assert index.read_document("old.py") is None
    index.close()
