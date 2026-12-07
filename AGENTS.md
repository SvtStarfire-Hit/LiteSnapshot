# S截图（SShot）项目约定

## 范围

本项目是 Windows 桌面截图工具，产品名「S截图」，进程/包名 `SShot` / `sshot`。入口是托盘，主交互是 `Alt+A`。

## 常用命令

```powershell
# 开发环境
powershell -ExecutionPolicy Bypass -File scripts\setup-dev.ps1
.venv\Scripts\python.exe run_dev.py

# 测试
.venv\Scripts\python.exe -m pytest -q

# 构建 / 快捷方式 / 发布
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
powershell -ExecutionPolicy Bypass -File scripts\install-shortcut.ps1 -Target exe
powershell -ExecutionPolicy Bypass -File scripts\package.ps1 -Version 0.1.0
```

## 硬约束

- 不要用 `RegisterHotKey` 注册 `Alt+A`；必须保留 `WH_KEYBOARD_LL` + 自动让位方案，否则会和微信争抢。
- 微信让位默认开启；托盘在微信运行时不得退出。
- 禁止使用系统通知（`QSystemTrayIcon.showMessage` / Toast / 托盘气泡）；状态只用托盘图标、菜单文字和 tooltip 表达。
- 截图工具条是 `Qt.Tool` 非活动窗口，必须保留 `WA_AlwaysShowToolTips`，否则悬停 tooltip 会被 Windows 吞掉。
- 钩子线程不得直接操作 QWidget；只能通过 Qt queued signal 回主线程。
- 高 DPI 导出必须走物理像素裁剪 + `setDevicePixelRatio(1.0)`，否则会退回“只画左上角”的 bug。
- 图标必须遵循本机统一规范：圆角 22% + 对角渐变 + 居中白色大写字母（字号 68%），不加取景框/阴影；生成入口是 `scripts\make_icon.py`，桌面快捷方式、exe、托盘共用 `assets\app.ico`。
- 截图数据不得上传；日志不得记录像素内容。
- 源码进 `src/sshot/`，构建产物进 `dist/`，发布包进 `release/`；这些产物目录已被 `.gitignore` 忽略。

## 结构

- `src/sshot/app.py`：控制器与入口
- `src/sshot/overlay.py`：截图覆盖层
- `src/sshot/capture.py`：抓屏/裁剪/DPR
- `src/sshot/hotkey.py`：钩子与 Alt+A 状态机
- `src/sshot/gate.py` + `process_watch.py`：让位状态机与微信检测
- `docs/`：PRD、设计、ADR

## 验证

改完先跑 `pytest -q`；涉及截图链路的改动，按 `docs\DESIGN.md` 第 9 节手工冒烟，至少覆盖：Alt+A、框选、复制、保存、贴图、微信让位、托盘暂停。
