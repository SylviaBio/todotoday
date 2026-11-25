"""待办条目模型。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True, slots=True)
class TodoItem:
    """一条待办；四个字段之外不保存任何业务数据。"""

    id: str
    text: str
    completed: bool
    created_at: datetime

    def __post_init__(self) -> None:
        if not isinstance(self.id, str) or not self.id.strip():
            raise ValueError("id 必须是非空字符串")
        if not isinstance(self.text, str):
            raise ValueError("text 必须是字符串")
        text = self.text.strip()
        if not text:
            raise ValueError("text 不能为空白")
        if text != self.text:
            object.__setattr__(self, "text", text)
        if not isinstance(self.completed, bool):
            raise ValueError("completed 必须是布尔值")
        if not isinstance(self.created_at, datetime):
            raise ValueError("created_at 必须是 datetime")
