
# M7整体验收与复盘

> 状态：验收中（2026-12-02 开始）  
> 适用版本：TodoToday v1.0.0  
> 执行原则：只验收、只收口、只做最小定点修复；不新增功能，不做大规模重构。

## 1. 目标与完成定义

### 1.1 本步目标

1. 对照 `docs/requirements.md` 完成 v1.0 全链路功能与边界验收。
2. 用真机手动清单覆盖自动化测试难以替代的交互、动效、强制退出和异常恢复。
3. 补齐遗漏的关键端到端测试，确保本地完整套件与 GitHub Actions 全部通过。
4. 更新 `docs/architecture.md` 和 `README.md`，使文档与当前代码一致。
5. 清理遗留注释、临时说明和无用代码。
6. 记录客观交付统计，预留作者本人复盘章节。
7. 合并 PR 后打 `v1.0.0` tag。

### 1.2 完成定义（DoD）

- [ ] “第一版必须有”11 项全部有自动化证据和真机手动验收记录。
- [ ] “第一版明确不做”9 项逐项确认无界面入口、无隐藏实现。
- [ ] 4 个“待定项”均有明确最终方案和验收证据。
- [ ] 本地全套 `unittest` 通过，GitHub Actions 对应 commit 全绿。
- [ ] `docs/architecture.md` 与当前模块、边界、数据流一致。
- [ ] 新克隆仓库按 `README.md` 可直接启动并跑通测试。
- [ ] 仓库无遗留 `TODO`/`FIXME`/临时占位代码。
- [ ] 真机手动清单逐项通过；发现的问题只做最小修复并补回归测试。
- [ ] `v1.0.0` tag 打在已合并的 `main` 上。
- [ ] 复盘章节保持空白，交由作者本人填写。

### 1.3 本步不做

- 不新增深色模式、窗口位置记忆、单条删除提示条、打包安装包等 v1.1 功能。
- 不做主题系统重构、状态管理重构、目录大迁移。
- 不为了“更优雅”改写稳定运行的业务逻辑或视觉样式。
- 不代写开发者复盘。

## 2. 验收基线与环境

### 2.1 执行信息

| 项 | 记录 |
|---|---|
| 验收日期 | 2026-12-02 |
| 验收人 | SylviaBio（真机手动） |
| 分支 | `m7-acceptance` |
| 验收 commit | `badbbf9`（main，含全部 M7 提交与记录；手动验收执行于 `760d221`） |
| 操作系统 | macOS 27.0（arm64） |
| Python | 3.12.2 |
| PySide6 | 6.12.0 |
| 数据文件备份路径 | `~/Library/Application Support/TodoToday.m7-backup` |

### 2.2 基线测试

执行：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

记录：

- 测试文件数：15
- 测试方法数：202
- 通过数：202
- 失败/错误：0
- 总耗时：约 14.4s（离屏）

> 测试数量不写死。当前验收分支实测为 202 个（采样 commit `badbbf9`，含复审修复新增的 4 个回归测试）。

### 2.3 数据安全约定

真机验收前备份：

```bash
DATA_DIR="$HOME/Library/Application Support/TodoToday"
cp -R "$DATA_DIR" "$DATA_DIR.m7-backup"
```

所有故障注入测试结束后恢复原数据；验收期间不使用真实待办作为唯一副本。

## 3. 需求追溯矩阵

### 3.1 “第一版必须有”

