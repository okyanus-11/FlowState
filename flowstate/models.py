"""Local model profiles and persistent registry."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from platformdirs import user_config_dir


@dataclass
class ModelProfile:
    name: str
    model_path: str
    backend: str = "llama.cpp"
    context_size: int = 8192
    gpu_layers: int = 0
    is_default: bool = False

    def validate(self) -> None:
        if not self.name.strip():
            raise ValueError("Model profile name cannot be empty.")
        if self.backend not in {"llama.cpp"}:
            raise ValueError(f"Unsupported backend: {self.backend}")
        if self.context_size < 512:
            raise ValueError("Context size must be at least 512 tokens.")
        if self.gpu_layers < 0:
            raise ValueError("GPU layer count cannot be negative.")


class ModelRegistry:
    """Stores model profiles; it never downloads or executes model files."""

    def __init__(self, path: Path | None = None):
        self.path = path or Path(user_config_dir("flowstate")) / "models.json"
        self.profiles: dict[str, ModelProfile] = {}
        self.load()

    @staticmethod
    def default_profile() -> ModelProfile:
        return ModelProfile(
            name="Qwen3 Abliterated (default)",
            model_path="",
            backend="llama.cpp",
            context_size=8192,
            gpu_layers=0,
            is_default=True,
        )

    def load(self) -> None:
        self.profiles = {}
        if self.path.exists():
            try:
                raw = json.loads(self.path.read_text(encoding="utf-8"))
                for item in raw:
                    profile = ModelProfile(**item)
                    profile.validate()
                    self.profiles[profile.name] = profile
            except (OSError, ValueError, TypeError, KeyError, json.JSONDecodeError):
                self.profiles = {}
        if not self.profiles:
            profile = self.default_profile()
            self.profiles[profile.name] = profile

    def save(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        payload = [asdict(profile) for profile in self.profiles.values()]
        self.path.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")

    def add(self, profile: ModelProfile) -> None:
        profile.validate()
        if profile.name in self.profiles:
            raise ValueError(f"A model profile named {profile.name!r} already exists.")
        if profile.is_default:
            for existing in self.profiles.values():
                existing.is_default = False
        self.profiles[profile.name] = profile
        self.save()

    def remove(self, name: str) -> None:
        if name not in self.profiles:
            raise KeyError(name)
        if self.profiles[name].is_default:
            raise ValueError("Choose another default model before removing this profile.")
        del self.profiles[name]
        self.save()

    def set_default(self, name: str) -> None:
        if name not in self.profiles:
            raise KeyError(name)
        for profile in self.profiles.values():
            profile.is_default = profile.name == name
        self.save()

    def get_default(self) -> ModelProfile:
        return next((p for p in self.profiles.values() if p.is_default),
                    next(iter(self.profiles.values())))
