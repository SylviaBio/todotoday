# 架构

TodoToday 是一个单进程 PySide6 桌面应用：Python 3.12 + PySide6 6.12，依赖只有 `requirements.txt` 中的 PySide6 及其绑定包。没有服务端、数据库、网络请求、账号系统或后台进程。

## 1. 总体分层

```text
main.py
  └─ todotoday.app
       ├─ QApplication / 主窗口 / 快捷键组装
       ├─ todotoday.data          纯 Python 数据层
       │    ├─ models.py          TodoItem
       │    ├─ store.py           TodoStore、校验、原子写入、损坏备份
       │    └─ paths.py           default_data_path()
       └─ todotoday.ui
            ├─ floating_window.py   通用浮窗外壳（不认待办）
            ├─ window_controls.py   顶部悬停窗口控制、平台布局
            ├─ todo_view.py         待办内容控制器与布局
            ├─ top_bar.py           日期与清空按钮
            ├─ todo_row.py          单条待办行
            ├─ wrapping_label.py    自绘换行文本
            ├─ multiline_edit.py    自动增高/按词撤销的编辑基类
            ├─ empty_state.py       空状态横线
            ├─ overlays.py          悬停提示与清空提示条
            ├─ theme.py             颜色、字体、尺寸、滚动条 QSS
            ├─ undo_history.py      内存双栈历史
            └─ undo_shortcuts.py    应用级撤销/重做事件过滤器
```

依赖方向：

- `todotoday.data` 不导入 PySide6，可脱离界面单独测试。
- `theme.py` 是视觉常量叶子模块，不包含业务逻辑。
- `FloatingWindow` 只认识“内容控件”和窗口控制，不知道待办、输入框或历史。
- `WindowControls` 只发出关闭/最小化/最大化信号，由外壳连接窗口动作。
- `TodoView` 是内容控制器：持有注入的 `TodoStore` 和 `UndoHistory`，组合行、输入框、顶部栏和浮层。
- `TodoRow` 只发出用户意图信号，不直接读写 store。
- `app.py` 是唯一组装根，负责把 QApplication、窗口、store 和快捷键接起来。

## 2. 入口与组装

- `main.py`：只调用 `todotoday.app.main()`，便于作为脚本或模块启动。
- `todotoday/app.py`：
  - `create_main_window(store=None, animations_enabled=True, platform=None)` 创建 `FloatingWindow`；测试可注入 `darwin`/`windows`/`linux`。
  - 未注入 store 时使用 `TodoStore(default_data_path())`；测试注入临时 store，避免碰真实数据。
  - 创建 `TodoView` 并注入外壳；默认 320×420，最小 280×280。
  - 连接 `FloatingWindow.closing` 到 `TodoView.prepare_for_close()`，关闭时取消未提交编辑。
  - `install_shortcuts()` 安装 `Ctrl+Q`（macOS 映射为 Cmd+Q）和 `UndoRedoShortcuts`。
- `main()` 创建 QApplication、主窗口和快捷键，进入事件循环。

### 2.1 应用图标

- `todotoday/app_icons.py` 只负责资源定位和 QIcon 组装，不依赖窗口或待办业务。
- 开发态从 `todotoday/assets/icons/` 读取；PyInstaller 冻结态从 `sys._MEIPASS/todotoday/assets/icons/` 读取。
- `build_window_icon()` 组合 10 个逻辑尺寸：16/20 使用 `tray/tray-color-*.png`，24/32/48/64/128/256/512/1024 使用 `app/png/todotoday-icon-*.png`。
- 每个 PNG 先由 `QPixmap` 解码并检查 `isNull()`，再 `addPixmap()`；损坏文件被跳过，全部缺失时返回空 QIcon，不阻塞启动。
- `create_main_window(..., window_icon=None)` 允许注入已加载的图标；`main()` 中 `configure_application()` 只加载一次，再传给窗口，避免重复读盘。
- `FloatingWindow` 不读取图标文件，保持纯 UI；图标统一由 `app.py` 注入。
- macOS 打包态以 `BUNDLE.icon` 写入的 `todotoday.icns` 为准；Windows exe/安装器使用 `todotoday.ico`；Linux 只做运行时 QIcon 和 `setDesktopFileName("todotoday")`。

