"""待办列表内容控件：列表、空状态和底部输入框。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, Qt, QTimer, Signal
from PySide6.QtGui import (
    QCursor,
    QFocusEvent,
    QInputMethodEvent,
    QKeyEvent,
)
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.empty_state import EmptyStateWidget
from todotoday.ui.multiline_edit import AutoGrowingTextEdit
from todotoday.ui.todo_row import TodoRow
from todotoday.ui.undo_history import UndoHistory

_INPUT_STYLE = f"""
QPlainTextEdit#todoInput {{
    background: {theme.INPUT_BACKGROUND.name()};
    border: 1px solid {theme.INPUT_BORDER.name()};
    border-radius: {theme.INPUT_RADIUS}px;
    padding: {theme.INPUT_PADDING_VERTICAL}px {theme.INPUT_PADDING_HORIZONTAL}px;
    color: {theme.TEXT_PRIMARY.name()};
    placeholder-text-color: {theme.TEXT_PLACEHOLDER.name()};
    selection-background-color: {theme.SELECTION_BACKGROUND.name()};
}}
QPlainTextEdit#todoInput:focus {{
    border-color: {theme.INPUT_BORDER_FOCUS.name()};
}}
"""

_CLEAR_BUTTON_STYLE = """
QPushButton#clearAllButton {
    background: #FFFDF5;
    border: 1px solid #D8C8A5;
    border-radius: 3px;
    padding: 2px 8px;
    color: #6A5A42;
}
QPushButton#clearAllButton:hover {
    border-color: #B59B63;
}
QPushButton#clearAllButton:disabled {
    border-color: #E6D9B8;
    color: #B8AA90;
}
"""


class TodoInput(AutoGrowingTextEdit):
    """1～4 行自动增高的输入框；Enter 提交，Cmd/Ctrl+Enter 换行。"""

    returnPressed = Signal()
    MAX_VISIBLE_LINES = 4
    LINE_HEIGHT = theme.INPUT_LINE_HEIGHT
    HEIGHT_EXTRA = theme.INPUT_CHROME_HEIGHT
    PLACEHOLDER_TEXT = "添加待办，回车确认"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("todoInput")
        self.setFont(theme.font_for(theme.FONT_SIZE_INPUT))
        self.setPlaceholderText(self.PLACEHOLDER_TEXT)
        self.setStyleSheet(_INPUT_STYLE)
        self.verticalScrollBar().setStyleSheet(theme.SCROLLBAR_STYLE)
        self._composing = False
        self.textChanged.connect(self._sync_placeholder)
        self._apply_height()

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.finish_undo_group()
                self.insertPlainText("\n")
                self._apply_height()
            else:
                self.finish_undo_group()
                self.returnPressed.emit()
            event.accept()
            return

        if event.key() == Qt.Key.Key_Escape:
            self.finish_undo_group()
            self.clear()
            self.clearFocus()
            event.accept()
            return

        super().keyPressEvent(event)

    def inputMethodEvent(self, event: QInputMethodEvent) -> None:
        self._composing = bool(event.preeditString())
        if self._composing:
            self.setPlaceholderText("")
            super().inputMethodEvent(event)
            return

        self.setPlaceholderText("")
        super().inputMethodEvent(event)
        self._sync_placeholder()

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self._composing = False
        super().focusOutEvent(event)
        self._sync_placeholder()

    def clear(self) -> None:
        self._composing = False
        super().clear()
        self._sync_placeholder()

    def _sync_placeholder(self) -> None:
        self.setPlaceholderText(
            "" if self._composing else self.PLACEHOLDER_TEXT
        )


class TodoView(QWidget):
    """列表 + 空状态 + 底部输入，由 app 注入 FloatingWindow。"""

    def __init__(self, store: TodoStore, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._store = store
        self._history = UndoHistory()
        self._rows_by_id: dict[str, TodoRow] = {}
        self._new_item_id: str | None = None
        self._editing_item_id: str | None = None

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
        self._scroll_area.verticalScrollBar().setStyleSheet(
            theme.SCROLLBAR_STYLE
        )

        self._list_content = QWidget()
        self._list_content.setObjectName("todoListContent")
        self._list_layout = QVBoxLayout(self._list_content)
        self._list_layout.setContentsMargins(0, 0, 0, 0)
        self._list_layout.setSpacing(0)
        self._scroll_area.setWidget(self._list_content)
        self._list_content.setAutoFillBackground(False)
        self._list_content.setStyleSheet("background: transparent;")
        self._empty_state.installEventFilter(self)
        self._scroll_area.viewport().installEventFilter(self)
        self._list_content.installEventFilter(self)

        self._pages.setAutoFillBackground(False)
        self._pages.setStyleSheet(
            "QStackedWidget { background: transparent; border: none; }"
        )
        self._pages.addWidget(self._scroll_area)
        self._pages.addWidget(self._empty_state)

        self._hover_timer = QTimer(self)
        self._hover_timer.setInterval(40)
        self._hover_timer.timeout.connect(self._sync_delete_hover)
        self._hover_timer.start()

        self._input = TodoInput(self)
        self._input.returnPressed.connect(self.add_current_text)

        self._clear_button = QPushButton("清空全部", self)
        self._clear_button.setObjectName("clearAllButton")
        self._clear_button.setAccessibleName("清空全部待办")
        self._clear_button.setToolTip("清空全部待办")
        self._clear_button.setStyleSheet(_CLEAR_BUTTON_STYLE)
        self._clear_button.setFixedHeight(24)
        self._clear_button.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )
        self._clear_button.clicked.connect(self.clear_all)

        toolbar = QHBoxLayout()
        toolbar.setContentsMargins(0, 0, 0, 0)
        toolbar.setSpacing(0)
        toolbar.addStretch(1)
        toolbar.addWidget(self._clear_button)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(*theme.TODO_VIEW_MARGINS)
        layout.setSpacing(6)
        layout.addLayout(toolbar)
        layout.addWidget(self._pages, 1)
        layout.addWidget(self._input, 0)

        self.refresh()

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().showEvent(event)
        self._hover_timer.start()
        QTimer.singleShot(0, self._sync_delete_hover)

    def hideEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self._hover_timer.stop()
        for row in self._rows_by_id.values():
            row.set_delete_hovered(False)
        super().hideEvent(event)

    def eventFilter(self, watched, event) -> bool:  # noqa: ANN001 - Qt 事件
        if (
            event.type() == QEvent.Type.MouseButtonPress
            and event.button() == Qt.MouseButton.LeftButton
            and self._input.hasFocus()
        ):
            self._input.clearFocus()
        return super().eventFilter(watched, event)

    def _sync_delete_hover(self) -> None:
        """按全局鼠标位置只点亮当前行，保证删除键不会残留或多个共存。"""
        hovered = None
        if self.isVisible() and self._pages.currentWidget() is self._scroll_area:
            viewport = self._scroll_area.viewport()
            cursor = QCursor.pos()
            if viewport.rect().contains(viewport.mapFromGlobal(cursor)):
                for row in self._rows_by_id.values():
                    if row.isVisible() and row.rect().contains(
                        row.mapFromGlobal(cursor)
                    ):
                        hovered = row
                        break
        for row in self._rows_by_id.values():
            row.set_delete_hovered(row is hovered)

    @property
    def store(self) -> TodoStore:
        return self._store

    @property
    def history(self) -> UndoHistory:
        return self._history

    @property
    def input(self) -> TodoInput:
        return self._input

    @property
    def clear_button(self) -> QPushButton:
        return self._clear_button

    def refresh(self) -> None:
        """按 store.items() 重建行并切换空状态/列表页。"""
        self._editing_item_id = None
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
            row.toggle_requested.connect(self._toggle_item)
            row.delete_requested.connect(self._delete_item)
            row.edit_requested.connect(self._begin_edit)
            row.edit_saved.connect(self._save_edit)
            row.edit_cancelled.connect(self._cancel_edit)
            row.height_changed.connect(self._relayout_rows)
            self._list_layout.addWidget(row)
            self._rows_by_id[item.id] = row
        self._list_layout.addStretch(1)

        self._pages.setCurrentWidget(
            self._scroll_area if items else self._empty_state
        )
        self._clear_button.setEnabled(bool(items))

    def _toggle_item(self, item_id: str) -> None:
        self._commit_active_edit()
        before = self._store.snapshot()
        try:
            self._store.toggle_completed(item_id)
        except (KeyError, OSError, ValueError):
            return
        self._history.record(before)
        self.refresh()
        self._release_input_focus()

    def _delete_item(self, item_id: str) -> None:
        self._commit_active_edit()
        before = self._store.snapshot()
        try:
            self._store.delete(item_id)
        except (KeyError, OSError, ValueError):
            return
        self._history.record(before)
        self.refresh()
        self._release_input_focus()

    def _begin_edit(self, item_id: str) -> None:
        self._commit_active_edit()
        row = self._rows_by_id.get(item_id)
        if row is None:
            return
        row.begin_edit()
        self._editing_item_id = item_id
        self._relayout_rows()
        self._scroll_area.ensureWidgetVisible(row)

    def _save_edit(self, item_id: str, text: str) -> None:
        row = self._rows_by_id.get(item_id)
        if row is None:
            self._editing_item_id = None
            return

        normalized = text.strip()
        if not normalized:
            row.finish_edit()
            self._editing_item_id = None
            return

        current = row.item
        if normalized != current.text:
            before = self._store.snapshot()
            try:
                updated = self._store.update_text(item_id, normalized)
            except (ValueError, OSError):
                row.finish_edit()
                self._editing_item_id = None
                return
            self._history.record(before)
        else:
            updated = current

        row.set_item(updated)
        row.finish_edit()
        self._editing_item_id = None
        self._relayout_rows()
        self._scroll_area.ensureWidgetVisible(row)

    def _release_input_focus(self) -> None:
        if self._input.hasFocus():
            self._input.clearFocus()

    def _relayout_rows(self) -> None:
        self._list_layout.activate()
        self._list_content.adjustSize()

    def _cancel_edit(self, item_id: str) -> None:
        row = self._rows_by_id.get(item_id)
        if row is not None:
            row.finish_edit()
        self._editing_item_id = None

    def _commit_active_edit(self) -> None:
        if self._editing_item_id is None:
            return
        row = self._rows_by_id.get(self._editing_item_id)
        if row is None:
            self._editing_item_id = None
            return
        self._save_edit(self._editing_item_id, row.editor_text())

    def add_current_text(self) -> None:
        text = self._input.text()
        if not text.strip():
            self._input.clear()
            return
        before = self._store.snapshot()
        try:
            item = self._store.add(text)
        except (ValueError, OSError):
            return
        self._history.record(before)
        self._input.clear()
        self._new_item_id = item.id
        self.refresh()
        self._input.setFocus()
        QTimer.singleShot(0, self._scroll_to_new_item)

    def clear_all(self) -> None:
        """清空全部待办；空列表不产生历史，也不写盘。"""
        self._commit_active_edit()
        if not self._store.items():
            return
        before = self._store.snapshot()
        try:
            self._store.clear()
        except OSError:
            return
        self._history.record(before)
        self.refresh()
        self._release_input_focus()

    def undo(self) -> bool:
        """撤销最近一次列表改动；没有历史时不写盘。"""
        self._commit_active_edit()
        try:
            changed = self._history.undo(
                self._store.snapshot(),
                self._store.restore,
            )
        except (ValueError, OSError):
            return False
        if changed:
            self.refresh()
        return changed

    def redo(self) -> bool:
        """重做最近一次被撤销的列表改动；没有历史时不写盘。"""
        self._commit_active_edit()
        try:
            changed = self._history.redo(
                self._store.snapshot(),
                self._store.restore,
            )
        except (ValueError, OSError):
            return False
        if changed:
            self.refresh()
        return changed

    def _scroll_to_new_item(self) -> None:
        if self._new_item_id is None:
            return
        row = self._rows_by_id.get(self._new_item_id)
        self._new_item_id = None
        if row is not None:
            self._list_layout.activate()
            self._list_content.adjustSize()
            self._scroll_area.ensureWidgetVisible(row)
