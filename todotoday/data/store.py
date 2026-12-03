"""JSON 持久化的待办数据仓库。"""

from __future__ import annotations

import json
import os
import tempfile
import uuid
from dataclasses import replace
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Iterable

from todotoday.data.models import TodoItem


class _CorruptDataError(Exception):
    """内部信号：文件内容不满足当前 schema。"""


_MAX_UTC = datetime.max.replace(tzinfo=timezone.utc)


class TodoStore:
    """管理待办条目并立即落盘的纯 Python 仓库。

    所有改动先作用在内存中的新列表上，再原子保存；保存失败会回滚
    内存状态，避免内存与磁盘不一致。
    """

    SCHEMA_VERSION = 1

    def __init__(self, path: str | Path) -> None:
        self._path = Path(path)
        self._cleanup_stale_temp_files()
        self._items: list[TodoItem] = self._load()

    @property
    def path(self) -> Path:
        return self._path

    # ---- 查询 -----------------------------------------------------

    def items(self) -> list[TodoItem]:
        """未完成在前、已完成在后。

        未完成组按创建时间升序；已完成组按完成动作顺序排列，最近勾选的
        条目沉到最底部。完成顺序记录在持久化的 ``_items`` 顺序中，不新增
        schema 字段。
        """
        positions = {item.id: index for index, item in enumerate(self._items)}
        return sorted(
            self._items,
            key=lambda item: (
                item.completed,
                _as_utc(item.created_at)
                if not item.completed
                else positions[item.id],
            ),
        )

    def get(self, item_id: str) -> TodoItem | None:
        for item in self._items:
            if item.id == item_id:
                return item
        return None

    def snapshot(self) -> tuple[TodoItem, ...]:
        """按存储顺序返回不可变快照，供撤销整体恢复。"""
        return tuple(self._items)

    # ---- 修改 -----------------------------------------------------

    def add(self, text: str) -> TodoItem:
        normalized = _normalize_text(text)
        item = TodoItem(
            id=str(uuid.uuid4()),
            text=normalized,
            completed=False,
            created_at=self._next_created_at(),
        )
        self._commit([*self._items, item])
        return item

    def update_text(self, item_id: str, text: str) -> TodoItem:
        normalized = _normalize_text(text)
        index = self._index_of(item_id)
        updated = replace(self._items[index], text=normalized)
        self._commit(
            self._items[:index] + [updated] + self._items[index + 1 :]
        )
        return updated

    def set_completed(self, item_id: str, completed: bool) -> TodoItem:
        if not isinstance(completed, bool):
            raise ValueError("completed 必须是布尔值")
        index = self._index_of(item_id)
        current = self._items[index]
        if current.completed == completed:
            return current
        updated = replace(current, completed=completed)
        if completed:
            items = self._items[:index] + self._items[index + 1 :] + [updated]
        else:
            items = self._items[:index] + [updated] + self._items[index + 1 :]
        self._commit(items)
        return updated

    def toggle_completed(self, item_id: str) -> TodoItem:
        index = self._index_of(item_id)
        current = self._items[index]
        completed = not current.completed
        updated = replace(current, completed=completed)
        if completed:
            items = self._items[:index] + self._items[index + 1 :] + [updated]
        else:
            items = self._items[:index] + [updated] + self._items[index + 1 :]
        self._commit(items)
        return updated

    def delete(self, item_id: str) -> None:
        index = self._index_of(item_id)
        self._commit(self._items[:index] + self._items[index + 1 :])

    def clear(self) -> None:
        self._commit([])

    def restore(self, items: Iterable[TodoItem]) -> None:
        """整体恢复快照，保留原 id 与 created_at；非法输入不改内存/磁盘。"""
        normalized = self._normalize_restore_items(items)
        self._commit(normalized)

    # ---- 内部：查找与状态 ----------------------------------------

    def _index_of(self, item_id: str) -> int:
        for index, item in enumerate(self._items):
            if item.id == item_id:
                return index
        raise KeyError(item_id)

    def _next_created_at(self) -> datetime:
        now = datetime.now(timezone.utc)
        if self._items:
            latest = max(_as_utc(item.created_at) for item in self._items)
            if now <= latest:
                if latest < _MAX_UTC:
                    now = latest + timedelta(microseconds=1)
                else:
                    now = _MAX_UTC
        return now

    def _commit(self, items: list[TodoItem]) -> None:
        previous = self._items
        self._items = items
        try:
            self._save()
        except BaseException:
            self._items = previous
            raise

    def _normalize_restore_items(
        self, items: Iterable[TodoItem]
    ) -> list[TodoItem]:
        try:
            candidates = list(items)
        except TypeError as exc:
            raise ValueError("items 必须是 TodoItem 的可迭代对象") from exc

        seen_ids: set[str] = set()
        normalized: list[TodoItem] = []
        for item in candidates:
            if not isinstance(item, TodoItem):
                raise ValueError("restore 只接受 TodoItem")
            if not isinstance(item.id, str) or not item.id.strip():
                raise ValueError("id 必须是非空字符串")
            if not isinstance(item.text, str) or not item.text.strip():
                raise ValueError("text 不能为空白")
            if not isinstance(item.completed, bool):
                raise ValueError("completed 必须是布尔值")
            if not isinstance(item.created_at, datetime):
                raise ValueError("created_at 必须是 datetime")
            if item.id in seen_ids:
                raise ValueError(f"重复的 id: {item.id}")
            seen_ids.add(item.id)
            try:
                created_at = _as_utc(item.created_at)
            except OverflowError as exc:
                raise ValueError("created_at 超出合法范围") from exc
            normalized.append(
                TodoItem(
                    id=item.id,
                    text=item.text.strip(),
                    completed=item.completed,
                    created_at=created_at,
                )
            )
        return normalized

    # ---- 内部：读写 -----------------------------------------------

    def _load(self) -> list[TodoItem]:
        try:
            raw = self._path.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        except UnicodeDecodeError:
            self._backup_corrupt_file()
            return []
        except OSError:
            return []

        try:
            document = json.loads(raw)
            return self._parse_document(document)
        except (json.JSONDecodeError, _CorruptDataError):
            self._backup_corrupt_file()
            return []

    def _parse_document(self, document: object) -> list[TodoItem]:
        if not isinstance(document, dict):
            raise _CorruptDataError
        version = document.get("version")
        if type(version) is not int or version != self.SCHEMA_VERSION:
            raise _CorruptDataError
        raw_items = document.get("items")
        if not isinstance(raw_items, list):
            raise _CorruptDataError

        items: list[TodoItem] = []
        seen_ids: set[str] = set()
        for raw_item in raw_items:
            if not isinstance(raw_item, dict):
                raise _CorruptDataError
            try:
                item_id = raw_item["id"]
                text = raw_item["text"]
                completed = raw_item["completed"]
                created_raw = raw_item["created_at"]
            except KeyError as exc:
                raise _CorruptDataError from exc

            if not isinstance(item_id, str) or not item_id.strip():
                raise _CorruptDataError
            if not isinstance(text, str) or not text.strip():
                raise _CorruptDataError
            if not isinstance(completed, bool):
                raise _CorruptDataError
            if not isinstance(created_raw, str):
                raise _CorruptDataError
            try:
                created_at = datetime.fromisoformat(
                    created_raw.replace("Z", "+00:00")
                )
            except ValueError as exc:
                raise _CorruptDataError from exc
            if item_id in seen_ids:
                raise _CorruptDataError
            seen_ids.add(item_id)

            try:
                items.append(
                    TodoItem(
                        id=item_id,
                        text=text,
                        completed=completed,
                        created_at=_as_utc(created_at),
                    )
                )
            except (ValueError, OverflowError) as exc:
                raise _CorruptDataError from exc
        return items

    def _cleanup_stale_temp_files(self) -> None:
        """清理上次强杀遗留的临时写盘文件，不触碰其他文件。"""
        parent = self._path.parent
        prefix = f".{self._path.name}."
        try:
            entries = list(parent.iterdir())
        except OSError:
            return
        for entry in entries:
            if (
                entry.name.startswith(prefix)
                and entry.name.endswith(".tmp")
                and entry.is_file()
            ):
                try:
                    entry.unlink()
                except OSError:
                    pass

    def _backup_corrupt_file(self) -> Path | None:
        backup = self._path.with_name(f"{self._path.name}.corrupt")
        suffix = 1
        while backup.exists():
            backup = self._path.with_name(
                f"{self._path.name}.corrupt.{suffix}"
            )
            suffix += 1
        try:
            os.replace(self._path, backup)
        except OSError:
            return None
        return backup

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = (
            json.dumps(
                {
                    "version": self.SCHEMA_VERSION,
                    "items": [self._serialize_item(item) for item in self._items],
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n"
        )

        fd, tmp_name = tempfile.mkstemp(
            prefix=f".{self._path.name}.",
            suffix=".tmp",
            dir=self._path.parent,
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as handle:
                handle.write(payload)
                handle.flush()
                os.fsync(handle.fileno())
            os.replace(tmp_name, self._path)
            tmp_name = None
            self._fsync_parent_dir()
        finally:
            if tmp_name is not None:
                try:
                    os.unlink(tmp_name)
                except FileNotFoundError:
                    pass

    def _fsync_parent_dir(self) -> None:
        """尽力 fsync 目录项；Windows 上打开目录会失败，直接跳过。"""
        try:
            directory_fd = os.open(self._path.parent, os.O_RDONLY)
        except OSError:
            return
        try:
            try:
                os.fsync(directory_fd)
            except OSError:
                pass
        finally:
            try:
                os.close(directory_fd)
            except OSError:
                pass

    @staticmethod
    def _serialize_item(item: TodoItem) -> dict[str, object]:
        return {
            "id": item.id,
            "text": item.text,
            "completed": item.completed,
            "created_at": _as_utc(item.created_at).isoformat(),
        }


def _normalize_text(text: str) -> str:
    if not isinstance(text, str):
        raise ValueError("text 必须是字符串")
    normalized = text.strip()
    if not normalized:
        raise ValueError("text 不能为空白")
    return normalized


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
