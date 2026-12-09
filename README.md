# FlowState

**A fully local AI coding workstation for Linux.**

FlowState is a native desktop app for running local language models and using them as repository-aware coding agents. Inference and project context stay on your machine.

## What it does

- **Local inference:** runs GGUF models through `llama.cpp`'s `llama-server`.
- **Qwen3 Abliterated default:** the first-run model profile is Qwen3 Abliterated.
- **Multi-model library:** add, configure, switch, and choose a default among local GGUF profiles.
- **Native chat:** streams responses from a local OpenAI-compatible endpoint.
- **Project awareness:** indexes source files locally with SQLite FTS5 and retrieves relevant snippets for chat.
- **Autonomous agent:** can inspect a selected workspace, edit files, search source, run the fixed pytest command, and inspect Git changes.
- **Recovery copies:** overwriting an existing file saves its previous contents under FlowState's user data directory before the atomic replacement.
- **Hardware telemetry:** reports CPU and RAM, plus NVIDIA GPU utilization and VRAM when `nvidia-smi` is available.
- **Offline-first:** no cloud API or account is required. Model weights are not bundled or silently downloaded.

## Security boundaries

Agent mode is autonomous inside the selected workspace, but it is not an unrestricted shell agent.

- It has a fixed tool allowlist; there is no arbitrary shell or command-execution tool.
- Workspace paths are resolved and checked before file access.
- Common credential files and private-key extensions are blocked from agent reads, writes, search results, and indexing.
- Existing files are backed up before the agent replaces them.
- The app will not close while an indexing or generation worker is still running; let the task finish first.
- Review the workspace diff before keeping agent changes.

The agent can run `python -m pytest -q` in the selected workspace when asked. Only use Agent mode on projects you trust, because tests and project code are still executable code.

## Requirements

- Linux (Arch Linux is the primary packaging target)
- Python 3.11+
- `llama-server` from llama.cpp on `PATH`
- A compatible GGUF model file

The Qwen3 Abliterated profile is pre-created and selected by default, but you must provide its GGUF file. FlowState does not redistribute model weights. Check the model publisher's license and download the GGUF from a source you trust.

## Arch Linux

### Install system dependencies

```bash
sudo pacman -S --needed git python python-pyside6 python-httpx python-platformdirs python-psutil
```

Install llama.cpp using your preferred Arch package source and confirm `llama-server` is on `PATH`.

### Run from source

```bash
git clone https://github.com/okyanus-11/FlowState.git
cd FlowState
python -m venv .venv --system-site-packages
source .venv/bin/activate
python -m pip install -e ".[dev]"
flowstate
```

### Build an Arch package

Install the build dependencies, then run `makepkg` from the repository root:

```bash
sudo pacman -S --needed base-devel git python-build python-installer python-wheel python-setuptools python-pytest python-pytest-qt
makepkg -si
```

The package installs the `flowstate` command and a desktop entry.

## First launch

1. Open **Models**.
2. Select **Qwen3 Abliterated (default)** and choose its local GGUF file, or add another GGUF profile.
3. Set the context size and GPU layer count for your hardware.
4. Start the local engine.
5. Select a project directory in **Settings** and use **Index workspace**.
6. Chat normally, or enable **Agent mode** when you want FlowState to work on files.

The local API listens on `127.0.0.1:8080` by default. Backend output is written to FlowState's user log directory.

## Hardware notes

GPU offloading is configurable per profile. If a model does not fit in VRAM, llama.cpp can keep some layers in system RAM/CPU memory, but generation speed and usable context depend on model size, quantization, memory bandwidth, and available RAM. Start with conservative context and GPU-layer settings, then benchmark locally.

## Development

Run the test suite:

```bash
QT_QPA_PLATFORM=offscreen python -m pytest
```

GitHub Actions runs the tests on pushes and pull requests to `main`.

## License

MIT. See [LICENSE](LICENSE).
