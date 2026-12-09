"""Local llama-server lifecycle and hardware telemetry helpers."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from platformdirs import user_log_dir


class RuntimeErrorFlowState(RuntimeError):
    """Raised when a local model runtime cannot be started or queried."""


class LlamaServerManager:
    """Starts llama-server without a shell and keeps the process local."""

    def __init__(self):
        self.process: subprocess.Popen | None = None
        self.log_path = Path(user_log_dir("flowstate")) / "llama-server.log"
        self._log_handle = None

    @staticmethod
    def executable() -> str | None:
        return shutil.which("llama-server")

    def start(self, model_path: str, port: int = 8080, context_size: int = 8192,
              gpu_layers: int = 0) -> None:
        if self.process and self.process.poll() is None:
            raise RuntimeErrorFlowState("A FlowState-managed model server is already running.")
        if self._log_handle:
            self._log_handle.close()
            self._log_handle = None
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
            self.log_path.parent.mkdir(parents=True, exist_ok=True)
            self._log_handle = self.log_path.open("ab")
            self.process = subprocess.Popen(
                command, stdin=subprocess.DEVNULL, stdout=self._log_handle,
                stderr=subprocess.STDOUT, start_new_session=True,
            )
        except OSError as exc:
            if self._log_handle:
                self._log_handle.close()
                self._log_handle = None
            raise RuntimeErrorFlowState(f"Could not start llama-server: {exc}") from exc

    def read_log_tail(self, max_chars: int = 5000) -> str:
        """Return a bounded tail of the backend log for startup diagnostics."""
        try:
            if not self.log_path.is_file():
                return ""
            return self.log_path.read_text(encoding="utf-8", errors="replace")[-max(1, max_chars):]
        except OSError:
            return ""

    def is_running(self) -> bool:
        return self.process is not None and self.process.poll() is None

    def stop(self) -> None:
        if not self.is_running():
            self.process = None
            if self._log_handle:
                self._log_handle.close()
                self._log_handle = None
            return
        assert self.process is not None
        self.process.terminate()
        try:
            self.process.wait(timeout=8)
        except subprocess.TimeoutExpired:
            self.process.kill()
            self.process.wait(timeout=3)
        self.process = None
        if self._log_handle:
            self._log_handle.close()
            self._log_handle = None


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
