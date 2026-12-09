"""Workspace-scoped filesystem primitives for the future coding agent."""
from __future__ import annotations
from pathlib import Path


class WorkspaceError(ValueError):
    """An operation attempted to escape the selected project directory."""


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise WorkspaceError(f"Workspace directory does not exist: {self.root}")

    def resolve(self, relative_path: str) -> Path:
        candidate = (self.root / relative_path).resolve()
        try:
            candidate.relative_to(self.root)
        except ValueError as exc:
            raise WorkspaceError("Path is outside the selected workspace.") from exc
        return candidate

    def read_text(self, relative_path: str, max_bytes: int = 1_000_000) -> str:
        path = self.resolve(relative_path)
        if not path.is_file():
            raise WorkspaceError(f"Not a file: {relative_path}")
        if path.stat().st_size > max_bytes:
            raise WorkspaceError("File exceeds the configured read limit.")
        return path.read_text(encoding="utf-8", errors="replace")

    def write_text(self, relative_path: str, content: str) -> Path:
        path = self.resolve(relative_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path
