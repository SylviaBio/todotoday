"""可自动折行、自动增高的 QPlainTextEdit 基础控件。"""

from __future__ import annotations

from PySide6.QtCore import QMimeData, Qt, QTimer, Signal
from PySide6.QtGui import (
    QFontMetrics,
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
        self.textChanged.connect(self._schedule_height_update)
        self._apply_height()

    def text(self) -> str:
        return _normalize_newlines(self.toPlainText())

    def setText(self, text: str) -> None:
        normalized = _normalize_newlines(text)
        if self.toPlainText() != normalized:
            self.setPlainText(normalized)
            cursor = self.textCursor()
            cursor.movePosition(QTextCursor.MoveOperation.End)
            self.setTextCursor(cursor)
        self._apply_height()

    def clear(self) -> None:
        super().clear()
        self._apply_height()

    def insertFromMimeData(self, source: QMimeData) -> None:
        if source.hasText():
            normalized = QMimeData()
            normalized.setText(_normalize_newlines(source.text()))
            super().insertFromMimeData(normalized)
            return
        super().insertFromMimeData(source)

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
