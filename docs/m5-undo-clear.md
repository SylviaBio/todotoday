# M5 撤销、重做与清空全部

## 1. 目标与文件分布

为列表补上内存多步撤销/重做和一键清空全部；复用 M2 的 `store.snapshot()` / `store.restore()`，不改数据层和 `FloatingWindow`，不做确认窗、清除已完成、退出清空、历史持久化或视觉精修。

- `todotoday/ui/undo_history.py`：纯 Python 的 `UndoHistory`，双栈、50 步上限，不依赖 Qt。
- `todotoday/ui/todo_view.py`：接入历史记录；新增 `undo()`、`redo()`、`clear_all()` 和顶部“清空全部”按钮；`refresh()` 同时同步按钮启用态。
- `todotoday/ui/undo_shortcuts.py`：`UndoRedoShortcuts`，应用级事件过滤器，负责快捷键匹配和输入框焦点仲裁。
- `todotoday/ui/multiline_edit.py`：按词/数字段结束编辑块，提供 `finish_undo_group()`；让输入框文字撤销不再一次清空全部。
- `todotoday/app.py`：`install_shortcuts()` 在 Ctrl+Q 之外安装撤销/重做路由器。
- `tests/test_undo_history.py`、`tests/test_undo_shortcuts.py`；扩展 `tests/test_todo_view.py`、`tests/test_app_integration.py`。
- `docs/m5-undo-clear.md`：本文件。

## 2. 核心接口

- `UndoHistory(limit=50)`：`record(snapshot)`、`undo(current, restore) -> bool`、`redo(current, restore) -> bool`、`can_undo`、`can_redo`。`record()` 清空重做栈；双栈都用 50 步上限。`undo/redo` 先调用 `restore`，成功后才移动两个栈，落盘失败时历史保持不变。
- `TodoView`：所有用户改动先取 `store.snapshot()`，`store` 调用成功后再 `history.record(before)`；编辑文字仅在规范化后确实变化时记录。
- `TodoView.undo()` / `redo()`：先提交当前行内编辑，再取当前快照调用 `history.undo/redo`；成功则 `refresh()`，栈空时静默返回 `False`，不写盘。
- `TodoView.clear_all()`：先提交编辑；列表为空直接返回；否则记录快照并 `store.clear()`，刷新到空状态横线。清空、勾选、删除完成后若底部输入框仍有焦点则主动失焦。
- `UndoRedoShortcuts`：匹配 Ctrl+Z、Ctrl+Shift+Z、Ctrl+Y；macOS 上沿用 Qt 的 Ctrl→Cmd 映射。焦点在 `TodoInput`/`TodoEdit` 且其文档有可撤销文字时优先撤销文字；无可撤销文字时落到列表撤销。重做仅在编辑器有 redo 时交给编辑器；编辑器只有 undo（正在打字）时拦截，避免误操作列表；两者都无才走列表重做。
- `AutoGrowingTextEdit`：每次按键都立即 `beginEditBlock()/joinPreviousEditBlock()` + `endEditBlock()`，不跨按键保持打开的编辑块；同一单词/数字段通过 `joinPreviousEditBlock()` 合并成一步，空格归入后一个词，标点留在当前词内。`finish_undo_group()` 只重置分组状态，并在鼠标点击、失焦、粘贴、保存、撤销/重做等时机调用。`TodoInput` 在 IME 预编辑期间隐藏占位文字，提交或取消后恢复。

## 3. 关键取舍与依据

