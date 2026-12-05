"""全局配色与控件样式。"""

from __future__ import annotations

from PySide6.QtGui import QColor, QFont, QPalette
from PySide6.QtWidgets import QApplication


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    font = QFont("Microsoft YaHei UI", 9)
    app.setFont(font)
    palette = QPalette()
    palette.setColor(QPalette.ColorRole.Window, QColor("#1B1C21"))
    palette.setColor(QPalette.ColorRole.WindowText, QColor("#ECECF0"))
    palette.setColor(QPalette.ColorRole.Base, QColor("#25262D"))
    palette.setColor(QPalette.ColorRole.AlternateBase, QColor("#202127"))
    palette.setColor(QPalette.ColorRole.Text, QColor("#ECECF0"))
    palette.setColor(QPalette.ColorRole.Button, QColor("#2B2C34"))
    palette.setColor(QPalette.ColorRole.ButtonText, QColor("#ECECF0"))
    palette.setColor(QPalette.ColorRole.Highlight, QColor("#2F69D8"))
    palette.setColor(QPalette.ColorRole.HighlightedText, QColor("#FFFFFF"))
    palette.setColor(QPalette.ColorRole.ToolTipBase, QColor("#202127"))
    palette.setColor(QPalette.ColorRole.ToolTipText, QColor("#ECECF0"))
    app.setPalette(palette)
    app.setStyleSheet(
        """
        QDialog { background-color: #1B1C21; }
        QLabel { color: #E8E8EC; }
        QGroupBox {
            color: #E8E8EC;
            border: 1px solid #34353D;
            border-radius: 8px;
            margin-top: 14px;
            padding: 12px 10px 10px 10px;
        }
        QGroupBox::title {
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 4px;
            color: #C9CAD2;
        }
        QLineEdit {
            background: #26272E;
            color: #F2F2F4;
            border: 1px solid #3A3B42;
            border-radius: 6px;
            padding: 6px 8px;
            selection-background-color: #2F69D8;
        }
        QLineEdit:focus { border-color: #2F69D8; }
        QLineEdit:disabled { color: #777882; }
        QCheckBox { color: #E8E8EC; spacing: 8px; }
        QPushButton {
            background: #2B2C34;
            color: #F2F2F4;
            border: 1px solid #3E3F47;
            border-radius: 6px;
            padding: 6px 16px;
        }
        QPushButton:hover { background: #363742; }
        QPushButton:pressed { background: #24252B; }
        QPushButton:default {
            background: #2F69D8;
            border-color: #2F69D8;
        }
        QPushButton:default:hover { background: #3A76EA; }
        QToolTip {
            background: #202127;
            color: #ECECF0;
            border: 1px solid #3A3B42;
            padding: 4px 6px;
        }
        """
    )