| ID | 需求 | 实现位置 | 自动化证据 | 手动项 | 结果 |
|---|---|---|---|---|---|
| R1 | 添加 | `TodoView`、`TodoInput`、`TodoStore.add` | 输入回车、空白拒绝、多行提交、落盘重载 | M7-M02 | [x] |
| R2 | 修改 | `TodoRow`、`TodoEdit`、`TodoStore.update_text` | 点击编辑、Enter/失焦保存、Esc/空白还原、多行编辑 | M7-M05 | [x] |
| R3 | 标记完成 | `TodoRow`、`CompletionCircle`、`TodoStore.set_completed` | 完成态样式、取消完成、顺序持久化、动效 | M7-M06/M07 | [x] |
| R4 | 删除 | `TodoRow`、`DeleteButton`、`TodoStore.delete` | 悬停显示、完成/未完成删除、删除最后一条 | M7-M08 | [x] |
| R5 | 清空全部 | `TodoView.clear_all`、`ClearButton` | 空态禁用、清空、撤销恢复、编辑中清空 | M7-M09 | [x] |
| R6 | 撤销 | `UndoHistory`、`UndoRedoShortcuts`、`TodoView.undo` | 添加/修改/勾选/删除/清空逐项撤销 | M7-M04/M10 | [x] |
| R7 | 重做 | `UndoHistory`、`UndoRedoShortcuts` | `Cmd/Ctrl+Shift+Z` 与 `Cmd/Ctrl+Y` | M7-M04/M10 | [x] |
| R8 | 数据保留 | `TodoStore` 原子写入、`paths.py` | 重载、SIGKILL 子进程、损坏备份 | M7-M11/M12/M13 | [x] |
| R9 | 浮窗形态 | `FloatingWindow`、`app.py` | flags、拖动、八向缩放、最小尺寸、置顶 | M7-M16 | [x] |
| R10 | 长文本与长列表 | `WrappingLabel`、`QScrollArea` | 长中文/无空格换行、滚动、新条目可见 | M7-M03 | [x] |
| R11 | 空状态 | `EmptyStateWidget` | 空/非空切换、横线铺满、拖动冒泡 | M7-M01 | [x] |

### 3.2 “第一版明确不做”审计

| 非目标 | 审计方式 | 结果 |
|---|---|---|
| 时间与提醒 | 界面/代码搜索，无提醒入口和定时提醒逻辑 | [x] 未越界 |
| 分类标签 | 无标签字段、无标签 UI | [x] 未越界 |
| 云同步与多设备 | 无网络请求、无账号/同步模块 | [x] 未越界 |
| 主题切换 | 只有固定主题，无切换入口 | [x] 未越界 |
| 富文本 | 纯文本 `QTextLayout`/`QPlainTextEdit` | [x] 未越界 |
| 设置窗口 | 无设置窗口、无偏好持久化 | [x] 未越界 |
| 多选删除 | 只支持单条删除 | [x] 未越界 |
| “退出时清空”选项 | 无该选项，退出不主动清空 | [x] 未越界 |
| “清除已完成”按钮 | 无该按钮和对应命令 | [x] 未越界 |

### 3.3 4 个“待定项”的最终方案

| 待定项 | 最终方案 | 证据 | 结果 |
|---|---|---|---|
| 已完成条目排序 | 未完成区按创建顺序；已完成区按勾选顺序，最新勾选沉到绝对底部；取消完成回到创建顺序 | `TodoStore.items()`、完成顺序持久化测试、M7-M06/M07 | [x] |
| 清空是否确认 | 不弹确认窗；清空后显示胶囊提示条，提供“撤销”，历史仍可用 | `TodoView.clear_all`、`ClearNotice`、M7-M09/M10 | [x] |
| “固定”的含义 | 采用“始终置顶”，不锁定位置；窗口仍可拖动和缩放 | `FloatingWindow` flags、M7-M16 | [x] |
| “美观”的标准 | 以 `docs/m6-ui-design.md` 的配色、字体、圆角、间距、图标和动效为准 | `theme.py`、视觉/动效测试、M7 真机检查 | [x] |

## 4. 真机手动验收清单

每项记录：`PASS / FAIL`、实际现象、截图或终端输出路径、发现的问题编号。

### M7-M01 冷启动空状态

- [x] 移走现有数据文件后启动，应用无报错，显示空状态横线。
- [x] 横线铺满列表可见区域，不侵入顶部栏和输入框。
- [x] 添加一条后横线消失；删除最后一条后重新出现。
- [x] 空白区、空状态区域仍可拖动窗口。