- 快照保留原 `id` 与 `created_at`，撤销删除、清空后条目顺序、完成状态和后续编辑都与原状态一致；`restore()` 立即落盘，界面刷新后与磁盘同步。
- 修改操作成功后才登记历史，但快照在操作前获取。写盘失败时 `TodoStore` 已回滚内存，历史也不留下脏记录；新改动成功才清空重做栈。
- 清空前先 `_commit_active_edit()`，不丢行内编辑；这次编辑与清空各自成为一步，撤销清空恢复的是编辑后的完整列表。
- 空列表、空白输入、未变化的编辑、栈空时的撤销/重做都不产生历史，也不触发 `restore()` 写盘。
- 撤销/重做不重建 `TodoInput`，只 `refresh()` 列表；刚回车添加后输入框已 `clear()`，文字历史被重置，因此焦点仍在空输入框时 Ctrl+Z 会落到列表。
- 焦点仲裁按方向判断：Undo 只在编辑器有 undo 时撤销文字，否则撤销列表；Redo 只在编辑器有 redo 时重做文字，编辑器只有 undo 时消费掉按键，二者都无时重做列表。这样撤空输入框后再次 Ctrl+Z 能继续撤销列表，也不会在打字时误改列表。
- `QPlainTextEdit` 默认会把整段连续输入合并成一步。现在每次按键都在当前 `keyPressEvent` 内关闭 edit block，保证 `textChanged` 和重绘立即发生；仅当仍是同一 token、无选区、光标未移动且已有 undo 时，用 `joinPreviousEditBlock()` 把这一步并入上一个步骤。这样输入实时可见，`我要123` 的“123”、`write my paper. and check it` 的最后一个单词仍各是一步。
- 初始化时 `setDocumentMargin(0)` 会留下一个空 undo 步，现用 `clearUndoRedoStacks()` 清掉，避免空输入框抢占列表撤销。
- 不能用普通 `QShortcut` 接管撤销/重做：`QPlainTextEdit` 会接受这些标准键的 `ShortcutOverride`，窗口快捷键在输入框聚焦时收不到事件。因此用应用级事件过滤器统一匹配、分流并消费按键；只在事件接收者属于当前窗口时处理，避免后续多窗口或测试中串扰。
- 清空、勾选、删除属于列表级操作，完成后主动让 `TodoInput` 失焦；点击空状态或列表空白区也清除输入焦点。事件过滤器只清除焦点并返回 `False`，拖动事件继续冒泡，不影响 M1 窗口拖动。
- 输入法预编辑（IME preedit）期间隐藏 `TodoInput` 占位文字，提交/取消后恢复，避免中文输入时占位提示与组合文本重叠。
- “清空全部”放在列表上方右侧的紧凑工具行，基础按钮样式，列表为空时禁用；不加确认窗，由撤销兜底。240×200 下工具行固定高度，列表仍可滚动，不产生横向滚动。
- 不改 `todotoday/data/` 和 `FloatingWindow`，无新依赖，撤销历史只存在本次运行内。

## 4. 验收与测试项

- 手动：添加、编辑、勾选、删除、清空后分别 Ctrl+Z/Cmd+Z 逐步回退；Ctrl+Shift+Z、Ctrl+Y/Cmd+Y 逐步恢复；新改动后重做栈失效；清空全部后 Cmd+Z 恢复全部条目和勾选状态；重启后状态与最后一次撤销/重做一致。
- 手动焦点：刚回车添加后直接 Cmd+Z 撤回添加，Cmd+Y/Cmd+Shift+Z 恢复；输入框或行内编辑框打字时 Cmd+Z 只撤销文字；240×200 下按钮、列表、输入框均可见，无横向滚动，空状态/空白区仍可拖窗。
- 自动（offscreen）：双栈上限、重做清空、栈空不写盘、restore 失败不动栈；添加/编辑/勾选/删除/清空各自的撤销重做、持久化重载、未变化不记录、清空时编辑先提交；按钮空态禁用、清空后空状态、撤销清空恢复已完成项；事件过滤器在输入框有可撤销文字时走编辑器、无历史时走列表；Ctrl+Shift+Z 和 Ctrl+Y 都可用；英文按词、`我要123` 只撤数字、IME 预编辑隐藏占位；逐字符输入时每次 `textChanged` 立即触发且仍按整词撤销；清空/勾选/删除和点击空状态/空白区释放输入焦点；撤空输入框后再次撤销落到列表；最小尺寸布局与既有拖动测试。
- 当前 140 个测试全部通过；M1～M4 行为不变。

## 5. 实施步骤（按 commit）

1. `M5: document undo and clear`：只新增本设计文档。
2. `M5: add undo history`：实现 `UndoHistory` 和单元测试，覆盖双栈、上限、清空重做、restore 失败。
3. `M5: record todo changes and undo`：在 `TodoView` 接入快照记录，新增 `undo()`/`redo()`，覆盖添加、编辑、勾选、删除及持久化。
4. `M5: add clear all button`：加入清空按钮、禁用态和 `clear_all()`，覆盖编辑中清空、撤销清空、240×200 布局。
5. `M5: route undo shortcuts by focus`：加入事件过滤器并在 `app.py` 安装，覆盖空输入框撤销列表、编辑框内撤销文字、两种重做键。
6. `M5: tick milestone status`：手动验收和完整测试通过后，更新 README 的 M5 状态。
7. `M5: fix undo granularity and focus`：按词/数字段分组文字撤销、IME 占位修复、列表操作后释放输入焦点、空白区失焦、撤销/重做焦点仲裁修复及对应回归测试。
8. `M5: fix typing repaint and undo merge`：每次按键立即关闭 edit block，同一 token 用 `joinPreviousEditBlock()` 合并；补逐字符 `textChanged`/实时文本/整词撤销回归测试。

每步结束运行：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```
