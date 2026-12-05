"""全屏截图遮罩、选择框、标注预览与导出。"""

from __future__ import annotations

import logging
import time
from pathlib import Path

from PySide6.QtCore import QPoint, QPointF, QRect, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QGuiApplication,
    QImage,
    QKeyEvent,
    QMouseEvent,
    QPainter,
    QPen,
    QPixmap,
    QWheelEvent,
)
from PySide6.QtWidgets import QApplication, QFileDialog, QLineEdit, QMenu, QWidget

from .annotations import (
    RED,
    TOOL_SHORTCUTS,
    Annotation,
    AnnotationLayer,
    Tool,
    pixelate_image,
    render_annotations,
)
from .capture import ScreenShot, capture_all_screens
from .config import AppConfig
from .geometry import (
    HANDLES,
    MIN_SELECTION,
    clamp_rect,
    cursor_for_handle,
    hit_test_handle,
    move_rect,
    normalized_rect,
    resize_rect,
    size_badge_position,
    toolbar_position,
)
from .toolbar import CaptureToolbar

log = logging.getLogger(__name__)

_MAGNIFIER_SIZE = 150
_SAMPLE_PIXELS = 9


class _TextEditor(QLineEdit):
    cancelled = Signal()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() == Qt.Key.Key_Escape:
            self.cancelled.emit()
            return
        super().keyPressEvent(event)