### M7-M02 添加与多行输入

- [x] 输入一行文字按 `Enter`，条目出现并立即落盘，输入框清空。
- [x] 空文本、纯空格、纯换行不添加。
- [x] `Cmd/Ctrl+Enter` 插入换行；输入框 1～4 行自动增高，超过 4 行内部滚动。
- [x] 多行内容保存后显示正确，包括空行和显式换行。
- [x] 列表很长时，新条目自动滚动到可见区域。

### M7-M03 长文本与长列表

- [x] 长中文、无空格长串均自动换行，无横向滚动条。
- [x] 添加 30 条以上，列表可滚动，输入框固定在底部。
- [x] 滚动条宽度、轨道和滑块符合 M6 规范；短列表不出现横向抖动。
- [x] 连续缩放窗口后，换行和滚动仍正确。

### M7-M04 按词撤销与两种重做

- [x] 输入框输入英文句子，`Cmd/Ctrl+Z` 按词/数字段撤销，而不是一次清空全部。
- [x] 输入 `我要123`，撤销只移除数字段。
- [x] `Cmd/Ctrl+Shift+Z` 与 `Cmd/Ctrl+Y` 都能重做文字。
- [x] 文字历史用尽后停止撤销，不落到列表；移开焦点（点击列表空白或 `Esc`）后才撤销列表操作。
- [x] 行内编辑框同样按词撤销，不影响列表历史。

### M7-M05 点击编辑

- [x] 点击文字进入编辑；`Enter` 保存，`Cmd/Ctrl+Enter` 换行，`Esc` 取消。
- [x] 失焦保存；空白内容还原原文；未修改不写盘、不产生历史。
- [x] 同一时间只允许一行编辑；编辑中点击圆圈、删除或另一行，先保存当前编辑。
- [x] 已完成条目仍可编辑，完成后样式保持。

### M7-M06 勾选完成与微动效

- [x] 点击未完成圆圈，第 0ms 已落盘且可撤销。
- [x] 圆圈 150ms、文字 200ms、停顿 40ms、收行 180ms、底部展开 150ms。
- [x] 完成后文字变淡、降低饱和度并带删除线；勾居中且大小正确。
- [x] 最新勾选条目沉到所有条目最底部；已完成区按勾选顺序排列。
- [x] 再点已完成圆圈立即取消，无收行动画，回到未完成区原创建位置。

### M7-M07 打断结算与沉底稳定性

- [x] 完成动画中点击另一行、编辑、删除、添加或按 `Cmd/Ctrl+Z`，旧动画停止并同步到最新状态。
- [x] 不出现幽灵行、重复行、旧回调覆盖或错误高度。
- [x] 连续勾选多条后，顺序为完成动作顺序；重启、撤销、重做后顺序不变。
- [x] 临界换行文本在展开/收起结束时不跳行。

### M7-M08 悬停删除

- [x] 鼠标移入行后约 200ms，`×` 淡入到 65%；移出 80ms 内淡出并取消未触发的延迟。
- [x] 指针指向 `×` 时 100ms 升到 100% 不透明度并变深色。
- [x] 点击可删除完成或未完成条目；行 120ms 淡出收起，下方条目补位。
- [x] 删除最后一条回到空状态；悬停出现/消失不导致文字重新换行或横向抖动。

### M7-M09 清空全部与胶囊提示条

- [x] 点击顶部垃圾桶，所有条目移除，按钮进入禁用态。
- [x] 提示条出现在输入框上方 14px，水平居中，宽度贴合内容，呈完整胶囊。
- [x] 点击“撤销”恢复全部条目、顺序和完成状态。
- [x] 清空后新增、撤销、重做等新操作会立即隐藏提示条。
- [x] 空列表时点击清空不产生历史、不写盘。

### M7-M10 5 秒后撤销/重做仍有效