## 3. 数据层

### 3.1 模型与存储

- `TodoItem` 是 frozen dataclass，字段固定为 `id`、`text`、`completed`、`created_at`。
- `TodoStore` 负责：
  - `items()`、`get(id)`、`snapshot()`
  - `add(text)`、`update_text(id, text)`、`set_completed(id, completed)`、`toggle_completed(id)`、`delete(id)`、`clear()`
  - `restore(items)` 供撤销/重做整体恢复。
- 空白文本抛 `ValueError`；未知 id 抛 `KeyError`；写盘失败时内存状态回滚。
- `items()` 的排序规则：
  - 未完成组按 `created_at` 升序；
  - 已完成组按条目在持久化 `_items` 中的完成动作顺序排列，最新勾选的条目沉到最底部；
  - 取消完成后回到未完成组，仍按创建时间排列。

### 3.2 持久化

- 文件格式固定为 `{"version": 1, "items": [...]}`，条目只有上述四个字段。
- `created_at` 使用 UTC ISO 8601；新增条目保证创建时间严格递增。
- 每次增删改、完成切换、清空、恢复后立即保存。
- 原子写入：同目录临时文件 → `fsync` → `os.replace`；失败时回滚内存并清理临时文件。
- 文件不存在时返回空列表。
- 非法 JSON、结构/类型错误、`version` 缺失或不为 1、重复 id、空白文本等损坏文件，会备份为 `.corrupt`（必要时 `.corrupt.N`），然后以空列表启动。
- `snapshot()` / `restore()` 保留原 id 与 `created_at`；非法恢复抛 `ValueError` 且不改内存/磁盘。
- 撤销历史只存在内存中，不写入 JSON；重启后历史为空，但数据和完成顺序保持。

### 3.3 跨平台路径

`todotoday/data/paths.py` 只依赖标准库：

| 平台 | 路径 |
|---|---|
| macOS | `~/Library/Application Support/TodoToday/todos.json` |
| Windows | `%APPDATA%\TodoToday\todos.json`（`APPDATA` 缺失时回退用户目录） |
| Linux | `${XDG_DATA_HOME:-~/.local/share}/todotoday/todos.json` |

## 4. 外壳层

`todotoday/ui/floating_window.py` 是无边框、始终置顶的通用外壳：

- flags 为 `FramelessWindowHint | WindowStaysOnTopHint`，启用 `WA_TranslucentBackground`。
- `paintEvent()` 用圆角路径和线性渐变绘制背景，再以 0.5px 内缩绘制 1px 描边；渐变顶部 120px 色带按实时窗口高度换算。
- 内容通过 `set_content_widget()` 注入；外壳负责旧控件销毁和新控件布局，不读取待办数据。
- 顶部预留固定 26px 控制带：8px 边缘缩放区 + 18px 悬停控制区；`TodoView` 顶部再留 6px。顶部栏仍为 26px。
- `window_controls.py` 的 `WindowControls` 是绝对定位子控件，显示/隐藏只改透明度，不参与布局，因此不会引起顶部栏或列表抖动。
- 拖动优先调用 `QWindow.startSystemMove()`，失败时退回手写拖动；最大化状态下不拖动、不缩放。
- 缩放完全手写，支持四边和四角，遵守最小尺寸；控制层左右内缩 8px，不遮挡侧边缩放区。
- 最大化时 `corner_radius=0`、不绘制外描边，避免四角透明缝隙；还原时恢复 28px 圆角和原 geometry。
- 关闭时发出 `closing` 信号，由组装根连接内容收尾；外壳不感知待办业务。
- 不修改内容控件内部的业务行为；窗口移动/缩放与待办编辑互不耦合。

## 5. 表现层与内容控制器

### 5.1 `theme.py`

集中维护：

- 字体族、字号、400/500 字重；
- 外壳渐变、文字、图标、输入框、提示层颜色；
- 圆角、内边距、行高、滚动条、按钮和动效时长；
- 共享滚动条 QSS。

