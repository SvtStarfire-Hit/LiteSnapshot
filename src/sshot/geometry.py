"""选择框几何、八向手柄与工具栏定位。"""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, QSize
from PySide6.QtGui import QCursor
from PySide6.QtCore import Qt

MIN_SELECTION = 8
HANDLE_SIZE = 8
HANDLE_TOLERANCE = 7

HANDLES = ("nw", "n", "ne", "e", "se", "s", "sw", "w")


def normalized_rect(a: QPoint, b: QPoint) -> QRect:
    x1, x2 = sorted((a.x(), b.x()))
    y1, y2 = sorted((a.y(), b.y()))
    return QRect(x1, y1, max(0, x2 - x1), max(0, y2 - y1))


def clamp_rect(rect: QRect, bounds: QRect) -> QRect:
    if rect.isNull():
        return rect
    width = min(rect.width(), bounds.width())
    height = min(rect.height(), bounds.height())
    x = min(max(rect.x(), bounds.x()), bounds.right() - width + 1)
    y = min(max(rect.y(), bounds.y()), bounds.bottom() - height + 1)
    return QRect(x, y, width, height)


def move_rect(rect: QRect, delta: QPoint, bounds: QRect) -> QRect:
    return clamp_rect(rect.translated(delta), bounds)


def hit_test_handle(rect: QRect, pos: QPoint, tolerance: int = HANDLE_TOLERANCE) -> str | None:
    if rect.isNull():
        return None
    expanded = rect.adjusted(-tolerance, -tolerance, tolerance, tolerance)
    if not expanded.contains(pos):
        return None
    near_left = abs(pos.x() - rect.left()) <= tolerance
    near_right = abs(pos.x() - rect.right()) <= tolerance
    near_top = abs(pos.y() - rect.top()) <= tolerance
    near_bottom = abs(pos.y() - rect.bottom()) <= tolerance
    vertical = "n" if near_top else "s" if near_bottom else ""
    horizontal = "w" if near_left else "e" if near_right else ""
    if vertical and horizontal:
        return vertical + horizontal
    if vertical:
        return vertical
    if horizontal:
        return horizontal
    return None


def cursor_for_handle(handle: str | None) -> Qt.CursorShape:
    if handle in ("nw", "se"):
        return Qt.CursorShape.SizeFDiagCursor
    if handle in ("ne", "sw"):
        return Qt.CursorShape.SizeBDiagCursor
    if handle in ("n", "s"):
        return Qt.CursorShape.SizeVerCursor
    if handle in ("e", "w"):
        return Qt.CursorShape.SizeHorCursor
    return Qt.CursorShape.SizeAllCursor


def resize_rect(rect: QRect, handle: str, pos: QPoint, min_size: int = MIN_SELECTION) -> QRect:
    left, top, right, bottom = rect.left(), rect.top(), rect.right(), rect.bottom()
    if "w" in handle:
        left = min(pos.x(), right - min_size + 1)
    if "e" in handle:
        right = max(pos.x(), left + min_size - 1)
    if "n" in handle:
        top = min(pos.y(), bottom - min_size + 1)
    if "s" in handle:
        bottom = max(pos.y(), top + min_size - 1)
    return QRect(left, top, right - left + 1, bottom - top + 1)


def toolbar_position(selection: QRect, screen: QRect, toolbar: QSize, gap: int = 10) -> QPoint:
    margin = 8
    x = selection.left()
    x = max(screen.left() + margin, min(x, screen.right() - toolbar.width() - margin + 1))
    below = selection.bottom() + gap
    above = selection.top() - toolbar.height() - gap
    if below + toolbar.height() <= screen.bottom() - margin + 1:
        y = below
    elif above >= screen.top() + margin:
        y = above
    else:
        y = max(screen.top() + margin, selection.bottom() - toolbar.height() - gap)
    return QPoint(x, y)


def size_badge_position(selection: QRect, screen: QRect, badge: QSize) -> QPoint:
    x = selection.left()
    y = selection.top() - badge.height() - 6
    if y < screen.top() + 4:
        y = selection.top() + 6
    if y + badge.height() > screen.bottom():
        y = max(screen.top() + 4, selection.bottom() - badge.height() - 6)
    x = max(screen.left() + 4, min(x, screen.right() - badge.width() - 4))
    return QPoint(x, y)


def current_cursor_pos() -> QPoint:
    return QCursor.pos()
