# M4 单条交互
## 1. 目标与文件分布

为列表补上完成圆圈、点击原地编辑和悬停删除；不改数据层和 FloatingWindow，不做撤销、清空全部或视觉精修。

- `todotoday/ui/multiline_edit.py`：抽取自动换行、换行符规范化和高度计算的 `AutoGrowingTextEdit`，最大行数可配置。
- `todotoday/ui/todo_row.py`：`CompletionCircle`、`DeleteButton`、`TodoEdit`、`TodoRow`。
- `todotoday/ui/todo_view.py`：保留 `TodoView` 和底部 `TodoInput`；连接行信号，处理 toggle/delete 和原地编辑保存。
- `todotoday/ui/wrapping_label.py`：增加完成态（淡色 + 删除线）和 `clicked` 信号。
- `tests/test_todo_row.py`：圆圈、删除、悬停、编辑、最小尺寸。
- `tests/test_todo_view.py`：连接 store、刷新、原地更新、M3 回归；更新“点文字拖动”断言。
- `tests/test_wrapping_label.py`：完成态与点击。
- `tests/test_todo_input.py`：适配抽取后的基础控件，保持原行为。
- `docs/m4-interactions.md`：本文件。

## 2. 核心接口

- `AutoGrowingTextEdit`：换行、`\r\n`/`\r` 规范化、按内容调整高度；`TodoInput` 限 4 行，`TodoEdit` 不设上限。
- `TodoRow` 信号：`toggle_requested(id)`、`edit_requested(id)`、`delete_requested(id)`、`edit_saved(id, text)`、`edit_cancelled(id)`；`set_item(item)` 原地更新。
- `CompletionCircle.set_completed(bool)` / `clicked`；`DeleteButton.set_hovered(bool)` / `clicked`，固定 22px 占位。
- `TodoEdit`：Enter 保存、Cmd/Ctrl+Enter 换行、Esc 取消、失焦保存、空白还原。
- `TodoView`：toggle/delete 后 refresh；编辑保存不 refresh，原地更新当前行。

## 3. 关键取舍与依据

- 编辑保存不整表重建：`store.update_text()` 不改变排序和条目数，保存后只更新当前 `TodoRow` 的 `item`/`WrappingLabel` 并退出编辑。
- 文本未变化时跳过 `update_text()`，避免无意义写盘。
- 这样编辑中点击圆圈、删除按钮或另一行时，`focusOut` 先保存当前行，但不会销毁目标控件，后续 `clicked` 不会被吞掉。
- 删除按钮固定占位、仅悬停时绘制并接收点击；文字宽度恒定，避免悬停进出抖动和重新换行。
- 删除键悬停由 TodoView 每 40ms 按全局鼠标位置统一计算，只点亮鼠标位于列表视口内的当前行；移动、离开或滚动后不会残留，也不会多行同时显示。
- 完成态用 `QFont` strikeout + 淡色绘制；toggle 后 refresh，自动下沉或回到原创建位置。
- 行内可交互控件消费鼠标；列表空白和空状态继续冒泡，M1 拖动不变。
- 删除最后一条后切回 `EmptyStateWidget`；240×200 下固定控件不产生横向滚动。
- 不改 `todotoday/data/` 和 `FloatingWindow`，无新依赖。

## 4. 验收与测试项

- 手动：点圆圈完成/取消；点文字编辑（Enter/失焦保存，Cmd+Enter 换行，Esc/空白还原）；编辑中点圆圈/删除/另一行不丢点击；悬停删除图标出现且文字不抖动，删最后一条回空状态；240×200 无横向滚动；M1/M3 功能正常。
- 自动（offscreen）：完成切换与排序回位、持久化重载、完成态样式、点击编辑、保存/失焦/取消/空白、多行编辑、未修改不写盘、编辑中点击其他控件、唯一编辑行、悬停显示与删除、删除最后一条、最小尺寸无横向溢出、空白区/空状态拖动、M3 输入回归。
- 原有 81 个测试中仅更新 M3“点文字拖动”断言；其余保持通过，新增 M4 测试全部通过。
