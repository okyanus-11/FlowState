"""Native FlowState window and dark desktop theme."""
from __future__ import annotations

from pathlib import Path
from urllib.parse import urlsplit

import time
from PySide6.QtCore import QObject, QThread, Signal, Qt, QTimer
from PySide6.QtGui import QFont
from PySide6.QtWidgets import (QApplication, QDialog, QDialogButtonBox, QFormLayout,
    QFrame, QHBoxLayout, QLabel, QLineEdit, QMainWindow, QPlainTextEdit, QPushButton,
    QSpinBox, QDoubleSpinBox, QVBoxLayout, QWidget, QCheckBox)
from flowstate.engine import LocalLLMClient, InferenceError, build_conversation_messages
from flowstate.models import ModelRegistry
from flowstate.model_dialog import ModelManagerDialog
from flowstate.runtime import LlamaServerManager, RuntimeErrorFlowState
from flowstate.telemetry import system_snapshot
from flowstate.indexer import ProjectIndexer
from flowstate.context import build_project_context
from flowstate.agent import AgentRunner
from flowstate.workspace import Workspace

STYLESHEET = """
QWidget { background:#101116; color:#e8e9f1; font-family:Inter,sans-serif; font-size:13px; }
QFrame#Sidebar { background:#151720; border-right:1px solid #292d3b; }
QLabel#Brand { font-size:23px; font-weight:800; letter-spacing:2px; }
QLabel#Muted { color:#9297aa; }
QPushButton { background:#252a3a; border:1px solid #373d52; border-radius:8px; padding:9px 13px; }
QPushButton:hover { border-color:#7770f5; background:#30364b; }
QPushButton#Primary { background:#655cf6; border:0; color:white; font-weight:700; }
QLineEdit,QPlainTextEdit,QSpinBox,QDoubleSpinBox { background:#151923; border:1px solid #30364a; border-radius:9px; padding:10px; }
QStatusBar { background:#151720; color:#9297aa; border-top:1px solid #292d3b; }
"""


def apply_theme(app: QApplication) -> None:
    app.setFont(QFont("Inter", 10))
    app.setStyleSheet(STYLESHEET)


class Worker(QObject):
    token = Signal(str)
    done = Signal()
    error = Signal(str)

    def __init__(self, client, model, messages, temperature, max_tokens):
        super().__init__()
        self.args = (client, model, messages, temperature, max_tokens)

    def run(self):
        try:
            client = self.args[0]
            if not client.health():
                raise InferenceError(
                    f"No ready model server at {client.base_url}. "
                    "Choose a GGUF in Models, click Start local engine, and wait for it to load."
                )
            for part in client.stream_chat(*self.args[1:]):
                self.token.emit(part)
            self.done.emit()
        except InferenceError as exc:
            self.error.emit(str(exc))


class AgentWorker(QObject):
    progress = Signal(str)
    done = Signal(str)
    error = Signal(str)

    def __init__(self, client, model, workspace, task, temperature, max_tokens,
                 context_messages=None, context_size=8192):
        super().__init__()
        self.args = (
            client, model, workspace, task, temperature, max_tokens,
            context_messages or [], context_size,
        )

    def run(self):
        try:
            (client, model, workspace, task, temperature, max_tokens,
             context_messages, context_size) = self.args
            runner = AgentRunner(
                client, Workspace(workspace), max_steps=16,
                on_event=self.progress.emit,
            )
            result = runner.run_task(
                model, task, temperature=temperature, max_tokens=max_tokens,
                context_messages=context_messages, context_size=context_size,
            )
            self.done.emit(result)
        except Exception as exc:
            self.error.emit(str(exc))


class IndexWorker(QObject):
    indexed = Signal(int)
    error = Signal(str)

    def __init__(self, root: str):
        super().__init__()
        self.root = root

    def run(self):
        indexer = None
        try:
            indexer = ProjectIndexer(self.root)
            self.indexed.emit(indexer.index())
        except Exception as exc:
            self.error.emit(str(exc))
        finally:
            if indexer:
                indexer.close()


