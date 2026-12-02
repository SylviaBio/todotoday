"""撤销/重做快捷键的焦点仲裁。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QObject
from PySide6.QtGui import QKeyEvent, QKeySequence
from PySide6.QtWidgets import QApplication, QWidget

from todotoday.ui.multiline_edit import AutoGrowingTextEdit
from todotoday.ui.todo_view import TodoView


class UndoRedoShortcuts(QObject):
    """在应用级拦截撤销/重做键，按焦点决定作用于编辑器还是列表。

    `QPlainTextEdit` 会接受这些标准键的 ShortcutOverride，普通窗口
    QShortcut 在输入框聚焦时收不到事件；因此这里统一在 KeyPress 阶段处理。
    """

    def __init__(
        self,
        app: QApplication,
        window: QWidget,
        view: TodoView,
    ) -> None:
        super().__init__(window)
        self._app = app
        self._window = window
        self._view = view
        self._undo = QKeySequence("Ctrl+Z")
        self._redo = (
            QKeySequence("Ctrl+Shift+Z"),
            QKeySequence("Ctrl+Y"),
        )
        app.installEventFilter(self)

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:
        if event.type() != QEvent.Type.KeyPress:
            return False
        if not self._belongs_to_window(watched):
            return False
        if not isinstance(event, QKeyEvent):
            return False

        sequence = QKeySequence(event.keyCombination())
        if self._matches(sequence, self._undo):
            self._dispatch(undo=True)
            event.accept()
            return True
        if any(self._matches(sequence, redo) for redo in self._redo):
            self._dispatch(undo=False)
            event.accept()
            return True
        return False

    def _belongs_to_window(self, watched: QObject) -> bool:
        if not isinstance(watched, QWidget):
            return False
        return watched is self._window or self._window.isAncestorOf(watched)

    def _dispatch(self, *, undo: bool) -> None:
        editor = self._focused_editor()
        if editor is not None:
            editor.finish_undo_group()
            document = editor.document()
            if undo:
                if document.isUndoAvailable():
                    editor.undo()
                    return
            else:
                if document.isRedoAvailable():
                    editor.redo()
                    return
                if document.isUndoAvailable():
                    # 正在输入、尚无 redo：不要让 Ctrl+Shift+Z 误操作列表。
                    return

        if undo:
            self._view.undo()
        else:
            self._view.redo()

    def _focused_editor(self) -> AutoGrowingTextEdit | None:
        widget = self._app.focusWidget()
        while widget is not None:
            if isinstance(widget, AutoGrowingTextEdit):
                if (
                    widget is self._window
                    or self._window.isAncestorOf(widget)
                ):
                    return widget
                return None
            widget = widget.parentWidget()
        return None

    @staticmethod
    def _matches(left: QKeySequence, right: QKeySequence) -> bool:
        return (
            QKeySequence.matches(left, right)
            == QKeySequence.SequenceMatch.ExactMatch
        )
