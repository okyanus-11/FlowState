import pytest
from flowstate.runtime import LlamaServerManager, RuntimeErrorFlowState


def test_runtime_rejects_missing_or_non_gguf_model(tmp_path):
    manager = LlamaServerManager()
    with pytest.raises(RuntimeErrorFlowState):
        manager.start(str(tmp_path / "missing.gguf"))
    text_file = tmp_path / "model.txt"
    text_file.write_text("not a model")
    with pytest.raises(RuntimeErrorFlowState):
        manager.start(str(text_file))


def test_runtime_rejects_invalid_port(tmp_path, monkeypatch):
    model = tmp_path / "model.gguf"
    model.write_bytes(b"not-a-real-model")
    manager = LlamaServerManager()
    monkeypatch.setattr(manager, "executable", lambda: "/usr/bin/true")
    with pytest.raises(ValueError, match="Port"):
        manager.start(str(model), port=70000)
