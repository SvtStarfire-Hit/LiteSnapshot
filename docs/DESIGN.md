# 设计：S截图（SShot）

- 版本：0.1.0
- 关联：`docs\PRD.md`、`docs\adr\ADR-0001-hotkey-and-auto-yield.md`

## 1. 总体结构

```text
┌─────────────────────────────────────────────────────────────┐
│ main thread (Qt)                                            │
│  QApplication                                               │
│   ├─ AppController                                          │
│   │   ├─ CaptureGate  ← ProcessWatcher (500ms)              │
│   │   ├─ ScreenshotTray                                     │
│   │   ├─ CaptureSession → CaptureOverlay[] + CaptureToolbar │
│   │   ├─ PinWindow[]                                        │
│   │   └─ HotkeyBridge ← queued signal                       │
│   └─ SingleInstance (QLocalServer)                          │
└─────────────────────────────────────────────────────────────┘
              ▲ queued signal
┌─────────────┴───────────────────────────────────────────────┐
│ hook thread                                                 │
│  WH_KEYBOARD_LL → HotkeyMatcher → on_trigger (thread-safe)  │
│  GetMessageW loop；WM_QUIT 退出                             │
└─────────────────────────────────────────────────────────────┘
```

设计原则：

- 钩子线程不碰 QWidget，只通过 Qt queued signal 通知主线程。
- 截图会话是短生命周期对象；结束后释放 overlay、工具栏、标注数据。
- 配置/日志/路径与 UI 解耦，便于测试与打包。
- 纯逻辑（热键状态机、几何、gate、配置）不依赖 QWidget，可用 pytest 覆盖。

## 2. 模块职责

| 模块 | 职责 |
|---|---|
| `app.py` | 应用入口、控制器、单实例、托盘/热键/进程/设置接线、退出清理 |
| `overlay.py` | 覆盖层绘制、框选、移动/缩放、标注交互、工具栏路由、导出 |
| `capture.py` | 多屏抓屏、`ScreenShot`（pixmap/geometry/scale）、逻辑矩形裁剪 |
| `pin.py` | 贴图置顶窗：拖动、滚轮缩放、右键复制/保存、关闭 |
| `hotkey.py` | 低级键盘钩子、Alt+A 状态机、线程消息循环 |
| `process_watch.py` | psutil 进程名检测、500ms 轮询、变化信号 |
| `gate.py` | `capture_enabled × auto_yield × foreign_running` 状态机 |
| `annotations.py` | 标注数据模型、撤销/重做、矢量绘制、马赛克像素化 |
| `geometry.py` | 选区归一化/夹取/移动/缩放、手柄命中、工具栏定位 |
| `toolbar.py` | 截图工具栏按钮、信号 |
| `tray.py` | 托盘菜单、状态图标、无弹窗状态提示 |
| `settings.py` | 设置对话框与配置回写 |
| `autostart.py` | HKCU Run 读写 |
| `single_instance.py` | QLocalServer/QLocalSocket 单实例唤醒 |
| `config.py` / `paths.py` | 配置加载/原子保存；APPDATA/资源路径 |
| `icons.py` / `theme.py` | 程序图标、状态点、工具图标、QSS |
| `logging_setup.py` | 轮转日志、excepthook |

## 3. 截图数据流

```text
Alt+A
  → HotkeyBridge.triggered (queued)
  → AppController._trigger_from_hotkey
  → gate.effective_enabled ? 
      否：return（让位/暂停）
      是：CaptureSession.start()
  → capture_all_screens(): 每个 QScreen → ScreenShot
  → 每个屏幕 CaptureOverlay（全屏、置顶、无边框）
  → 用户框选/标注
  → export_image():
      1. screen.crop_logical(selection)
      2. image.setDevicePixelRatio(1.0)
      3. painter.scale(scale_x, scale_y)
      4. render_annotations(...)
  → copy / save / pin
  → session.finish()
```

### 3.1 坐标系统

- 覆盖层几何：`ScreenShot.geometry`，Qt 逻辑坐标（例如 1920×1080）。
- 抓屏 pixmap：物理像素（例如 3840×2160），`devicePixelRatio=2`。
- 选区：逻辑坐标，相对覆盖层左上角。
- 标注：相对选区左上角的逻辑坐标。
- 导出：
  - 物理裁剪矩形 = `selection * scale_x/scale_y`
  - 裁剪后 DPR 强制 1.0
  - 画笔按 `scale_x/scale_y` 缩放，标注线宽/字号随之清晰

### 3.2 覆盖层层级

- `CaptureOverlay`：`Tool | Frameless | WindowStaysOnTop`，每个屏幕一个。
- `CaptureToolbar`：单独置顶 `Tool` 窗，跟随活动选区。
- `PinWindow`：独立置顶 `Tool` 窗，会话结束后仍存在。

工具栏不放在 overlay 内部，避免被全屏遮罩裁剪，也便于跨屏移动。

## 4. 热键与让位状态机

### 4.1 为什么不用 RegisterHotKey

`RegisterHotKey` 是“注册独占热键”：谁先注册谁得到，后注册失败。微信先启动时，本工具注册失败；本工具先启动时，微信可能注册失败。无法做到“微信在时自动让给微信”。

低级键盘钩子只观察事件，不改变注册归属；让位时直接放行，微信的 `RegisterHotKey` 仍然有效。

### 4.2 状态

```text
effective_enabled = capture_enabled AND NOT (auto_yield AND foreign_running)
```