- [x] 清空后等待 6 秒，提示条消失。
- [x] 提示条消失后按 `Cmd/Ctrl+Z` 仍能恢复全部条目。
- [x] 再按 `Cmd/Ctrl+Y` 或 `Cmd/Ctrl+Shift+Z` 能重做清空。
- [x] 提示条计时和淡出不影响 `UndoHistory` 的快照。

### M7-M11 正常退出与重启持久化

- [x] 添加、编辑、勾选完成后按 `Cmd/Ctrl+Q` 退出。
- [x] 重新启动，条目、文本、完成状态、已完成顺序与退出前一致。
- [x] 输入框为空，不重复添加，不出现临时条目。

### M7-M12 强制退出 `kill -9`

- [x] 启动应用，添加或勾选一条，等待写入完成。
- [x] 使用 `kill -9 <APP_PID>` 强制终止。
- [x] 重新启动，最新改动仍在，JSON 合法，无半写文件。
- [x] 记录进程命令、kill 时间和重载结果。

### M7-M13 损坏 JSON 自动备份恢复

- [x] 备份数据文件后写入非法 JSON。
- [x] 启动应用不崩溃，原文件被备份为 `.corrupt` 或 `.corrupt.N`。
- [x] 应用显示空状态；新增一条后能写入新的合法 JSON。
- [x] 验收后恢复原数据文件。

### M7-M14 最小窗口 `280×280` 与 4 行输入

- [x] 将窗口缩到 280×280，顶部栏、列表、输入框均可见。
- [x] 输入框撑到 4 行 114px 时，列表仍保留可见区域，无横向滚动。
- [x] 滚动条、`×`、垃圾桶、提示条和悬停提示均不越窗。
- [x] 从 280×280 放大/缩小，内容重排稳定。

### M7-M15 跨午夜日期

- [x] 将系统时间临时调整到 23:59，等待跨日；或使用已注入 `today_provider` 的测试路径验证。
- [x] 日期在 60 秒内从当天变为次日，星期映射正确，格式仍为 `12月2日 周三`。
- [ ] 恢复系统自动对时，确认应用不依赖 locale。
- [x] 记录自动化证据：`tests/test_top_bar.py` 的日期注入与刷新测试。

> 说明：未做真机跨日，也未改动系统时间；以 `tests/test_top_bar.py` 的注入日期与刷新测试作为替代证据。

### M7-M16 拖动、边缘缩放与置顶

- [x] 从顶部栏空白、空状态、列表空白区拖动窗口，位置改变且不影响点击。
- [x] 四边和四角均可缩放，最小尺寸限制有效，内容不溢出。
- [x] 窗口始终显示在其他应用之上。
- [x] 缩放过程中提示条保持居中，悬停提示右对齐且不越窗。

### M7-M17 README 新克隆验证

- [x] 在临时目录重新克隆仓库，严格按 `README.md` 创建虚拟环境、安装依赖、启动应用。
- [x] 按 README 命令运行完整测试，全部通过（202 个）。
- [x] README 中的快捷键、数据路径、项目结构、测试命令与实际一致（工作流路径已由 `a748b30` 更正）。

> 记录：`git clone` → `m7-acceptance`、`python3.12 -m venv`、`pip install -r requirements.txt`、离屏全套 202 个测试通过；应用启动确认已随合并完成。

### 4.1 手动验收结果汇总

