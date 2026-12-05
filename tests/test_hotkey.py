"""热键状态机测试：不安装钩子，只验证纯逻辑。"""

from sshot.hotkey import VK_A, VK_LMENU, VK_MENU, HotkeyMatcher

ENABLED = True
DISABLED = False


def _press_alt(matcher: HotkeyMatcher, vk: int = VK_LMENU) -> None:
    assert matcher.feed(vk, True, ENABLED).trigger is False


def test_alt_a_triggers_once_and_swallows_until_up() -> None:
    m = HotkeyMatcher()
    _press_alt(m)
    first = m.feed(VK_A, True, ENABLED)
    assert first.trigger and first.swallow

    repeat = m.feed(VK_A, True, ENABLED)
    assert not repeat.trigger and repeat.swallow

    up = m.feed(VK_A, False, ENABLED)
    assert not up.trigger and up.swallow
    assert not m.feed(VK_A, False, ENABLED).swallow


def test_disabled_hotkey_passes_through() -> None:
    m = HotkeyMatcher()
    _press_alt(m)
    result = m.feed(VK_A, True, DISABLED)
    assert not result.trigger and not result.swallow
    m.feed(VK_A, False, DISABLED)
    # 松开重新按：暂停期间的那次 A 不应留下“吞键”状态。
    m.feed(VK_LMENU, False, ENABLED)
    _press_alt(m)
    assert m.feed(VK_A, True, ENABLED).trigger is True


def test_a_without_alt_does_not_trigger() -> None:
    m = HotkeyMatcher()
    assert not m.feed(VK_A, True, ENABLED).trigger


def test_alt_released_before_a_does_not_trigger() -> None:
    m = HotkeyMatcher()
    _press_alt(m, VK_MENU)
    m.feed(VK_MENU, False, ENABLED)
    assert not m.feed(VK_A, True, ENABLED).trigger


def test_left_and_right_alt_both_work() -> None:
    for alt in (VK_LMENU, 0xA5, VK_MENU):
        m = HotkeyMatcher()
        _press_alt(m, alt)
        assert m.feed(VK_A, True, ENABLED).trigger


def test_reset_clears_state() -> None:
    m = HotkeyMatcher()
    _press_alt(m)
    assert m.feed(VK_A, True, ENABLED).trigger
    m.reset()
    assert not m.feed(VK_A, True, ENABLED).trigger