窗口、标签、自绘控件和 QSS 共用同一组常量，避免散落魔法数字。

### 5.2 `top_bar.py`

- `TopBar` 固定 26px，高包含日期和清空按钮。
- `DateLabel` 使用固定星期映射，格式如 `12月2日 周三`，不依赖系统 locale；60 秒定时检查日期变化。
- `ClearButton` 自绘 Tabler 风格垃圾桶，按 enabled/hover 换颜色，不使用 emoji 或系统 `QToolTip`。
- 顶部栏空白区的鼠标按下不消费事件，继续冒泡给外壳拖动。

### 5.3 `todo_view.py`

`TodoView` 是内容控制器和布局容器：

- 顶部栏、列表页/空状态页、底部输入框、两个绝对定位浮层。
- `QStackedWidget` 在空状态和滚动列表之间切换。
- 列表滚动区始终为 5px 纵向滚动条预留宽度；列表内容右侧留 7px 内边距，使 `×`、滚动条槽和顶部垃圾桶保持固定列。
- `TodoInput` 固定在列表下方，1～4 行自动增高；`Enter` 提交，`Cmd/Ctrl+Enter` 换行。
- `refresh()` 从 `store.items()` 重建所有行；空列表切到空状态并禁用清空按钮。
- 用户操作先提交当前行内编辑，再取快照、调用 store、成功后登记历史，最后刷新/播放动效。
- `undo()` / `redo()` 先结算动画和编辑，再调用 `UndoHistory`；恢复成功后刷新。
- `clear_all()` 空列表直接返回；否则快照、清空、记录历史、刷新并显示胶囊提示条。
- 管理三组计时器：删除悬停轮询、垃圾桶悬停提示延迟、清空提示条寿命。
- 管理行动画：完成收行/沉底展开、删除收起、新增展开；统一 `_settle_animations()` 打断旧动画。

### 5.4 `todo_row.py`

- `TodoRow` 由一个自绘圆圈、换行文本/行内编辑栈和删除按钮组成。
- 横向固定为 20px 圆圈 + 12px 间距 + 自动换行文字 + 8px + 24px 删除占位。
- `CompletionCircle` 自绘圆环、完成填充和居中浅白小勾。
- `WrappingLabel` 负责文字、完成态颜色和逐行删除线；点击发出编辑请求。
- `TodoEdit` 复用 `AutoGrowingTextEdit`，Enter 保存、Cmd/Ctrl+Enter 换行、Esc 取消、失焦保存。
- `DeleteButton` 固定 24px 占位，约 12px 纯线条 `×`；行悬停延迟显示，指针指向时强调。
- 行只发出 `toggle_requested`、`delete_requested`、`edit_requested`、`edit_saved`、`edit_cancelled` 等信号，不直接操作 store。

### 5.5 `wrapping_label.py`、`multiline_edit.py`、`empty_state.py`

- `WrappingLabel`：用 `QTextLayout` 和 `WrapAtWordBoundaryOrAnywhere` 实现长中文/无空格长串换行；自绘完成态颜色混合和逐行删除线扫过。
- `AutoGrowingTextEdit`：QPlainTextEdit 子类，按 22px 行高和额外 chrome 高度计算 1～4 行；提供 `heightChanged`、粘贴换行规范化、按词/数字段撤销分组和 IME 处理。
- `TodoInput` 在基类上增加占位文字、Enter 提交、Esc 清空并失焦。
- `EmptyStateWidget`：自绘淡横线铺满可见区域，不创建大量子控件；鼠标按下冒泡给外壳拖动。

### 5.6 `overlays.py`

- `HoverTip`：垃圾桶悬停提示，绝对定位在按钮下方，右对齐并夹紧在内容区；用 `QVariantAnimation` 驱动自绘透明度。
- `ClearNotice`：清空后的“已清空 · 撤销”胶囊提示条，内容宽度自适应，水平居中在输入框上方；点击撤销只发出 `undo_requested`。
- 两个浮层都不参与布局、不抢焦点；透明度由自绘 painter 控制，不使用 `QGraphicsOpacityEffect`。

