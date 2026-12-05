"""设置对话框。"""

from __future__ import annotations

import dataclasses
import re
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .config import AppConfig
from .process_watch import normalize_process_names


class SettingsDialog(QDialog):
    def __init__(self, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._config = dataclasses.replace(config, yield_processes=list(config.yield_processes))
        self.setWindowTitle("S截图设置")
        self.setModal(True)
        self.setMinimumWidth(540)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)

        title = QLabel("S截图")
        title.setStyleSheet("font-size: 18px; font-weight: 600;")
        root.addWidget(title)
        subtitle = QLabel("全局快捷键 Alt+A  ·  修改后立即生效")
        subtitle.setStyleSheet("color: #9A9BA4;")
        root.addWidget(subtitle)

        behavior = QGroupBox("截图行为")
        form = QFormLayout(behavior)
        form.setContentsMargins(12, 16, 12, 12)
        form.setSpacing(9)
        self._enabled = QCheckBox("启用截图（Alt+A）")
        self._enabled.setChecked(config.capture_enabled)
        form.addRow(self._enabled)

        self._auto_yield = QCheckBox("检测到微信运行时，自动让出 Alt+A（截图工具不退出）")
        self._auto_yield.setChecked(config.auto_yield)
        self._auto_yield.toggled.connect(self._sync_process_enabled)
        form.addRow(self._auto_yield)

        self._processes = QLineEdit(", ".join(config.yield_processes))
        self._processes.setPlaceholderText("WeChat.exe, Weixin.exe")
        form.addRow("让出对象", self._processes)

        self._magnifier = QCheckBox("拖动选择时显示放大镜与颜色值")
        self._magnifier.setChecked(config.show_magnifier)
        form.addRow(self._magnifier)

        self._notify = QCheckBox("微信让出 / 恢复时显示托盘通知")
        self._notify.setChecked(config.notify_on_yield)
        form.addRow(self._notify)

        self._sound = QCheckBox("复制或保存成功时播放提示音")
        self._sound.setChecked(config.play_sound)
        form.addRow(self._sound)
        root.addWidget(behavior)

        output = QGroupBox("保存")
        output_layout = QFormLayout(output)
        output_layout.setContentsMargins(12, 16, 12, 12)
        output_layout.setSpacing(9)
        path_row = QHBoxLayout()
        path_row.setSpacing(6)
        self._save_dir = QLineEdit(config.save_dir)
        path_row.addWidget(self._save_dir, 1)
        browse = QPushButton("浏览…")
        browse.clicked.connect(self._browse)
        path_row.addWidget(browse)
        output_layout.addRow("默认目录", path_row)
        self._autostart_hint = QLabel("开机自启可在托盘菜单中切换。")
        self._autostart_hint.setStyleSheet("color: #8E8F98;")
        output_layout.addRow(self._autostart_hint)
        root.addWidget(output)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Save | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.button(QDialogButtonBox.StandardButton.Save).setText("保存")
        buttons.button(QDialogButtonBox.StandardButton.Cancel).setText("取消")
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

        self._sync_process_enabled(self._auto_yield.isChecked())

    def _sync_process_enabled(self, enabled: bool) -> None:
        self._processes.setEnabled(enabled)

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(
            self,
            "选择截图保存目录",
            str(Path(self._save_dir.text()).expanduser()),
        )
        if folder:
            self._save_dir.setText(folder)

    def _accept(self) -> None:
        self._config.capture_enabled = self._enabled.isChecked()
        self._config.auto_yield = self._auto_yield.isChecked()
        parts = re.split(r"[,，;；\s]+", self._processes.text().strip())
        self._config.yield_processes = normalize_process_names(parts)
        self._config.show_magnifier = self._magnifier.isChecked()
        self._config.notify_on_yield = self._notify.isChecked()
        self._config.play_sound = self._sound.isChecked()
        save_dir = self._save_dir.text().strip()
        if save_dir:
            self._config.save_dir = save_dir
        self.accept()

    def config(self) -> AppConfig:
        return self._config


def edit_config(config: AppConfig, parent: QWidget | None = None) -> AppConfig | None:
    dialog = SettingsDialog(config, parent)
    if dialog.exec() == QDialog.DialogCode.Accepted:
        return dialog.config()
    return None
