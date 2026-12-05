"""贴图：把截图钉在屏幕最上层。"""

from __future__ import annotations

import time
from pathlib import Path

from PySide6.QtCore import QPoint, QRect, QSize, Qt, Signal
from PySide6.QtGui import QColor, QCursor, QGuiApplication, QImage, QMouseEvent, QPainter, QPen, QScreen
from PySide6.QtWidgets import QFileDialog, QMenu, QWidget

from .paths import default_save_dir, ensure_dir


class PinWindow(QWidget):
    closed = Signal()

    def __init__(self, image: QImage, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._image = image
        self._drag_offset: QPoint | None = None
        self._closed_emitted = False
        self._screen = QGuiApplication.screenAt(QCursor.pos()) or QGuiApplication.primaryScreen()
        dpr = self._screen.devicePixelRatio() if self._screen is not None else 1.0
        width = max(40, int(round(image.width() / max(0.1, dpr))))
        height = max(40, int(round(image.height() / max(0.1, dpr))))
        self._initial_size = QSize(width, height)
        self._max_size = QSize(max(80, width * 4), max(80, height * 4))

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setToolTip("拖动移动 · 滚轮缩放 · 双击关闭 · 右键菜单")
        self.setCursor(Qt.CursorShape.SizeAllCursor)
        self.resize(self._fit_size(QSize(width, height)))
        self._move_near_cursor()
        self.show()
        self.raise_()

    def _fit_size(self, size: QSize) -> QSize:
        if self._screen is None:
            return size
        available = self._screen.availableGeometry()
        max_w = int(available.width() * 0.95)
        max_h = int(available.height() * 0.95)
        ratio = min(1.0, max_w / max(1, size.width()), max_h / max(1, size.height()))
        return QSize(max(40, int(size.width() * ratio)), max(40, int(size.height() * ratio)))

    def _move_near_cursor(self) -> None:
        if self._screen is None:
            return
        available = self._screen.availableGeometry()
        cursor = QCursor.pos()
        x = cursor.x() + 18
        y = cursor.y() + 18
        x = min(max(x, available.left() + 8), max(available.left() + 8, available.right() - self.width() - 8))
        y = min(max(y, available.top() + 8), max(available.top() + 8, available.bottom() - self.height() - 8))
        self.move(x, y)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)
        inner = self.rect().adjusted(1, 1, -1, -1)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(0, 0, 0, 80))
        painter.drawRoundedRect(inner, 3, 3)
        painter.drawImage(inner, self._image)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor("#36D399"), 1.4))
        painter.drawRoundedRect(self.rect().adjusted(0.7, 0.7, -0.7, -0.7), 3, 3)
        painter.end()

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            self.setCursor(Qt.CursorShape.ClosedHandCursor)
        elif event.button() == Qt.MouseButton.RightButton:
            self._show_menu(event.globalPosition().toPoint())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._drag_offset is not None:
            self.move(event.globalPosition().toPoint() - self._drag_offset)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            self.setCursor(Qt.CursorShape.SizeAllCursor)

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton:
            self.close()

    def wheelEvent(self, event) -> None:
        delta = event.angleDelta().y()
        if delta == 0:
            return
        factor = 1.1 if delta > 0 else 1 / 1.1
        max_size = self._max_size
        new_w = max(40, min(max_size.width(), int(self.width() * factor)))
        new_h = max(40, min(max_size.height(), int(self.height() * factor)))
        if new_w == self.width() and new_h == self.height():
            return
        center = self.frameGeometry().center()
        self.resize(new_w, new_h)
        self.move(center.x() - new_w // 2, center.y() - new_h // 2)

    def keyPressEvent(self, event) -> None:  # type: ignore[override]
        if event.key() == Qt.Key.Key_Escape:
            self.close()
            return
        if event.key() == Qt.Key.Key_C and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._copy()
            return
        if event.key() == Qt.Key.Key_S and event.modifiers() & Qt.KeyboardModifier.ControlModifier:
            self._save()
            return
        super().keyPressEvent(event)

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #202127; color: #F0F0F2; border: 1px solid #3A3B42;"
            " padding: 5px; } QMenu::item { padding: 6px 24px 6px 12px; border-radius: 4px; }"
            " QMenu::item:selected { background: #2F69D8; }"
        )
        copy_action = menu.addAction("复制图片        Ctrl+C")
        save_action = menu.addAction("保存图片        Ctrl+S")
        menu.addSeparator()
        close_action = menu.addAction("关闭贴图        Esc")
        chosen = menu.exec(global_pos)
        if chosen is copy_action:
            self._copy()
        elif chosen is save_action:
            self._save()
        elif chosen is close_action:
            self.close()

    def _copy(self) -> None:
        QGuiApplication.clipboard().setImage(self._image)

    def _save(self) -> None:
        folder = ensure_dir(default_save_dir())
        name = time.strftime("S贴图_%Y%m%d_%H%M%S.png")
        path, _ = QFileDialog.getSaveFileName(
            self,
            "保存贴图",
            str(folder / name),
            "PNG 图片 (*.png);;JPEG 图片 (*.jpg *.jpeg);;所有文件 (*.*)",
        )
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".png")
        self._image.save(str(target))

    def closeEvent(self, event) -> None:  # type: ignore[override]
        if not self._closed_emitted:
            self._closed_emitted = True
            self.closed.emit()
        super().closeEvent(event)
