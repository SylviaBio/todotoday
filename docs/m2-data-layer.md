# M2 数据层
## 1. 目标与文件分布

纯 Python 数据层：不导入 PySide6，不改 M1 窗口和 `main.py`；负责模型、CRUD、排序与 JSON 持久化。

- `todotoday/data/models.py`：`TodoItem`（id、text、completed、created_at）。
- `todotoday/data/store.py`：`TodoStore`、校验、排序、原子写入、损坏备份、`snapshot`/`restore`。
- `todotoday/data/paths.py`：`default_data_path()`；`todotoday/data/__init__.py` 导出公共接口。
- `tests/test_todo_store.py`、`tests/test_data_paths.py`：标准库 unittest。

## 2. 核心接口

- `TodoItem(id: str, text: str, completed: bool, created_at: datetime)`，frozen；仅这四个字段。
- `TodoStore(path)`：`items()` / `get(id)`、`add(text)`、`update_text(id, text)`、`set_completed(id, completed)`、`toggle_completed(id)`、`delete(id)`、`clear()`。
- `snapshot()` / `restore(items)`：M5 撤销恢复，保留原 `id` 与 `created_at`；`restore` 校验重复 id 与 strip 后空白，非法时抛 `ValueError` 且不改内存/磁盘。
- `default_data_path()`：返回完整文件 Path；macOS `TodoToday`、Windows `%APPDATA%\TodoToday`、Linux `XDG_DATA_HOME/todotoday`（未设置或为空时回退 `~/.local/share/todotoday`）。
- 空白文本抛 `ValueError`；未知 id 抛 `KeyError`。

## 3. 关键取舍与依据

- JSON 固定 `{"version": 1, "items": [...]}`；`created_at` 用 UTC ISO 8601，添加时保证严格递增。
- 排序键 `(completed, created_at)`；稳定排序保留同时间条目的原顺序，取消完成后自然回到原位。
- 写入：`parent.mkdir(parents=True, exist_ok=True)` 后，同目录临时文件 + `fsync` + `os.replace`；保存失败回滚内存并清理临时文件。
- 文件不存在→空列表；非法 JSON、结构缺失、字段类型错误、`version` 缺失或不为 1、重复 id→备份为 `.corrupt`（必要时 `.corrupt.N`）后空列表。
- 每次增删改、切换、清空、恢复立即保存；无 UI、无撤销栈、无 SQLite、无额外字段。

## 4. 验收与测试项

- unittest 全部使用 `TemporaryDirectory`；覆盖 CRUD、strip/空白拒绝、排序与取消完成回位、重载一致、缺失文件、损坏备份、M5 `snapshot`/`restore`、默认路径三分支、无 PySide6 导入；运行 `python -m unittest discover -s tests -p "test_*.py" -v`。
- 子进程添加并保存后 `proc.kill()`（POSIX 上即 SIGKILL），父进程重载验证旧/新条目均在且 JSON 合法。
