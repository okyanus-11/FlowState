"""Native model profile manager."""
from __future__ import annotations

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton, QSpinBox, QVBoxLayout,
)
from flowstate.models import ModelProfile, ModelRegistry


class ModelManagerDialog(QDialog):
    def __init__(self, registry: ModelRegistry, parent=None):
        super().__init__(parent)
        self.registry = registry
        self.setWindowTitle("FlowState · Model Library")
        self.setMinimumSize(660, 440)

        root = QVBoxLayout(self)
        root.addWidget(QLabel("LOCAL MODEL PROFILES"))
        body = QHBoxLayout()
        self.list = QListWidget()
        self.list.setMinimumWidth(245)
        self.details = QVBoxLayout()
        self.name = QLineEdit()
        self.path = QLineEdit()
        self.path.setReadOnly(False)
        self.path.setPlaceholderText("Paste a GGUF path, or choose Add GGUF for a new profile")
        self.context = QSpinBox()
        self.context.setRange(512, 262144)
        self.gpu_layers = QSpinBox()
        self.gpu_layers.setRange(0, 999)
        form = QFormLayout()
        form.addRow("Profile name", self.name)
        form.addRow("GGUF file", self.path)
        form.addRow("Context size", self.context)
        form.addRow("GPU layers", self.gpu_layers)
        self.details.addLayout(form)
        self.default_label = QLabel("Default profile")
        self.details.addWidget(self.default_label)
        self.details.addStretch()
        body.addWidget(self.list, 1)
        right = QVBoxLayout()
        right.addLayout(self.details)
        body.addLayout(right, 2)
        root.addLayout(body)

        actions = QHBoxLayout()
        self.add_button = QPushButton("＋ Add GGUF")
        self.default_button = QPushButton("Set as default")
        self.save_button = QPushButton("Save profile settings")
        self.remove_button = QPushButton("Remove")
        actions.addWidget(self.add_button)
        actions.addWidget(self.save_button)
        actions.addWidget(self.default_button)
        actions.addWidget(self.remove_button)
        actions.addStretch()
        root.addLayout(actions)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        buttons.accepted.connect(self.accept)
        root.addWidget(buttons)

        self.add_button.clicked.connect(self.add_profile)
        self.default_button.clicked.connect(self.set_default)
        self.save_button.clicked.connect(self.save_profile)
        self.remove_button.clicked.connect(self.remove_profile)
        self.list.currentTextChanged.connect(self.show_profile)
        self.refresh()

    def refresh(self, selected: str | None = None):
        self.list.clear()
        for profile in self.registry.profiles.values():
            suffix = "  ·  DEFAULT" if profile.is_default else ""
            self.list.addItem(profile.name + suffix)
        if selected:
            for index in range(self.list.count()):
                if self.list.item(index).text().startswith(selected):
                    self.list.setCurrentRow(index)
                    break
        if self.list.currentRow() < 0 and self.list.count():
            self.list.setCurrentRow(0)

    def selected_profile(self):
        item = self.list.currentItem()
        if not item:
            return None
        name = item.text().removesuffix("  ·  DEFAULT")
        return self.registry.profiles.get(name)

    def show_profile(self, _text: str):
        profile = self.selected_profile()
        if not profile:
            return
        self.name.setText(profile.name)
        self.path.setText(profile.model_path)
        self.context.setValue(profile.context_size)
        self.gpu_layers.setValue(profile.gpu_layers)
        self.default_label.setText("★ Default model" if profile.is_default else "Available model")

    def add_profile(self):
        name, ok = QInputDialog.getText(self, "Add model", "Profile name:")
        if not ok or not name.strip():
            return
        path, _ = QFileDialog.getOpenFileName(
            self, "Select GGUF model", "", "GGUF models (*.gguf)"
        )
        if not path:
            return
        try:
            profile = ModelProfile(name=name.strip(), model_path=path)
            self.registry.add(profile)
            self.refresh(profile.name)
        except ValueError as exc:
            QMessageBox.warning(self, "Cannot add model", str(exc))

    def save_profile(self):
        profile = self.selected_profile()
        if not profile:
            return
        new_name = self.name.text().strip()
        if not new_name:
            QMessageBox.warning(self, "Invalid profile", "Profile name cannot be empty.")
            return
        if new_name != profile.name and new_name in self.registry.profiles:
            QMessageBox.warning(self, "Duplicate profile", "That profile name already exists.")
            return
        del self.registry.profiles[profile.name]
        profile.name = new_name
        profile.model_path = self.path.text().strip()
        profile.context_size = self.context.value()
        profile.gpu_layers = self.gpu_layers.value()
        try:
            profile.validate()
            self.registry.profiles[profile.name] = profile
            self.registry.save()
            self.refresh(profile.name)
        except ValueError as exc:
            QMessageBox.warning(self, "Invalid profile", str(exc))
            self.registry.profiles[profile.name] = profile

    def set_default(self):
        profile = self.selected_profile()
        if not profile:
            return
        self.registry.set_default(profile.name)
        self.refresh(profile.name)

    def remove_profile(self):
        profile = self.selected_profile()
        if not profile:
            return
        try:
            self.registry.remove(profile.name)
            self.refresh()
        except (ValueError, KeyError) as exc:
            QMessageBox.warning(self, "Cannot remove model", str(exc))
