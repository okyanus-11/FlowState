"""Workspace-scoped filesystem primitives with atomic writes and recovery copies."""
from __future__ import annotations

import hashlib
import os
import tempfile
from pathlib import Path
from platformdirs import user_data_dir


class WorkspaceError(ValueError):
    """An operation attempted an unsafe or out-of-scope filesystem change."""


class Workspace:
    def __init__(self, root: str | Path):
        self.root = Path(root).expanduser().resolve()
        if not self.root.is_dir():
            raise WorkspaceError(f"Workspace directory does not exist: {self.root}")

    def resolve(self, relative_path: str) -> Path:
        if not relative_path or not str(relative_path).strip():
            raise WorkspaceError("A relative file path is required.")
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

    def _recovery_path(self, path: Path) -> Path:
        root_key = hashlib.sha256(str(self.root).encode()).hexdigest()[:20]
        return (
            Path(user_data_dir("flowstate")) / "recovery" / root_key
            / path.relative_to(self.root)
        )

    def write_text(self, relative_path: str, content: str) -> tuple[Path, Path | None]:
        path = self.resolve(relative_path)
        if path.exists() and not path.is_file():
            raise WorkspaceError("Refusing to replace a non-file workspace entry.")
        path.parent.mkdir(parents=True, exist_ok=True)

        recovery = None
        if path.is_file():
            recovery = self._recovery_path(path)
            recovery.parent.mkdir(parents=True, exist_ok=True)
            recovery.write_bytes(path.read_bytes())

        fd, temporary_name = tempfile.mkstemp(
            prefix=f".{path.name}.", suffix=".flowstate-tmp", dir=path.parent
        )
        temporary = Path(temporary_name)
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
                handle.write(content)
                handle.flush()
                os.fsync(handle.fileno())
            if path.exists():
                os.chmod(temporary, path.stat().st_mode)
            os.replace(temporary, path)
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
        return path, recovery