class CaptureOverlay(QWidget):
    activated = Signal()
    selection_changed = Signal(object)  # QRect or None
    state_changed = Signal(bool, bool)  # undo, redo
    tool_changed = Signal(object)
    copy_requested = Signal(object)
    save_requested = Signal(object)
    pin_requested = Signal(object)
    cancel_requested = Signal()

    def __init__(self, shot: ScreenShot, config: AppConfig, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._shot = shot
        self._config = config
        self._canvas = QRect(0, 0, shot.geometry.width(), shot.geometry.height())
        self._selection = QRect()
        self._selecting = False
        self._select_anchor = QPoint()
        self._drag_handle: str | None = None
        self._drag_origin = QPoint()
        self._drag_rect = QRect()
        self._moving = False
        self._draft: Annotation | None = None
        self._layer = AnnotationLayer()
        self._active_tool: Tool | None = None
        self._hover = QPoint(-1, -1)
        self._magnifier = False
        self._text_edit: _TextEditor | None = None
        self._text_annotation: Annotation | None = None
        self._last_toolbar_rect = QRect()

        self.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose, False)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.CrossCursor)
        self.setGeometry(shot.geometry)
        self.show()

    # ------------------------------------------------------------------ 状态
    @property
    def selection(self) -> QRect:
        return QRect(self._selection)

    @property
    def active_tool(self) -> Tool | None:
        return self._active_tool

    @property
    def can_undo(self) -> bool:
        return self._layer.can_undo

    @property
    def can_redo(self) -> bool:
        return self._layer.can_redo

    @property
    def selecting(self) -> bool:
        return self._selecting

    def has_selection(self) -> bool:
        return self._valid_selection(self._selection)

    def _valid_selection(self, rect: QRect) -> bool:
        return rect.width() >= MIN_SELECTION and rect.height() >= MIN_SELECTION

    def _emit_selection(self) -> None:
        rect = QRect(self._selection) if self.has_selection() else QRect()
        self.selection_changed.emit(rect)

    def _emit_state(self) -> None:
        self.state_changed.emit(self._layer.can_undo, self._layer.can_redo)

    def set_tool(self, tool: Tool | None) -> None:
        self._active_tool = tool
        self.tool_changed.emit(tool)
        self._update_cursor(self._hover)
        self.update()

    def undo(self) -> None:
        if self._text_edit is not None:
            self._finish_text(False)
        if self._layer.undo():
            self._emit_state()
            self.update()

    def redo(self) -> None:
        if self._layer.redo():
            self._emit_state()
            self.update()

    # ------------------------------------------------------------------ 导出
    def export_image(self) -> QImage | None:
        if not self.has_selection():
            return None
        rect = self._selection.intersected(self._canvas)
        cropped = self._shot.crop_logical(rect)
        if cropped.isNull():
            return None
        output = QImage(cropped.size(), QImage.Format.Format_ARGB32_Premultiplied)
        output.fill(Qt.GlobalColor.transparent)
        painter = QPainter(output)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.drawImage(0, 0, cropped)
        painter.scale(self._shot.scale_x, self._shot.scale_y)
        logical = (max(1, rect.width()), max(1, rect.height()))
        pixelated = None
        if any(item.tool is Tool.MOSAIC for item in self._layer.items):
            pixelated = pixelate_image(cropped)
        render_annotations(painter, self._layer.items, cropped, pixelated, logical)
        painter.end()
        return output

    def copy_selection(self) -> None:
        image = self.export_image()
        if image is not None:
            self.copy_requested.emit(image)

    def save_selection(self) -> None:
        image = self.export_image()
        if image is not None:
            self.save_requested.emit(image)

    def pin_selection(self) -> None:
        image = self.export_image()
        log.info("pin_selection: image=%s", None if image is None else f"{image.width()}x{image.height()}")
        if image is not None:
            self.pin_requested.emit(image)

    def cancel(self) -> None:
        self.cancel_requested.emit()

    def toolbar_local_rect(self, toolbar_size: QSize) -> QRect:
        if not self.has_selection():
            return QRect()
        pos = toolbar_position(self._selection, self._canvas, toolbar_size)
        return QRect(pos, toolbar_size)

    # ------------------------------------------------------------------ 事件
    def enterEvent(self, event) -> None:  # type: ignore[override]
        self.activated.emit()
        super().enterEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.RightButton:
            if self._text_edit is not None:
                self._finish_text(True)
            self._show_context_menu(event.globalPosition().toPoint())
            return
        if event.button() != Qt.MouseButton.LeftButton:
            return
        self.activated.emit()
        self.setFocus(Qt.FocusReason.MouseFocusReason)
        pos = event.position().toPoint()
        if self._text_edit is not None:
            self._finish_text(True)

        if not self.has_selection():
            self._begin_selection(pos)
            return

        handle = hit_test_handle(self._selection, pos)
        if handle is not None:
            self._drag_handle = handle
            self._drag_rect = QRect(self._selection)
            self._drag_origin = pos
            self._update_cursor(pos)
            return

        if self._selection.contains(pos) and self._active_tool is None:
            self._moving = True
            self._drag_rect = QRect(self._selection)
            self._drag_origin = pos
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return

        if self._selection.contains(pos) and self._active_tool is Tool.TEXT:
            self._begin_text(pos)
            return

        if self._selection.contains(pos) and self._active_tool is not None:
            self._begin_annotation(pos)
            return

        # 在选区外点击：重新选择，旧标注随旧选区丢弃
        self._begin_selection(pos)

    def _begin_selection(self, pos: QPoint) -> None:
        pos = self._clamp_point(pos)
        self._select_anchor = pos
        self._selection = QRect(pos, QSize(1, 1))
        self._selecting = True
        self._magnifier = self._config.show_magnifier
        self._clear_editing()
        self._layer.clear()
        self._emit_state()
        self._emit_selection()
        self._update_cursor(pos)
        self.update()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        pos = event.position().toPoint()
        self._hover = pos
        if self._selecting:
            self._selection = normalized_rect(self._select_anchor, self._clamp_point(pos))
            self._emit_selection()
            self._update_cursor(pos)
            self.update()
            return
        if self._drag_handle is not None:
            self._selection = clamp_rect(
                resize_rect(self._drag_rect, self._drag_handle, self._clamp_point(pos)),
                self._canvas,
            )
            self._emit_selection()
            self._update_cursor(pos)
            self.update()
            return
        if self._moving:
            delta = pos - self._drag_origin
            self._selection = move_rect(self._drag_rect, delta, self._canvas)
            self._emit_selection()
            self.update()
            return
        if self._draft is not None:
            self._extend_annotation(pos)
            self.update()
            return
        self._update_cursor(pos)
        self.update()

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            return
        pos = event.position().toPoint()
        if self._selecting:
            self._selecting = False
            self._magnifier = False
            if not self.has_selection():
                self._selection = QRect()
            self._emit_selection()
            self._update_cursor(pos)
            self.update()
            return
        if self._drag_handle is not None:
            self._drag_handle = None
            self._update_cursor(pos)
            self.update()
            return
        if self._moving:
            self._moving = False
            self._update_cursor(pos)
            self.update()
            return
        if self._draft is not None:
            self._commit_annotation()
            self.update()

    def mouseDoubleClickEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and self.has_selection():
            if self._selection.contains(event.position().toPoint()):
                self.copy_selection()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        key = event.key()
        modifiers = event.modifiers()
        ctrl = bool(modifiers & Qt.KeyboardModifier.ControlModifier)
        shift = bool(modifiers & Qt.KeyboardModifier.ShiftModifier)

        if key == Qt.Key.Key_Escape:
            self.cancel()
            return
        if ctrl and key == Qt.Key.Key_C:
            self.copy_selection()
            return
        if ctrl and key == Qt.Key.Key_S:
            self.save_selection()
            return
        if ctrl and key == Qt.Key.Key_P:
            self.pin_selection()
            return
        if ctrl and key == Qt.Key.Key_Z:
            if shift:
                self.redo()
            else:
                self.undo()
            return
        if ctrl and key == Qt.Key.Key_Y:
            self.redo()
            return
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            self.copy_selection()
            return
        if key == Qt.Key.Key_Delete or key == Qt.Key.Key_Backspace:
            self._layer.clear()
            self._emit_state()
            self.update()
            return
        if key == Qt.Key.Key_V:
            self.set_tool(None)
            return
        if key in (Qt.Key.Key_Left, Qt.Key.Key_Right, Qt.Key.Key_Up, Qt.Key.Key_Down):
            if self.has_selection():
                step = 10 if shift else 1
                dx = -step if key == Qt.Key.Key_Left else step if key == Qt.Key.Key_Right else 0
                dy = -step if key == Qt.Key.Key_Up else step if key == Qt.Key.Key_Down else 0
                self._selection = move_rect(self._selection, QPoint(dx, dy), self._canvas)
                self._emit_selection()
                self.update()
            return
        text = event.text().upper()
        if text in TOOL_SHORTCUTS:
            self.set_tool(TOOL_SHORTCUTS[text])
            self.update()
            return
        super().keyPressEvent(event)

    # ------------------------------------------------------------------ 标注
    def _begin_annotation(self, pos: QPoint) -> None:
        if self._active_tool is None:
            return
        local = QPointF(pos - self._selection.topLeft())
        self._draft = Annotation(
            tool=self._active_tool,
            points=[local],
            color=QColor(RED),
            width=3.0 if self._active_tool in (Tool.PEN, Tool.HIGHLIGHT, Tool.MOSAIC) else 2.5,
        )
        if self._active_tool in (Tool.RECT, Tool.ELLIPSE, Tool.ARROW):
            self._draft.points.append(local)
        self.update()

    def _extend_annotation(self, pos: QPoint) -> None:
        if self._draft is None:
            return
        if not self._selection.contains(pos):
            pos = QPoint(
                min(max(pos.x(), self._selection.left()), self._selection.right()),
                min(max(pos.y(), self._selection.top()), self._selection.bottom()),
            )
        local = QPointF(pos - self._selection.topLeft())
        if self._draft.tool in (Tool.RECT, Tool.ELLIPSE, Tool.ARROW):
            self._draft.points = [self._draft.points[0], local]
        else:
            self._draft.points.append(local)

    def _commit_annotation(self) -> None:
        draft = self._draft
        self._draft = None
        if draft is None:
            return
        if len(draft.points) >= 2:
            first, last = draft.points[0], draft.points[-1]
            if abs(first.x() - last.x()) + abs(first.y() - last.y()) < 2.0:
                return
            self._layer.add(draft)
            self._emit_state()

    def _begin_text(self, pos: QPoint) -> None:
        self._finish_text(True)
        local = QPointF(pos - self._selection.topLeft())
        self._text_annotation = Annotation(
            tool=Tool.TEXT,
            points=[local],
            color=QColor(RED),
            width=1.0,
            font_size=18,
        )
        edit = _TextEditor(self)
        edit.setStyleSheet(
            "QLineEdit { background: rgba(20,20,24,220); color: #FFFFFF;"
            " border: 1px solid #FF453A; border-radius: 3px; padding: 2px 5px; }"
        )
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(18)
        edit.setFont(font)
        width = min(260, max(140, self._selection.width() - (pos.x() - self._selection.left()) - 6))
        x = min(pos.x(), self._selection.right() - width + 1)
        y = min(max(pos.y() - 2, self._selection.top()), self._selection.bottom() - 26)
        edit.setGeometry(x, y, max(80, width), 28)
        edit.returnPressed.connect(lambda: self._finish_text(True))
        edit.editingFinished.connect(lambda: self._finish_text(True))
        edit.cancelled.connect(lambda: self._finish_text(False))
        self._text_edit = edit
        edit.show()
        edit.raise_()
        edit.setFocus(Qt.FocusReason.MouseFocusReason)

    def _finish_text(self, commit: bool) -> None:
        edit = self._text_edit
        annotation = self._text_annotation
        self._text_edit = None
        self._text_annotation = None
        if edit is None:
            return
        text = edit.text().strip()
        edit.hide()
        edit.deleteLater()
        if commit and annotation is not None and text:
            annotation.text = text
            self._layer.add(annotation)
            self._emit_state()
        self.setFocus(Qt.FocusReason.OtherFocusReason)
        self.update()

    def _clear_editing(self) -> None:
        if self._text_edit is not None:
            self._finish_text(False)

    # ------------------------------------------------------------------ 绘制
    def paintEvent(self, event) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)

        # 全屏截图打底，再压暗；选区重新画亮
        painter.drawPixmap(QRect(0, 0, self.width(), self.height()), self._shot.pixmap)
        painter.fillRect(self.rect(), QColor(0, 0, 0, 125))
        if self.has_selection():
            self._paint_selection(painter)
            self._paint_annotations(painter)
        else:
            self._paint_empty_hint(painter)
            if self._hover.x() >= 0:
                self._paint_crosshair(painter)

        if self.has_selection():
            self._paint_border_handles(painter)
            self._paint_size_badge(painter)
        if self._magnifier and (self._selecting or self._drag_handle is not None):
            self._paint_magnifier(painter)
        painter.end()

    def _paint_selection(self, painter: QPainter) -> None:
        sel = self._selection
        source = QRectF(
            sel.x() * self._shot.scale_x,
            sel.y() * self._shot.scale_y,
            max(1.0, sel.width() * self._shot.scale_x),
            max(1.0, sel.height() * self._shot.scale_y),
        )
        painter.drawPixmap(QRectF(sel), self._shot.pixmap, source)

    def _paint_annotations(self, painter: QPainter) -> None:
        if not self.has_selection():
            return
        sel = self._selection
        cropped = self._shot.crop_logical(sel)
        if cropped.isNull():
            return
        items = list(self._layer.items)
        if self._draft is not None:
            items = items + [self._draft]
        pixelated = None
        if any(item.tool is Tool.MOSAIC for item in items):
            pixelated = pixelate_image(cropped)
        painter.save()
        painter.setClipRect(QRectF(sel))
        painter.translate(sel.topLeft())
        render_annotations(
            painter,
            items,
            cropped,
            pixelated,
            (max(1, sel.width()), max(1, sel.height())),
        )
        painter.restore()

    def _paint_border_handles(self, painter: QPainter) -> None:
        sel = self._selection
        border = QColor("#36D399")
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(border, 1.6))
        painter.drawRect(QRectF(sel).adjusted(0.5, 0.5, -0.5, -0.5))
        if self._selecting or self._drag_handle is not None or self._moving:
            return
        painter.setBrush(QColor("#FFFFFF"))
        painter.setPen(QPen(border, 1.2))
        half = 4
        points = self._handle_points(sel)
        for point in points:
            painter.drawRect(QRectF(point.x() - half, point.y() - half, half * 2, half * 2))

    def _handle_points(self, rect: QRect) -> list[QPoint]:
        left, right = rect.left(), rect.right()
        top, bottom = rect.top(), rect.bottom()
        cx, cy = rect.center().x(), rect.center().y()
        return [
            QPoint(left, top),
            QPoint(cx, top),
            QPoint(right, top),
            QPoint(right, cy),
            QPoint(right, bottom),
            QPoint(cx, bottom),
            QPoint(left, bottom),
            QPoint(left, cy),
        ]

    def _paint_size_badge(self, painter: QPainter) -> None:
        if not self.has_selection():
            return
        text = f"{self._selection.width()} × {self._selection.height()}"
        font = QFont("Segoe UI")
        font.setPixelSize(12)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        size = QSize(metrics.horizontalAdvance(text) + 16, 24)
        pos = size_badge_position(self._selection, self._canvas, size)
        rect = QRect(pos, size)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(20, 21, 26, 225))
        painter.drawRoundedRect(QRectF(rect), 5, 5)
        painter.setPen(QColor("#F2F2F4"))
        painter.drawText(QRectF(rect), Qt.AlignmentFlag.AlignCenter, text)

    def _paint_crosshair(self, painter: QPainter) -> None:
        pen = QPen(QColor(255, 255, 255, 95), 1, Qt.PenStyle.DashLine)
        painter.setPen(pen)
        x, y = self._hover.x(), self._hover.y()
        painter.drawLine(QPoint(0, y), QPoint(self.width(), y))
        painter.drawLine(QPoint(x, 0), QPoint(x, self.height()))

    def _paint_empty_hint(self, painter: QPainter) -> None:
        text = "拖动鼠标选择区域    ·    Esc 取消    ·    右键更多"
        font = QFont("Microsoft YaHei UI")
        font.setPixelSize(14)
        painter.setFont(font)
        metrics = QFontMetrics(font)
        width = metrics.horizontalAdvance(text) + 32
        rect = QRect((self.width() - width) // 2, 34, width, 34)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(20, 21, 26, 205))
        painter.drawRoundedRect(QRectF(rect), 8, 8)
        painter.setPen(QColor("#E8E8EC"))
        painter.drawText(QRectF(rect), Qt.AlignmentFlag.AlignCenter, text)

    def _paint_magnifier(self, painter: QPainter) -> None:
        cursor = self._hover
        panel = 172
        inner = _MAGNIFIER_SIZE
        x = cursor.x() + 24
        y = cursor.y() + 24
        if x + panel > self.width() - 8:
            x = cursor.x() - panel - 24
        if y + panel + 28 > self.height() - 8:
            y = cursor.y() - panel - 28 - 24
        x = max(8, x)
        y = max(8, y)
        bg = QRect(x, y, panel, panel + 28)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(QColor(18, 19, 23, 235))
        painter.drawRoundedRect(QRectF(bg), 8, 8)

        image = self._shot.pixmap.toImage()
        cx = int(round(cursor.x() * self._shot.scale_x))
        cy = int(round(cursor.y() * self._shot.scale_y))
        half = _SAMPLE_PIXELS // 2
        cell = inner / _SAMPLE_PIXELS
        for row in range(_SAMPLE_PIXELS):
            for col in range(_SAMPLE_PIXELS):
                sx = cx - half + col
                sy = cy - half + row
                if 0 <= sx < image.width() and 0 <= sy < image.height():
                    color = image.pixelColor(sx, sy)
                else:
                    color = QColor(0, 0, 0)
                painter.setBrush(color)
                painter.drawRect(QRectF(x + 11 + col * cell, y + 11 + row * cell, cell + 0.5, cell + 0.5))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(255, 255, 255, 90), 1))
        painter.drawRect(QRectF(x + 11, y + 11, inner, inner))
        painter.setPen(QPen(QColor("#36D399"), 1.5))
        center = x + 11 + half * cell
        painter.drawRect(QRectF(center, y + 11 + half * cell, cell, cell))

        color = image.pixelColor(cx, cy) if 0 <= cx < image.width() and 0 <= cy < image.height() else QColor(0, 0, 0)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawRoundedRect(QRectF(x + 11, y + inner + 18, 14, 14), 3, 3)
        font = QFont("Consolas")
        font.setPixelSize(12)
        painter.setFont(font)
        painter.setPen(QColor("#D8D8DE"))
        painter.drawText(
            QRectF(x + 31, y + inner + 15, panel - 40, 18),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            f"#{color.red():02X}{color.green():02X}{color.blue():02X}  ({cx}, {cy})",
        )

    # ------------------------------------------------------------------ 菜单/光标
    def _show_context_menu(self, global_pos: QPoint) -> None:
        menu = QMenu(self)
        menu.setStyleSheet(
            "QMenu { background: #202127; color: #F0F0F2; border: 1px solid #3A3B42;"
            " padding: 5px; } QMenu::item { padding: 6px 24px 6px 12px; border-radius: 4px; }"
            " QMenu::item:selected { background: #2F69D8; }"
        )
        has_selection = self.has_selection()
        copy_action = menu.addAction("复制                Ctrl+C")
        save_action = menu.addAction("保存为文件        Ctrl+S")
        pin_action = menu.addAction("贴到屏幕            Ctrl+P")
        menu.addSeparator()
        undo_action = menu.addAction("撤销                Ctrl+Z")
        redo_action = menu.addAction("重做                Ctrl+Y")
        menu.addSeparator()
        cancel_action = menu.addAction("取消截图            Esc")
        copy_action.setEnabled(has_selection)
        save_action.setEnabled(has_selection)
        pin_action.setEnabled(has_selection)
        undo_action.setEnabled(self._layer.can_undo)
        redo_action.setEnabled(self._layer.can_redo)
        chosen = menu.exec(global_pos)
        if chosen is copy_action:
            self.copy_selection()
        elif chosen is save_action:
            self.save_selection()
        elif chosen is pin_action:
            self.pin_selection()
        elif chosen is undo_action:
            self.undo()
        elif chosen is redo_action:
            self.redo()
        elif chosen is cancel_action:
            self.cancel()

    def _update_cursor(self, pos: QPoint) -> None:
        if self._selecting:
            self.setCursor(Qt.CursorShape.CrossCursor)
            return
        if self._drag_handle is not None:
            self.setCursor(cursor_for_handle(self._drag_handle))
            return
        if self._moving:
            self.setCursor(Qt.CursorShape.SizeAllCursor)
            return
        if self.has_selection():
            handle = hit_test_handle(self._selection, pos)
            if handle is not None:
                self.setCursor(cursor_for_handle(handle))
                return
            if self._selection.contains(pos) and self._active_tool is None:
                self.setCursor(Qt.CursorShape.SizeAllCursor)
                return
        self.setCursor(Qt.CursorShape.CrossCursor)

    def _clamp_point(self, pos: QPoint) -> QPoint:
        return QPoint(
            min(max(pos.x(), self._canvas.left()), self._canvas.right()),
            min(max(pos.y(), self._canvas.top()), self._canvas.bottom()),
        )


