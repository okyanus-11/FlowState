import pytest
from flowstate.models import ModelProfile, ModelRegistry


def test_registry_starts_with_abliterated_qwen_default(tmp_path):
    registry = ModelRegistry(tmp_path / "models.json")
    profile = registry.get_default()
    assert "Qwen3 Abliterated" in profile.name
    assert profile.is_default


def test_registry_adds_and_switches_default(tmp_path):
    registry = ModelRegistry(tmp_path / "models.json")
    other = ModelProfile(name="Local coder", model_path="/models/coder.gguf")
    registry.add(other)
    registry.set_default("Local coder")
    assert registry.get_default().name == "Local coder"
    reloaded = ModelRegistry(tmp_path / "models.json")
    assert reloaded.get_default().name == "Local coder"


def test_registry_prevents_duplicate_names(tmp_path):
    registry = ModelRegistry(tmp_path / "models.json")
    with pytest.raises(ValueError):
        registry.add(ModelProfile(name=registry.get_default().name, model_path=""))


def test_profile_validates_context_and_gpu_layers():
    with pytest.raises(ValueError):
        ModelProfile(name="bad", model_path="", context_size=128).validate()
    with pytest.raises(ValueError):
        ModelProfile(name="bad", model_path="", gpu_layers=-1).validate()


def test_default_profile_cannot_be_removed(tmp_path):
    registry = ModelRegistry(tmp_path / "models.json")
    with pytest.raises(ValueError):
        registry.remove(registry.get_default().name)
