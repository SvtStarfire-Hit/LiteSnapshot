"""标注数据模型与绘制。

坐标一律使用“选择框内部”的逻辑像素；最终导出时按屏幕缩放绘制到物理像素。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from enum import Enum

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetricsF,
    QImage,
    QPainter,
    QPainterPath,
    QPainterPathStroker,
    QPen,
    QPolygonF,
)

RED = QColor("#FF453A")
YELLOW = QColor(255, 214, 10, 120)
WHITE = QColor("#FFFFFF")


class Tool(str, Enum):
    RECT = "rect"
    ELLIPSE = "ellipse"
    ARROW = "arrow"
    PEN = "pen"
    HIGHLIGHT = "highlight"
    TEXT = "text"
    MOSAIC = "mosaic"


TOOL_LABELS = {
    Tool.RECT: "矩形",
    Tool.ELLIPSE: "椭圆",
    Tool.ARROW: "箭头",
    Tool.PEN: "画笔",
    Tool.HIGHLIGHT: "荧光笔",
    Tool.TEXT: "文字",
    Tool.MOSAIC: "马赛克",
}

TOOL_SHORTCUTS = {
    "R": Tool.RECT,
    "E": Tool.ELLIPSE,
    "A": Tool.ARROW,
    "P": Tool.PEN,
    "H": Tool.HIGHLIGHT,
    "T": Tool.TEXT,
    "M": Tool.MOSAIC,
}


@dataclass
class Annotation:
    tool: Tool
    points: list[QPointF]
    color: QColor = field(default_factory=lambda: QColor(RED))
    width: float = 2.0
    text: str = ""
    font_size: int = 16


class AnnotationLayer:
    def __init__(self) -> None:
        self.items: list[Annotation] = []
        self._redo: list[Annotation] = []

    @property
    def can_undo(self) -> bool:
        return bool(self.items)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def add(self, annotation: Annotation) -> None:
        self.items.append(annotation)
        self._redo.clear()

    def undo(self) -> bool:
        if not self.items:
            return False
        self._redo.append(self.items.pop())
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        self.items.append(self._redo.pop())
        return True

    def clear(self) -> None:
        self.items.clear()
        self._redo.clear()


def pixelate_image(image: QImage, block: int = 10) -> QImage:
    if image.isNull():
        return image
    block = max(2, int(block))
    small_w = max(1, image.width() // block)
    small_h = max(1, image.height() // block)
    small = image.scaled(
        small_w,
        small_h,
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )
    return small.scaled(
        image.width(),
        image.height(),
        Qt.AspectRatioMode.IgnoreAspectRatio,
        Qt.TransformationMode.FastTransformation,
    )


def _path_for(points: list[QPointF]) -> QPainterPath:
    path = QPainterPath()
    if not points:
        return path
    path.moveTo(points[0])
    for point in points[1:]:
        path.lineTo(point)
    if len(points) == 1:
        path.lineTo(points[0] + QPointF(0.1, 0.1))
    return path


def _draw_arrow(painter: QPainter, start: QPointF, end: QPointF, color: QColor, width: float) -> None:
    painter.setPen(QPen(color, width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    painter.setBrush(Qt.BrushStyle.NoBrush)
    painter.drawLine(start, end)
    dx, dy = end.x() - start.x(), end.y() - start.y()
    length = math.hypot(dx, dy)
    if length < 0.5:
        return
    angle = math.atan2(dy, dx)
    head = max(12.0, width * 5.0)
    spread = math.radians(26)
    p1 = QPointF(
        end.x() - head * math.cos(angle - spread),
        end.y() - head * math.sin(angle - spread),
    )
    p2 = QPointF(
        end.x() - head * math.cos(angle + spread),
        end.y() - head * math.sin(angle + spread),
    )
    painter.setBrush(color)
    painter.setPen(Qt.PenStyle.NoPen)
    painter.drawPolygon(QPolygonF([end, p1, p2]))


def render_annotations(
    painter: QPainter,
    items: list[Annotation],
    base_image: QImage,
    pixelated_image: QImage | None,
    logical_size: tuple[float, float],
) -> None:
    """在已经按屏幕缩放好的 painter 上绘制；坐标是选择框内逻辑像素。"""
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    width, height = logical_size

    for annotation in items:
        painter.save()
        tool = annotation.tool
        color = QColor(annotation.color)
        if tool is Tool.RECT and len(annotation.points) >= 2:
            rect = QRectF(annotation.points[0], annotation.points[1]).normalized()
            painter.setPen(QPen(color, annotation.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(rect)
        elif tool is Tool.ELLIPSE and len(annotation.points) >= 2:
            rect = QRectF(annotation.points[0], annotation.points[1]).normalized()
            painter.setPen(QPen(color, annotation.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(rect)
        elif tool is Tool.ARROW and len(annotation.points) >= 2:
            _draw_arrow(painter, annotation.points[0], annotation.points[-1], color, annotation.width)
        elif tool is Tool.PEN and annotation.points:
            painter.setPen(QPen(color, annotation.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(_path_for(annotation.points))
        elif tool is Tool.HIGHLIGHT and annotation.points:
            highlight = QColor(color)
            highlight.setAlpha(105)
            painter.setPen(QPen(highlight, annotation.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(_path_for(annotation.points))
        elif tool is Tool.TEXT and annotation.text:
            font = QFont("Microsoft YaHei UI")
            font.setPixelSize(annotation.font_size)
            font.setBold(False)
            painter.setFont(font)
            painter.setPen(color)
            metrics = QFontMetricsF(font)
            point = annotation.points[0] if annotation.points else QPointF(0, 0)
            painter.drawText(QPointF(point.x(), point.y() + metrics.ascent()), annotation.text)
        elif tool is Tool.MOSAIC and annotation.points:
            path = _path_for(annotation.points)
            stroker = QPainterPathStroker()
            stroker.setWidth(max(8.0, annotation.width))
            stroker.setCapStyle(Qt.PenCapStyle.RoundCap)
            stroker.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            region = stroker.createStroke(path)
            painter.setClipPath(region, Qt.ClipOperation.IntersectClip)
            if pixelated_image is not None and not pixelated_image.isNull():
                painter.drawImage(QRectF(0, 0, width, height), pixelated_image)
            else:
                painter.fillRect(QRectF(0, 0, width, height), QColor(120, 120, 120, 190))
        painter.restore()
