"""检测微信等“需要让位”的进程。"""

from __future__ import annotations

import logging
from pathlib import Path

import psutil
from PySide6.QtCore import QObject, QTimer, Signal

from .config import DEFAULT_YIELD_PROCESSES

log = logging.getLogger(__name__)


def _with_exe(name: str) -> str:
    name = name.strip()
    if not name:
        return ""
    if "." not in Path(name).name:
        return name + ".exe"
    return name


def normalize_process_names(names: list[str] | tuple[str, ...]) -> list[str]:
    out: list[str] = []
    seen: set[str] = set()
    for raw in names:
        name = _with_exe(str(raw))
        if name and name.casefold() not in seen:
            seen.add(name.casefold())
            out.append(name)
    return out


def find_running(names: list[str] | tuple[str, ...]) -> list[str]:
    wanted = {name.casefold() for name in normalize_process_names(names)}
    if not wanted:
        return []
    found: list[str] = []
    try:
        for proc in psutil.process_iter(["name"]):
            try:
                actual = proc.info.get("name") or ""
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
            if actual and actual.casefold() in wanted and actual not in found:
                found.append(actual)
    except Exception:
        log.exception("扫描进程失败")
        return []
    return sorted(found, key=str.casefold)


def matches_process(actual: str, names: list[str] | tuple[str, ...]) -> bool:
    wanted = {name.casefold() for name in normalize_process_names(names)}
    return bool(actual) and actual.casefold() in wanted


class ProcessWatcher(QObject):
    changed = Signal(bool, list)  # (running, matched names)

    def __init__(
        self,
        names: list[str] | tuple[str, ...] | None = None,
        interval_ms: int = 500,
        parent: QObject | None = None,
    ) -> None:
        super().__init__(parent)
        self._names = normalize_process_names(list(names or DEFAULT_YIELD_PROCESSES))
        self._interval_ms = max(200, int(interval_ms))
        self._running = False
        self._matched: list[str] = []
        self._first_poll = True
        self._timer = QTimer(self)
        self._timer.setInterval(self._interval_ms)
        self._timer.timeout.connect(self.poll)

    @property
    def running(self) -> bool:
        return self._running

    @property
    def matched(self) -> list[str]:
        return list(self._matched)

    @property
    def names(self) -> list[str]:
        return list(self._names)

    def set_names(self, names: list[str] | tuple[str, ...]) -> None:
        self._names = normalize_process_names(list(names))
        self.poll(force=True)

    def start(self) -> None:
        self._timer.start()
        self.poll(force=True)

    def stop(self) -> None:
        self._timer.stop()

    def poll(self, force: bool = False) -> None:
        matched = find_running(self._names)
        running = bool(matched)
        changed = running != self._running or matched != self._matched
        self._running = running
        self._matched = matched
        if changed or force or self._first_poll:
            self._first_poll = False
            self.changed.emit(running, matched)