| capture_enabled | auto_yield | 微信运行 | 结果 |
|---|---|---|---|
| true | true | false | ACTIVE：Alt+A 本工具截图 |
| true | true | true | YIELDED：Alt+A 放行给微信 |
| true | false | true | ACTIVE：本工具截图（可能和微信同时响应） |
| false | * | * | USER_PAUSED：Alt+A 完全放行 |

### 4.3 钩子细节

- `WH_KEYBOARD_LL=13`；Alt 键集合 `{VK_MENU, VK_LMENU, VK_RMENU}`；A=`0x41`。
- 只吞 A 键的 down/up，Alt 本身不吞，避免影响系统菜单。
- 长按 A 不重复触发：`_a_down` 标记，松开后复位。
- `enabled` 是回调，每次事件实时读取 gate，避免线程间共享可变状态。
- 注入事件默认接受（便于自动化测试）；正常物理按键也接受。
- `stop()` 通过 `PostThreadMessageW(WM_QUIT)` 退出消息循环，`join(timeout)`。

## 5. 标注

`Annotation` 保存：

- `tool`：矩形/椭圆/箭头/画笔/高亮/文字/马赛克
- `points`：逻辑坐标点列
- `color`、`width`、`text`、`font_size`

`AnnotationLayer` 用 `items + redo_stack` 实现撤销/重做；新标注会清空 redo。

`render_annotations`：

- 矩形/椭圆：`drawRect` / `drawEllipse`
- 箭头：线段 + 两条箭头边
- 画笔：`drawPolyline`
- 高亮：半透明粗线，`CompositionMode_Multiply` 或普通 alpha
- 文字：`drawText`，背景半透明
- 马赛克：`pixelate_image` 生成像素化图，用 `QPainterPathStroker` 裁剪后绘制

## 6. 托盘与设置

- `ScreenshotTray` 继承 `QSystemTrayIcon`，菜单动作通过无参信号发给控制器。
- 状态点画在图标右下角：绿/灰/橙。
- 设置对话框直接编辑 `AppConfig`，确定后控制器统一保存并刷新 gate/watcher。
- 开机自启写 HKCU，不需要管理员权限。
- 单实例：第二个进程连接 `QLocalServer` 发 `activate`，第一个进程收到后按当前状态打开截图或提示。

### 6.1 图标规范

桌面快捷方式、exe、托盘必须使用同一套几何，来源是本机统一图标规范（`E:\AigcWorkbench\scripts\make-icons.py`）：

- 1024 主图：圆角方形，圆角半径 22%，对角线性渐变，左上柔光。
- 居中白色大写字母，字号 68%，按字形实际包围盒居中；不加取景框、阴影或额外装饰。
- 同时产出多尺寸 ICO（16/24/32/48/64/128/256）、512/128 PNG 与 SVG，托盘和快捷方式共用 `assets\app.ico`。
- S截图使用翠绿 `#16A34A → #4ADE80`，与已有 A 紫 / C 橙 / D 蓝 / S 青绿区分；改色只改 `scripts\make_icon.py` 的 `PALETTE`。
- 托盘状态点由 `icons.state_icon()` 运行时叠加，不画进 `.ico`。

## 7. 错误处理

- 配置 JSON 损坏：备份为 `config.json.broken-<时间戳>`，使用默认配置。
- 配置保存：临时文件 + `os.replace` 原子替换。
- 抓屏失败：跳过该屏幕；全部失败则截图会话不启动。
- 保存失败：托盘提示，日志记录。
- 托盘不可用：启动时弹错误并退出。
- 钩子安装失败：记录日志，托盘仍可用（可手动截图）。
- 线程退出：`aboutToQuit` → controller.shutdown → hotkey.stop/watcher.stop/single.close。

## 8. 打包

- PyInstaller `--windowed --name SShot --icon assets/app.ico --add-data assets;assets`。
- `paths.asset_dir()` 在 frozen 时用 `sys._MEIPASS/assets`。
- 默认 onedir，启动快、便于替换资源；`-OneFile` 可选。
- 发布包只包含 `dist\SShot\*` + README，附 SHA256。
- 开发产物、日志、截图、虚拟环境不进发布包（见 `.gitignore`）。

## 9. 测试与验收

### 自动测试

```powershell
.venv\Scripts\python.exe -m pytest -q
```

- `test_hotkey.py`：Alt+A 触发、长按、松开重按、暂停放行
- `test_geometry.py`：归一化、夹取、移动、手柄、缩放、工具栏/角标

### 手工冒烟

1. 启动 → 托盘图标出现。
2. Alt+A → 覆盖层、提示、十字线、放大镜。
3. 框选 → 尺寸角标、8 手柄、工具栏。
4. R 画矩形 → Ctrl+Z 撤销 → Ctrl+Y 重做。
5. Ctrl+C → 粘贴到画图/聊天，尺寸内容正确。
6. Ctrl+S → 文件出现在默认目录。
7. Ctrl+P → 贴图窗置顶、可拖动/缩放/双击关闭。
8. 启动微信 → 托盘橙色、Alt+A 由微信响应、S截图不弹。
9. 退出微信 → 托盘绿色、Alt+A 恢复。
10. 托盘暂停 → Alt+A 不响应；恢复 → 可用。
11. 双击桌面快捷方式 → 无控制台启动、托盘出现。
12. 构建 exe → 双击可启动、Alt+A 可用。

## 10. 已知设计取舍

- 选区限制单屏：跨屏拼接需要更复杂的坐标/合成模型，v0.1 不做。
- 不使用 OCR/滚动截图：保持依赖小、启动快。
- 不监听鼠标中键/其他手势：避免与用户已有工具冲突。
- 托盘是唯一常驻入口：不提供主窗口，降低存在感。
- 贴图窗不做阴影/动画：减少 GPU/合成问题，优先稳定。
