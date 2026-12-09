"""Fast, local repository index using SQLite FTS5."""
from __future__ import annotations

import hashlib
import os
import re
import sqlite3
from pathlib import Path
from platformdirs import user_cache_dir

TEXT_EXTENSIONS = {
    ".py", ".pyi", ".js", ".jsx", ".ts", ".tsx", ".html", ".css", ".scss",
    ".json", ".toml", ".yaml", ".yml", ".md", ".rst", ".rs", ".go", ".java",
    ".c", ".h", ".cc", ".cpp", ".hpp", ".sh", ".bash", ".zsh", ".sql",
    ".txt", ".ini", ".cfg", ".xml", ".kt", ".swift", ".cs", ".vue", ".svelte",
}
IGNORED_DIRS = {
    ".git", ".hg", ".svn", ".venv", "venv", "node_modules", "__pycache__",
    ".mypy_cache", ".pytest_cache", ".ruff_cache", "dist", "build", "target",
    ".next", ".tox", ".idea", ".vscode", ".ssh", ".aws", ".gnupg", ".kube",
}
SENSITIVE_NAMES = {
    ".env", ".env.local", ".env.production", "id_rsa", "id_ed25519",
    "secrets.json", "credentials.json", ".npmrc", ".pypirc", ".netrc", ".envrc",
}
MAX_FILE_BYTES = 750_000


class ProjectIndexer:
    """Indexes text source files locally; skips common secrets and generated folders."""

    def __init__(self, root: str | Path, database: str | Path | None = None):
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise ValueError(f"Project directory does not exist: {self.root}")
        if database is None:
            key = hashlib.sha256(str(self.root).encode()).hexdigest()[:20]
            database = Path(user_cache_dir("flowstate")) / "indexes" / f"{key}.sqlite3"
        self.database = Path(database)
        self.database.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.database)
        self.connection.execute(
            "CREATE TABLE IF NOT EXISTS documents "
            "(path TEXT PRIMARY KEY, content TEXT NOT NULL, mtime_ns INTEGER NOT NULL, size INTEGER NOT NULL)"
        )
        self.connection.execute(
            "CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(path UNINDEXED, content)"
        )
        self.connection.commit()

    def _iter_files(self):
        for current, dirs, filenames in os.walk(self.root, followlinks=False):
            dirs[:] = [
                name for name in dirs
                if name not in IGNORED_DIRS and not (Path(current) / name).is_symlink()
            ]
            for filename in filenames:
                path = Path(current) / filename
                if path.is_symlink() or filename in SENSITIVE_NAMES:
                    continue
                secret_extensions = {".pem", ".key", ".p12", ".pfx", ".crt", ".cer", ".der"}
                if filename.startswith(".env.") or path.suffix.lower() in secret_extensions:
                    continue
                if path.suffix.lower() not in TEXT_EXTENSIONS:
                    continue
                try:
                    if path.stat().st_size > MAX_FILE_BYTES:
                        continue
                except OSError:
                    continue
                yield path

    def index(self) -> int:
        seen: set[str] = set()
        with self.connection:
            for path in self._iter_files():
                relative = path.relative_to(self.root).as_posix()
                try:
                    stat = path.stat()
                    content = path.read_text(encoding="utf-8", errors="replace")
                    if "\x00" in content:
                        continue
                except OSError:
                    continue
                seen.add(relative)
                cached = self.connection.execute(
                    "SELECT mtime_ns, size FROM documents WHERE path = ?", (relative,)
                ).fetchone()
                if cached == (stat.st_mtime_ns, stat.st_size):
                    continue
                self.connection.execute(
                    "INSERT INTO documents(path, content, mtime_ns, size) VALUES (?, ?, ?, ?) "
                    "ON CONFLICT(path) DO UPDATE SET content=excluded.content, "
                    "mtime_ns=excluded.mtime_ns, size=excluded.size",
                    (relative, content, stat.st_mtime_ns, stat.st_size),
                )
                self.connection.execute("DELETE FROM documents_fts WHERE path = ?", (relative,))
                self.connection.execute(
                    "INSERT INTO documents_fts(path, content) VALUES (?, ?)", (relative, content)
                )
            existing = self.connection.execute("SELECT path FROM documents").fetchall()
            for (relative,) in existing:
                if relative not in seen:
                    self.connection.execute("DELETE FROM documents WHERE path = ?", (relative,))
                    self.connection.execute("DELETE FROM documents_fts WHERE path = ?", (relative,))
        return len(seen)

    def search(self, query: str, limit: int = 8) -> list[dict[str, str]]:
        terms = re.findall(r"[A-Za-z0-9_]{2,}", query.lower())
        if not terms:
            return []
        safe_query = " OR ".join(f'"{term}"' for term in dict.fromkeys(terms[:16]))
        try:
            rows = self.connection.execute(
                "SELECT path, snippet(documents_fts, 1, '', '', ' … ', 24) "
                "FROM documents_fts WHERE documents_fts MATCH ? "
                "ORDER BY bm25(documents_fts) LIMIT ?",
                (safe_query, max(1, min(limit, 30))),
            ).fetchall()
            return [{"path": path, "snippet": snippet} for path, snippet in rows]
        except sqlite3.OperationalError:
            return []

    def read_document(self, relative_path: str) -> str | None:
        row = self.connection.execute(
            "SELECT content FROM documents WHERE path = ?", (relative_path,)
        ).fetchone()
        return row[0] if row else None

    def close(self) -> None:
        self.connection.close()
