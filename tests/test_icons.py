"""工具栏矢量图标回归测试。"""

from __future__ import annotations

import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from sshot.annotations import Tool
from sshot.icons import _icon_base
from sshot.toolbar import CaptureToolbar


def test_tool_icon_source_pixmap_has_no_dpr() -> None:
    """图标源画布必须是普通 2x 位图，不能再带 DPR。

    QPainter 已经按 24 单位画布缩放；若 QPixmap 同时设置 DPR=2，
    会再叠加一次变换，24 单位内容放大 4 倍后被裁成左上角。
    """
    app = QApplication.instance() or QApplication([])
    pix, painter = _icon_base(22)
    painter.end()
    assert app is not None
    assert pix.width() == 44
    assert pix.height() == 44
    assert pix.devicePixelRatio() == 1.0


def test_toolbar_draws_opaque_panel_under_translucent_window() -> None:
    """WA_TranslucentBackground 下必须自绘面板，否则图标直接浮在截图上。"""
    QApplication.instance() or QApplication([])
    toolbar = CaptureToolbar()
    toolbar.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
    toolbar.resize(toolbar.sizeHint())
    image = toolbar.grab().toImage()
    # 左边缘中部是圆角面板内部，不应全透明。
    assert image.pixelColor(2, image.height() // 2).alpha() >= 200


def test_toolbar_exposes_descriptive_tooltips() -> None:
    """工具条是非活动 Qt.Tool，必须允许非活动窗口显示 tooltip。"""
    QApplication.instance() or QApplication([])
    toolbar = CaptureToolbar()
    assert toolbar.testAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips)
    assert toolbar._buttons[Tool.RECT].toolTip() == "矩形框选标注 (R)"
    assert "复制到剪贴板" in toolbar._copy.toolTip()
    assert "贴到屏幕" in toolbar._pin.toolTip()
    assert "取消本次截图" in toolbar._cancel.toolTip()
