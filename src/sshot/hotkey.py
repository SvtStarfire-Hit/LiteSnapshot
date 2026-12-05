"""全局 Alt+A 监听。

设计要点：使用 WH_KEYBOARD_LL 钩子，而不是 RegisterHotKey。
- 不向系统“占用” Alt+A，微信无论何时启动都能正常收到自己的热键；
- 截图开关/微信让位只决定钩子是否吞掉这一次按键；
- 微信运行期间钩子照样挂着，但直接放行，不存在注册冲突与释放竞态。
"""

from __future__ import annotations

import ctypes
import ctypes.wintypes as wt
import logging
import threading
from dataclasses import dataclass
from typing import Callable

log = logging.getLogger(__name__)

WH_KEYBOARD_LL = 13
WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_QUIT = 0x0012
PM_NOREMOVE = 0x0000
LLKHF_INJECTED = 0x10

VK_MENU = 0x12
VK_LMENU = 0xA4
VK_RMENU = 0xA5
VK_A = 0x41
ALT_KEYS = frozenset((VK_MENU, VK_LMENU, VK_RMENU))

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


class KBDLLHOOKSTRUCT(ctypes.Structure):
    _fields_ = [
        ("vkCode", wt.DWORD),
        ("scanCode", wt.DWORD),
        ("flags", wt.DWORD),
        ("time", wt.DWORD),
        ("dwExtraInfo", ctypes.c_size_t),
    ]


LowLevelKeyboardProc = ctypes.WINFUNCTYPE(
    ctypes.c_ssize_t, ctypes.c_int, wt.WPARAM, wt.LPARAM
)


class MSG(ctypes.Structure):
    _fields_ = [
        ("hwnd", wt.HWND),
        ("message", wt.UINT),
        ("wParam", wt.WPARAM),
        ("lParam", wt.LPARAM),
        ("time", wt.DWORD),
        ("pt", wt.POINT),
    ]


user32.SetWindowsHookExW.argtypes = [ctypes.c_int, LowLevelKeyboardProc, ctypes.c_void_p, wt.DWORD]
user32.SetWindowsHookExW.restype = ctypes.c_void_p
user32.CallNextHookEx.argtypes = [ctypes.c_void_p, ctypes.c_int, wt.WPARAM, wt.LPARAM]
user32.CallNextHookEx.restype = ctypes.c_ssize_t
user32.UnhookWindowsHookEx.argtypes = [ctypes.c_void_p]
user32.UnhookWindowsHookEx.restype = wt.BOOL
user32.GetMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT]
user32.GetMessageW.restype = wt.BOOL
user32.PeekMessageW.argtypes = [ctypes.POINTER(MSG), wt.HWND, wt.UINT, wt.UINT, wt.UINT]
user32.PeekMessageW.restype = wt.BOOL
user32.PostThreadMessageW.argtypes = [wt.DWORD, wt.UINT, wt.WPARAM, wt.LPARAM]
user32.PostThreadMessageW.restype = wt.BOOL
kernel32.GetCurrentThreadId.restype = wt.DWORD
kernel32.GetModuleHandleW.argtypes = [wt.LPCWSTR]
kernel32.GetModuleHandleW.restype = ctypes.c_void_p


@dataclass(frozen=True)
class FeedResult:
    trigger: bool = False
    swallow: bool = False


class HotkeyMatcher:
    """纯状态机：Alt+A 按下触发一次；按住 A 的自动重复不重复触发。"""

    def __init__(self) -> None:
        self._alts: set[int] = set()
        self._a_down = False
        self._swallow_a_until_up = False

    def reset(self) -> None:
        self._alts.clear()
        self._a_down = False
        self._swallow_a_until_up = False

    def feed(self, vk: int, down: bool, enabled: bool) -> FeedResult:
        if vk in ALT_KEYS:
            if down:
                self._alts.add(vk)
            else:
                self._alts.discard(vk)
            return FeedResult()

        if vk != VK_A:
            return FeedResult()

        if down:
            if self._a_down:
                # 自动重复：若这次按下已经被吞，就继续吞到抬起。
                return FeedResult(swallow=self._swallow_a_until_up)
            self._a_down = True
            if self._alts and enabled:
                self._swallow_a_until_up = True
                return FeedResult(trigger=True, swallow=True)
            return FeedResult()

        self._a_down = False
        swallow = self._swallow_a_until_up
        self._swallow_a_until_up = False
        return FeedResult(swallow=swallow)