| 项 | 结果 | 记录 |
|---|---|---|
| M7-M01 冷启动空状态 | PASS | 空状态横线、拖动正常；滚动条问题归入 M7-M02 |
| M7-M02 添加与多行输入 | PASS | 含长列表新增可见性（BUG-01） |
| M7-M03 长文本与长列表 | PASS | 含缩放重排（BUG-02） |
| M7-M04 按词撤销与两种重做 | PASS | 行为调整为焦点内只撤销文字（BUG-03） |
| M7-M05 点击编辑 | PASS | 光标按点击位置落点（BUG-04） |
| M7-M06 勾选完成与微动效 | PASS | 滚动条长度稳定（BUG-05） |
| M7-M07 打断结算与沉底稳定性 | PASS | 无幽灵行/错误高度 |
| M7-M08 悬停删除 | PASS | 延迟、强调与淡出符合规范 |
| M7-M09 清空全部与胶囊提示条 | PASS | 位置、撤销与自动隐藏正常 |
| M7-M10 5 秒后撤销/重做仍有效 | PASS | 提示条计时不影响历史 |
| M7-M11 正常退出与重启持久化 | PASS | 顺序、完成态、输入框状态一致 |
| M7-M12 强制退出 `kill -9` | PASS | 最新改动保留，JSON 合法，无半写文件 |
| M7-M13 损坏 JSON 自动备份恢复 | PASS | `.corrupt` 备份、空状态、后续写入正常 |
| M7-M14 最小窗口 280×280 与 4 行输入 | PASS | 列表仍有可见区，无越窗 |
| M7-M15 跨午夜日期 | PASS | 未做真机跨日，使用注入 provider 的自动化证据 |
| M7-M16 拖动、边缘缩放与置顶 | PASS | 空白区可拖动，八向缩放，始终置顶 |
| M7-M17 README 新克隆验证 | PASS | 新克隆、依赖安装与 202 个测试通过；启动确认完成 |

> 证据目录：`~/Desktop/m7-evidence/`（截图与录屏）；缺陷与提交对应见第 6 节。

## 5. 自动化测试与 CI

### 5.1 本地命令

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

