"""截图标注工具条。"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QColor, QPainter, QPen
from PySide6.QtWidgets import QButtonGroup, QFrame, QHBoxLayout, QToolButton, QWidget

from .annotations import Tool
from .icons import tool_icon

_TOOL_ICONS = {
    Tool.RECT: "rect",
    Tool.ELLIPSE: "ellipse",
    Tool.ARROW: "arrow",
    Tool.PEN: "pen",
    Tool.HIGHLIGHT: "highlight",
    Tool.TEXT: "text",
    Tool.MOSAIC: "mosaic",
}

_TOOL_TIPS = {
    Tool.RECT: "矩形框选标注",
    Tool.ELLIPSE: "椭圆框选标注",
    Tool.ARROW: "箭头指向标注",
    Tool.PEN: "自由画笔",
    Tool.HIGHLIGHT: "荧光笔高亮",
    Tool.TEXT: "添加文字",
    Tool.MOSAIC: "马赛克打码",
}


class CaptureToolbar(QWidget):
    tool_selected = Signal(object)
    undo_requested = Signal()
    redo_requested = Signal()
    copy_requested = Signal()
    save_requested = Signal()
    pin_requested = Signal()
    cancel_requested = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        # 工具条是 Qt.Tool + WindowDoesNotAcceptFocus，不会成为活动窗口；
        # 不设这个属性时 Windows 会吞掉 QToolTip，鼠标悬停看不到说明。
        self.setAttribute(Qt.WidgetAttribute.WA_AlwaysShowToolTips, True)
        self.setObjectName("CaptureToolbar")
        self.setStyleSheet(
            """
            QToolButton {
                border: none;
                border-radius: 6px;
                padding: 3px;
                background: transparent;
            }
            QToolButton:hover { background-color: rgba(255, 255, 255, 26); }
            QToolButton:pressed { background-color: rgba(255, 255, 255, 42); }
            QToolButton:checked { background-color: #2563EB; }
            QToolButton:disabled { opacity: 0.28; }
            QFrame#Sep { background-color: rgba(255, 255, 255, 24); border: none; }
            """
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(7, 5, 7, 5)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self._buttons: dict[Tool, QToolButton] = {}

        for tool in (
            Tool.RECT,
            Tool.ELLIPSE,
            Tool.ARROW,
            Tool.PEN,
            Tool.HIGHLIGHT,
            Tool.TEXT,
            Tool.MOSAIC,
        ):
            button = self._tool_button(
                _TOOL_ICONS[tool],
                f"{_TOOL_TIPS[tool]} ({self._shortcut_for(tool)})",
                checkable=True,
            )
            button.clicked.connect(lambda checked=False, t=tool: self._on_tool(t))
            self._group.addButton(button)
            self._buttons[tool] = button
            layout.addWidget(button)

        layout.addWidget(self._separator())
        self._undo = self._action_button("undo", "撤销上一步 (Ctrl+Z)")
        self._undo.clicked.connect(self.undo_requested)
        layout.addWidget(self._undo)
        self._redo = self._action_button("redo", "重做 (Ctrl+Y)")
        self._redo.clicked.connect(self.redo_requested)
        layout.addWidget(self._redo)
        layout.addWidget(self._separator())

        self._pin = self._action_button("pin", "贴到屏幕，保持置顶 (Ctrl+P)")
        self._pin.clicked.connect(self.pin_requested)
        layout.addWidget(self._pin)
        self._save = self._action_button("save", "保存为图片 (Ctrl+S)")
        self._save.clicked.connect(self.save_requested)
        layout.addWidget(self._save)
        self._copy = self._action_button("copy", "复制到剪贴板 (Ctrl+C / Enter)")
        self._copy.clicked.connect(self.copy_requested)
        layout.addWidget(self._copy)
        layout.addWidget(self._separator())
        self._cancel = self._action_button("close", "取消本次截图 (Esc)")
        self._cancel.clicked.connect(self.cancel_requested)
        layout.addWidget(self._cancel)

        self.set_undo_enabled(False)
        self.set_redo_enabled(False)

    def paintEvent(self, event) -> None:  # type: ignore[override]
        """自绘圆角面板。

        WA_TranslucentBackground 下 QSS 的父级背景不会稳定绘制，
        工具条会变成“图标浮在截图上”；这里显式画半透明深色底。
        """
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        painter.setPen(QPen(QColor(255, 255, 255, 28), 1.0))
        painter.setBrush(QColor(28, 29, 34, 246))
        painter.drawRoundedRect(self.rect().adjusted(0, 0, -1, -1), 10, 10)
        painter.end()

    @staticmethod
    def _shortcut_for(tool: Tool) -> str:
        return {
            Tool.RECT: "R",
            Tool.ELLIPSE: "E",
            Tool.ARROW: "A",
            Tool.PEN: "P",
            Tool.HIGHLIGHT: "H",
            Tool.TEXT: "T",
            Tool.MOSAIC: "M",
        }[tool]

    def _tool_button(self, icon_name: str, tooltip: str, checkable: bool = False) -> QToolButton:
        button = QToolButton(self)
        button.setIcon(tool_icon(icon_name))
        button.setIconSize(QSize(20, 20))
        button.setFixedSize(32, 32)
        button.setToolTip(tooltip)
        button.setToolTipDuration(4000)
        button.setCheckable(checkable)
        button.setCursor(Qt.CursorShape.ArrowCursor)
        button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        return button

    def _action_button(self, icon_name: str, tooltip: str) -> QToolButton:
        button = self._tool_button(icon_name, tooltip)
        return button

    def _separator(self) -> QFrame:
        line = QFrame(self)
        line.setObjectName("Sep")
        line.setFrameShape(QFrame.Shape.VLine)
        line.setFixedWidth(1)
        line.setFixedHeight(22)
        return line

    def _on_tool(self, tool: Tool) -> None:
        self.tool_selected.emit(tool)

    def select_tool(self, tool: Tool | None) -> None:
        if tool is None:
            self._group.setExclusive(False)
            for button in self._buttons.values():
                button.setChecked(False)
            self._group.setExclusive(True)
            return
        button = self._buttons.get(tool)
        if button is not None:
            button.setChecked(True)

    def set_undo_enabled(self, enabled: bool) -> None:
        self._undo.setEnabled(enabled)

    def set_redo_enabled(self, enabled: bool) -> None:
        self._redo.setEnabled(enabled)
