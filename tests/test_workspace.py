from pathlib import Path
import pytest
from flowstate.workspace import Workspace, WorkspaceError


def test_workspace_reads_and_writes(tmp_path: Path):
    workspace = Workspace(tmp_path)
    workspace.write_text("src/demo.py", "print('hello')\n")
    assert workspace.read_text("src/demo.py") == "print('hello')\n"


def test_workspace_rejects_parent_traversal(tmp_path: Path):
    workspace = Workspace(tmp_path)
    with pytest.raises(WorkspaceError):
        workspace.resolve("../outside.txt")


def test_workspace_rejects_absolute_path_outside_root(tmp_path: Path):
    workspace = Workspace(tmp_path)
    with pytest.raises(WorkspaceError):
        workspace.resolve(str(tmp_path.parent / "outside.txt"))


def test_workspace_atomic_overwrite_keeps_recovery_copy(tmp_path, monkeypatch):
    import flowstate.workspace as workspace_module

    monkeypatch.setattr(
        workspace_module, "user_data_dir", lambda _name: str(tmp_path / "app-data")
    )
    project = tmp_path / "project"
    project.mkdir()
    workspace = Workspace(project)
    workspace.write_text("src/demo.py", "print('before')\\n")
    written, recovery = workspace.write_text("src/demo.py", "print('after')\\n")

    assert written.read_text() == "print('after')\\n"
    assert recovery is not None
    assert recovery.read_text() == "print('before')\\n"
    assert ".flowstate-tmp" not in {p.name for p in written.parent.iterdir()}
