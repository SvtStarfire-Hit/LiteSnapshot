"""截图开关状态机。

不依赖 Qt，便于单元测试：

    用户开关 × 自动让位 × 外来进程运行
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class GateReason(str, Enum):
    ACTIVE = "active"
    USER_PAUSED = "user-paused"
    YIELDED = "yielded"


@dataclass
class CaptureGate:
    user_enabled: bool = True
    auto_yield: bool = True
    foreign_running: bool = False
    foreign_processes: tuple[str, ...] = field(default_factory=tuple)

    @property
    def effective_enabled(self) -> bool:
        return self.user_enabled and not (self.auto_yield and self.foreign_running)

    @property
    def reason(self) -> GateReason:
        if not self.user_enabled:
            return GateReason.USER_PAUSED
        if self.auto_yield and self.foreign_running:
            return GateReason.YIELDED
        return GateReason.ACTIVE

    @property
    def status_text(self) -> str:
        if self.reason is GateReason.ACTIVE:
            return "截图已启用"
        if self.reason is GateReason.USER_PAUSED:
            return "截图已手动暂停"
        names = "、".join(self.foreign_processes) or "微信"
        return f"已让位给 {names}"

    def set_user_enabled(self, enabled: bool) -> None:
        self.user_enabled = bool(enabled)

    def set_auto_yield(self, enabled: bool) -> None:
        self.auto_yield = bool(enabled)

    def set_foreign(self, running: bool, processes: list[str] | tuple[str, ...] = ()) -> None:
        self.foreign_running = bool(running)
        self.foreign_processes = tuple(processes)
