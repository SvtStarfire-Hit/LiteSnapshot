"""允许 `python -m sshot` 启动。"""

from .app import main

if __name__ == "__main__":
    raise SystemExit(main())
