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

def test_runtime_starts_and_stops_managed_process(tmp_path, monkeypatch):
    model = tmp_path / "tiny.gguf"
    model.write_bytes(b"placeholder")
    fake_server = tmp_path / "llama-server"
    fake_server.write_text("#!/bin/sh\nexec /bin/sleep 30\n")
    fake_server.chmod(0o755)

    manager = LlamaServerManager()
    manager.log_path = tmp_path / "llama-server.log"
    monkeypatch.setattr(manager, "executable", lambda: str(fake_server))

    manager.start(str(model), port=18080, context_size=2048, gpu_layers=0)
    assert manager.is_running()
    manager.stop()
    assert not manager.is_running()
    assert manager.log_path.exists()


def test_runtime_reads_bounded_log_tail(tmp_path):
    manager = LlamaServerManager()
    manager.log_path = tmp_path / "llama-server.log"
    manager.log_path.write_text("0123456789")
    assert manager.read_log_tail(4) == "6789"
