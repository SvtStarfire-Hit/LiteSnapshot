"""运行时图标：应用图标、托盘状态点、工具栏矢量图标。"""

from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QIcon,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPen,
    QPixmap,
    QPolygonF,
)

from .gate import GateReason
from .paths import asset_path

_DOT_COLORS = {
    GateReason.ACTIVE: QColor("#30D158"),
    GateReason.USER_PAUSED: QColor("#8E8E93"),
    GateReason.YIELDED: QColor("#FF9F0A"),
}


def _fallback_app_pixmap(size: int) -> QPixmap:
    pix = QPixmap(size, size)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    rect = QRectF(size * 0.04, size * 0.04, size * 0.92, size * 0.92)
    gradient = QLinearGradient(rect.topLeft(), rect.bottomRight())
    gradient.setColorAt(0.0, QColor("#2563EB"))
    gradient.setColorAt(1.0, QColor("#0EA5A4"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(gradient)
    p.drawRoundedRect(rect, size * 0.22, size * 0.22)

    # 取景框四角
    p.setPen(QPen(QColor(255, 255, 255, 205), max(1.0, size * 0.035), Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
    m = size * 0.17
    arm = size * 0.13
    for x1, y1, x2, y2 in (
        (m, m, m + arm, m),
        (m, m, m, m + arm),
        (size - m, m, size - m - arm, m),
        (size - m, m, size - m, m + arm),
        (m, size - m, m + arm, size - m),
        (m, size - m, m, size - m - arm),
        (size - m, size - m, size - m - arm, size - m),
        (size - m, size - m, size - m, size - m - arm),
    ):
        p.drawLine(QPointF(x1, y1), QPointF(x2, y2))

    font = QFont("Segoe UI")
    font.setBold(True)
    font.setPixelSize(max(1, int(size * 0.52)))
    p.setFont(font)
    p.setPen(QColor("#FFFFFF"))
    p.drawText(QRectF(0, -size * 0.015, size, size), Qt.AlignmentFlag.AlignCenter, "S")
    p.end()
    return pix


def app_pixmap(size: int = 256) -> QPixmap:
    path = asset_path("app.png")
    if path.exists():
        pix = QPixmap(str(path))
        if not pix.isNull():
            return pix.scaled(
                size,
                size,
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.SmoothTransformation,
            )
    return _fallback_app_pixmap(size)


def app_icon() -> QIcon:
    ico = asset_path("app.ico")
    icon = QIcon(str(ico)) if ico.exists() else QIcon()
    if icon.isNull():
        for size in (16, 24, 32, 48, 64, 128, 256):
            icon.addPixmap(_fallback_app_pixmap(size))
    return icon


def state_icon(reason: GateReason) -> QIcon:
    base = app_pixmap(64)
    icon = QIcon()
    color = _DOT_COLORS.get(reason, _DOT_COLORS[GateReason.ACTIVE])
    for size in (16, 20, 24, 32, 48, 64):
        pix = base.scaled(
            size,
            size,
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        p = QPainter(pix)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        dot = max(4.0, size * 0.30)
        margin = max(0.0, size * 0.015)
        center = QPointF(size - dot / 2 - margin, size - dot / 2 - margin)
        p.setPen(QPen(QColor("#15161A"), max(1.0, size * 0.045)))
        p.setBrush(color)
        p.drawEllipse(center, dot / 2, dot / 2)
        p.end()
        icon.addPixmap(pix)
    return icon


def _icon_base(size: int = 22) -> tuple[QPixmap, QPainter]:
    pix = QPixmap(size * 2, size * 2)
    pix.setDevicePixelRatio(2)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.scale(2.0 * size / 24.0, 2.0 * size / 24.0)
    p.setPen(QPen(QColor("#E9E9EC"), 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    return pix, p


def tool_icon(name: str, color: str | QColor = "#E9E9EC", size: int = 22) -> QIcon:
    pix, p = _icon_base(size)
    pen_color = QColor(color)
    p.setPen(QPen(pen_color, 1.9, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))

    if name == "rect":
        p.drawRect(QRectF(4, 5.5, 16, 13))
    elif name == "ellipse":
        p.drawEllipse(QRectF(4, 5.5, 16, 13))
    elif name == "arrow":
        p.drawLine(QPointF(5, 19), QPointF(18.5, 5.5))
        p.setBrush(pen_color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(19.5, 4.5), QPointF(12.0, 7.5), QPointF(16.5, 12.0)]))
    elif name == "pen":
        p.drawLine(QPointF(5, 19), QPointF(17, 7))
        p.drawLine(QPointF(17, 7), QPointF(19, 9))
        p.drawLine(QPointF(5, 19), QPointF(8.2, 18.2))
    elif name == "highlight":
        p.setPen(QPen(QColor(255, 214, 10, 190), 6.0, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(5.5, 17.5), QPointF(17.5, 5.5))
        p.setPen(QPen(pen_color, 1.4))
        p.drawLine(QPointF(4, 20), QPointF(9, 20))
    elif name == "text":
        font = QFont("Segoe UI")
        font.setBold(True)
        font.setPixelSize(17)
        p.setFont(font)
        p.drawText(QRectF(2, 1, 20, 22), Qt.AlignmentFlag.AlignCenter, "T")
    elif name == "mosaic":
        p.setPen(Qt.PenStyle.NoPen)
        for row in range(3):
            for col in range(3):
                if (row + col) % 2 == 0:
                    p.setBrush(pen_color)
                else:
                    p.setBrush(QColor(pen_color.red(), pen_color.green(), pen_color.blue(), 80))
                p.drawRect(QRectF(5 + col * 4.7, 5 + row * 4.7, 4.0, 4.0))
    elif name == "undo":
        path = QPainterPath()
        path.moveTo(7, 9)
        path.lineTo(15, 9)
        path.cubicTo(20, 9, 20, 18, 14.5, 19)
        p.drawPath(path)
        p.setBrush(pen_color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(7.5, 4.5), QPointF(7.5, 13.5), QPointF(2.5, 9.0)]))
    elif name == "redo":
        path = QPainterPath()
        path.moveTo(17, 9)
        path.lineTo(9, 9)
        path.cubicTo(4, 9, 4, 18, 9.5, 19)
        p.drawPath(path)
        p.setBrush(pen_color)
        p.setPen(Qt.PenStyle.NoPen)
        p.drawPolygon(QPolygonF([QPointF(16.5, 4.5), QPointF(16.5, 13.5), QPointF(21.5, 9.0)]))
    elif name == "copy":
        p.drawRoundedRect(QRectF(4, 3.5, 11, 13), 1.5, 1.5)
        p.drawRoundedRect(QRectF(8.5, 7.5, 11, 13), 1.5, 1.5)
    elif name == "save":
        p.drawRoundedRect(QRectF(4, 3.5, 16, 17), 2, 2)
        p.drawRect(QRectF(8, 4, 8, 5))
        p.drawRoundedRect(QRectF(7, 13, 10, 7), 1.2, 1.2)
    elif name == "pin":
        p.drawEllipse(QRectF(6, 4, 9, 9))
        p.drawLine(QPointF(12, 12), QPointF(19, 20))
        p.drawLine(QPointF(4, 9), QPointF(9, 4))
    elif name == "close":
        p.drawLine(QPointF(6, 6), QPointF(18, 18))
        p.drawLine(QPointF(18, 6), QPointF(6, 18))
    elif name == "settings":
        p.drawEllipse(QRectF(8, 8, 8, 8))
        p.drawEllipse(QRectF(4, 4, 16, 16))
        for angle in range(0, 360, 45):
            import math

            dx = math.cos(math.radians(angle)) * 9
            dy = math.sin(math.radians(angle)) * 9
            p.drawLine(QPointF(12 + dx * 0.65, 12 + dy * 0.65), QPointF(12 + dx, 12 + dy))
    p.end()
    return QIcon(pix)
