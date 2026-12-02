"""可自动折行、自动增高的 QPlainTextEdit 基础控件。"""

from __future__ import annotations

import unicodedata

from PySide6.QtCore import QMimeData, Qt, QTimer, Signal
from PySide6.QtGui import (
    QFocusEvent,
    QFontMetrics,
    QInputMethodEvent,
    QKeyEvent,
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
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )
        self.setMinimumWidth(0)

        self._height_pending = False
        self._adjusting_height = False
        self._undo_group_cursor: QTextCursor | None = None
        self._undo_group_kind: str | None = None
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
        self._begin_or_continue_undo_group(text)
        super().keyPressEvent(event)
        if len(text) > 1 or _text_kind(text) == "symbol":
            self.finish_undo_group()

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
            return
        super().inputMethodEvent(event)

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
        """结束当前按词分组的编辑块，让撤销栈立即得到一步。"""
        cursor = self._undo_group_cursor
        self._undo_group_cursor = None
        self._undo_group_kind = None
        if cursor is not None:
            cursor.endEditBlock()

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

    def _begin_or_continue_undo_group(self, text: str) -> None:
        # 连续单词/数字合并为一步；空格附着到后一个词，标点留在当前词内。
        kind = _text_kind(text)
        if self._undo_group_cursor is not None:
            if kind == "space" and self._undo_group_kind in (
                "word",
                "digit",
            ):
                self.finish_undo_group()
            elif self._undo_group_kind == "space" and kind in (
                "word",
                "digit",
            ):
                self._undo_group_kind = kind
                return
            elif self._undo_group_kind in ("word", "digit") and kind in (
                "word",
                "digit",
            ):
                if kind != self._undo_group_kind:
                    self.finish_undo_group()
            elif self._undo_group_kind == "space" and kind == "space":
                return

        if self._undo_group_cursor is None:
            cursor = self.textCursor()
            cursor.beginEditBlock()
            self._undo_group_cursor = cursor
            self._undo_group_kind = kind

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
            target = (
                max(1, line_count) * QFontMetrics(self.font()).lineSpacing()
                + self.HEIGHT_EXTRA
            )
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
