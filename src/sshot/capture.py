"""屏幕抓取与 DPI 换算。"""

from __future__ import annotations

from dataclasses import dataclass

from PySide6.QtCore import QRect
from PySide6.QtGui import QGuiApplication, QImage, QPixmap, QScreen


@dataclass
class ScreenShot:
    screen: QScreen
    pixmap: QPixmap
    geometry: QRect  # 逻辑坐标（全局）
    scale_x: float
    scale_y: float

    @classmethod
    def grab(cls, screen: QScreen) -> "ScreenShot":
        pixmap = screen.grabWindow(0)
        logical = screen.geometry()
        scale_x = (pixmap.width() / logical.width()) if logical.width() else 1.0
        scale_y = (pixmap.height() / logical.height()) if logical.height() else 1.0
        return cls(screen=screen, pixmap=pixmap, geometry=QRect(logical), scale_x=scale_x, scale_y=scale_y)

    def crop_logical(self, rect: QRect) -> QImage:
        """裁切选择框（逻辑坐标）对应物理像素。"""
        rect = rect.intersected(QRect(0, 0, self.geometry.width(), self.geometry.height()))
        if rect.isNull():
            return QImage()
        x = int(round(rect.x() * self.scale_x))
        y = int(round(rect.y() * self.scale_y))
        w = max(1, int(round(rect.width() * self.scale_x)))
        h = max(1, int(round(rect.height() * self.scale_y)))
        x = max(0, min(x, self.pixmap.width() - 1))
        y = max(0, min(y, self.pixmap.height() - 1))
        w = min(w, self.pixmap.width() - x)
        h = min(h, self.pixmap.height() - y)
        image = self.pixmap.toImage().copy(x, y, w, h)
        # 高 DPI 抓屏得到的 QImage 带 devicePixelRatio=2；导出画布按物理像素使用，
        # 必须清掉 DPR，否则 QPainter.drawImage 只画到一半尺寸。
        image.setDevicePixelRatio(1.0)
        return image

    def pixel_color(self, point) -> tuple[int, int, int]:
        x = int(round(point.x() * self.scale_x))
        y = int(round(point.y() * self.scale_y))
        if x < 0 or y < 0 or x >= self.pixmap.width() or y >= self.pixmap.height():
            return (0, 0, 0)
        color = self.pixmap.toImage().pixelColor(x, y)
        return (color.red(), color.green(), color.blue())


def capture_all_screens() -> list[ScreenShot]:
    shots: list[ScreenShot] = []
    for screen in QGuiApplication.screens():
        try:
            shot = ScreenShot.grab(screen)
        except Exception:
            continue
        if not shot.pixmap.isNull():
            shots.append(shot)
    return shots
