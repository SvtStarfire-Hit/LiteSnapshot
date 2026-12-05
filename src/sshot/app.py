"""应用入口：托盘、热键、微信让位、截图会话。"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QObject, QTimer, QUrl, Qt, Signal
from PySide6.QtGui import QDesktopServices, QGuiApplication
from PySide6.QtWidgets import QApplication, QMessageBox, QSystemTrayIcon

from . import autostart
from .config import AppConfig, load_config, save_config
from .gate import CaptureGate, GateReason
from .hotkey import HotkeyListener
from .icons import app_icon
from .logging_setup import setup_logging
from .overlay import CaptureSession
from .paths import default_save_dir, ensure_dir
from .pin import PinWindow
from .process_watch import ProcessWatcher
from .settings import edit_config
from .single_instance import SingleInstance
from .theme import apply_theme
from .tray import ScreenshotTray
from .version import APP_ID, APP_NAME, APP_VERSION

log = logging.getLogger(__name__)


class _HotkeyBridge(QObject):
    """把低级键盘钩子线程的回调排队回 GUI 主线程。"""

    triggered = Signal()


class AppController(QObject):
    def __init__(self, app: QApplication, single: SingleInstance) -> None:
        super().__init__(app)
        self._app = app
        self._single = single
        self._config: AppConfig = load_config()
        self._gate = CaptureGate(
            user_enabled=self._config.capture_enabled,
            auto_yield=self._config.auto_yield,
        )
        self._session: CaptureSession | None = None
        self._pins: list[PinWindow] = []
        self._watcher: ProcessWatcher | None = None
        self._hotkey: HotkeyListener | None = None
        self._settings_open = False
        self._quitting = False
        self._last_saved: Path | None = None

        self._bridge = _HotkeyBridge(self)
        self._bridge.triggered.connect(
            self._trigger_from_hotkey, Qt.ConnectionType.QueuedConnection
        )
        self._tray = ScreenshotTray(self)
        self._tray.capture_requested.connect(self.manual_capture)
        self._tray.toggle_requested.connect(self.toggle_capture)
        self._tray.folder_requested.connect(self.open_save_folder)
        self._tray.settings_requested.connect(self.open_settings)
        self._tray.autostart_toggled.connect(self.toggle_autostart)
        self._tray.quit_requested.connect(self.quit)
        self._single.activated.connect(self.on_second_instance)

    # ------------------------------------------------------------------ 启动
    def start(self) -> None:
        self._watcher = ProcessWatcher(self._config.yield_processes, 500, self)
        self._watcher.changed.connect(self._on_process_changed)
        self._watcher.start()

        self._hotkey = HotkeyListener(
            on_trigger=self._bridge.triggered.emit,
            enabled=lambda: (
                not self._quitting
                and not self._settings_open
                and self._session is None
                and self._gate.effective_enabled
            ),
        )
        try:
            self._hotkey.start()
        except Exception as exc:
            log.exception("全局热键启动失败")
            QTimer.singleShot(
                500,
                lambda: self._tray.notify(
                    APP_NAME, f"全局热键不可用：{exc}\n可从托盘菜单手动截图。", 5000
                ),
            )

        first_run = self._config.first_run
        if first_run:
            self._config.first_run = False
            save_config(self._config)
            QTimer.singleShot(
                800,
                lambda: self._tray.notify(
                    APP_NAME,
                    "已启动。按 Alt+A 截图；微信运行时自动让出。",
                    4500,
                ),
            )
        self._refresh_ui()
        log.info("S截图已启动，配置=%s", self._config)

    # ------------------------------------------------------------------ 状态
    def _refresh_ui(self) -> None:
        self._tray.update_state(
            self._gate.reason,
            list(self._gate.foreign_processes),
            self._gate.user_enabled,
            autostart.is_enabled(),
        )

    def _trigger_from_hotkey(self) -> None:
        if self._quitting or self._session is not None:
            return
        if not self._gate.effective_enabled:
            return
        self._start_capture()

    def manual_capture(self) -> None:
        if self._quitting or self._session is not None:
            return
        if not self._gate.user_enabled:
            self._tray.notify(APP_NAME, "截图已暂停，请先在托盘菜单启用。", 2500)
            return
        # 手动点击是明确意图：即使用户让位给微信，也允许主动截图。
        self._start_capture()

    def _start_capture(self) -> None:
        session = CaptureSession(self._config)
        self._session = session
        session.finished.connect(lambda s=session: self._on_session_finished(s))
        session.message.connect(self._on_capture_message)
        session.pin_requested.connect(self._add_pin)
        session.saved.connect(self._on_saved)
        log.info("开始截图")
        if not session.start() and self._session is session:
            self._session = None

    def _on_session_finished(self, session: CaptureSession) -> None:
        if self._session is session:
            self._session = None
            log.info("截图结束")
            self._refresh_ui()

    def _on_capture_message(self, message: str) -> None:
        log.info("%s", message)
        self._tray.notify(APP_NAME, message, 1800)

    def _on_saved(self, path: str) -> None:
        self._last_saved = Path(path)
        log.info("已保存 %s", path)

    def _add_pin(self, image) -> None:
        log.info("贴图请求：%sx%s", image.width(), image.height())
        pin = PinWindow(image)
        self._pins.append(pin)
        pin.closed.connect(lambda p=pin: self._remove_pin(p))
        log.info("贴图窗口已创建：visible=%s geometry=%s", pin.isVisible(), pin.geometry())

    def _remove_pin(self, pin: PinWindow) -> None:
        if pin in self._pins:
            self._pins.remove(pin)

    # ------------------------------------------------------------------ 微信让位
    def _on_process_changed(self, running: bool, names: list[str]) -> None:
        previous = self._gate.reason
        self._gate.set_foreign(running, names)
        self._refresh_ui()
        if not self._config.notify_on_yield:
            return
        current = self._gate.reason
        if (
            running
            and self._gate.auto_yield
            and self._gate.user_enabled
            and previous is not GateReason.YIELDED
            and current is GateReason.YIELDED
        ):
            label = " / ".join(names) or "微信"
            self._tray.notify(
                "已让出 Alt+A",
                f"检测到 {label} 运行，截图热键已放行；托盘保持运行。",
                3500,
            )
        elif (
            not running
            and previous is GateReason.YIELDED
            and current is GateReason.ACTIVE
        ):
            self._tray.notify("截图已恢复", "微信已退出，Alt+A 恢复给 S截图。", 3000)

    # ------------------------------------------------------------------ 托盘动作
    def toggle_capture(self) -> None:
        if self._session is not None:
            self._session.finish()
        enabled = not self._gate.user_enabled
        self._gate.set_user_enabled(enabled)
        self._config.capture_enabled = enabled
        save_config(self._config)
        self._refresh_ui()
        if enabled and self._gate.reason is GateReason.YIELDED:
            self._tray.notify(
                APP_NAME, "截图已启用，但检测到微信运行，Alt+A 仍让出。", 3000
            )
        else:
            self._tray.notify(
                APP_NAME,
                "截图已启用，Alt+A 可用。" if enabled else "截图已暂停，Alt+A 放行。",
                2500,
            )

    def open_settings(self) -> None:
        if self._settings_open:
            return
        self._settings_open = True
        try:
            updated = edit_config(self._config)
        finally:
            self._settings_open = False
        if updated is None:
            return
        previous = self._gate.reason
        self._config = updated
        save_config(self._config)
        self._gate.set_user_enabled(updated.capture_enabled)
        self._gate.set_auto_yield(updated.auto_yield)
        if self._watcher is not None:
            self._watcher.set_names(updated.yield_processes)
        self._refresh_ui()
        if previous is not self._gate.reason and self._gate.reason is GateReason.YIELDED:
            self._tray.notify(APP_NAME, "已按新设置让出 Alt+A。", 2500)
        log.info("配置已更新：%s", self._config)

    def toggle_autostart(self, checked: bool) -> None:
        if autostart.set_enabled(checked):
            self._tray.notify(
                APP_NAME,
                "已设置开机自启。" if checked else "已取消开机自启。",
                2200,
            )
        else:
            self._tray.notify(APP_NAME, "开机自启设置失败，请查看日志。", 3000)
            log.error("开机自启设置失败")
        self._refresh_ui()

    def open_save_folder(self) -> None:
        folder = Path(self._config.save_dir).expanduser()
        try:
            ensure_dir(folder)
        except OSError:
            folder = ensure_dir(default_save_dir())
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))

    def on_second_instance(self) -> None:
        if self._session is not None:
            return
        if self._gate.user_enabled:
            self._tray.notify(APP_NAME, "S截图已在运行，正在打开截图…", 1800)
            QTimer.singleShot(120, self.manual_capture)
        else:
            self._tray.notify(APP_NAME, "S截图已在运行（截图当前暂停）。", 2500)

    # ------------------------------------------------------------------ 退出
    def shutdown(self) -> None:
        self._quitting = True
        if self._hotkey is not None:
            self._hotkey.stop()
            self._hotkey = None
        if self._watcher is not None:
            self._watcher.stop()
            self._watcher = None
        self._single.close()

    def quit(self) -> None:
        if self._quitting:
            return
        self._quitting = True
        if self._session is not None:
            self._session.finish()
            self._session = None
        for pin in list(self._pins):
            pin.close()
        self._pins.clear()
        self.shutdown()
        self._tray.hide()
        self._app.quit()


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="SShot",
        description="S截图：Alt+A 全局截图，微信运行时自动让出。",
    )
    parser.add_argument("--version", action="store_true", help="显示版本并退出")
    parser.add_argument("--debug", action="store_true", help="输出调试日志")
    parser.add_argument("--capture", action="store_true", help="启动后立即打开截图")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = _parse_args(argv)
    if args.version:
        print(f"{APP_NAME} {APP_VERSION}")
        return 0

    app = QApplication([sys.argv[0]])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setOrganizationName("SShot")
    app.setApplicationVersion(APP_VERSION)
    app.setQuitOnLastWindowClosed(False)
    app.setWindowIcon(app_icon())
    apply_theme(app)
    log_file = setup_logging(args.debug)
    log.info("启动 %s %s，日志=%s", APP_NAME, APP_VERSION, log_file)

    single = SingleInstance(APP_ID, app)
    try:
        if not single.acquire():
            log.info("已有实例在运行，唤醒后退出")
            return 0
    except Exception:
        log.exception("单实例初始化失败")
        return 1

    if not QSystemTrayIcon.isSystemTrayAvailable():
        QMessageBox.critical(
            None, APP_NAME, "未检测到系统托盘，S截图需要系统托盘才能运行。"
        )
        return 1

    try:
        controller = AppController(app, single)
        controller.start()
    except Exception:
        log.exception("应用启动失败")
        QMessageBox.critical(None, APP_NAME, "S截图启动失败，请查看日志。")
        return 1

    app.aboutToQuit.connect(controller.shutdown)
    if args.capture:
        QTimer.singleShot(350, controller.manual_capture)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
