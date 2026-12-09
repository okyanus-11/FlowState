# FlowState

**A fully local AI coding workstation for Linux.**

FlowState is a native desktop environment for running local language models and using them as repository-aware coding agents.

## Principles
- Local-first inference through llama.cpp and GGUF models.
- Qwen3 Abliterated is the recommended default model; model weights are not bundled.
- Multi-model support through a provider-neutral local API.
- Offline runtime after setup: no cloud inference or API keys.
- Workspace-scoped coding tools and reviewable changes.
- Native Linux UI built with PySide6.

## Current status
Early development. This first milestone establishes the desktop shell and local inference connection. Repository indexing and autonomous coding are planned next.

## Requirements
- Linux and Python 3.11+
- A local OpenAI-compatible inference server, such as llama.cpp `llama-server`

## Run
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e ".[dev]"
flowstate
```

Configure the local API endpoint in Settings (default `http://127.0.0.1:8080/v1`). FlowState does not silently download models. Select a compatible Qwen3 Abliterated GGUF and run it with your local backend.

## License
MIT. See [LICENSE](LICENSE).
