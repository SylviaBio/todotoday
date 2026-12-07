# TodoToday

一个简洁、美观、随取随用的桌面待办浮窗。

TodoToday 使用 Python 3.12 + PySide6 6.12，无服务端、无账号、无网络请求，数据只在本地保存。

<p align="center">
  <img src="docs/assets/todotoday-preview.png" width="320" alt="TodoToday 预览">
</p>

## 安装

从 [Releases v1.0.0](https://github.com/SylviaBio/todotoday/releases/tag/v1.0.0) 下载安装包：

| 平台 | 安装包 |
|---|---|
| macOS（Apple Silicon） | [TodoToday-1.0.0-macOS-arm64.dmg](https://github.com/SylviaBio/todotoday/releases/download/v1.0.0/TodoToday-1.0.0-macOS-arm64.dmg) |
| Windows（x64） | [TodoToday-1.0.0-windows-x64-setup.exe](https://github.com/SylviaBio/todotoday/releases/download/v1.0.0/TodoToday-1.0.0-windows-x64-setup.exe) |

macOS：打开 DMG，把 `TodoToday` 拖入 `Applications`，若系统提示风险，需要在系统设置—安全性与隐私-安全性中开启“允许从App Store和已知的开发者”安装。Windows：运行安装程序，按向导完成。

安装包未签名：macOS 首次打开需右键 → 打开；Windows 若出现 SmartScreen 提示，选择“仍要运行”。

## 核心功能

- 在底部输入框写一条待办，按 `Enter` 添加；支持 1～4 行多行输入。
- 点击条目文字直接修改；`Enter` 保存，`Cmd/Ctrl+Enter` 换行，`Esc` 取消。
- 点击左侧圆圈标记完成：文字变淡、加删除线，最新完成的条目沉到列表最底部；再点取消。
- 鼠标悬停条目尾部显示 `×`，点击删除；无论完成与否都可删除。
- 顶部垃圾桶一键清空全部，清空后可用胶囊提示条的“撤销”或 `Cmd/Ctrl+Z` 恢复。
- 覆盖添加、修改、勾选、删除、清空的 50 步内存撤销/重做。
- 每次改动立即原子写盘；正常退出或强制退出后，重新打开数据仍在。
- 长文本自动换行，长列表可滚动；空列表显示淡横线空状态。
- 窗口默认 320×420，最小 280×280，始终显示在其他窗口之上。
- 顶部悬停显示窗口控制：macOS 左侧交通灯（关闭/最小化/缩放），Windows/Linux 右侧最小化/最大化/关闭；最大化时直角铺满、不可拖边缩放。
- 应用与窗口使用 todotoday 图标：16/20px 小尺寸取 tray 小图，24px 起取应用大图；macOS 打包使用 `.icns`，Windows 使用 `.ico`。

## 环境要求

- Python 3.12
- PySide6 6.12（版本固定在 `requirements.txt`）
- macOS、Windows 或 Linux

macOS 是主要开发与视觉验收环境；Windows/Linux 使用同一套 Qt 代码，数据路径分支有自动化测试覆盖。

## 本地启动

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python main.py
```

Windows PowerShell：

```powershell
py -3.12 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python main.py
```

首次启动时会在对应平台的数据目录创建 `todos.json`。

## 安装包

macOS（Apple Silicon，产物未签名/未公证）：

```bash
bash packaging/build_macos.sh
# dist/TodoToday-1.0.0-macOS-arm64.dmg
```

Windows（在 Windows 上执行，需要 Inno Setup 6）：

```powershell
powershell -ExecutionPolicy Bypass -File packaging\build_windows.ps1
# dist\TodoToday-1.0.0-windows-x64-setup.exe
```

也可以在 GitHub Actions 手动运行 `build-installers` workflow，下载两端的安装包产物。

安装包未做代码签名：macOS 首次打开需右键 → 打开（或 `xattr -dr com.apple.quarantine /Applications/TodoToday.app`）；Windows 可能提示 SmartScreen，需要“仍要运行”。

## 快捷键

macOS 使用 `Cmd`，Windows/Linux 使用 `Ctrl`。

| 快捷键 | 作用 |
|---|---|
| `Enter` | 提交输入框 / 保存行内编辑 |
| `Cmd/Ctrl+Enter` | 输入框或行内编辑换行 |
| `Esc` | 清空输入并失焦 / 取消行内编辑（不退出应用） |
| `Cmd/Ctrl+Z` | 撤销文字输入或列表操作 |
| `Cmd/Ctrl+Shift+Z` | 重做 |
| `Cmd/Ctrl+Y` | 重做 |
| `Cmd/Ctrl+Q` | 退出应用 |

鼠标操作：点击圆圈完成/取消；点击文字编辑；悬停行尾显示删除 `×`；点击顶部垃圾桶清空全部。

撤销/重做作用于当前聚焦的输入框或行内编辑框；文字历史用尽即停止，不会连带撤销列表。要让快捷键作用于列表，先点击列表空白处或按 `Esc` 移开焦点。撤销历史只保存在本次运行内，重启后清空。

## 数据文件

| 平台      | 默认路径                                                    |
| ------- | ------------------------------------------------------- |
| macOS   | `~/Library/Application Support/TodoToday/todos.json`    |
| Windows | `%APPDATA%\TodoToday\todos.json`                        |
| Linux   | `${XDG_DATA_HOME:-~/.local/share}/todotoday/todos.json` |

数据格式为 `{"version": 1, "items": [...]}`，每个条目包含 `id`、`text`、`completed`、`created_at`。写入使用同目录临时文件、`fsync` 和原子替换，启动时自动清理异常退出遗留的 `.tmp` 文件；如果 JSON 损坏，原文件会备份为 `.corrupt`（必要时 `.corrupt.N`），应用以空列表继续启动。应用面向单实例桌面使用，不处理多实例同时写入同一数据文件的并发合并。

## 运行测试

macOS / Linux：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

Windows PowerShell：

```powershell
$env:QT_QPA_PLATFORM="offscreen"
.venv\Scripts\python -m unittest discover -s tests -p "test_*.py" -v
```

测试使用标准库 `unittest` 和临时目录，不会读写真实待办数据。GitHub Actions 工作流见 `.github/workflows/test.yml`。

## 项目结构

```text
main.py                    启动入口
todotoday/
  app.py                   QApplication、主窗口、图标注入、快捷键组装
  app_icons.py             图标资源路径与多尺寸 QIcon 组装
  assets/icons/            运行期 app/tray PNG
  data/                    模型、JSON 持久化、跨平台路径
  ui/
    floating_window.py     无边框置顶浮窗外壳
    window_controls.py     顶部悬停窗口控制（macOS/Windows/Linux）
    todo_view.py           列表、输入框、顶部栏、浮层和动效控制
    top_bar.py             日期与清空按钮
    todo_row.py            单条待办行、圆圈、删除按钮
    wrapping_label.py      自绘换行文本
    multiline_edit.py      自动增高/按词撤销的编辑控件
    empty_state.py         空状态横线
    overlays.py            悬停提示与清空提示条
    theme.py               颜色、字体、尺寸与滚动条样式
    undo_history.py        内存撤销/重做双栈
    undo_shortcuts.py      撤销/重做焦点仲裁
tests/                     标准库 unittest
docs/                      需求、架构与里程碑文档
```

## 文档

- [需求一页纸](docs/requirements.md)
- [架构](docs/architecture.md)
- [M1 窗口外壳](docs/m1-window-shell.md)
- [M2 数据层](docs/m2-data-layer.md)
- [M3 列表界面](docs/m3-list-view.md)
- [M4 交互](docs/m4-interactions.md)
- [M5 撤销与清空](docs/m5-undo-clear.md)
- [M6 视觉打磨](docs/m6-ui-design.md)
- [M7 整体验收](docs/m7-acceptance.md)
- [M8 窗口控制](docs/m8-window-controls.md)
- [M9 应用图标](docs/m9-app-icons.md)
- [M10 体积与启动](docs/m10-size-and-startup.md)

## 里程碑

当前状态：v1.1 开发中（M10 体积与启动优化，自动化与本地 macOS 打包验证完成）

- [x] M0 搭环境：Python 虚拟环境、安装 PySide6、建立 Git 仓库，把需求一页纸放进仓库
- [x] M1 空壳实验：无边框小窗口，可拖动、可拖边缘调整大小、显示在所有窗口之上
- [x] M2 数据层：条目模型 + 自动保存到本地文件（暂无界面）
- [x] M3 列表界面：显示条目、底部输入框添加、空状态横线、长文本换行、滚动
- [x] M4 交互：点击修改、圆圈标记完成（含样式和下沉）、悬停删除
- [x] M5 撤销与清空全部：多步撤销/重做、清空全部、输入框焦点仲裁
- [x] M6 视觉打磨：先定设计规范（配色、字体、圆角、间距），再统一应用
- [x] M7 整体验收与复盘
- [x] M8 无边框悬停窗口控制：macOS 交通灯 / Windows-Linux 右侧按钮
- [x] M9 应用图标：多尺寸 QIcon、macOS `.icns`、Windows `.ico` 与安装器图标
- [x] M10 压缩程序大小与启动速度：裁剪未使用 Qt/OpenSSL，APP/DMG 约 −26%，补打包后 smoke


## 贡献者

### v1.0版本

Gemini-4-Neon（项目管理、Code Review）

Deepseek-v41-flash-1017（全栈开发）

Claude-Sonnet-5.5（UI设计）

GLM-5.3-flash（测试）
