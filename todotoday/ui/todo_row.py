"""待办行：完成圆圈、可换行文本，以及后续的删除/编辑控件。"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import QCursor, QColor, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (
    QAbstractButton,
    QHBoxLayout,
    QSizePolicy,
    QWidget,
)

from todotoday.data import TodoItem
from todotoday.ui.wrapping_label import WrappingLabel


class CompletionCircle(QAbstractButton):
    """左侧完成圆圈；完成后填充并画勾。"""

    SIZE = 20

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("completionCircle")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("标记完成")
        self.setAccessibleName("标记完成")
        self._completed = False

    def is_completed(self) -> bool:
        return self._completed

    def set_completed(self, completed: bool) -> None:
        completed = bool(completed)
        if completed == self._completed:
            return
        self._completed = completed
        self.setToolTip("取消完成" if completed else "标记完成")
        self.setAccessibleName("取消完成" if completed else "标记完成")
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(self.SIZE, self.SIZE)

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        circle = QRectF(2.5, 2.5, self.SIZE - 5, self.SIZE - 5)

        border = QColor(120, 105, 80)
        painter.setPen(QPen(border, 1.5))
        if self._completed:
            painter.setBrush(QColor(120, 105, 80))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(circle)

        if self._completed:
            check = QPainterPath()
            check.moveTo(6.0, 10.0)
            check.lineTo(8.8, 13.0)
            check.lineTo(14.0, 7.2)
            painter.setPen(QPen(QColor(255, 255, 255), 1.8))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawPath(check)


class DeleteButton(QAbstractButton):
    """固定在行尾的删除按钮；只有行悬停时绘制并接收点击。"""

    SIZE = 22

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("deleteButton")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("删除")
        self.setAccessibleName("删除待办")
        self._hovered = False
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

    def is_hovered(self) -> bool:
        return self._hovered

    def set_hovered(self, hovered: bool) -> None:
        hovered = bool(hovered)
        if hovered == self._hovered:
            return
        self._hovered = hovered
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            not hovered,
        )
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(self.SIZE, self.SIZE)

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if not self._hovered:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(QPen(QColor(120, 85, 65), 1.4))
        painter.setBrush(QColor(245, 232, 210))
        painter.drawRoundedRect(QRectF(2, 2, 18, 18), 4, 4)
        painter.drawLine(7, 7, 15, 15)
        painter.drawLine(15, 7, 7, 15)


class TodoRow(QWidget):
    """一行待办：完成圆圈 + 换行文本 + 行尾删除按钮。"""

    toggle_requested = Signal(str)
    delete_requested = Signal(str)

    RIGHT_SLOT_WIDTH = 22

    def __init__(self, item: TodoItem, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._item = item
        self.setObjectName("todoRow")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self.setMinimumWidth(0)

        self._circle = CompletionCircle(self)
        self._circle.set_completed(item.completed)

        self._label = WrappingLabel(item.text, self)
        self._label.setObjectName("todoText")
        self._label.set_completed(item.completed)

        self._delete_button = DeleteButton(self)
        self.setMouseTracking(True)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 6, 4, 6)
        self._layout.setSpacing(6)
        self._layout.addWidget(
            self._circle, 0, Qt.AlignmentFlag.AlignTop
        )
        self._layout.addWidget(self._label, 1)
        self._layout.addWidget(
            self._delete_button, 0, Qt.AlignmentFlag.AlignTop
        )

        self._circle.clicked.connect(
            lambda: self.toggle_requested.emit(self._item.id)
        )
        self._delete_button.clicked.connect(
            lambda: self.delete_requested.emit(self._item.id)
        )

    @property
    def item(self) -> TodoItem:
        return self._item

    @property
    def label(self) -> WrappingLabel:
        return self._label

    @property
    def circle(self) -> CompletionCircle:
        return self._circle

    @property
    def delete_button(self) -> DeleteButton:
        return self._delete_button

    def set_delete_hovered(self, hovered: bool) -> None:
        self._delete_button.set_hovered(hovered)

    def enterEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.set_delete_hovered(True)
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if not self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            self.set_delete_hovered(False)
        super().leaveEvent(event)

    def hasHeightForWidth(self) -> bool:
        return True

    def heightForWidth(self, width: int) -> int:
        margins = self._layout.contentsMargins()
        text_width = (
            width
            - margins.left()
            - margins.right()
            - self._circle.width()
            - self._delete_button.width()
            - 2 * self._layout.spacing()
        )
        text_height = self._label.heightForWidth(max(1, text_width))
        return (
            max(
                text_height,
                self._circle.height(),
                self._delete_button.height(),
            )
            + margins.top()
            + margins.bottom()
        )

    def sizeHint(self) -> QSize:
        return QSize(200, self.heightForWidth(200))

    def minimumSizeHint(self) -> QSize:
        margins = self._layout.contentsMargins()
        return QSize(
            0,
            max(
                self._label.minimumSizeHint().height(),
                self._circle.height(),
                self._delete_button.height(),
            )
            + margins.top()
            + margins.bottom(),
        )
