# 架构

单进程桌面应用：Python 3.12 + PySide6 6.12，依赖仅 `requirements.txt`。

## 分层

- `main.py`：入口，只调用 `todotoday.app.main()`。
- `todotoday/app.py`：组装根。创建 `QApplication`、主窗口、快捷键和 M1 占位样式；M3 在这里把内容控件注入外壳。
- `todotoday/ui/`：界面层。
  - `floating_window.py`：通用无边框浮窗外壳，负责置顶、拖动、边缘缩放、内容插槽和最小尺寸；不包含待办业务。
  - 后续列表、输入框等作为内容控件实现，不修改外壳。
- `todotoday/data/`（M2 起）：条目模型与持久化，不依赖 Qt Widgets。

## 边界

- 外壳只认“内容控件”，不认待办；内容通过 `FloatingWindow.set_content_widget()` 注入。
- 组装根负责把外壳、内容和快捷键连起来；业务代码不直接改窗口 flags。
- 只用 Qt API，不写平台分支；确需 macOS 原生能力时，隔离到独立模块，不新增依赖。