class CaptureSession(QWidget):
    """管理一次截图中的多个屏幕遮罩与工具条。"""

    finished = Signal()
    message = Signal(str)
    pin_requested = Signal(object)
    saved = Signal(str)

    def __init__(self, config: AppConfig) -> None:
        super().__init__(None)
        self._config = config
        self._overlays: list[CaptureOverlay] = []
        self._active: CaptureOverlay | None = None
        self._finished = False
        self._toolbar = CaptureToolbar()
        self._toolbar.setWindowFlags(
            Qt.WindowType.Tool
            | Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.WindowDoesNotAcceptFocus
        )
        self._toolbar.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self._toolbar.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating, True)
        self._toolbar.tool_selected.connect(self._on_tool_selected)
        self._toolbar.undo_requested.connect(lambda: self._active_call("undo"))
        self._toolbar.redo_requested.connect(lambda: self._active_call("redo"))
        self._toolbar.copy_requested.connect(self._copy_active)
        self._toolbar.save_requested.connect(self._save_active)
        self._toolbar.pin_requested.connect(self._pin_active)
        self._toolbar.cancel_requested.connect(self.finish)
        self._toolbar.adjustSize()
        self.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)

    def start(self) -> bool:
        shots = capture_all_screens()
        log.debug("capture_all_screens -> %d 块", len(shots))
        if not shots:
            self.message.emit("没有可截取的屏幕")
            self.finish()
            return False
        for shot in shots:
            overlay = CaptureOverlay(shot, self._config)
            log.debug(
                "overlay created: geometry=%s shot_geometry=%s visible=%s",
                overlay.geometry(),
                shot.geometry,
                overlay.isVisible(),
            )
            overlay.activated.connect(lambda o=overlay: self._activate(o))
            overlay.selection_changed.connect(lambda rect, o=overlay: self._on_selection_changed(o, rect))
            overlay.state_changed.connect(lambda undo, redo, o=overlay: self._on_state_changed(o, undo, redo))
            overlay.tool_changed.connect(lambda tool, o=overlay: self._on_tool_changed(o, tool))
            overlay.copy_requested.connect(self._copy_image)
            overlay.save_requested.connect(self._save_image)
            overlay.pin_requested.connect(self._pin_image)
            overlay.cancel_requested.connect(self.finish)
            self._overlays.append(overlay)
        if not self._overlays:
            self.message.emit("截屏失败，请重试")
            self.finish()
            return False
        for overlay in self._overlays:
            overlay.raise_()
        self._activate(self._overlays[0])
        QTimer.singleShot(0, self._force_foreground)
        return True

    def _force_foreground(self) -> None:
        if self._active is None or self._finished:
            return
        try:
            import ctypes

            hwnd = int(self._active.winId())
            ctypes.windll.user32.SetForegroundWindow(hwnd)
        except Exception:
            pass
        self._active.activateWindow()
        self._active.raise_()
        self._active.setFocus(Qt.FocusReason.OtherFocusReason)

    def _activate(self, overlay: CaptureOverlay) -> None:
        if self._finished:
            return
        self._active = overlay
        overlay.raise_()
        overlay.setFocus(Qt.FocusReason.MouseFocusReason)
        self._toolbar.select_tool(overlay.active_tool)
        self._toolbar.set_undo_enabled(overlay.can_undo)
        self._toolbar.set_redo_enabled(overlay.can_redo)
        self._place_toolbar(overlay, overlay.selection if overlay.has_selection() else QRect())

    def _on_selection_changed(self, overlay: CaptureOverlay, rect: QRect) -> None:
        if overlay is not self._active:
            return
        if overlay.selecting:
            self._toolbar.hide()
            return
        self._place_toolbar(overlay, rect)

    def _place_toolbar(self, overlay: CaptureOverlay, selection: QRect) -> None:
        if self._finished or not overlay.has_selection():
            self._toolbar.hide()
            return
        size = self._toolbar.sizeHint()
        overlay_rect = overlay.toolbar_local_rect(size)
        if overlay_rect.isNull():
            self._toolbar.hide()
            return
        global_pos = overlay.mapToGlobal(overlay_rect.topLeft())
        self._toolbar.move(global_pos)
        self._toolbar.show()
        self._toolbar.raise_()

    def _on_state_changed(self, overlay: CaptureOverlay, undo: bool, redo: bool) -> None:
        if overlay is not self._active:
            return
        self._toolbar.set_undo_enabled(undo)
        self._toolbar.set_redo_enabled(redo)

    def _on_tool_changed(self, overlay: CaptureOverlay, tool: Tool | None) -> None:
        if overlay is self._active:
            self._toolbar.select_tool(tool)

    def _on_tool_selected(self, tool: Tool) -> None:
        if self._active is not None:
            self._active.set_tool(tool)

    def _active_call(self, method: str) -> None:
        if self._active is not None:
            getattr(self._active, method)()

    def _copy_active(self) -> None:
        if self._active is not None:
            self._active.copy_selection()

    def _save_active(self) -> None:
        if self._active is not None:
            self._active.save_selection()

    def _pin_active(self) -> None:
        if self._active is not None:
            self._active.pin_selection()

    def _copy_image(self, image: QImage) -> None:
        if image is None or image.isNull():
            self.message.emit("没有可复制的内容")
            return
        QGuiApplication.clipboard().setImage(image)
        if self._config.play_sound:
            QApplication.beep()
        self.message.emit(f"已复制 {image.width()} × {image.height()} 像素")
        self.finish()

    def _save_image(self, image: QImage) -> None:
        if image is None or image.isNull() or self._active is None:
            return
        folder = Path(self._config.save_dir).expanduser()
        try:
            folder.mkdir(parents=True, exist_ok=True)
        except OSError:
            folder = Path.home() / "Pictures"
        default_name = time.strftime("S截图_%Y%m%d_%H%M%S.png")
        path, _ = QFileDialog.getSaveFileName(
            self._active,
            "保存截图",
            str(folder / default_name),
            "PNG 图片 (*.png);;JPEG 图片 (*.jpg *.jpeg);;所有文件 (*.*)",
        )
        if not path:
            return
        target = Path(path)
        if not target.suffix:
            target = target.with_suffix(".png")
        if image.save(str(target)):
            if self._config.play_sound:
                QApplication.beep()
            self.saved.emit(str(target))
            self.message.emit(f"已保存：{target.name}")
            self.finish()
        else:
            self.message.emit(f"保存失败：{target}")

    def _pin_image(self, image: QImage) -> None:
        log.info("_pin_image: %s, null=%s", None if image is None else f"{image.width()}x{image.height()}", image is None or image.isNull())
        if image is None or image.isNull():
            return
        self.pin_requested.emit(image)
        self.finish()

    def finish(self) -> None:
        if self._finished:
            return
        self._finished = True
        self._toolbar.hide()
        for overlay in self._overlays:
            overlay.hide()
            overlay.close()
        self._overlays.clear()
        self._active = None
        self.finished.emit()
        self.deleteLater()