class HotkeyListener:
    """安装低级键盘钩子并维护独立消息循环。"""

    def __init__(
        self,
        on_trigger: Callable[[], None],
        enabled: Callable[[], bool],
        accept_injected: bool = True,
    ) -> None:
        self._on_trigger = on_trigger
        self._enabled = enabled
        self._accept_injected = accept_injected
        self._matcher = HotkeyMatcher()
        self._thread: threading.Thread | None = None
        self._hook: ctypes.c_void_p | None = None
        self._thread_id: int = 0
        self._ready = threading.Event()
        self._error: BaseException | None = None
        self._proc = LowLevelKeyboardProc(self._hook_proc)

    @property
    def error(self) -> BaseException | None:
        return self._error

    def start(self) -> None:
        if self._thread and self._thread.is_alive():
            return
        self._ready.clear()
        self._error = None
        self._thread = threading.Thread(target=self._run, name="SShotHotkey", daemon=True)
        self._thread.start()
        if not self._ready.wait(2.0):
            raise RuntimeError("全局热键线程启动超时")
        if self._error:
            raise RuntimeError(f"全局热键安装失败：{self._error}") from self._error

    def stop(self) -> None:
        thread = self._thread
        if not thread or not thread.is_alive():
            return
        if self._thread_id:
            user32.PostThreadMessageW(self._thread_id, WM_QUIT, 0, 0)
        thread.join(timeout=2.0)
        self._thread = None

    def _run(self) -> None:
        self._thread_id = int(kernel32.GetCurrentThreadId())
        try:
            self._hook = user32.SetWindowsHookExW(
                WH_KEYBOARD_LL, self._proc, kernel32.GetModuleHandleW(None), 0
            )
            if not self._hook:
                self._error = ctypes.WinError(ctypes.get_last_error())
                return
            # 先创建线程消息队列，确保 PostThreadMessage 能送达。
            msg = MSG()
            user32.PeekMessageW(ctypes.byref(msg), None, 0, 0, PM_NOREMOVE)
        finally:
            self._ready.set()

        try:
            while True:
                ret = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if ret <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        except Exception as exc:  # pragma: no cover - 仅异常路径
            log.exception("热键消息循环异常")
            self._error = exc
        finally:
            if self._hook:
                user32.UnhookWindowsHookEx(self._hook)
                self._hook = None

    def _hook_proc(self, n_code: int, w_param: int, l_param: int) -> int:
        if n_code < 0:
            return int(user32.CallNextHookEx(None, n_code, w_param, l_param))

        try:
            data = ctypes.cast(l_param, ctypes.POINTER(KBDLLHOOKSTRUCT)).contents
            if not self._accept_injected and (data.flags & LLKHF_INJECTED):
                return int(user32.CallNextHookEx(None, n_code, w_param, l_param))

            is_down = w_param in (WM_KEYDOWN, WM_SYSKEYDOWN)
            is_up = w_param in (WM_KEYUP, WM_SYSKEYUP)
            if not is_down and not is_up:
                return int(user32.CallNextHookEx(None, n_code, w_param, l_param))

            result = self._matcher.feed(int(data.vkCode), is_down, bool(self._enabled()))
            if result.trigger:
                try:
                    self._on_trigger()
                except Exception:
                    log.exception("热键回调异常")
            if result.swallow:
                return 1
        except Exception:
            log.exception("键盘钩子处理异常")

        return int(user32.CallNextHookEx(None, n_code, w_param, l_param))
