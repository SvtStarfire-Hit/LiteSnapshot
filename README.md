# S截图（SShot）

> 项目仓库：<https://github.com/SvtStarfire-Hit/LiteSnapshot> · 发布包下载：<https://github.com/SvtStarfire-Hit/LiteSnapshot/releases/latest>

一个面向 Windows 的轻量截图工具：**Alt+A 全局截图**，能力对标微信截图，并在微信运行时**自动让出 Alt+A**，托盘常驻、不退出、不争抢。

- 产品名：S截图
- 内部名 / 进程名：`SShot`
- 版本：0.1.0
- 技术栈：Python 3.10+ / PySide6（Qt 6）/ psutil
- 许可证：Apache License 2.0（见 [LICENSE](LICENSE)）

> 设计目标：**随时按 Alt+A 就能截，微信在运行时把 Alt+A 还给微信。** 截图数据只在本机处理，不上传。

---

## 1. 功能

### 截图

- `Alt+A` 全局触发（低级键盘钩子，不占用系统热键注册）
- 鼠标拖拽框选；选区可移动、8 向缩放
- 全屏压暗 + 十字线 + 放大镜 + 坐标/颜色值
- 选区尺寸角标
- 多显示器：每个屏幕一个覆盖层，选区限制在单个屏幕内
- 高 DPI：按物理像素抓屏，导出不模糊、不裁切

### 标注

| 工具 | 快捷键 | 说明 |
|---|---|---|
| 矩形 | `R` | 空心矩形 |
| 椭圆 | `E` | 空心椭圆 |
| 箭头 | `A` | 起点到终点 |
| 画笔 | `P` | 自由绘制 |
| 高亮 | `H` | 半透明荧光笔 |
| 文字 | `T` | 在选区内点击输入 |
| 马赛克 | `M` | 涂抹区域像素化 |

- 撤销 `Ctrl+Z` / 重做 `Ctrl+Y`
- 工具栏按钮与快捷键等价
- `V` 取消当前工具，回到“移动选区”模式

### 输出

- `Ctrl+C` 复制到剪贴板
- `Ctrl+S` 另存为 PNG
- `Ctrl+P` 贴图（把选区变成置顶小窗）
- 托盘菜单“打开截图文件夹”
- 保存目录默认 `%USERPROFILE%\Pictures\S截图`

### 托盘与运行时控制

托盘菜单：

- 立即截图（手动触发，即使微信让位也允许）
- 暂停 / 启用截图响应
- 打开截图文件夹
- 设置
- 开机自启（写入 HKCU Run）
- 退出

**不弹系统通知。** 运行状态只通过托盘图标右下角状态点、菜单首行文字和鼠标悬停 tooltip 表达；截图成功/保存默认不发声，需要时可在设置打开轻提示音，不会弹气泡或 Toast。

托盘图标右下角状态点：

- 绿色：截图可用
- 灰色：用户暂停
- 橙色：检测到微信，已让出 Alt+A

### 微信共存（核心需求）

启动微信（`WeChat.exe` / `Weixin.exe`）后：

- S截图托盘**不退出**
- 自动检测微信进程（默认每 500ms）
- 截图热键进入“让出”状态：键盘钩子继续监听，但 **Alt+A 直接放行**
- 微信收到 Alt+A，正常打开微信截图
- 微信退出后自动恢复
- 状态点变橙，菜单/tooltip 显示“已让出 Alt+A”，不弹系统通知

实现方式不是 `RegisterHotKey`，而是 `WH_KEYBOARD_LL` 低级键盘钩子：钩子只观察，不注册系统热键，因此不会和微信争抢注册权。让位时返回 `CallNextHookEx`，事件完整交给微信。

> 注意：如果在设置里关闭“微信运行时自动让出”，又手动保持截图启用，微信和本工具可能同时响应 Alt+A。想要稳定共存，请保持自动让位开启。

---

## 2. 快速开始

### 开发运行

```powershell
git clone https://github.com/SvtStarfire-Hit/LiteSnapshot.git
cd LiteSnapshot
powershell -ExecutionPolicy Bypass -File scripts\setup-dev.ps1
.venv\Scripts\python.exe run_dev.py
```

`run_dev.py` 带控制台，便于看日志；日常使用推荐 `run_dev.pyw` 或 `SShot.pyw`（无控制台）。

### 直接启动（已有环境）

```powershell
.venv\Scripts\pythonw.exe SShot.pyw
```

或双击 `panel\启动 S截图.vbs`（隐藏启动，优先使用构建产物）。

### 构建 Windows 可执行文件

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

产物：

```text
dist\SShot\SShot.exe
```

单文件模式：

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1 -OneFile
# 产物：dist\SShot.exe
```

### 创建桌面快捷方式

```powershell
# 有构建产物时自动用 exe，否则回退到开发环境
powershell -ExecutionPolicy Bypass -File scripts\install-shortcut.ps1

