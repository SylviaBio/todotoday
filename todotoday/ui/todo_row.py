"""待办行：完成圆圈、可换行文本，以及后续的删除/编辑控件。"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QCursor,
    QColor,
    QFocusEvent,
    QKeyEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QFrame,
    QHBoxLayout,
    QSizePolicy,
    QStackedWidget,
    QWidget,
)

from todotoday.data import TodoItem
from todotoday.ui.multiline_edit import AutoGrowingTextEdit
from todotoday.ui.wrapping_label import WrappingLabel

_EDIT_STYLE = """
QPlainTextEdit#todoEdit {
    background: #FFFDF5;
    border: 1px solid #C9B88E;
    border-radius: 4px;
    padding: 4px 6px;
    color: #3A3225;
    selection-background-color: #D8C8A5;
}
"""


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


class TodoEdit(AutoGrowingTextEdit):
    """行内编辑：Enter 保存，Cmd/Ctrl+Enter 换行，Esc 取消。"""

    saveRequested = Signal()
    cancelRequested = Signal()
    MAX_VISIBLE_LINES = None

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("todoEdit")
        self.setStyleSheet(_EDIT_STYLE)
        self._finished = False
        self.setText(text)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mark_finished(self) -> None:
        self._finished = True

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.insertPlainText("\n")
                self._apply_height()
            else:
                self._emit_save()
            event.accept()
            return

        if event.key() == Qt.Key.Key_Escape:
            self._emit_cancel()
            event.accept()
            return

        super().keyPressEvent(event)

    def focusOutEvent(self, event: QFocusEvent) -> None:
        super().focusOutEvent(event)
        self._emit_save()

    def _emit_save(self) -> None:
        if self._finished:
            return
        self._finished = True
        self.saveRequested.emit()

    def _emit_cancel(self) -> None:
        if self._finished:
            return
        self._finished = True
        self.cancelRequested.emit()


class TodoRow(QWidget):
    """一行待办：完成圆圈 + 换行文本/编辑框 + 行尾删除按钮。"""

    toggle_requested = Signal(str)
    delete_requested = Signal(str)
    edit_requested = Signal(str)
    edit_saved = Signal(str, str)
    edit_cancelled = Signal(str)
    height_changed = Signal()

    def __init__(self, item: TodoItem, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._item = item
        self._editing = False
        self._editor: TodoEdit | None = None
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

        self._text_stack = QStackedWidget(self)
        self._text_stack.setObjectName("todoTextStack")
        self._text_stack.setFrameShape(QFrame.Shape.NoFrame)
        self._text_stack.setStyleSheet(
            "QStackedWidget { background: transparent; border: none; }"
        )
        self._text_stack.addWidget(self._label)

        self._delete_button = DeleteButton(self)
        self.setMouseTracking(True)

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(4, 6, 4, 6)
        self._layout.setSpacing(6)
        self._layout.addWidget(
            self._circle, 0, Qt.AlignmentFlag.AlignTop
        )
        self._layout.addWidget(self._text_stack, 1)
        self._layout.addWidget(
            self._delete_button, 0, Qt.AlignmentFlag.AlignTop
        )

        self._circle.clicked.connect(
            lambda: self.toggle_requested.emit(self._item.id)
        )
        self._delete_button.clicked.connect(
            lambda: self.delete_requested.emit(self._item.id)
        )
        self._label.clicked.connect(
            lambda: self.edit_requested.emit(self._item.id)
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

    @property
    def editor(self) -> TodoEdit | None:
        return self._editor

    def is_editing(self) -> bool:
        return self._editing

    def editor_text(self) -> str:
        return self._editor.text() if self._editor is not None else ""

    def begin_edit(self) -> None:
        if self._editing:
            return
        self._editing = True
        self._editor = TodoEdit(self._item.text, self._text_stack)
        self._text_stack.addWidget(self._editor)
        self._text_stack.setCurrentWidget(self._editor)
        self._editor.saveRequested.connect(self._on_editor_save)
        self._editor.cancelRequested.connect(self._on_editor_cancel)
        self._editor.heightChanged.connect(self._on_editor_height)
        self._layout.activate()
        self.updateGeometry()
        self._sync_edit_height()
        self.height_changed.emit()
        self._editor.setFocus()

    def finish_edit(self) -> None:
        if not self._editing:
            return
        self._editing = False
        editor = self._editor
        self._editor = None
        if editor is not None:
            editor.mark_finished()
            self._text_stack.removeWidget(editor)
            editor.deleteLater()
        self._text_stack.setCurrentWidget(self._label)
        self.setMinimumHeight(0)
        self._layout.activate()
        self.updateGeometry()
        self.height_changed.emit()

    def set_item(self, item: TodoItem) -> None:
        self._item = item
        self._label.setText(item.text)
        self._label.set_completed(item.completed)
        self._circle.set_completed(item.completed)
        self._text_stack.updateGeometry()
        self.updateGeometry()
        self._layout.activate()
        self.height_changed.emit()

    def _on_editor_save(self) -> None:
        if self._editor is not None:
            self.edit_saved.emit(self._item.id, self._editor.text())

    def _on_editor_cancel(self) -> None:
        self.edit_cancelled.emit(self._item.id)

    def _on_editor_height(self) -> None:
        self._text_stack.updateGeometry()
        self.updateGeometry()
        self._layout.activate()
        self._sync_edit_height()
        self.height_changed.emit()

    def _sync_edit_height(self) -> None:
        if not self._editing:
            return
        target = self.heightForWidth(max(1, self.width()))
        if self.minimumHeight() != target:
            self.setMinimumHeight(target)

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().resizeEvent(event)
        self._sync_edit_height()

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
        if (
            self._editing
            and self._editor is not None
            and self._editor.height() > 0
        ):
            text_height = self._editor.height()
        else:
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
                (
                    self._editor.minimumSizeHint().height()
                    if self._editing and self._editor is not None
                    else self._label.minimumSizeHint().height()
                ),
                self._circle.height(),
                self._delete_button.height(),
            )
            + margins.top()
            + margins.bottom(),
        )
