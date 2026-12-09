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
