"""Persistent application settings."""
from __future__ import annotations
import json
from dataclasses import asdict, dataclass
from pathlib import Path
from platformdirs import user_config_dir


@dataclass
class AppConfig:
    api_base_url: str = "http://127.0.0.1:8080/v1"
    model_name: str = "qwen3-abliterated"
    temperature: float = 0.2
    max_tokens: int = 4096
    workspace: str = str(Path.home() / "Projects")

    @staticmethod
    def config_path() -> Path:
        return Path(user_config_dir("flowstate")) / "settings.json"

    @classmethod
    def load(cls) -> "AppConfig":
        path = cls.config_path()
        if not path.exists():
            return cls()
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
            return cls(**{k: v for k, v in data.items() if k in cls.__dataclass_fields__})
        except (OSError, ValueError, TypeError):
            return cls()

    def save(self) -> None:
        path = self.config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(asdict(self), indent=2) + "\n", encoding="utf-8")