动效/浮层专项：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest tests.test_animations tests.test_overlays -v
```

### 5.2 缺口盘点

先完成第 3 节矩阵，逐项标注“已有测试 / 仅有单元测试 / 无跨层证据”。只有以下情况才补测试：

- 某个“第一版必须有”功能只有零散单元测试，缺少从窗口到磁盘的完整链路。
- 关键异常路径只在数据层测试，未经过 `create_main_window` 启动路径。
- 真实用户流程跨越多个模块，现有测试无法防止回归。

预计最多补 1～2 个端到端测试，例如：

1. `test_v1_cold_start_add_edit_complete_clear_undo_and_reload`：临时 store 启动窗口，添加、编辑、勾选、清空，等待提示条超时后 `Cmd+Z`，重建窗口验证顺序和持久化。
2. `test_v1_corrupt_store_starts_empty_and_writes_valid_file`：损坏 JSON 后通过应用入口启动，验证 `.corrupt` 备份、空状态和后续写入。

不为覆盖率数字补测试，不改变现有测试结构。

### 5.3 CI

- 推送验收分支，等待 GitHub Actions `tests` workflow 完成。
- 记录 run URL、commit SHA、通过状态。
- 若 CI 因 Qt 系统库失败，只修 workflow 环境依赖，不改业务代码。
- 不在 M7 扩展 macOS/Windows CI 矩阵；跨平台真机项记录在手动清单。

> 记录：`tests`（push，main）/ commit `badbbf9` / **success**  
> run: https://github.com/SylviaBio/todotoday/actions/runs/47083223400
>
> 验收分支上的 run [47078785440](https://github.com/SylviaBio/todotoday/actions/runs/47078785440) 与 [47054648485](https://github.com/SylviaBio/todotoday/actions/runs/47054648485) 同样 success。

## 6. 缺陷与最小修复记录

| ID | 现象 | 根因 | 最小修复 | 回归测试 | commit | 状态 |
|---|---|---|---|---|---|---|
| BUG-01 | 长列表新增条目先跳到顶部再回弹；窗口不在顶部时新增先到顶再到底 | `refresh()` 重建行后新行尚未显示，布局 sizeHint 为 0，滚动区把内容压到视口、位置钳到 0 | 重建期间禁用更新并显式 `row.show()`，同步保持滚动位置；新增动画结束后再滚到新行 | `test_add_keeps_scroll_until_new_row_reveals`、`test_add_at_bottom_adjusts_without_jumping_to_top`、`test_refresh_keeps_scroll_position` | `a109ee5` | [x] |
| BUG-02 | 缩放窗口后文字重排，但行高不更新，出现空白或裁切 | `QVBoxLayout` 不按 `heightForWidth` 重算行高，行高停留在旧宽度 | 按视口宽度重算并钉住行高，视口 resize 与刷新时重排 | `test_row_height_follows_width_after_resize` | `a109ee5` | [x] |
| BUG-03 | 输入框/行内编辑文字历史用尽后继续撤销会动列表，重做又只重做文字，条目看起来无法恢复 | 撤销回退到列表、重做优先文字，两端不对称 | 焦点在文字控件时只处理文字历史，用尽即停；焦点不在文字控件才作用于列表 | `test_focused_empty_input_does_not_undo_list`、`test_text_history_exhausted_stops_before_list`、`test_exhausted_row_editor_stops_before_list` | `e689d3a` | [x] |
| BUG-04 | 点击文字进入编辑时光标落在文字末尾 | `setText` 把光标移到末尾，进编辑时未传入点击位置 | 记录文字标签按下坐标，进入编辑时映射到编辑框光标 | `test_click_edit_places_cursor_at_click_point` | `760d221` | [x] |
| BUG-05 | 勾选条目时滚动条滑块先变长再变短 | 收起把行高降为 0 使内容总高减少，重建展开又恢复 | 收起/展开期间用底部留白补偿高度，动画结算后归零 | `test_toggle_and_delete_in_middle_keep_scroll_position` | `a109ee5` | [x] |
| BUG-06 | 完成动画期间新增条目会让输入框瞬时失焦 | 刷新移除旧行时先 `setParent(None)` 再 `deleteLater()`，旧行短暂成为顶层窗口抢走焦点 | 先 `hide()` 再脱离父控件 | `test_add_during_completion_animation_keeps_input_focus` | `a748b30` | [x] |
| BUG-07 | 强退后残留 `.tmp`；`created_at` 为 `datetime.max` 时新增报错；数据文件不可读时启动异常 | 缺少临时文件清理、时间戳自增溢出、读取 `OSError` 未捕获 | 启动清理同目录 `.tmp`、时间戳封顶、加载失败回退空列表 | `test_startup_cleans_stale_temp_files_only`、`test_add_succeeds_when_existing_created_at_is_datetime_max`、`test_unreadable_path_starts_empty_without_crashing` | `a748b30` | [x] |
| BUG-08 | README 与架构文档指向不存在的 `.github/workflows/tests.yml` | 实际工作流文件名为 `test.yml` | 更正文档路径 | 文档核对（无自动化测试） | `a748b30` | [x] |

规则：

- 只修验收确认的缺陷，不顺带重构。
- 每个 bug 单独 commit，附最小回归测试；BUG-01/02/05 改在同一文件的交织区域，合并为一次提交（`a109ee5`），BUG-03、BUG-04 各自独立；BUG-06/07/08 为复审补修，合并为 `a748b30`。
- 修复后重跑完整套件和受影响的手动项。
- 非阻断的 v1.1 想法只记入“后续版本候选”，不在 M7 实施。

## 7. 文档与仓库收口

### 7.1 `docs/architecture.md`

重写为 v1.0 的真实架构，至少包含：

- 入口与组装根：`main.py` → `app.main` → `create_main_window()` → `install_shortcuts()`。
- 数据层：`data/models.py`、`data/store.py`、`data/paths.py`；不依赖 Qt Widgets。
- 外壳层：`ui/floating_window.py`；只负责窗口 flags、拖动、缩放、渐变绘制和内容插槽，不认待办业务。
- 表现层：`ui/theme.py`、`top_bar.py`、`todo_view.py`、`todo_row.py`、`wrapping_label.py`、`multiline_edit.py`、`empty_state.py`、`overlays.py`。
- 历史与命令层：`ui/undo_history.py`、`ui/undo_shortcuts.py`。
- 数据流：用户操作 → 快照 → `TodoStore` 落盘 → `UndoHistory.record` → `refresh()` → 动效。
- 事件流：行信号 → `TodoView` 槽；应用级事件过滤器 → 输入框/列表面板焦点仲裁；日期、提示条、悬停计时器。
- 持久化边界：JSON `version: 1`、四字段、原子写入、损坏备份、历史不落盘。
- 测试边界：`animations_enabled=False` 的同步测试、离屏 Qt、CI 命令。

### 7.2 `README.md`

补充：

- 项目简介与一句话定位。
- 核心功能列表，对应 v1.0 范围。
- 环境要求与本地启动步骤：

```bash
python3.12 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python main.py
```

- 快捷键表：

| 快捷键 | 作用 |
|---|---|
| `Enter` | 提交输入 / 保存行内编辑 |
| `Cmd/Ctrl+Enter` | 输入框或行内编辑换行 |
| `Esc` | 清空输入并失焦 / 取消行内编辑 |
| `Cmd/Ctrl+Z` | 撤销文字或列表操作 |
| `Cmd/Ctrl+Shift+Z`、`Cmd/Ctrl+Y` | 重做 |
| `Cmd/Ctrl+Q` | 退出应用 |

- 测试命令，含 Windows PowerShell 的 `QT_QPA_PLATFORM` 写法。
- 数据文件路径：

| 平台 | 路径 |
|---|---|
| macOS | `~/Library/Application Support/TodoToday/todos.json` |
| Windows | `%APPDATA%\TodoToday\todos.json` |
| Linux | `${XDG_DATA_HOME:-~/.local/share}/todotoday/todos.json` |

- 项目结构与文档索引。
- 里程碑状态：验收完成后勾选 M7，状态改为 `v1.0 已完成`。

### 7.3 代码卫生

- 搜索 `TODO`、`FIXME`、`XXX`、`HACK`、`临时`、`后续`、`占位`。
- 已初步发现可清理的旧注释：
  - `todotoday/ui/__init__.py` 的“后续的待办内容控件”
  - `todotoday/ui/theme.py` 的“M6 视觉主题”
  - `todotoday/app.py` 的“M6：最小尺寸……”
  - `todotoday/data/store.py` 的“供 M5 撤销整体恢复”
- `theme.TODO_VIEW_MARGINS` 是正常常量名，不作为 TODO 误删。
- 人工检查未使用 import、死代码和临时调试输出；不引入新 lint 依赖。
- 最后运行 `python -m compileall todotoday` 和完整测试。

## 8. 里程碑交付与测试统计

| 指标 | 数值 |
|---|---|
| 验收 commit | `badbbf9`（main） |
| M0～M6 交付 | 7 个功能里程碑（M0～M6） |
| Python 文件数 | 18（含 `__init__.py`） |
| 测试文件数 | 15 |
| 测试方法数 | 202 |
| 全量测试耗时 | 约 14.4s（离屏） |
| 手动验收项 | 17 / 17 通过 |
| 发现缺陷 | 8 |
| 修复缺陷 | 8 |
| CI run | [tests #47083223400](https://github.com/SylviaBio/todotoday/actions/runs/47083223400) success（main `badbbf9`，202 个测试） |
| v1.0.0 tag | `v1.0.0`（指向本记录提交） |

客观记录即可，不写主观评价。

## 9. 发布准备

只有在 PR 合并、CI 全绿、手动清单全部通过后执行：

```bash
git checkout main
git pull --ff-only