# 强制开发版 / 强制 exe
powershell -ExecutionPolicy Bypass -File scripts\install-shortcut.ps1 -Target dev
powershell -ExecutionPolicy Bypass -File scripts\install-shortcut.ps1 -Target exe -StartMenu
```

快捷方式名称：**S截图**，图标：`assets\app.ico`（统一规范：圆角渐变底 + 居中白色大写 S）。

### 打包发布

```powershell
powershell -ExecutionPolicy Bypass -File scripts\package.ps1 -Version 0.1.0
```

输出：

```text
release\SShot-0.1.0-win64.zip
release\SShot-0.1.0-win64.sha256.txt
```

---

## 3. 使用说明

1. 启动后托盘出现 S 图标。
2. 按 `Alt+A`，屏幕变暗，拖动鼠标框选。
3. 选区出现后，按工具快捷键或点工具栏标注。
4. `Ctrl+C` 复制，`Ctrl+S` 保存，`Ctrl+P` 贴图，`Esc` 取消。
5. 微信启动后，托盘显示橙色状态点；此时 Alt+A 交给微信。
6. 需要暂停本工具时，托盘菜单点“暂停截图响应”；恢复同理。

### 键盘速查

| 按键 | 行为 |
|---|---|
| `Alt+A` | 开始截图（被让位时不响应） |
| `Esc` | 取消截图 / 关闭贴图 |
| `Enter` | 确认文字输入 |
| `Ctrl+C` | 复制选区 |
| `Ctrl+S` | 保存选区 |
| `Ctrl+P` | 贴图 |
| `Ctrl+Z` / `Ctrl+Y` | 撤销 / 重做 |
| `R/E/A/P/H/T/M` | 切换标注工具 |
| `V` | 取消工具 |
| 方向键 | 微调选区（`Shift` 加速） |
| 双击选区 | 复制 |
| 贴图窗滚轮 | 缩放 |
| 贴图窗双击 | 关闭 |

---

## 4. 配置与数据

| 项目 | 位置 |
|---|---|
| 配置 | `%APPDATA%\SShot\config.json` |
| 日志 | `%APPDATA%\SShot\logs\sshot.log`（轮转，1.5MB × 3） |
| 默认截图目录 | `%USERPROFILE%\Pictures\S截图` |
| 源码 | `src\sshot\` |
| 构建临时文件 | `build\` |
| 构建产物 | `dist\` |
| 发布包 | `release\` |

配置项：

```json
{
  "capture_enabled": true,
  "auto_yield": true,
  "yield_processes": ["WeChat.exe", "Weixin.exe"],
  "save_dir": "C:\\Users\\<你>\\Pictures\\S截图",
  "play_sound": false,
  "show_magnifier": true
}
```

- `capture_enabled`：截图响应总开关
- `auto_yield`：微信运行时自动让出
- `yield_processes`：让位进程名，可在设置里用逗号/空格分隔
- `save_dir`：默认保存目录
- `play_sound`：复制/保存提示音（默认关闭，可在设置打开）
- `show_magnifier`：框选时显示放大镜

---

## 5. 项目结构

```text
LiteSnapshot/
├─ SShot.pyw                  # 无控制台入口（快捷方式/打包入口）
├─ run_dev.py                 # 开发入口（带控制台）
├─ run_dev.pyw                # 开发入口（无控制台）
├─ src/sshot/
│  ├─ app.py                  # QApplication、控制器、单实例、托盘/热键/进程接线
│  ├─ overlay.py              # 截图覆盖层、选区、标注、工具栏路由
│  ├─ capture.py              # 多屏抓屏、物理像素裁剪、DPR 处理
│  ├─ pin.py                  # 贴图窗
│  ├─ hotkey.py               # WH_KEYBOARD_LL 钩子 + Alt+A 状态机
│  ├─ process_watch.py        # 微信进程检测
│  ├─ gate.py                 # 用户开关 × 自动让位 状态机
│  ├─ annotations.py          # 标注数据与绘制
│  ├─ geometry.py             # 选区几何、手柄、工具栏定位
│  ├─ toolbar.py              # 截图工具栏
│  ├─ tray.py                 # 托盘菜单与状态图标
│  ├─ settings.py             # 设置对话框
│  ├─ autostart.py            # HKCU Run 开机自启
│  ├─ single_instance.py      # QLocalServer 单实例
│  ├─ config.py / paths.py    # 配置、路径
│  ├─ icons.py / theme.py     # 图标、主题
│  └─ logging_setup.py        # 日志
├─ assets/                    # app.png / app.ico
├─ scripts/                   # 环境、图标、构建、快捷方式、打包
├─ panel/                     # 隐藏启动器
├─ tests/                     # 纯逻辑测试
├─ docs/                      # PRD / DESIGN / ADR
└─ dist/ release/             # 产物
```

---

## 6. 实现要点

### 6.1 热键：观察而不是注册

- `WH_KEYBOARD_LL` 全局低级键盘钩子，独立线程 + `GetMessageW` 消息循环。
- `HotkeyMatcher` 维护 Alt 按下状态，Alt+A 只触发一次，避免长按重复。
- 让位时钩子返回 0，不吞事件；正常触发也只吞 A 键，Alt 仍交给系统。
- GUI 更新通过 Qt 队列信号回到主线程，钩子线程不碰 QWidget。

### 6.2 微信让位状态机

```text
effective_enabled = capture_enabled AND NOT (auto_yield AND foreign_running)
```

- `capture_enabled`：用户托盘开关
- `auto_yield`：是否自动让位
- `foreign_running`：`ProcessWatcher` 是否看到微信进程

三种状态：`ACTIVE` / `USER_PAUSED` / `YIELDED`，对应托盘绿/灰/橙状态点。

### 6.3 高 DPI 抓屏

- `QScreen.grabWindow(0)` 返回物理像素 `QPixmap`，其 `devicePixelRatio` 可能为 2。
- 选区坐标是逻辑像素；裁剪时乘以 `scale_x/scale_y`。
- 裁剪后的 `QImage` 强制 `setDevicePixelRatio(1.0)`，否则 `drawImage` 会按 DPR 再缩一次，表现为“只画左上角”。
- 导出时先裁物理像素，再 `painter.scale(scale_x, scale_y)` 画矢量标注，保证清晰。

### 6.4 线程

- 主线程：Qt GUI、托盘、截图会话。
- 钩子线程：键盘事件，只做判定与队列信号。
- 进程监控：`QTimer` 500ms 轮询（psutil），主线程执行。

### 6.5 图标

- 统一图标规范：圆角 22%、对角渐变、白色大写字母、字号 68%。
- `scripts\make_icon.py` 产出 `assets\app.ico`（16–256 全尺寸）、`app.png`、`app-512.png`、`app-128.png`、`app.svg`。
- 桌面快捷方式、exe、托盘共用同一张 `app.ico`；托盘状态点只在运行时叠加，不画进图标。
- S截图配色为翠绿 `#16A34A → #4ADE80`，与已有 A 紫 / C 橙 / D 蓝区分。

