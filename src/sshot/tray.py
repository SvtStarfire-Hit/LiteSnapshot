"""系统托盘入口与状态展示。"""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QMenu, QSystemTrayIcon

from .gate import GateReason
from .icons import state_icon
from .version import APP_NAME, APP_VERSION


class ScreenshotTray(QSystemTrayIcon):
    capture_requested = Signal()
    toggle_requested = Signal()
    folder_requested = Signal()
    settings_requested = Signal()
    autostart_toggled = Signal(bool)
    quit_requested = Signal()

    def __init__(self, parent: QObject | None = None) -> None:
        super().__init__(state_icon(GateReason.ACTIVE), parent)
        self._reason = GateReason.ACTIVE
        self._foreign: list[str] = []
        self._user_enabled = True
        self._warning = ""

        self.menu = QMenu()
        self.menu.setStyleSheet(
            "QMenu { background: #202127; color: #F0F0F2; border: 1px solid #3A3B42;"
            " padding: 6px; } QMenu::item { padding: 7px 28px 7px 12px; border-radius: 5px; }"
            " QMenu::item:selected { background: #2F69D8; }"
            " QMenu::item:disabled { color: #80818A; }"
            " QMenu::separator { height: 1px; background: #3A3B42; margin: 5px 8px; }"
        )
        title = self.menu.addAction(f"{APP_NAME}  {APP_VERSION}")
        title.setEnabled(False)
        self._status = self.menu.addAction("正在启动…")
        self._status.setEnabled(False)
        self.menu.addSeparator()

        self._capture = self.menu.addAction("立即截图        Alt+A")
        self._capture.triggered.connect(lambda checked=False: self.capture_requested.emit())
        self._toggle = self.menu.addAction("暂停截图")
        self._toggle.triggered.connect(lambda checked=False: self.toggle_requested.emit())
        self._folder = self.menu.addAction("打开截图文件夹")
        self._folder.triggered.connect(lambda checked=False: self.folder_requested.emit())
        self.menu.addSeparator()
        self._settings = self.menu.addAction("设置…")
        self._settings.triggered.connect(lambda checked=False: self.settings_requested.emit())
        self._autostart = self.menu.addAction("开机自启")
        self._autostart.setCheckable(True)
        self._autostart.toggled.connect(self._on_autostart_toggled)
        self.menu.addSeparator()
        self._quit = self.menu.addAction("退出")
        self._quit.triggered.connect(lambda checked=False: self.quit_requested.emit())

        self.setContextMenu(self.menu)
        self.setToolTip(f"{APP_NAME} · Alt+A 截图")
        self.activated.connect(self._on_activated)
        self.show()

    def _on_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        if reason == QSystemTrayIcon.ActivationReason.DoubleClick:
            self.capture_requested.emit()

    def _on_autostart_toggled(self, checked: bool) -> None:
        self.autostart_toggled.emit(checked)

    def set_autostart_checked(self, checked: bool) -> None:
        self._autostart.blockSignals(True)
        self._autostart.setChecked(checked)
        self._autostart.blockSignals(False)

    def update_state(
        self,
        reason: GateReason,
        foreign: list[str],
        user_enabled: bool,
        autostart_enabled: bool,
    ) -> None:
        self._reason = reason
        self._foreign = list(foreign)
        self._user_enabled = user_enabled
        self.setIcon(state_icon(reason))
        self._capture.setEnabled(user_enabled)
        self._toggle.setText("暂停截图" if user_enabled else "启用截图")
        self.set_autostart_checked(autostart_enabled)
        self._apply_status()

    def set_warning(self, message: str) -> None:
        """在托盘状态中显示一条低干扰警告；空字符串表示清除。"""
        self._warning = message.strip()
        self._apply_status()

    def _apply_status(self) -> None:
        reason = self._reason
        foreign = self._foreign
        if reason is GateReason.ACTIVE:
            status = "已启用 · Alt+A 截图"
            tip = f"{APP_NAME} · 已启用（Alt+A）"
        elif reason is GateReason.USER_PAUSED:
            status = "已暂停 · Alt+A 放行给其他程序"
            tip = f"{APP_NAME} · 已暂停"
        else:
            names = " / ".join(foreign) if foreign else "微信"
            status = f"已让出 Alt+A · 检测到 {names}"
            tip = f"{APP_NAME} · 已让出（{names} 运行中）"

        if self._warning:
            status = f"{status} · {self._warning}"
            tip = f"{tip} · {self._warning}"
        self._status.setText(status)
        self.setToolTip(tip)