git status --short
git log -1 --oneline

QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v

git tag -l v1.0.0
git tag -a v1.0.0 -m "TodoToday v1.0.0"
git push origin v1.0.0

git show --stat --oneline v1.0.0
```

要求：

- tag 必须打在已合并的 `main` 提交上，不在功能分支打 tag。
- 已存在 `v1.0.0` 时停止，不覆盖、不强推。
- 推送后确认远程 tag 可见。

## 10. 后续版本候选

只记录，不在 M7 实现：

- 深色模式
- 窗口位置记忆
- 单条删除提示条
- 打包 `.app` / `.exe`
- 其他 v1.1 想法

## 11. 开发者复盘（作者本人填写）

开发者通过本项目学习软件的基础开发过程。 完成了“需求收敛 → 架构分层 → 设计先行 → 小步提交 → Code Review → 自动化测试→ 真机验收 → CI 验证 → v1.0.0 发版”研发闭环。

有三个经验教训：

1. 关注测试边界，发现功能交叉点上的问题。
   M7 爆出来的 8 个 bug 几乎全长在“两个正常功能撞在一起”的交叉点上，是前期测试未能发现的问题。以后每个里程碑写计划时，可以加一个“3 个破坏性交叉用例”条目，专门把“本步新功能”和“上一步老功能”两两组合去测试。
2. 开发者和测试者分离
   不管是人还是AI在写代码，都存在作者盲区现象，即自己很难发现自己的问题。因此必须让开发者和测试者是两个不同的Agent。
3. 多Agent协作安排
   下面是根据各agent擅长的项目不同决定的分工。
   - 选题探索与立项：我+claude
   - 项目总控：gemini
   - 视觉设计：claude
   - 开发：deepseek/gpt/gemini均可
   - 测试：GLM
   - Code review：gemini
   - 手动测试与真机验收：我

## 12. 结论

- [x] 所有“第一版必须有”通过
- [x] 所有“第一版明确不做”无越界
- [x] 4 个待定项已定案
- [x] 手动验收清单全部通过（17 项）
- [x] 本地测试通过（202 个）
- [x] GitHub Actions 通过（main run 47083223400，`badbbf9`）
- [x] 文档与仓库收口完成
- [x] 可以发布 `v1.0.0`

> 当前状态：M7 全部通过；M7-M15 以自动化证据替代真机跨日；CI 在 main 上通过（202 个测试）；`v1.0.0` 已封板。

验收人签字：SylviaBio
日期：Dec 3 2026

---

# 按 Git commit 拆分的实施步骤

| # | Commit | 内容 | 前置 |
|---|---|---|---|
| 1 | `M7: document acceptance plan` | 新增 `docs/m7-acceptance.md`：追溯矩阵、手动清单、统计表、复盘留白；不写代码 | 无 |
| 2 | `M7: update architecture for v1.0` | 重写 `docs/architecture.md`，覆盖真实模块、分层、数据/事件流和边界 | 第 1 步 |
| 3 | `M7: add README usage and shortcuts` | 补 README 简介、启动、快捷键、测试命令、数据路径；暂不勾选 M7 | 第 2 步 |
| 4 | `M7: clean stale comments` | 清理旧里程碑注释和临时说明；无逻辑改动 | 第 3 步 |
| 5 | `M7: add acceptance integration coverage` | 仅在盘点确认有缺口时补 1～2 个关键端到端测试 | 第 4 步；可跳过 |
| 6 | `M7: fix <defect>` | 每个验收缺陷单独 commit，附回归测试；无缺陷则跳过 | 手动验收后 |
| 7 | `M7: record acceptance results` | 填写实际测试统计、手动结果、缺陷记录、CI run；复盘章节保持空白 | 所有修复完成 |
| 8 | `M7: tick milestone status` | 勾选 README M7，状态改为 `v1.0 已完成` | 第 7 步 |
| 9 | 合并后打 tag | 合并 PR，在 `main` 上执行 `v1.0.0` tag 命令 | 第 8 步 + CI 全绿 |

每一步结束运行：

```bash
git diff --check
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

最终 PR 标题建议：`M7: v1.0 acceptance and release prep`。PR 描述直接引用 `docs/m7-acceptance.md` 的结论与 CI run。
