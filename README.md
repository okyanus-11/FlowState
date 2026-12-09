# FlowState

**A fully local AI coding workstation for Linux.**

FlowState is a native desktop environment for running local language models and using them as repository-aware coding agents.

## Principles

- **Local-first inference:** llama.cpp and GGUF are the first supported runtime path.
- **Abliterated Qwen default:** the starter profile is Qwen3 Abliterated. Users provide their own compatible GGUF weights.
- **Multi-model:** add and switch between local GGUF profiles.
- **Offline runtime:** after setup, inference, settings, and model management do not require cloud services.
- **Agent-ready foundation:** workspace-scoped filesystem primitives are in place; autonomous planning and execution are being developed.
- **Native Linux UI:** built with PySide6.

## Current implementation

- Native dark desktop application.
- Streaming chat through a local OpenAI-compatible API.
- Persistent application settings.
- Model profile registry with a Qwen3 Abliterated default.
- Native model library dialog for adding GGUF files and configuring context/GPU layers.
- In-app start/stop controls for a local `llama-server`.
- Live CPU, RAM, and NVIDIA GPU telemetry when supported by the host.
- Captured backend output at the platform-specific FlowState log directory for troubleshooting.
- Workspace-scoped file read/write primitives.
- Initial pytest suite and GitHub Actions workflow.

## Requirements

- Linux
- Python 3.11+
- `llama-server` from llama.cpp available on `PATH`
- A compatible GGUF model file (not bundled)

## Run from source

```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
flowstate
```

Open **Models** to add a GGUF model. The Qwen3 Abliterated profile is the default profile; paste a local GGUF path into that profile or add other models. Configure context size and GPU layers, then choose **Start local engine**. The local API listens on `127.0.0.1:8080`. Backend stdout/stderr is captured in FlowState's user log directory so startup failures can be investigated.

FlowState never downloads model weights silently. You choose the model file and retain control over its source and license.

## Hardware notes

GPU offloading is configurable per profile. A model larger than available VRAM can use CPU/RAM offloading through llama.cpp, but generation speed and usable context depend heavily on system memory, memory bandwidth, quantization, and GPU layer count. Start conservatively and benchmark on the target machine.

## Roadmap

1. Native application foundation and local streaming chat.
2. Multi-model profiles and llama.cpp lifecycle controls.
3. Hardware telemetry, backend diagnostics, and model benchmarks.
4. Repository indexing and code-aware retrieval.
5. Autonomous coding agent with planning, scoped tools, tests, and diff review.
6. Arch Linux packaging and release automation.

## License

MIT. See [LICENSE](LICENSE).
