from flowstate.core import AppConfig


def test_defaults_use_local_endpoint_and_abliterated_qwen():
    config = AppConfig()
    assert config.api_base_url == "http://127.0.0.1:8080/v1"
    assert "qwen" in config.model_name.lower()
    assert "abliterated" in config.model_name.lower()


def test_settings_round_trip(tmp_path, monkeypatch):
    target = tmp_path / "settings.json"
    monkeypatch.setattr(AppConfig, "config_path", staticmethod(lambda: target))
    AppConfig(model_name="my-local-model", temperature=0.45).save()
    loaded = AppConfig.load()
    assert loaded.model_name == "my-local-model"
    assert loaded.temperature == 0.45
