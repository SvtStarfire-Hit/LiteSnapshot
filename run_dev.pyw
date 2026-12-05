"""源码模式无控制台启动（开机自启/快捷方式用）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from sshot.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
