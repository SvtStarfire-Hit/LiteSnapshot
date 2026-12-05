"""路径解析：开发态与 PyInstaller 打包态共用。"""

from __future__ import annotations

import os
import sys
from pathlib import Path


def project_root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def asset_dir() -> Path:
    if getattr(sys, "frozen", False):
        # PyInstaller --add-data "assets;assets"：运行时在 _MEIPASS/assets
        return Path(getattr(sys, "_MEIPASS", project_root())) / "assets"
    return project_root() / "assets"


def asset_path(name: str) -> Path:
    return asset_dir() / name


def app_data_dir() -> Path:
    base = os.environ.get("APPDATA")
    if base:
        return Path(base) / "SShot"
    return Path.home() / ".sshot"


def config_path() -> Path:
    return app_data_dir() / "config.json"


def logs_dir() -> Path:
    return app_data_dir() / "logs"


def default_save_dir() -> Path:
    pictures = Path.home() / "Pictures"
    return pictures / "S截图"


def ensure_dir(path: Path) -> Path:
    path.mkdir(parents=True, exist_ok=True)
    return path
