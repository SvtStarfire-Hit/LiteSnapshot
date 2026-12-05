"""选择框与工具栏几何测试。"""

from PySide6.QtCore import QPoint, QRect, QSize

from sshot.geometry import (
    clamp_rect,
    hit_test_handle,
    move_rect,
    normalized_rect,
    resize_rect,
    toolbar_position,
)


def test_normalized_rect_handles_reverse_drag() -> None:
    assert normalized_rect(QPoint(20, 30), QPoint(10, 5)) == QRect(10, 5, 10, 25)
    assert normalized_rect(QPoint(5, 5), QPoint(5, 5)).isNull()


def test_clamp_rect_keeps_inside_screen() -> None:
    bounds = QRect(0, 0, 1920, 1080)
    assert clamp_rect(QRect(-20, -30, 100, 80), bounds) == QRect(0, 0, 100, 80)
    assert clamp_rect(QRect(1900, 1000, 100, 80), bounds) == QRect(1820, 1000, 100, 80)
    assert clamp_rect(QRect(10, 10, 3000, 2000), bounds) == QRect(0, 0, 1920, 1080)


def test_move_rect_stays_in_bounds() -> None:
    bounds = QRect(0, 0, 100, 100)
    rect = QRect(10, 10, 20, 20)
    assert move_rect(rect, QPoint(100, 100), bounds) == QRect(80, 80, 20, 20)
    assert move_rect(rect, QPoint(-100, -100), bounds) == QRect(0, 0, 20, 20)


def test_hit_test_handles() -> None:
    rect = QRect(100, 100, 200, 100)
    assert hit_test_handle(rect, QPoint(100, 100)) == "nw"
    assert hit_test_handle(rect, QPoint(300, 200)) == "se"
    assert hit_test_handle(rect, QPoint(200, 100)) == "n"
    assert hit_test_handle(rect, QPoint(300, 150)) == "e"
    assert hit_test_handle(rect, QPoint(200, 150)) is None
    assert hit_test_handle(rect, QPoint(20, 20)) is None


def test_resize_rect_min_size() -> None:
    rect = QRect(100, 100, 200, 100)
    resized = resize_rect(rect, "nw", QPoint(500, 500), min_size=8)
    assert resized.width() >= 8 and resized.height() >= 8
    assert resized.right() == rect.right() and resized.bottom() == rect.bottom()

    resized = resize_rect(rect, "se", QPoint(110, 110), min_size=8)
    assert resized.width() >= 8 and resized.height() >= 8
    assert resized.left() == rect.left() and resized.top() == rect.top()


def test_toolbar_prefers_below_then_above() -> None:
    screen = QRect(0, 0, 1000, 800)
    selection = QRect(100, 100, 200, 100)
    pos = toolbar_position(selection, screen, QSize(300, 40))
    assert pos.y() == 209
    assert pos.x() == 100

    # 下方放不下，翻到上方。
    selection = QRect(100, 700, 200, 80)
    pos = toolbar_position(selection, screen, QSize(300, 40))
    assert pos.y() == 700 - 40 - 10
    # 水平不越界。
    selection = QRect(950, 100, 40, 40)
    pos = toolbar_position(selection, screen, QSize(300, 40))
    assert pos.x() <= screen.right() - 300
