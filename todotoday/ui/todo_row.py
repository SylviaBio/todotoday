"""待办行：完成圆圈、可换行文本、删除按钮和行内编辑。"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QPoint,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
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
    QVBoxLayout,
    QWidget,
)

from todotoday.data import TodoItem
from todotoday.ui import theme
from todotoday.ui.multiline_edit import AutoGrowingTextEdit
from todotoday.ui.wrapping_label import WrappingLabel

_EDIT_STYLE = f"""
QPlainTextEdit#todoEdit {{
    background: {theme.EDIT_BACKGROUND.name()};
    border: 1px solid {theme.INPUT_BORDER_FOCUS.name()};
    border-radius: {theme.EDIT_RADIUS}px;
    padding: {theme.EDIT_PADDING_VERTICAL}px {theme.EDIT_PADDING_HORIZONTAL}px;
    color: {theme.TEXT_ITEM.name()};
    selection-background-color: {theme.SELECTION_BACKGROUND.name()};
}}
"""


class CompletionCircle(QAbstractButton):
    """左侧完成圆圈；完成后填充并画勾。"""

    SIZE = theme.CIRCLE_SIZE

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("completionCircle")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("标记完成")
        self.setAccessibleName("标记完成")
        self._completed = False
        self._completion_progress = 0.0
        self._opacity = 1.0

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
        self.setToolTip("取消完成" if completed else "标记完成")
        self.setAccessibleName("取消完成" if completed else "标记完成")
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

    def sizeHint(self) -> QSize:
        return QSize(self.SIZE, self.SIZE)

    @staticmethod
    def check_path() -> QPainterPath:
        check = QPainterPath()
        check.moveTo(7.0, 10.0)
        check.lineTo(9.2, 12.2)
        check.lineTo(13.0, 7.8)
        return check

    def enterEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        inset = theme.CIRCLE_BORDER_WIDTH / 2.0
        circle = QRectF(
            inset,
            inset,
            self.SIZE - theme.CIRCLE_BORDER_WIDTH,
            self.SIZE - theme.CIRCLE_BORDER_WIDTH,
        )
        painter.setOpacity(self._opacity)
        base_color = (
            theme.ACCENT_DARK
            if self.underMouse() and not self._completed
            else theme.ICON_MUTED
        )
        painter.setPen(QPen(base_color, theme.CIRCLE_BORDER_WIDTH))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(circle)

        progress = self._completion_progress
        if progress <= 0:
            return

        painter.save()
        painter.setOpacity(self._opacity * progress)
        painter.setPen(QPen(theme.ACCENT_DARK, theme.CIRCLE_BORDER_WIDTH))
        painter.setBrush(theme.ACCENT_DARK)
        painter.drawEllipse(circle)

        check = self.check_path()
        pen = QPen(theme.CHECK_COLOR, theme.CHECK_STROKE_WIDTH)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        center = self.SIZE / 2.0
        scale = 0.6 + 0.4 * progress
        painter.translate(center, center)
        painter.scale(scale, scale)
        painter.translate(-center, -center)
        painter.drawPath(check)
        painter.restore()


class DeleteButton(QAbstractButton):
    """固定在行尾的删除按钮；行悬停延迟显示，指向按钮时加深。"""

    SIZE = theme.DELETE_SIZE

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        animations_enabled: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("deleteButton")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("删除")
        self.setAccessibleName("删除待办")
        self._hovered = False
        self._visual_opacity = 1.0
        self._row_presence = 0.0
        self._emphasis = 0.0
        self._animations_enabled = bool(animations_enabled)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, True)

        self._hover_delay = QTimer(self)
        self._hover_delay.setSingleShot(True)
        self._hover_delay.setInterval(theme.ROW_HOVER_DELAY_MS)
        self._hover_delay.timeout.connect(self._show_after_hover_delay)

        self._presence_animation = QVariantAnimation(self)
        self._presence_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._presence_animation.valueChanged.connect(
            lambda value: self._set_row_presence(float(value))
        )

        self._emphasis_animation = QVariantAnimation(self)
        self._emphasis_animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._emphasis_animation.valueChanged.connect(
            lambda value: self._set_emphasis(float(value))
        )

    def is_hovered(self) -> bool:
        return self._hovered

    def opacity(self) -> float:
        return self._visual_opacity

    def hover_opacity(self) -> float:
        base = theme.ROW_HOVER_OPACITY
        return self._row_presence * (
            base + (1.0 - base) * self._emphasis
        )

    def set_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._visual_opacity:
            return
        self._visual_opacity = opacity
        self.update()

    def finish_animations(self) -> None:
        self._hover_delay.stop()
        self._presence_animation.stop()
        self._emphasis_animation.stop()
        self._set_row_presence(1.0 if self._hovered else 0.0)
        self._set_emphasis(
            1.0 if self._hovered and self.underMouse() else 0.0
        )

    def set_hovered(self, hovered: bool) -> None:
        hovered = bool(hovered)
        if hovered == self._hovered:
            return
        self._hovered = hovered
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            not hovered,
        )
        if hovered:
            self._hover_delay.stop()
            if not self._animations_enabled:
                self._set_row_presence(1.0)
                self._set_emphasis(1.0 if self.underMouse() else 0.0)
            else:
                self._hover_delay.start(theme.ROW_HOVER_DELAY_MS)
            return

        self._hover_delay.stop()
        self._animate_row_presence(0.0, theme.ROW_HOVER_OUT_MS)
        self._animate_emphasis(0.0, theme.ROW_HOVER_OUT_MS)

    def _show_after_hover_delay(self) -> None:
        if not self._hovered:
            return
        self._animate_row_presence(1.0, theme.ROW_HOVER_IN_MS)
        if self.underMouse():
            self._animate_emphasis(
                1.0,
                theme.ROW_HOVER_EMPHASIS_MS,
            )

    def _animate_row_presence(self, target: float, duration: int) -> None:
        self._presence_animation.stop()
        if not self._animations_enabled or not self.isVisible():
            self._set_row_presence(target)
            return
        self._presence_animation.setStartValue(self._row_presence)
        self._presence_animation.setEndValue(target)
        self._presence_animation.setDuration(duration)
        self._presence_animation.start()

    def _animate_emphasis(self, target: float, duration: int) -> None:
        self._emphasis_animation.stop()
        if not self._animations_enabled or not self.isVisible():
            self._set_emphasis(target)
            return
        self._emphasis_animation.setStartValue(self._emphasis)
        self._emphasis_animation.setEndValue(target)
        self._emphasis_animation.setDuration(duration)
        self._emphasis_animation.start()

    def _set_row_presence(self, presence: float) -> None:
        presence = min(1.0, max(0.0, float(presence)))
        if presence == self._row_presence:
            return
        self._row_presence = presence
        self.update()

    def _set_emphasis(self, emphasis: float) -> None:
        emphasis = min(1.0, max(0.0, float(emphasis)))
        if emphasis == self._emphasis:
            return
        self._emphasis = emphasis
        self.update()

    def sizeHint(self) -> QSize:
        return QSize(self.SIZE, self.SIZE)

    def enterEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if self._hovered:
            self._animate_emphasis(
                1.0,
                theme.ROW_HOVER_EMPHASIS_MS,
            )
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if self._hovered:
            self._animate_emphasis(
                0.0,
                theme.ROW_HOVER_EMPHASIS_MS,
            )
        self.update()
        super().leaveEvent(event)

    def _line_color(self) -> QColor:
        start = theme.ICON_MUTED
        end = theme.ACCENT_DARK
        amount = self._emphasis
        return QColor(
            round(start.red() + (end.red() - start.red()) * amount),
            round(start.green() + (end.green() - start.green()) * amount),
            round(start.blue() + (end.blue() - start.blue()) * amount),
            round(start.alpha() + (end.alpha() - start.alpha()) * amount),
        )

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        opacity = self._visual_opacity * self.hover_opacity()
        if opacity <= 0.001:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(opacity)

        pen = QPen(self._line_color(), 1.5)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        inset = (self.SIZE - theme.DELETE_ICON_SIZE) / 2.0
        far = self.SIZE - inset
        painter.drawLine(inset, inset, far, far)
        painter.drawLine(far, inset, inset, far)


class TodoEdit(AutoGrowingTextEdit):
    """行内编辑：Enter 保存，Cmd/Ctrl+Enter 换行，Esc 取消。"""

    saveRequested = Signal()
    cancelRequested = Signal()
    MAX_VISIBLE_LINES = None
    LINE_HEIGHT = theme.BODY_LINE_HEIGHT
    HEIGHT_EXTRA = theme.EDIT_CHROME_HEIGHT

    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("todoEdit")
        self.setFont(theme.font_for(theme.FONT_SIZE_BODY))
        self.setStyleSheet(_EDIT_STYLE)
        self.setVerticalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._finished = False
        self.setText(text)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def mark_finished(self) -> None:
        self._finished = True

    def place_cursor(self, point: QPoint) -> None:
        """按点击位置放置光标；point 是文本控件的本地坐标。"""
        offset = QPoint(
            theme.EDIT_PADDING_HORIZONTAL + 1,
            theme.EDIT_PADDING_VERTICAL + 1,
        )
        self.setTextCursor(self.cursorForPosition(point + offset))

    def keyPressEvent(self, event: QKeyEvent) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if event.modifiers() & Qt.KeyboardModifier.ControlModifier:
                self.finish_undo_group()
                self.insertPlainText("\n")
                self._apply_height()
            else:
                self.finish_undo_group()
                self._emit_save()
            event.accept()
            return

        if event.key() == Qt.Key.Key_Escape:
            self.finish_undo_group()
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

    def __init__(
        self,
        item: TodoItem,
        parent: QWidget | None = None,
        *,
        animations_enabled: bool = True,
    ) -> None:
        super().__init__(parent)
        self._item = item
        self._editing = False
        self._editor: TodoEdit | None = None
        self._visual_opacity = 1.0
        self._animations_enabled = bool(animations_enabled)
        self.setObjectName("todoRow")
        self.setFont(theme.font_for(theme.FONT_SIZE_BODY))
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Minimum,
        )
        self.setMinimumWidth(0)

        self._circle = CompletionCircle(self)
        self._circle.set_completed(item.completed)

        self._circle_holder = QWidget(self)
        self._circle_holder.setObjectName("completionCircleHolder")
        self._circle_holder.setFixedSize(
            theme.CIRCLE_SIZE,
            theme.CIRCLE_SIZE + theme.CIRCLE_TOP_OFFSET,
        )
        circle_layout = QVBoxLayout(self._circle_holder)
        circle_layout.setContentsMargins(
            0,
            theme.CIRCLE_TOP_OFFSET,
            0,
            0,
        )
        circle_layout.setSpacing(0)
        circle_layout.addWidget(self._circle)

        self._label = WrappingLabel(item.text, self)
        self._label.setObjectName("todoText")
        self._label.setFont(self.font())
        self._label.set_completed(item.completed)

        self._text_stack = QStackedWidget(self)
        self._text_stack.setObjectName("todoTextStack")
        self._text_stack.setFrameShape(QFrame.Shape.NoFrame)
        self._text_stack.setStyleSheet(
            "QStackedWidget { background: transparent; border: none; }"
        )
        self._text_stack.addWidget(self._label)

        self._delete_button = DeleteButton(
            self,
            animations_enabled=self._animations_enabled,
        )

        self._layout = QHBoxLayout(self)
        self._layout.setContentsMargins(
            0,
            theme.ROW_VERTICAL_PADDING,
            0,
            theme.ROW_VERTICAL_PADDING,
        )
        self._layout.setSpacing(0)
        self._layout.addWidget(
            self._circle_holder, 0, Qt.AlignmentFlag.AlignTop
        )
        self._layout.addSpacing(theme.CIRCLE_TEXT_GAP)
        self._layout.addWidget(self._text_stack, 1)
        self._layout.addSpacing(theme.TEXT_DELETE_GAP)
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

    def visual_opacity(self) -> float:
        return self._visual_opacity

    def set_visual_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._visual_opacity:
            return
        self._visual_opacity = opacity
        self._label.set_opacity(opacity)
        self._circle.set_opacity(opacity)
        self._delete_button.set_opacity(opacity)

    def begin_completion(self) -> None:
        self._circle.set_completed(True)
        self._circle.set_completion_progress(0.0)
        self._label.set_completed(True)
        self._label.set_completion_progress(0.0)
        self._delete_button.set_hovered(False)

    def finish_animations(self) -> None:
        self._delete_button.finish_animations()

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
        # 展示态行高被钉成固定值；进入编辑先放开，允许随行数增高。
        self.setMinimumHeight(0)
        self.setMaximumHeight(16777215)
        self._layout.activate()
        self.updateGeometry()
        self._sync_edit_height()
        self.height_changed.emit()
        click_point = self._label.last_click_position()
        if click_point is not None:
            self._editor.place_cursor(click_point)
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
            - theme.CIRCLE_TEXT_GAP
            - theme.TEXT_DELETE_GAP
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
