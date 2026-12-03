"""会按可用宽度换行的纯文本控件。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QPointF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QFont,
    QPainter,
    QPen,
    QTextLayout,
    QTextOption,
)
from PySide6.QtWidgets import QSizePolicy, QWidget

from todotoday.ui import theme


class WrappingLabel(QWidget):
    """用 QTextLayout 绘制文本，长单词/无空格长串也能断行。

    没有使用 QLabel：QLabel 的 WordWrap 对无空格长串的行为不可靠，
    QTextOption.WrapAtWordBoundaryOrAnywhere 可以保证内容不会横向溢出。
    """

    clicked = Signal()
    LINE_HEIGHT = theme.BODY_LINE_HEIGHT

    def __init__(self, text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = _normalize_newlines(text)
        self._completed = False
        self._completion_progress = 0.0
        self._opacity = 1.0
        self._pressed = False
        self._click_position: QPoint | None = None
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

    def completion_progress(self) -> float:
        return self._completion_progress

    def opacity(self) -> float:
        return self._opacity

    def set_completed(self, completed: bool) -> None:
        completed = bool(completed)
        if completed == self._completed:
            return
        self._completed = completed
        self._completion_progress = 1.0 if completed else 0.0
        self.update()

    def set_completion_progress(self, progress: float) -> None:
        progress = min(1.0, max(0.0, float(progress)))
        if progress == self._completion_progress:
            return
        self._completion_progress = progress
        self.update()

    def set_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._opacity:
            return
        self._opacity = opacity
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
        return QSize(
            0,
            self.LINE_HEIGHT + margins.top() + margins.bottom(),
        )

    def paintEvent(self, event: QEvent) -> None:  # noqa: ANN001 - Qt 事件
        if not self._text:
            return
        margins = self.contentsMargins()
        available = max(1, self.width() - margins.left() - margins.right())
        layout = self._build_layout(available)
        painter = QPainter(self)
        painter.setOpacity(self._opacity)
        progress = self._completion_progress
        painter.setPen(
            _mix_color(theme.TEXT_ITEM, theme.TEXT_COMPLETED, progress)
        )
        layout.draw(painter, QPointF(margins.left(), margins.top()))

        if progress <= 0:
            return
        strike_pen = QPen(theme.TEXT_COMPLETED, 1.0)
        painter.setPen(strike_pen)
        for index in range(layout.lineCount()):
            line = layout.lineAt(index)
            width = line.naturalTextWidth() * progress
            if width <= 0:
                continue
            x = margins.left() + line.x()
            y = margins.top() + line.y() + line.height() / 2.0
            painter.drawLine(QPointF(x, y), QPointF(x + width, y))

    def last_click_position(self) -> QPoint | None:
        """最近一次左键按下的本地坐标，用于行内编辑定位光标。"""
        return self._click_position

    def mousePressEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if event.button() == Qt.MouseButton.LeftButton:
            self._pressed = True
            self._click_position = event.position().toPoint()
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
        return QFont(self.font())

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
            y += self.LINE_HEIGHT
        layout.endLayout()
        return layout

    def _text_height(self, width: int) -> int:
        if not self._text:
            return self.LINE_HEIGHT
        layout = self._build_layout(width)
        return layout.lineCount() * self.LINE_HEIGHT


def _normalize_newlines(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n")


def _mix_color(start: QColor, end: QColor, progress: float) -> QColor:
    progress = min(1.0, max(0.0, progress))
    return QColor(
        round(start.red() + (end.red() - start.red()) * progress),
        round(start.green() + (end.green() - start.green()) * progress),
        round(start.blue() + (end.blue() - start.blue()) * progress),
        round(start.alpha() + (end.alpha() - start.alpha()) * progress),
    )