---

## 7. 测试

```powershell
.venv\Scripts\python.exe -m pytest -q
```

当前覆盖：

- Alt+A 状态机：首次触发、长按不重复、松开重按、暂停放行
- 选区几何：归一化、夹取、移动、手柄命中、缩放、工具栏/角标定位

手工验证清单见 `docs\DESIGN.md` 的“验收”一节。

---

## 8. 已知限制

- 只支持 Windows 10/11。
- 多显示器时选区限制在单个屏幕；跨屏拼接未实现。
- 不支持滚动截图、长截图、OCR、录屏、圆角窗口自动识别。
- 微信/企业微信的进程名如不同，需要在设置里补充。
- 以普通权限运行；若目标窗口以管理员权限运行，可能无法截取其内容（Windows 限制）。
- 贴图窗是普通置顶窗，不参与窗口管理器的贴边/分组。
- 首次启动会创建配置目录和默认截图目录。

---

## 9. 故障排查

| 现象 | 排查 |
|---|---|
| Alt+A 没反应 | 看托盘状态点是否灰色（暂停）或橙色（微信让位）；看 `%APPDATA%\SShot\logs\sshot.log` |
| 和微信同时弹出截图 | 设置里确认“微信运行时自动让出”开启；不要手动关闭自动让位后继续启用 |
| 截图只显示左上角/空白 | 确认使用当前版本（`capture.py` 已修复 DPR 裁剪）；升级后重启 |
| 托盘图标不显示 | Windows 托盘溢出区里找 S 图标；确认系统托盘可用 |
| 开机自启无效 | 检查 HKCU `Software\Microsoft\Windows\CurrentVersion\Run` 的 `SShot` 值；开发版路径变化后需重设 |
| 打包后闪退 | 用 `dist\SShot\SShot.exe` 的控制台版排查：`python -m PyInstaller` 构建时临时去掉 `--windowed`，或查看日志 |
| 中文路径保存失败 | 检查 `save_dir` 是否存在、是否有写权限 |

日志默认不记录截图内容，只记录尺寸、路径、状态。

---

## 10. 隐私

- 截图只在内存中处理，复制/保存由用户主动触发。
- 不上传、不联网、不包含遥测。
- 日志不含图片像素，仅含尺寸、文件路径、状态。
- 微信进程检测只读取进程名，不读取微信数据。

---

## 11. 路线图

- [ ] 跨屏选区 / 多屏拼接
- [ ] 滚动截图
- [ ] 窗口/控件自动识别
- [ ] OCR 与二维码识别
- [ ] 贴图窗阴影、缩放记忆
- [ ] 安装包（MSIX/Inno Setup）与代码签名

---

## 12. 文档

- `docs\PRD.md`：产品需求与验收标准
- `docs\DESIGN.md`：架构、数据流、线程、坐标、测试
- `docs\adr\ADR-0001-hotkey-and-auto-yield.md`：为什么用低级钩子 + 自动让位

---

## 13. 许可证

本项目基于 [Apache License 2.0](LICENSE) 开源。
