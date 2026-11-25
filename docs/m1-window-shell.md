# M1 窗口外壳
## 1. 目标与文件分布

在 macOS/Windows/Linux 上提供一个可拖动、可手动缩放、始终置顶的无边框空窗口，不含待办功能。

- `todotoday/ui/floating_window.py`：通用 `FloatingWindow` 外壳（flags、拖动、缩放、内容插槽）。
- `todotoday/app.py`：组装 QApplication、窗口、快捷键、M1 占位配色；M3 在此注入内容。
- `main.py`：仅入口。
- `tests/test_floating_window.py`：离屏自动化测试。

## 2. 核心接口

- `FloatingWindow.set_content_widget(widget)` / `content_widget()`：放入/读取内容控件，内容区从 9px 开始。
- `FloatingWindow.start_window_move() -> bool`：原生窗口移动；供 M3 内容空白区复用。
- 常量 `EDGE_MARGIN = 8`、`CONTENT_MARGIN = 9`；缩放夹紧依据 `minimumSize()`。

## 3. 关键取舍与依据

- macOS 实测 `startSystemResize()` 返回 `False`，因此三端统一手写边缘/角缩放，只维护一条路径。
- 移动优先 `QWindow.startSystemMove()`（Cocoa 实测真实按下时返回 `True`），失败才手写拖动；兜底有离屏测试。
- 普通窗口 + `WindowStaysOnTopHint`，不用 `Qt.Tool`：实测置顶 level 8，Tool 单独 level 3，两者都开置顶同为 8；全屏 Space 另立实验。
- 显式 `Ctrl+Q`（macOS 映射 ⌘Q）和 `Esc`，不使用 `StandardKey.Quit`；Esc 是 M1 临时行为。
- 初始 320×420、最小 240×200；背景色 `#FFF8E1` 是 M1 占位，M6 换设计规范；不加占位文字。
- 内容区预留 9px，M3 子控件不会遮住缩放环；可交互子控件消费点击，空白处才拖动。

## 4. 验收与测试项

- 手动：便签压在普通 App 窗口上；任意空白处拖动；四边四角缩放且不小于 240×200；Cmd+Q/Esc 退出。
- 自动（offscreen）：窗口 flags、初始/最小尺寸、边角命中、缩放几何与夹紧、强制禁用原生移动后的兜底拖动、内容 9px 边距。
- Windows/Linux 实机拖动/置顶留到 M7 验证。