### 5.7 `window_controls.py`

- `WindowControls` 是顶部悬停带内的透明容器，包含三个无焦点自绘 `WindowControlButton`。
- 平台由 `platform` 参数注入并归一化为 `darwin`、`windows`、`linux`；绘制代码不直接读取 `sys.platform`。
- macOS：左侧 `关闭 → 最小化 → 最大化/还原` 交通灯；12px 圆点、三色、整组悬停显示 `×`/`−`/斜向箭头，非激活时变淡。
- Windows/Linux：右侧 `最小化 → 最大化/还原 → 关闭` 扁平按钮；关闭悬停使用 Windows 语义红色。
- 悬停带淡入 140ms、淡出 100ms、激活变化 120ms，均由自绘透明度控制；不使用 `QGraphicsOpacityEffect`。
- 按钮 `Qt.FocusPolicy.NoFocus`，点击窗口控制不会让输入框/行内编辑失焦保存；隐藏状态下点击透传给外壳拖动。
- 信号：`close_requested`、`minimize_requested`、`maximize_restore_requested`；外壳分别连接 `close()`、`showMinimized()`、`toggle_maximized()`。
- `handle_shell_leave()` 由 `FloatingWindow.leaveEvent()` 同步调用，兜住 macOS 快速甩出时子控件漏发 `leaveEvent` 的情况。

## 6. 历史与快捷键

### 6.1 `undo_history.py`

- 纯 Python 双栈，默认上限 50；`record()` 记录修改前快照并清空重做栈。
- `undo()` / `redo()` 先调用 `restore`，成功后才移动两个栈；失败时历史不变。
- 快照是 `TodoItem` 元组，保留 id、文本、完成状态和创建时间；历史不持久化。

### 6.2 `undo_shortcuts.py`

- 应用级事件过滤器，匹配 `Ctrl+Z`、`Ctrl+Shift+Z`、`Ctrl+Y`（macOS 由 Qt 映射为 Cmd）。
- `QPlainTextEdit` 会接受标准键的 `ShortcutOverride`，因此不用普通窗口 QShortcut，而是在 KeyPress 阶段统一处理。
- 焦点仲裁：
  - 编辑器有可撤销文字时，撤销/重做只作用于文字；
  - 编辑器正在输入、只有 undo 没有 redo 时，重做被消费，避免误改列表；
  - 编辑器无对应历史时停止，不落到列表；焦点不在编辑器时才作用于列表。
- 只在事件接收者属于当前主窗口时处理，避免多窗口或测试串扰。

## 7. 数据流与事件流

### 7.1 启动

```text
main.py
  → app.main()
  → QApplication
  → create_main_window()
  → TodoStore(default_data_path())
  → TodoView(store)
  → FloatingWindow.set_content_widget(view)
  → window.closing.connect(view.prepare_for_close)
  → install_shortcuts()
  → window.show()
```

启动时 `TodoStore` 读取并校验 JSON；损坏文件先备份再以空列表继续，界面显示空状态。

### 7.2 一次用户修改

```text
用户操作（回车/编辑/圆圈/删除/清空）
  → TodoView 先提交当前编辑并结算动画
  → store.snapshot() 取修改前状态
  → TodoStore 修改并原子写盘
  → 成功后 history.record(修改前快照)
  → TodoView.refresh() 从 store.items() 重建视图
  → 可选：播放完成/新增/删除动效
```

写盘失败时 `TodoStore` 回滚内存，`TodoView` 不记录历史、不播放成功动效。

### 7.3 撤销/重做

```text
Cmd/Ctrl+Z / Cmd/Ctrl+Shift+Z / Cmd/Ctrl+Y
  → UndoRedoShortcuts 按焦点选择编辑器或列表
  → TodoView.undo()/redo()
  → TodoView 提交编辑、结算动画
  → UndoHistory 调用 TodoStore.restore()
  → 恢复成功后移动双栈并 refresh()
```

### 7.4 渲染与动效