class SettingsDialog(QDialog):
    def __init__(self, config, parent=None):
        super().__init__(parent)
        self.config = config
        self.setWindowTitle("FlowState Settings")
        self.setMinimumWidth(470)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.endpoint = QLineEdit(config.api_base_url)
        self.model = QLineEdit(config.model_name)
        self.workspace = QLineEdit(config.workspace)
        self.temp = QDoubleSpinBox()
        self.temp.setRange(0, 2)
        self.temp.setSingleStep(0.05)
        self.temp.setValue(config.temperature)
        self.tokens = QSpinBox()
        self.tokens.setRange(128, 32768)
        self.tokens.setValue(config.max_tokens)
        for label, widget in [
            ("Local API endpoint", self.endpoint), ("Model identifier", self.model),
            ("Workspace directory", self.workspace), ("Temperature", self.temp),
            ("Maximum output tokens", self.tokens),
        ]:
            form.addRow(label, widget)
        layout.addLayout(form)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def save_config(self):
        self.config.api_base_url = self.endpoint.text().strip().rstrip("/")
        self.config.model_name = self.model.text().strip()
        self.config.workspace = self.workspace.text().strip()
        self.config.temperature = self.temp.value()
        self.config.max_tokens = self.tokens.value()
        self.config.save()


class MainWindow(QMainWindow):
    def __init__(self, config):
        super().__init__()
        self.config = config
        self.model_registry = ModelRegistry()
        self.runtime_manager = LlamaServerManager()
        self.project_indexer = None
        self.index_thread = None
        self.history = []
        self.thread = None
        self.streamed = ""
        self.setWindowTitle("FlowState")
        self.resize(1240, 800)
        self.setMinimumSize(900, 600)

        root = QWidget()
        row = QHBoxLayout(root)
        row.setContentsMargins(0, 0, 0, 0)
        row.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(230)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(20, 25, 20, 20)
        brand = QLabel("FLOWSTATE")
        brand.setObjectName("Brand")
        side.addWidget(brand)
        tagline = QLabel("LOCAL AI WORKSPACE")
        tagline.setObjectName("Muted")
        side.addWidget(tagline)
        side.addSpacing(30)
        section = QLabel("ACTIVE WORKSPACE")
        section.setObjectName("Muted")
        side.addWidget(section)
        self.workspace_label = QLabel(config.workspace)
        self.workspace_label.setWordWrap(True)
        side.addWidget(self.workspace_label)
        side.addSpacing(18)
        telemetry_title = QLabel("SYSTEM TELEMETRY")
        telemetry_title.setObjectName("Muted")
        side.addWidget(telemetry_title)
        self.telemetry_label = QLabel("CPU · --\\nRAM · --\\nGPU · --")
        self.telemetry_label.setObjectName("Muted")
        self.telemetry_label.setWordWrap(True)
        side.addWidget(self.telemetry_label)
        side.addStretch()
        self.model_label = QLabel("MODEL  ·  " + config.model_name)
        self.model_label.setWordWrap(True)
        self.model_label.setObjectName("Muted")
        side.addWidget(self.model_label)
        self.index_button = QPushButton("⌕  Index workspace")
        self.index_button.clicked.connect(self.index_workspace)
        side.addWidget(self.index_button)
        models = QPushButton("▦  Models")
        models.clicked.connect(self.open_models)
        side.addWidget(models)
        self.engine_button = QPushButton("▶  Start local engine")
        self.engine_button.clicked.connect(self.start_engine)
        side.addWidget(self.engine_button)
        self.stop_engine_button = QPushButton("■  Stop engine")
        self.stop_engine_button.clicked.connect(self.stop_engine)
        self.stop_engine_button.setEnabled(False)
        side.addWidget(self.stop_engine_button)
        settings = QPushButton("⚙  Settings")
        settings.clicked.connect(self.open_settings)
        side.addWidget(settings)

        content = QWidget()
        col = QVBoxLayout(content)
        col.setContentsMargins(30, 26, 30, 22)
        col.setSpacing(14)
        title = QLabel("Local coding intelligence")
        title.setStyleSheet("font-size:26px;font-weight:750;")
        col.addWidget(title)
        subtitle = QLabel("Your models. Your machine. Your code.")
        subtitle.setObjectName("Muted")
        col.addWidget(subtitle)
        self.transcript = QPlainTextEdit()
        self.transcript.setReadOnly(True)
        self.transcript.setPlaceholderText(
            "Welcome to FlowState. Configure your local inference server in Settings to begin."
        )
        col.addWidget(self.transcript, 1)
        self.agent_mode = QCheckBox("Agent mode · can edit workspace files and run tests")
        self.agent_mode.setToolTip("Autonomous changes are restricted to the selected workspace. No arbitrary shell is exposed.")
        col.addWidget(self.agent_mode)
        self.prompt = QPlainTextEdit()
        self.prompt.setFixedHeight(100)
        self.prompt.setPlaceholderText("Ask FlowState to explain, design, or work on code…")
        col.addWidget(self.prompt)
        self.send = QPushButton("Send  ↗")
        self.send.setObjectName("Primary")
        self.send.setFixedWidth(120)
        self.send.clicked.connect(self.send_prompt)
        col.addWidget(self.send, alignment=Qt.AlignmentFlag.AlignRight)

        row.addWidget(sidebar)
        row.addWidget(content, 1)
        self.setCentralWidget(root)
        self.statusBar().showMessage("Offline-first · Waiting for local inference server")
        self.telemetry_timer = QTimer(self)
        self.telemetry_timer.timeout.connect(self.refresh_telemetry)
        self.telemetry_timer.start(3000)
        self.refresh_telemetry()
        self.prompt.keyPressEvent = self._key_handler(self.prompt.keyPressEvent)

    def _key_handler(self, original):
        def handler(event):
            if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter) and not (
                event.modifiers() & Qt.KeyboardModifier.ShiftModifier
            ):
                self.send_prompt()
                return
            original(event)
        return handler


    def index_workspace(self):
        workspace = Path(self.config.workspace).expanduser()
        if not workspace.is_dir():
            self.statusBar().showMessage("Choose an existing project directory in Settings")
            return
        if self.index_thread and self.index_thread.isRunning():
            return
        self.index_button.setEnabled(False)
        self.statusBar().showMessage("Indexing project files locally…")
        self.index_thread = QThread(self)
        self.index_worker = IndexWorker(str(workspace))
        self.index_worker.moveToThread(self.index_thread)
        self.index_thread.started.connect(self.index_worker.run)
        self.index_worker.indexed.connect(self._index_finished)
        self.index_worker.error.connect(self._index_failed)
        self.index_worker.indexed.connect(self.index_thread.quit)
        self.index_worker.error.connect(self.index_thread.quit)
        self.index_thread.finished.connect(self.index_worker.deleteLater)
        self.index_thread.start()

    def _index_finished(self, count: int):
        if self.project_indexer:
            self.project_indexer.close()
        self.project_indexer = ProjectIndexer(self.config.workspace)
        self.index_button.setEnabled(True)
        self.statusBar().showMessage(
            f"Indexed {count} source files · repository context enabled"
        )

    def _index_failed(self, message: str):
        self.index_button.setEnabled(True)
        self.statusBar().showMessage(f"Indexing failed: {message}")

    def refresh_telemetry(self):
        data = system_snapshot()
        self.telemetry_label.setText(
            f"CPU  ·  {data['cpu_percent']}\\n"
            f"RAM  ·  {data['memory_used_gib']}/{data['memory_total_gib']} GiB "
            f"({data['memory_percent']})\\n"
            f"GPU  ·  {data.get('gpu', 'unavailable')}"
        )

    def start_engine(self):
        profile = self.model_registry.get_default()
        if not profile.model_path:
            self.statusBar().showMessage(
                "No GGUF is configured. Open Models and select the actual model file first."
            )
            return
        try:
            port = urlsplit(self.config.api_base_url).port or 8080
            self.runtime_manager.start(
                profile.model_path,
                port=port,
                context_size=profile.context_size,
                gpu_layers=profile.gpu_layers,
            )
        except (RuntimeErrorFlowState, ValueError) as exc:
            self.statusBar().showMessage(str(exc))
            return
        self.engine_wait_started = time.monotonic()
        self.engine_button.setEnabled(False)
        self.stop_engine_button.setEnabled(True)
        self.statusBar().showMessage(
            f"Loading model · context {profile.context_size:,} · waiting for API readiness…"
        )
        QTimer.singleShot(500, self._check_engine_start)

    def _check_engine_start(self):
        if not self.runtime_manager.is_running():
            self.engine_button.setEnabled(True)
            self.stop_engine_button.setEnabled(False)
            log_tail = self.runtime_manager.read_log_tail()
            self.statusBar().showMessage(
                f"llama-server exited · see {self.runtime_manager.log_path}"
            )
            if log_tail:
                self.transcript.appendPlainText(
                    "\n[llama-server startup log, latest output]\n" + log_tail
                )
            return
        client = LocalLLMClient(self.config.api_base_url)
        if client.health():
            self.statusBar().showMessage(
                f"Model ready · {self.config.api_base_url} · send a message"
            )
            return
        elapsed = time.monotonic() - self.engine_wait_started
        if elapsed < 180:
            self.statusBar().showMessage(
                f"Loading model… {int(elapsed)}s elapsed. Large models can take a while."
            )
            QTimer.singleShot(1000, self._check_engine_start)
            return
        self.engine_button.setEnabled(True)
        self.stop_engine_button.setEnabled(True)
        self.statusBar().showMessage(
            "Server process is alive but its API is not ready after 3 minutes. Check llama-server logs."
        )

    def stop_engine(self):
        self.runtime_manager.stop()
        self.engine_button.setEnabled(True)
        self.stop_engine_button.setEnabled(False)
        self.statusBar().showMessage("Local model server stopped")

    def closeEvent(self, event):
        active_threads = [
            thread for thread in (self.thread, self.index_thread)
            if thread is not None and thread.isRunning()
        ]
        if active_threads:
            self.statusBar().showMessage(
                "A background task is still running. Let it finish before closing FlowState."
            )
            event.ignore()
            return
        self.telemetry_timer.stop()
        self.runtime_manager.stop()
        if self.project_indexer:
            self.project_indexer.close()
            self.project_indexer = None
        super().closeEvent(event)

    def open_models(self):
        dialog = ModelManagerDialog(self.model_registry, self)
        dialog.exec()
        active = self.model_registry.get_default()
        self.config.model_name = active.name
        self.config.save()
        self.model_label.setText("MODEL  ·  " + active.name)
        self.statusBar().showMessage("Model profile selected · start its local backend to chat")

    def open_settings(self):
        previous_workspace = self.config.workspace
        dialog = SettingsDialog(self.config, self)
        if dialog.exec():
            dialog.save_config()
            if self.config.workspace != previous_workspace and self.project_indexer:
                self.project_indexer.close()
                self.project_indexer = None
            self.workspace_label.setText(self.config.workspace)
            self.model_label.setText("MODEL  ·  " + self.config.model_name)
            self.statusBar().showMessage("Settings saved")

    def send_prompt(self):
        prompt = self.prompt.toPlainText().strip()
        if not prompt or (self.thread and self.thread.isRunning()):
            return
        self.prompt.clear()
        self.transcript.appendPlainText("YOU\n" + prompt + "\n")
        self.history.append({"role": "user", "content": prompt})
        self.transcript.appendPlainText("FLOWSTATE\n")
        self.send.setEnabled(False)
        self.send.setText("Thinking…")
        self.streamed = ""
        self.generation_started = time.perf_counter()
        self.thread = QThread(self)
        project_context = ""
        if self.project_indexer:
            project_context = build_project_context(self.project_indexer, prompt)
        profile = self.model_registry.get_default()
        messages = build_conversation_messages(
            self.history,
            project_context=project_context,
            context_size=profile.context_size,
            max_output_tokens=self.config.max_tokens,
        )
        client = LocalLLMClient(self.config.api_base_url)
        if self.agent_mode.isChecked():
            workspace = Path(self.config.workspace).expanduser()
            if not workspace.is_dir():
                self._failed("Choose an existing workspace directory in Settings before enabling Agent mode.")
                return
            self.worker = AgentWorker(
                client, self.config.model_name, str(workspace), prompt,
                self.config.temperature, self.config.max_tokens,
                messages[:-1], profile.context_size,
            )
            self.worker.moveToThread(self.thread)
            self.thread.started.connect(self.worker.run)
            self.worker.progress.connect(self._agent_progress)
            self.worker.done.connect(self._agent_finished)
            self.worker.error.connect(self._failed)
            self.worker.done.connect(self.thread.quit)
            self.worker.error.connect(self.thread.quit)
            self.thread.finished.connect(self.worker.deleteLater)
            self.thread.start()
            self.statusBar().showMessage("Agent working · inspecting, editing, and testing locally…")
            return
        self.worker = Worker(
            client, self.config.model_name, messages,
            self.config.temperature, self.config.max_tokens
        )
        self.worker.moveToThread(self.thread)
        self.thread.started.connect(self.worker.run)
        self.worker.token.connect(self._token)
        self.worker.done.connect(self._finished)
        self.worker.error.connect(self._failed)
        self.worker.done.connect(self.thread.quit)
        self.worker.error.connect(self.thread.quit)
        self.thread.finished.connect(self.worker.deleteLater)
        self.thread.start()
        self.statusBar().showMessage("Generating locally…")

    def _token(self, text):
        self.streamed += text
        cursor = self.transcript.textCursor()
        cursor.movePosition(cursor.MoveOperation.End)
        cursor.insertText(text)
        self.transcript.setTextCursor(cursor)
        elapsed = max(time.perf_counter() - self.generation_started, 0.01)
        estimated_tokens = max(1, len(self.streamed) // 4)
        rate = estimated_tokens / elapsed
        self.statusBar().showMessage(f"Generating locally · ~{rate:.1f} estimated tokens/sec")

    def _finished(self):
        if self.streamed:
            self.history.append({"role": "assistant", "content": self.streamed})
        self._restore_send()
        elapsed = max(time.perf_counter() - self.generation_started, 0.01)
        estimated_tokens = max(1, len(self.streamed) // 4)
        self.statusBar().showMessage(
            f"Ready · ~{estimated_tokens / elapsed:.1f} estimated tokens/sec"
        )

    def _agent_progress(self, message):
        self.transcript.appendPlainText("  " + message)
        self.statusBar().showMessage(message)

    def _agent_finished(self, summary):
        self.transcript.appendPlainText(summary + "\n")
        self.history.append({"role": "assistant", "content": summary})
        self._restore_send()
        self.statusBar().showMessage("Agent task finished · inspect workspace changes")

    def _failed(self, message):
        self.transcript.appendPlainText("\n[FlowState error] " + message)
        self._restore_send()
        self.statusBar().showMessage("Local inference unavailable")

    def _restore_send(self):
        self.send.setEnabled(True)
        self.send.setText("Send  ↗")
