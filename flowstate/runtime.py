"""Local llama-server lifecycle and hardware telemetry helpers."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path


class RuntimeErrorFlowState(RuntimeError):
    """Raised when a local model runtime cannot be started or queried."""


class LlamaServerManager:
    """Starts llama-server without a shell and keeps the process local."""

    def __init__(self):
        self.process: subprocess.Popen | None = None

    @staticmethod
    def executable() -> str | None:
        return shutil.which("llama-server")

    def start(self, model_path: str, port: int = 8080, context_size: int = 8192,
              gpu_layers: int = 0) -> None:
        if self.process and self.process.poll() is None:
            raise RuntimeErrorFlowState("A FlowState-managed model server is already running.")
        model = Path(model_path).expanduser().resolve()
        if not model.is_file() or model.suffix.lower() != ".gguf":
            raise RuntimeErrorFlowState("Select an existing GGUF model file.")
        executable = self.executable()
        if not executable:
            raise RuntimeErrorFlowState(
                "llama-server was not found. Install llama.cpp and ensure it is on PATH."
            )
        if not 1 <= port <= 65535:
            raise ValueError("Port must be between 1 and 65535.")
        if context_size < 512 or gpu_layers < 0:
            raise ValueError("Invalid context size or GPU layer count.")
        command = [
            executable, "--model", str(model), "--host", "127.0.0.1",
            "--port", str(port), "--ctx-size", str(context_size),
            "--n-gpu-layers", str(gpu_layers),
        ]
        try:
            self.process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL, start_new_session=True,
            )
        except OSError as exc:
            raise RuntimeErrorFlowState(f"Could not start llama-server: {exc}") from exc

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def stop(self) -> None:
        if not self.is_running():
            self.process = None
            return
        assert self.process is not None
        self.process.terminate()
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.process = None


def nvidia_smi_summary() -> dict[str, str] | None:
    """Return NVIDIA utilization and memory values when nvidia-smi is available."""
    executable = shutil.which("nvidia-smi")
    if not executable:
        return None
    try:
        result = subprocess.run(
            [executable, "--query-gpu=name,utilization.gpu,memory.used,memory.total",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=2, check=True,
        )
        name, utilization, used, total = result.stdout.strip().split(",", 3)
        return {"name": name.strip(), "utilization_percent": utilization.strip(),
                "memory_used_mib": used.strip(), "memory_total_mib": total.strip()}
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
