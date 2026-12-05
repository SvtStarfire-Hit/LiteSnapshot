"""配置读写：JSON 原子写入，损坏配置自动旁路备份。"""

from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from .paths import config_path as default_config_path
from .paths import default_save_dir

DEFAULT_YIELD_PROCESSES = ["WeChat.exe", "Weixin.exe"]


def _normalise_processes(value: Any) -> list[str]:
    if isinstance(value, str):
        value = value.replace("，", ",").split(",")
    if not isinstance(value, (list, tuple)):
        return list(DEFAULT_YIELD_PROCESSES)
    out: list[str] = []
    seen: set[str] = set()
    for item in value:
        name = str(item).strip()
        if not name:
            continue
        if "." not in Path(name).name:
            name += ".exe"
        key = name.casefold()
        if key not in seen:
            seen.add(key)
            out.append(name)
    return out or list(DEFAULT_YIELD_PROCESSES)


def _as_bool(value: Any, default: bool) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, str):
        return value.strip().lower() in {"1", "true", "yes", "on"}
    if isinstance(value, (int, float)):
        return bool(value)
    return default


@dataclass
class AppConfig:
    format_version: int = 1
    capture_enabled: bool = True
    auto_yield: bool = True
    yield_processes: list[str] = field(default_factory=lambda: list(DEFAULT_YIELD_PROCESSES))
    save_dir: str = field(default_factory=lambda: str(default_save_dir()))
    play_sound: bool = True
    show_magnifier: bool = True
    notify_on_yield: bool = True
    first_run: bool = True

    def __post_init__(self) -> None:
        self.capture_enabled = bool(self.capture_enabled)
        self.auto_yield = bool(self.auto_yield)
        self.yield_processes = _normalise_processes(self.yield_processes)
        self.save_dir = os.path.expandvars(os.path.expanduser(str(self.save_dir or default_save_dir())))
        self.play_sound = bool(self.play_sound)
        self.show_magnifier = bool(self.show_magnifier)
        self.notify_on_yield = bool(self.notify_on_yield)
        self.first_run = bool(self.first_run)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AppConfig":
        base = cls()
        return cls(
            format_version=int(data.get("format_version", base.format_version) or 1),
            capture_enabled=_as_bool(data.get("capture_enabled"), base.capture_enabled),
            auto_yield=_as_bool(data.get("auto_yield"), base.auto_yield),
            yield_processes=_normalise_processes(data.get("yield_processes", base.yield_processes)),
            save_dir=str(data.get("save_dir") or base.save_dir),
            play_sound=_as_bool(data.get("play_sound"), base.play_sound),
            show_magnifier=_as_bool(data.get("show_magnifier"), base.show_magnifier),
            notify_on_yield=_as_bool(data.get("notify_on_yield"), base.notify_on_yield),
            first_run=_as_bool(data.get("first_run"), base.first_run),
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def load_config(path: Path | None = None) -> AppConfig:
    path = path or default_config_path()
    if not path.exists():
        return AppConfig()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            raise ValueError("配置根节点不是对象")
        return AppConfig.from_dict(data)
    except Exception:
        # 保留现场，避免用户配置被静默覆盖。
        try:
            backup = path.with_name(f"{path.name}.broken-{time.strftime('%Y%m%d-%H%M%S')}")
            shutil.copy2(path, backup)
        except OSError:
            pass
        return AppConfig()


def save_config(config: AppConfig, path: Path | None = None) -> Path:
    path = path or default_config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(config.to_dict(), ensure_ascii=False, indent=2)
    tmp.write_text(payload + "\n", encoding="utf-8")
    os.replace(tmp, path)
    return path
