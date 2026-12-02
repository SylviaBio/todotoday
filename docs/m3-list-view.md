# M3 列表界面
## 1. 目标与文件分布

把 M2 的 TodoStore 接入 M1 外壳，做只读列表、底部添加、空状态横线、长文本换行和纵向滚动；不做 M4/M5/M6。

- `todotoday/ui/wrapping_label.py`：QTextLayout 换行文本，中文/无空格长串均可断行，支持显式 `\n`（含空行）。
- `todotoday/ui/empty_state.py`：自绘淡横线，随可见高度重绘，左键不拦截。
- `todotoday/ui/todo_view.py`：TodoView、TodoRow、TodoInput，以及原生 QScrollArea（左键事件自然冒泡）。
- `todotoday/app.py`：`create_main_window(store=None)` 支持注入；`main()` 才用 default_data_path()；去掉 Esc 退出，保留 Ctrl+Q。
- `tests/test_wrapping_label.py`、`tests/test_empty_state.py`、`tests/test_todo_view.py`、`tests/test_todo_input.py`、`tests/test_app_integration.py`；更新 M1 的 Esc 断言。
- `docs/m3-list-view.md`：本文件。

## 2. 核心接口

- `TodoView(store: TodoStore)`：`refresh()`、`add_current_text()`；由 `FloatingWindow.set_content_widget()` 注入。
- `create_main_window(store: TodoStore | None = None)`：None 时使用 `TodoStore(default_data_path())`；测试传临时 store。
- `WrappingLabel.heightForWidth(width)`：`QTextOption.WrapAtWordBoundaryOrAnywhere`；换行统一为 `\n`，排版时转成 `\u2028`。
- `EmptyStateWidget.paintEvent` 画横线；与 QScrollArea 用 QStackedWidget 切换。
- `TodoInput(QPlainTextEdit)`：1～4 行自动增高；Enter 提交；Cmd/Ctrl+Enter 换行；粘贴保留并规范化换行；Esc 清空、复原 1 行、失焦；`install_shortcuts()` 只保留 Ctrl+Q（macOS ⌘Q）。

## 3. 关键取舍与依据

- 用 QScrollArea + QVBoxLayout，不用 QListWidget：行高随宽度变化，换行、空状态和 M4 行控件更可控。
- 自定义 QTextLayout 换行：QLabel 的 WordWrap 对无空格长串不可靠；WrapAtWordBoundaryOrAnywhere 保证无横向溢出。
- 空白/条目/空状态不拦截左键，原生 QScrollArea 也不额外拦截，事件自然冒泡到 FloatingWindow，复用原生拖动 + 手写兜底；TodoView 不依赖 start_window_move；输入框和滚动条正常消费。
- 添加后对新行 `ensureWidgetVisible()`，不滚到底部：M2 的已完成条目排在新未完成条目之后，滚底会看不到新条目。
- 输入框固定在滚动区外底部，1～4 行自动增高、超过 4 行内部滚动；刷新只读 store.items()；空状态用自绘横线填满可见区域。
- 显式换行先规范 `\r\n`/`\r` 为 `\n`，再转 `\u2028` 交给 QTextLayout，保证高度计算与绘制一致（含连续空行）。
- 保留 240×200，加最小尺寸测试；输入框 4 行封顶时列表区仍可用；Esc 只在输入框内处理，Cmd+Q 退出。

## 4. 验收与测试项

- 手动：空横线铺满且空状态可拖动窗口；回车添加并落盘；空白不添加；长中文/无空格长串换行；显式换行（含空行）显示正确；输入框 1～4 行增高、4 行封顶后内部滚动；多条滚动、输入框固定底部；新条目（含已有已完成数据时）可见；Esc 不退出；Cmd+Q 退出；M1 拖动/缩放/置顶正常。
- 自动（offscreen）：空/非空切换、添加/清空、空白拒绝、重载、排序展示、长文本 heightForWidth、显式换行/空行、无横向滚动条、输入框自动增高与封顶、Enter/Cmd+Enter/粘贴/Esc、纵向滚动、新行 ensureWidgetVisible、空状态/列表区拖动冒泡、最小尺寸、快捷键仅 Ctrl+Q、临时 store 注入。
- 既有 65 个测试保持通过，新增多行输入与显式换行测试全部通过。
