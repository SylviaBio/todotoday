"""会按可用宽度换行的纯文本控件。"""

from __future__ import annotations

import math

from PySide6.QtCore import QEvent, QPointF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QFontMetrics,
    QPainter,
    QPalette,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import QSizePolicy, QWidget


class WrappingLabel(QWidget):
    """用 QTextLayout 绘制文本，长单词/无空格长串也能断行。

    没有使用 QLabel：QLabel 的 WordWrap 对无空格长串的行为不可靠，
    QTextOption.WrapAtWordBoundaryOrAnywhere 可以保证内容不会横向溢出。
    """

    clicked = Signal()

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = _normalize_newlines(text)
        self._completed = False
        self._pressed = False
        policy = QSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)
        self.setMinimumWidth(0)
        self.setAccessibleName(self._text)

    def text(self) -> str:
        return self._text

    def is_completed(self) -> bool:
        return self._completed

    def set_completed(self, completed: bool) -> None:
        completed = bool(completed)
        if completed == self._completed:
            return
        self._completed = completed
        self.updateGeometry()
        self.update()

    def setText(self, text: str) -> None:
        normalized = _normalize_newlines(text)
        if normalized == self._text:
            return
        self._text = normalized
        self.setAccessibleName(normalized)
        self.updateGeometry()
        self.update()

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        margins = self.contentsMargins()
        available = width - margins.left() - margins.right()
        if available <= 0:
            available = 1
        return self._text_height(available) + margins.top() + margins.bottom()

    def sizeHint(self) -> QSize:
        return QSize(200, self.heightForWidth(200))

    def minimumSizeHint(self) -> QSize:
        margins = self.contentsMargins()
        line_height = QFontMetrics(self.font()).height()
        return QSize(0, line_height + margins.top() + margins.bottom())

    def paintEvent(self, event: QEvent) -> None:  # noqa: ANN001 - Qt 事件
        if not self._text:
            return
        margins = self.contentsMargins()
        available = max(1, self.width() - margins.left() - margins.right())
        layout = self._build_layout(available)
        painter = QPainter(self)
        if self._completed:
            painter.setPen(QColor(100, 90, 70, 130))
        else:
            painter.setPen(self.palette().color(QPalette.ColorRole.WindowText))
        layout.draw(painter, QPointF(margins.left(), margins.top()))

    def mousePressEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if event.button() == Qt.MouseButton.LeftButton:
            was_pressed = self._pressed
            self._pressed = False
            if was_pressed and self.rect().contains(event.position().toPoint()):
                event.accept()
                self.clicked.emit()
                return
        super().mouseReleaseEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.FontChange:
            self.updateGeometry()
            self.update()
        super().changeEvent(event)

    def _display_text(self) -> str:
        # QTextLayout 不把普通 \n 当作换行；U+2028 才是它识别的行分隔符。
        return self._text.replace("\n", "\u2028")

    def _display_font(self) -> QFont:
        font = QFont(self.font())
        font.setStrikeOut(self._completed)
        return font

    def _build_layout(self, width: int) -> QTextLayout:
        layout = QTextLayout(self._display_text(), self._display_font())
        option = QTextOption()
        option.setWrapMode(QTextOption.WrapMode.WrapAtWordBoundaryOrAnywhere)
        layout.setTextOption(option)
        layout.beginLayout()
        y = 0.0
        while True:
            line = layout.createLine()
            if not line.isValid():
                break
            line.setLineWidth(width)
            line.setPosition(QPointF(0.0, y))
            y += line.height()
        layout.endLayout()
        return layout

    def _text_height(self, width: int) -> int:
        if not self._text:
            return QFontMetrics(self.font()).height()
        layout = self._build_layout(width)
        return math.ceil(
            sum(layout.lineAt(index).height() for index in range(layout.lineCount()))
        )


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")