- `refresh()` 重建行并切换空/列表页，是界面对 store 的唯一同步入口。
- 行折叠/展开用 `QVariantAnimation` 驱动 `setFixedHeight()`；透明度用控件自绘属性，不叠加图形效果。
- 任何新交互先 `_settle_animations()`，防止旧回调触碰已删除的行。
- `animations_enabled=False` 时所有过渡同步完成，供旧测试和确定性验收使用；`finish_animations()` 可立即结算。

## 8. 边界与非目标

- 数据层不依赖 Qt；UI 层不直接写 JSON 文件。
- 外壳不包含待办业务；待办控件不修改窗口 flags。
- 只有 `paths.py` 按平台分支；其余代码使用统一 Qt API。
- 窗口控制只属于外壳层；`WindowControls` 不读取 store，不修改待办状态。
- 不引入网络、数据库、账号、主题切换、提醒、标签、多选、设置窗口或历史持久化。
- JSON schema 保持 `version: 1`，不因视觉或动效需求增加字段。
- 单实例桌面定位：不提供多实例文件锁或并发写合并；退出应用时未提交的行内编辑草稿按取消处理，不自动落盘。

## 9. 测试与 CI

- 测试使用标准库 `unittest`，全部临时目录隔离数据。
- Qt 测试设置 `QT_QPA_PLATFORM=offscreen`；旧测试用 `animations_enabled=False` 保持同步行为。
- 主要覆盖：
  - 数据层 CRUD、排序、原子写、损坏备份、SIGKILL 重载；
  - 列表布局、输入/编辑、完成顺序、删除悬停、浮层和快捷键仲裁；
  - 外壳渐变、圆角、flags、拖动/缩放几何、最大化/还原、关闭/最小化；
  - 三种平台的窗口控制布局、图标语义、悬停淡入淡出和顶部热区仲裁；
  - 应用集成、最小窗口和滚动条列对齐；
  - 动效进度、打断结算和真实落盘顺序；
  - 图标资源路径、多尺寸选择、损坏/缺失兜底和打包资源清单；
  - 打包后 `--smoke-test` 的图标/数据自检。
- 本地命令：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

- GitHub Actions 在 Ubuntu 上安装 Qt 运行库并以 offscreen 模式运行完整测试；工作流位于 `.github/workflows/test.yml`。

## 10. 图标与打包

- 运行期图标位于 `todotoday/assets/icons/`，只保留实际加载的 `app/png/todotoday-icon-{24..1024}.png` 与 `tray/tray-color-{16,20}.png`。
- `packaging/icons/` 存放构建期资源：Windows `.ico`、macOS `.icns`/`.iconset`、未使用的 tray PNG 和 SVG 母版，不进入运行期 payload。
- `packaging/TodoToday.spec` 使用 `os.path.join(ROOT, ...)` 定位所有资源；`datas` 只收集运行期 PNG。
- `EXE.icon` 仅在 `sys.platform == "win32"` 时传入 `.ico`，其他平台为 `None`；macOS 的 `BUNDLE.icon` 指向 `.icns`。
- `packaging/verify_icons.py` 在构建前校验 PNG 尺寸、ICO 帧、ICNS 帧和 iconset 完整性；本地脚本和 CI 都调用。
- Windows `build_windows.ps1` 与 `build-installers.yml` 统一走 `packaging/TodoToday.spec`，不再使用 CLI 参数；Inno Setup 使用 `SetupIconFile` 设置安装器图标。
- Linux 暂不提供安装脚本，只设置运行时 QIcon 和 `setDesktopFileName("todotoday")`。
- M10 在 spec 中过滤 translations、imageformats、QtNetwork/TLS、OpenSSL、QtSvg、QtDBus Python 绑定、minimal/touch 插件；保留 macOS QtDBus.framework、libqoffscreen、unicodedata 和 10 张运行期 PNG。
- `packaging/build_macos.sh`、`build_windows.ps1` 与 CI 在打包后运行 `--smoke-test`，并检查 APP ≤ 60 MiB、DMG ≤ 24 MiB。
- `packaging/bench_startup.py` 记录源码/打包态启动数据，`docs/m10-baseline.json` 保存前后对比。
