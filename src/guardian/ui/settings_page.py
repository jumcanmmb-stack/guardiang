"""Local privacy preferences and browser companion pairing information."""

from __future__ import annotations

import sqlite3

from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QComboBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from guardian.browser.activity import BrowserActivityService
from guardian.browser.bridge import LocalBrowserBridge
from guardian.classification.models import CLOUD_MODELS
from guardian.classification.providers import provider_configured
from guardian.paths import get_database_path
from guardian.settings.repository import SettingsRepository


class SettingsPage(QWidget):
    """Edit local preferences and pair the optional local browser companion."""

    def __init__(
        self,
        repository: SettingsRepository,
        browser_bridge: LocalBrowserBridge | None = None,
        browser_activity: BrowserActivityService | None = None,
    ) -> None:
        super().__init__()
        self._repository = repository
        self._browser_bridge = browser_bridge
        self._browser_activity = browser_activity

        settings = repository.get_settings()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        content = QWidget()
        scroll.setWidget(content)
        outer.addWidget(scroll)
        layout = QVBoxLayout(content)
        layout.setContentsMargins(26, 22, 26, 22)
        layout.setSpacing(13)

        heading = QLabel("Settings")
        heading.setObjectName("pageTitle")
        layout.addWidget(heading)

        explanation = QLabel(
            "Manage local preferences and optional cloud classification."
        )
        explanation.setObjectName("muted")
        explanation.setWordWrap(True)
        layout.addWidget(explanation)

        self.cloud_ai_checkbox = QCheckBox("Enable cloud activity classification")
        self.cloud_ai_checkbox.setChecked(settings.cloud_ai_enabled)
        self.cloud_ai_checkbox.toggled.connect(
            lambda checked: self._save_preference("cloud_ai_enabled", checked)
        )
        layout.addWidget(self.cloud_ai_checkbox)

        cloud_note = QLabel(
            "When enabled during monitoring, Guardian sends the current task name and "
            "the app name or website hostname to the selected provider. Avoid private "
            "information in task names. When off, unreviewed activity stays Needs checking."
        )
        cloud_note.setObjectName("muted")
        cloud_note.setWordWrap(True)
        layout.addWidget(cloud_note)
        provider_note = QLabel(
            "Gemini unpaid services may use submissions to improve products. Google advises "
            "against submitting sensitive or confidential information to unpaid services."
        )
        provider_note.setObjectName("muted")
        provider_note.setWordWrap(True)
        layout.addWidget(provider_note)
        cloud_row = QHBoxLayout()
        cloud_row.addWidget(QLabel("Provider"))
        self.provider_choice = QComboBox()
        self.provider_choice.addItems(list(CLOUD_MODELS))
        self.provider_choice.setCurrentText(settings.cloud_provider)
        cloud_row.addWidget(self.provider_choice)
        cloud_row.addWidget(QLabel("Model"))
        self.model_input = QLineEdit(settings.cloud_model)
        self.model_input.setMaxLength(100)
        cloud_row.addWidget(self.model_input, 1)
        layout.addLayout(cloud_row)
        self.cloud_status = QLabel()
        self.cloud_status.setObjectName("muted")
        self.cloud_status.setWordWrap(True)
        layout.addWidget(self.cloud_status)
        self.provider_choice.currentTextChanged.connect(self._change_provider)
        self.model_input.editingFinished.connect(self._save_cloud_config)
        self.cloud_ai_checkbox.toggled.connect(lambda _checked: self._update_cloud_status())
        self._update_cloud_status()

        self.webcam_checkbox = QCheckBox("Allow optional webcam analysis in a future phase")
        self.webcam_checkbox.setChecked(settings.webcam_enabled)
        self.webcam_checkbox.toggled.connect(
            lambda checked: self._save_preference("webcam_enabled", checked)
        )
        layout.addWidget(self.webcam_checkbox)

        self.status_label = QLabel("Preferences are stored locally only.")
        self.status_label.setWordWrap(True)
        layout.addWidget(self.status_label)

        browser_heading = QLabel("Browser Companion")
        browser_heading.setObjectName("cardTitle")
        layout.addSpacing(8)
        layout.addWidget(browser_heading)
        browser_note = QLabel(
            "The optional Chrome and Edge companion sends only the active website hostname "
            "to Guardian on this computer, and only while monitoring is active. It does not "
            "send page text, URL paths, search terms, or browser titles."
        )
        browser_note.setObjectName("muted")
        browser_note.setWordWrap(True)
        layout.addWidget(browser_note)

        self.bridge_status = QLabel()
        self.bridge_status.setObjectName("muted")
        layout.addWidget(self.bridge_status)
        self.bridge_port_label = QLabel()
        self.bridge_port_label.setObjectName("muted")
        layout.addWidget(self.bridge_port_label)

        token_row = QHBoxLayout()
        self.token_field = QLineEdit()
        self.token_field.setReadOnly(True)
        self.token_field.setEchoMode(QLineEdit.EchoMode.Password)
        self.token_field.setAccessibleName("Local browser pairing token")
        self.copy_token_button = QPushButton("Copy pairing token")
        self.rotate_token_button = QPushButton("Regenerate token")
        self.copy_token_button.clicked.connect(self._copy_token)
        self.rotate_token_button.clicked.connect(self._rotate_token)
        token_row.addWidget(self.token_field, 1)
        token_row.addWidget(self.copy_token_button)
        token_row.addWidget(self.rotate_token_button)
        layout.addLayout(token_row)

        self.extension_instructions = QLabel(
            "To connect: load the browser_extension folder as an unpacked extension in "
            "Chrome or Edge, open its popup, enter this port and token, then choose Connect. "
            "The browser will ask before granting optional tab and local-connection access."
        )
        self.extension_instructions.setObjectName("muted")
        self.extension_instructions.setWordWrap(True)
        layout.addWidget(self.extension_instructions)

        database_label = QLabel(f"Local database: {get_database_path()}")
        database_label.setObjectName("muted")
        database_label.setWordWrap(True)
        layout.addWidget(database_label)
        layout.addStretch(1)

        self._token: str | None = None
        if browser_bridge is not None:
            self._token = repository.get_or_create_browser_token()
            self.token_field.setText(self._token)
        else:
            self.token_field.setEnabled(False)
            self.copy_token_button.setEnabled(False)
            self.rotate_token_button.setEnabled(False)
        self.refresh_bridge_status()

    def refresh_bridge_status(self) -> None:
        if self._browser_bridge is None:
            self.bridge_status.setText("Local browser connection is unavailable.")
            self.bridge_port_label.setText("Start Guardian with the browser bridge enabled to pair.")
            return
        if not self._browser_bridge.is_running:
            self.bridge_status.setText("Local browser connection could not start.")
            self.bridge_port_label.setText(
                self._browser_bridge.error or "Restart Guardian and check the local port."
            )
            return
        self.bridge_port_label.setText(
            f"Guardian local connection: 127.0.0.1:{self._browser_bridge.port}"
        )
        if self._browser_activity is not None and self._browser_activity.is_connected:
            self.bridge_status.setText("●  Browser companion connected")
        else:
            self.bridge_status.setText("●  Ready to pair · browser tracking waits for monitoring")

    def _copy_token(self) -> None:
        if self._token:
            QApplication.clipboard().setText(self._token)
            self.status_label.setText(
                "Pairing token copied. Paste it into the browser companion on this computer."
            )

    def _rotate_token(self) -> None:
        answer = QMessageBox.question(
            self,
            "Regenerate pairing token",
            "This will disconnect the browser companion until you pair it again. Continue?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if answer != QMessageBox.StandardButton.Yes:
            return
        try:
            if self._browser_activity is not None:
                self._browser_activity.close_current()
            self._token = self._repository.rotate_browser_token()
            self.token_field.setText(self._token)
            if self._browser_bridge is not None:
                self._browser_bridge.set_token(self._token)
        except (OSError, RuntimeError, sqlite3.Error, TypeError, ValueError):
            self.status_label.setText("Could not replace the pairing token.")
        else:
            self.status_label.setText(
                "Pairing token regenerated. Connect the browser companion with the new token."
            )
            self.refresh_bridge_status()

    def _save_preference(self, key: str, checked: bool) -> None:
        try:
            self._repository.set_setting(key, checked)
        except (OSError, RuntimeError, sqlite3.Error, TypeError, ValueError, KeyError):
            self.status_label.setText("Could not save that preference. Please try again.")
        else:
            self.status_label.setText("Preference saved on this computer.")

    def _change_provider(self, provider: str) -> None:
        self.model_input.setText(CLOUD_MODELS[provider])
        self._save_cloud_config()

    def _save_cloud_config(self) -> None:
        try:
            self._repository.set_cloud_config(
                self.provider_choice.currentText(), self.model_input.text().strip()
            )
        except (OSError, RuntimeError, sqlite3.Error, ValueError):
            self.cloud_status.setText("Could not save the provider and model.")
            return
        self._update_cloud_status()

    def _update_cloud_status(self) -> None:
        provider = self.provider_choice.currentText()
        variable = {"Groq": "GROQ_API_KEY", "Gemini": "GEMINI_API_KEY"}[provider]
        if not self.cloud_ai_checkbox.isChecked():
            text = "Cloud classification is off."
        elif not provider_configured(provider):
            text = f"Cloud classification is waiting for {variable}."
        else:
            text = f"{provider} is configured. Requests run only with a current task."
        self.cloud_status.setText(text)
