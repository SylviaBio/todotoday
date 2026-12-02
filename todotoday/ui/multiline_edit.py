"""可自动折行、自动增高的 QPlainTextEdit 基础控件。"""

from __future__ import annotations

import unicodedata

from PySide6.QtCore import QMimeData, Qt, QTimer, Signal
from PySide6.QtGui import (
    QFocusEvent,
    QFontMetrics,
    QInputMethodEvent,
    QKeyEvent,
    QMouseEvent,
    QResizeEvent,
    QTextCursor,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import (
    QFrame,
    QPlainTextEdit,
    QSizePolicy,
    QWidget,
)


class AutoGrowingTextEdit(QPlainTextEdit):
    """统一处理换行、换行符规范化、粘贴和高度更新。

    子类只负责 Enter/Esc 等交互语义；`MAX_VISIBLE_LINES` 为 None
    表示不限制高度，由外层滚动容器承载。
    """

    MAX_VISIBLE_LINES: int | None = 4
    LINE_HEIGHT: int | None = None
    HEIGHT_EXTRA = 11

    heightChanged = Signal()

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setLineWrapMode(QPlainTextEdit.LineWrapMode.WidgetWidth)
        self.setWordWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        self.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.document().setDocumentMargin(0)
        self.document().clearUndoRedoStacks()
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setMinimumWidth(0)

        self._height_pending = False
        self._adjusting_height = False
        self._undo_group_kind: str | None = None
        self._undo_group_pos: int | None = None
        self.textChanged.connect(self._schedule_height_update)
        self._apply_height()

    def text(self) -> str:
        return _normalize_newlines(self.toPlainText())

    def setText(self, text: str) -> None:
        self.finish_undo_group()
        normalized = _normalize_newlines(text)
        if self.toPlainText() != normalized:
            self.setPlainText(normalized)
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.setTextCursor(cursor)
        self._apply_height()

    def clear(self) -> None:
        self.finish_undo_group()
        super().clear()
        self._apply_height()

    def insertFromMimeData(self, source: QMimeData) -> None:
        self.finish_undo_group()
        if source.hasText():
            normalized = QMimeData()
            normalized.setText(_normalize_newlines(source.text()))
            super().insertFromMimeData(normalized)
            return
        super().insertFromMimeData(source)

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if not self._is_plain_text_input(event):
            self.finish_undo_group()
            super().keyPressEvent(event)
            return

        text = event.text()
        cursor = self.textCursor()
        if self._should_join_previous(text):
            cursor.joinPreviousEditBlock()
        else:
            cursor.beginEditBlock()
        try:
            super().keyPressEvent(event)
        finally:
            cursor.endEditBlock()

        kind = _text_kind(text)
        if len(text) > 1 or kind == "symbol":
            self.finish_undo_group()
        else:
            if kind != "punct" or self._undo_group_kind is None:
                self._undo_group_kind = kind
            self._undo_group_pos = self.textCursor().position()

    def inputMethodEvent(self, event: QInputMethodEvent) -> None:
        preedit = event.preeditString()
        commit = event.commitString()
        self.finish_undo_group()
        if commit and not preedit:
            cursor = self.textCursor()
            cursor.beginEditBlock()
            try:
                super().inputMethodEvent(event)
            finally:
                cursor.endEditBlock()
            self.finish_undo_group()
            return
        super().inputMethodEvent(event)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        self.finish_undo_group()
        super().mousePressEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        self.finish_undo_group()
        super().focusOutEvent(event)

    def undo(self) -> None:
        self.finish_undo_group()
        super().undo()

    def redo(self) -> None:
        self.finish_undo_group()
        super().redo()

    def finish_undo_group(self) -> None:
        """结束当前按词分组，下一次输入重新建立 edit block。"""
        self._undo_group_kind = None
        self._undo_group_pos = None

    def _is_plain_text_input(self, event: QKeyEvent) -> bool:
        if event.modifiers() & (
            Qt.KeyboardModifier.ControlModifier
            | Qt.KeyboardModifier.AltModifier
            | Qt.KeyboardModifier.MetaModifier
        ):
            return False
        if event.key() in (
            Qt.Key.Key_Backspace,
            Qt.Key.Key_Delete,
            Qt.Key.Key_Return,
            Qt.Key.Key_Enter,
            Qt.Key.Key_Escape,
            Qt.Key.Key_Tab,
        ):
            return False
        text = event.text()
        return bool(text) and any(ord(char) >= 32 for char in text)

    def _should_join_previous(self, text: str) -> bool:
        # 每次按键都立刻关闭 edit block；同一 token 才并入上一步。
        if self._undo_group_kind is None or self._undo_group_pos is None:
            return False
        kind = _text_kind(text)
        if len(text) > 1 or kind == "symbol":
            return False

        cursor = self.textCursor()
        if (
            cursor.hasSelection()
            or not self.document().isUndoAvailable()
            or cursor.position() != self._undo_group_pos
        ):
            return False

        current = self._undo_group_kind
        if current == "punct" or kind == "punct":
            return True
        if current == "space":
            return kind in ("word", "digit", "space")
        if current in ("word", "digit") and kind in ("word", "digit"):
            return kind == current
        return False

    def resizeEvent(self, event: QResizeEvent) -> None:
        super().resizeEvent(event)
        self._schedule_height_update()

    def _schedule_height_update(self) -> None:
        if self._height_pending:
            return
        self._height_pending = True
        QTimer.singleShot(0, self._apply_height)

    def _apply_height(self) -> None:
        if self._adjusting_height:
            return
        self._height_pending = False
        self._adjusting_height = True
        try:
            line_count = self._visible_line_count()
            if self.MAX_VISIBLE_LINES is not None:
                line_count = min(line_count, self.MAX_VISIBLE_LINES)
            line_height = (
                self.LINE_HEIGHT
                if self.LINE_HEIGHT is not None
                else QFontMetrics(self.font()).lineSpacing()
            )
            target = max(1, line_count) * line_height + self.HEIGHT_EXTRA
            if self.height() != target:
                self.setFixedHeight(target)
                self.heightChanged.emit()
        finally:
            self._adjusting_height = False

    def _visible_line_count(self) -> int:
        text = self.text()
        if not text:
            return 1

        width = self.viewport().width()
        if width <= 0:
            width = max(1, self.width() - 12)
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)

        count = 0
        for paragraph in text.split("\n"):
            layout = QTextLayout(paragraph, self.font())
            layout.setTextOption(option)
            layout.beginLayout()
            lines = 0
            while True:
                line = layout.createLine()
                if not line.isValid():
                    break
                line.setLineWidth(width)
                lines += 1
            layout.endLayout()
            count += max(1, lines)
            if (
                self.MAX_VISIBLE_LINES is not None
                and count >= self.MAX_VISIBLE_LINES
            ):
                return self.MAX_VISIBLE_LINES
        return max(1, count)


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _text_kind(text: str) -> str:
    char = text[0]
    if char.isspace():
        return "space"
    if char.isdigit():
        return "digit"
    if char.isalpha():
        return "word"
    if unicodedata.category(char).startswith("P"):
        return "punct"
    return "symbol"
