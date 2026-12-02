"""内存中的多步撤销/重做历史。"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Iterable
from typing import TypeAlias

from todotoday.data import TodoItem

Snapshot: TypeAlias = tuple[TodoItem, ...]
Restore: TypeAlias = Callable[[Iterable[TodoItem]], None]

DEFAULT_LIMIT = 50


class UndoHistory:
    """保存整体列表快照的双栈；不负责持久化。

    `record()` 应在一次修改成功落盘后调用。`undo()`/`redo()` 先执行
    `restore`，只有恢复成功才移动两个栈，避免恢复失败时丢失历史。
    """

    def __init__(self, limit: int = DEFAULT_LIMIT) -> None:
        if not isinstance(limit, int) or limit <= 0:
            raise ValueError("limit 必须是正整数")
        self._limit = limit
        self._undo: deque[Snapshot] = deque(maxlen=limit)
        self._redo: deque[Snapshot] = deque(maxlen=limit)

    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    def record(self, snapshot: Snapshot) -> None:
        """记录修改前的快照，并清空重做栈。"""
        self._undo.append(tuple(snapshot))
        self._redo.clear()

    def undo(self, current: Snapshot, restore: Restore) -> bool:
        """恢复到上一个快照；没有历史时返回 False。"""
        if not self._undo:
            return False
        target = self._undo[-1]
        restore(target)
        self._undo.pop()
        self._redo.append(tuple(current))
        return True

    def redo(self, current: Snapshot, restore: Restore) -> bool:
        """重新应用下一个快照；没有历史时返回 False。"""
        if not self._redo:
            return False
        target = self._redo[-1]
        restore(target)
        self._redo.pop()
        self._undo.append(tuple(current))
        return True
