"""待办列表内容控件：列表、空状态和底部输入框。"""

from __future__ import annotations

from PySide6.QtCore import QSize, Qt, QTimer, Signal
from PySide6.QtGui import QKeyEvent
from PySide6.QtWidgets import (
    QFrame,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from todotoday.data import TodoItem, TodoStore
from todotoday.ui.empty_state import EmptyStateWidget
from todotoday.ui.multiline_edit import AutoGrowingTextEdit
from todotoday.ui.wrapping_label import WrappingLabel

_INPUT_STYLE = """
QPlainTextEdit {
    background: #FFFDF5;
    border: 1px solid #D8C8A5;
    border-radius: 4px;
    padding: 4px 6px;
    color: #3A3225;
    selection-background-color: #D8C8A5;
}
QPlainTextEdit:focus {
    border-color: #B59B63;
}
"""


class TodoInput(AutoGrowingTextEdit):
    """1～4 行自动增高的输入框；Enter 提交，Cmd/Ctrl+Enter 换行。"""

    returnPressed = Signal()
    MAX_VISIBLE_LINES = 4

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("todoInput")
        self.setPlaceholderText("添加待办，回车确认")
        self.setStyleSheet(_INPUT_STYLE)
        self._apply_height()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.insertPlainText("\n")
                self._apply_height()
            else:
                self.returnPressed.emit()
            event.accept()
            return

        if event.key() == Qt.Key.Key_Escape:
            self.clear()
            self.clearFocus()
            event.accept()
            return

        super().keyPressEvent(event)


class TodoRow(QWidget):
    """一行待办；M3 只显示文本，M4 再在这里加圆圈和删除按钮。"""

    def __init__(self, item: TodoItem, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._item = item
        self.setObjectName("todoRow")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self.setMinimumWidth(0)

        self._label = WrappingLabel(item.text, self)
        self._label.setObjectName("todoText")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 6, 4, 6)
        layout.setSpacing(0)
        layout.addWidget(self._label)

    @property
    def item(self) -> TodoItem:
        return self._item

    @property
    def label(self) -> WrappingLabel:
        return self._label

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        margins = self.layout().contentsMargins()
        available = max(1, width - margins.left() - margins.right())
        return (
            self._label.heightForWidth(available)
            + margins.top()
            + margins.bottom()
        )

    def sizeHint(self) -> QSize:
        return QSize(200, self.heightForWidth(200))

    def minimumSizeHint(self) -> QSize:
        margins = self.layout().contentsMargins()
        return QSize(
            0,
            self._label.minimumSizeHint().height()
            + margins.top()
            + margins.bottom(),
        )


class TodoView(QWidget):
    """列表 + 空状态 + 底部输入，由 app 注入 FloatingWindow。"""

    def __init__(self, store: TodoStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._rows_by_id: dict[str, TodoRow] = {}
        self._new_item_id: str | None = None

        self.setObjectName("todoView")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )

        self._empty_state = EmptyStateWidget()
        self._pages = QStackedWidget()
        self._pages.setObjectName("todoPages")

        self._scroll_area = QScrollArea()
        self._scroll_area.setObjectName("todoScrollArea")
        self._scroll_area.setWidgetResizable(True)
        self._scroll_area.setFrameShape(QFrame.Shape.NoFrame)
        self._scroll_area.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._scroll_area.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAsNeeded
        )
        self._scroll_area.setStyleSheet(
            "QScrollArea { background: transparent; border: none; }"
        )
        self._scroll_area.viewport().setAutoFillBackground(False)
        self._scroll_area.viewport().setStyleSheet("background: transparent;")

        self._list_content = QWidget()
        self._list_content.setObjectName("todoListContent")
        self._list_layout = QVBoxLayout(self._list_content)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(2)
        self._scroll_area.setWidget(self._list_content)
        self._list_content.setAutoFillBackground(False)
        self._list_content.setStyleSheet("background: transparent;")

        self._pages.setAutoFillBackground(False)
        self._pages.setStyleSheet(
            "QStackedWidget { background: transparent; border: none; }"
        )
        self._pages.addWidget(self._scroll_area)
        self._pages.addWidget(self._empty_state)

        self._input = TodoInput(self)
        self._input.returnPressed.connect(self.add_current_text)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(6)
        layout.addWidget(self._pages, 1)
        layout.addWidget(self._input, 0)

        self.refresh()

    @property
    def store(self) -> TodoStore:
        return self._store

    @property
    def input(self) -> TodoInput:
        return self._input

    def refresh(self) -> None:
        """按 store.items() 重建行并切换空状态/列表页。"""
        while self._list_layout.count():
            layout_item = self._list_layout.takeAt(0)
            widget = layout_item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        self._rows_by_id.clear()

        items = self._store.items()
        for item in items:
            row = TodoRow(item)
            self._list_layout.addWidget(row)
            self._rows_by_id[item.id] = row
        self._list_layout.addStretch(1)

        self._pages.setCurrentWidget(
            self._scroll_area if items else self._empty_state
        )

    def add_current_text(self) -> None:
        text = self._input.text()
        if not text.strip():
            self._input.clear()
            return
        try:
            item = self._store.add(text)
        except (ValueError, OSError):
            return
        self._input.clear()
        self._new_item_id = item.id
        self.refresh()
        self._input.setFocus()
        QTimer.singleShot(0, self._scroll_to_new_item)

    def _scroll_to_new_item(self) -> None:
        if self._new_item_id is None:
            return
        row = self._rows_by_id.get(self._new_item_id)
        self._new_item_id = None
        if row is not None:
            self._list_layout.activate()
            self._list_content.adjustSize()
            self._scroll_area.ensureWidgetVisible(row)
