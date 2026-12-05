"""源码模式启动（保留控制台，方便看日志）。"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "src"))

from sshot.app import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
