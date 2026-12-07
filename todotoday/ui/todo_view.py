"""待办列表内容控件：列表、空状态和底部输入框。"""

from __future__ import annotations

from collections.abc import Callable

from PySide6.QtCore import (
    QAbstractAnimation,
    QEasingCurve,
    QEvent,
    QParallelAnimationGroup,
    QPauseAnimation,
    QPoint,
    QSequentialAnimationGroup,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QCursor,
    QFocusEvent,
    QInputMethodEvent,
    QKeyEvent,
)
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QHBoxLayout,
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
from todotoday.ui.overlays import ClearNotice, HoverTip
from todotoday.ui.todo_row import TodoRow
from todotoday.ui.top_bar import ClearButton, TopBar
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

    def __init__(
        self,
        store: TodoStore,
        parent: QWidget | None = None,
        *,
        animations_enabled: bool = True,
    ) -> None:
        super().__init__(parent)
        self._store = store
        self._history = UndoHistory()
        self._rows_by_id: dict[str, TodoRow] = {}
        self._new_item_id: str | None = None
        self._editing_item_id: str | None = None
        self._animations_enabled = bool(animations_enabled)
        self._row_animation: QAbstractAnimation | None = None
        self._row_animation_finished: Callable[[], None] | None = None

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
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn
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
        self._list_layout.setContentsMargins(
            0,
            0,
            theme.LIST_CONTENT_RIGHT_PADDING,
            0,
        )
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

        self._top_bar = TopBar(parent=self)
        self._clear_button = self._top_bar.clear_button
        self._clear_button.clicked.connect(lambda: self._hide_clear_tip())
        self._clear_button.clicked.connect(self.clear_all)

        # 浮层按需创建：首次悬停/清空时才计算字体尺寸并构建。
        self._clear_tip: HoverTip | None = None
        self._clear_tip_timer = QTimer(self)
        self._clear_tip_timer.setSingleShot(True)
        self._clear_tip_timer.setInterval(theme.TOOLTIP_DELAY_MS)
        self._clear_tip_timer.timeout.connect(self._show_clear_tip)
        self._clear_button.hover_entered.connect(self._schedule_clear_tip)
        self._clear_button.hover_left.connect(self._hide_clear_tip)

        self._clear_notice: ClearNotice | None = None
        self._clear_notice_timer = QTimer(self)
        self._clear_notice_timer.setSingleShot(True)
        self._clear_notice_timer.setInterval(theme.NOTICE_LIFETIME_MS)
        self._clear_notice_timer.timeout.connect(self._hide_clear_notice)
        self._input.heightChanged.connect(self._position_clear_notice)

        header_row = QHBoxLayout()
        header_row.setContentsMargins(0, 0, 0, 0)
        header_row.setSpacing(0)
        header_row.addWidget(self._top_bar, 1)
        header_row.addSpacing(theme.LIST_RIGHT_GUTTER)

        input_row = QHBoxLayout()
        input_row.setContentsMargins(0, 0, 0, 0)
        input_row.setSpacing(0)
        input_row.addWidget(self._input, 1)
        input_row.addSpacing(theme.LIST_RIGHT_GUTTER)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(*theme.TODO_VIEW_MARGINS)
        layout.setSpacing(0)
        layout.addLayout(header_row)
        layout.addSpacing(theme.HEADER_LIST_GAP)
        layout.addWidget(self._pages, 1)
        layout.addSpacing(theme.LIST_INPUT_GAP)
        layout.addLayout(input_row)

        self.refresh()

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().showEvent(event)
        self._hover_timer.start()
        QTimer.singleShot(0, self._sync_delete_hover)

    def hideEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self._hover_timer.stop()
        self._hide_clear_tip(animated=False)
        self._hide_clear_notice(animated=False)
        for row in self._rows_by_id.values():
            row.set_delete_hovered(False)
        super().hideEvent(event)

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().resizeEvent(event)
        layout = self.layout()
        if layout is not None:
            layout.activate()
        if self._clear_tip is not None and self._clear_tip.isVisible():
            self._position_clear_tip()
        if self._clear_notice is not None and self._clear_notice.isVisible():
            self._position_clear_notice()

    def eventFilter(self, watched, event) -> bool:  # noqa: ANN001 - Qt 事件
        if (
            watched is self._scroll_area.viewport()
            and event.type() == QEvent.Type.Resize
        ):
            # 视口宽度变化时重新钉住各行高度（含滚动条出现/消失）。
            self._relayout_rows()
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
    def animations_enabled(self) -> bool:
        return self._animations_enabled

    @property
    def row_animation_active(self) -> bool:
        return self._row_animation is not None

    @property
    def input(self) -> TodoInput:
        return self._input

    @property
    def top_bar(self) -> TopBar:
        return self._top_bar

    @property
    def clear_button(self) -> ClearButton:
        return self._clear_button

    @property
    def clear_tooltip(self) -> HoverTip:
        if self._clear_tip is None:
            self._clear_tip = HoverTip(self)
            self._clear_tip.raise_()
        return self._clear_tip

    @property
    def clear_notice(self) -> ClearNotice:
        if self._clear_notice is None:
            self._clear_notice = ClearNotice(self)
            self._clear_notice.undo_requested.connect(self._undo_from_notice)
        return self._clear_notice

    def refresh(self) -> None:
        """按 store.items() 重建行并切换空状态/列表页。"""
        scroll_bar = self._scroll_area.verticalScrollBar()
        scroll_value = scroll_bar.value()
        self._editing_item_id = None
        self._list_content.setUpdatesEnabled(False)
        try:
            while self._list_layout.count():
                layout_item = self._list_layout.takeAt(0)
                widget = layout_item.widget()
                if widget is not None:
                    # 先隐藏再脱离父控件，避免旧行在销毁前成为临时顶层窗口，
                    # 触发 ActiveWindow 焦点抖动把输入框焦点抢走。
                    widget.hide()
                    widget.setParent(None)
                    widget.deleteLater()
            self._rows_by_id.clear()

            items = self._store.items()
            self._pages.setCurrentWidget(
                self._scroll_area if items else self._empty_state
            )
            for item in items:
                row = TodoRow(
                    item,
                    animations_enabled=self._animations_enabled,
                )
                row.toggle_requested.connect(self._toggle_item)
                row.delete_requested.connect(self._delete_item)
                row.edit_requested.connect(self._begin_edit)
                row.edit_saved.connect(self._save_edit)
                row.edit_cancelled.connect(self._cancel_edit)
                row.height_changed.connect(self._relayout_rows)
                self._list_layout.addWidget(row)
                # 立即显式 show，避免新建行在下次事件循环前保持 hidden，
                # 导致布局 sizeHint 退化为 0、滚动条 maximum/value 被钳到 0。
                row.show()
                self._rows_by_id[item.id] = row
            self._list_layout.addStretch(1)

            self._clear_button.setEnabled(bool(items))
            self._hide_clear_tip()
            self._set_list_bottom_compensation(0)
            self._relayout_rows()
            if items:
                scroll_bar.setValue(min(scroll_value, scroll_bar.maximum()))
        finally:
            self._list_content.setUpdatesEnabled(True)

    def _settle_animations(self) -> None:
        """停止当前行动画并立即同步到最新真实状态。"""
        if self._row_animation is None:
            return
        self._stop_row_animation()
        self.refresh()

    def prepare_for_close(self) -> None:
        """关闭窗口前收尾：不保存行内草稿，不写盘。"""
        self._settle_animations()
        if self._editing_item_id is not None:
            self._cancel_edit(self._editing_item_id)
        self._hover_timer.stop()
        self._clear_tip_timer.stop()
        self._clear_notice_timer.stop()
        self._hide_clear_tip(animated=False)
        self._hide_clear_notice(animated=False)

    def finish_animations(self) -> None:
        """测试用：立即结算所有行过渡。"""
        if self._row_animation is not None:
            self._stop_row_animation()
            self.refresh()
            QApplication.processEvents()
        self._clear_tip_timer.stop()
        self._clear_notice_timer.stop()
        if self._clear_tip is not None:
            self._clear_tip.finish_animation()
        if self._clear_notice is not None:
            self._clear_notice.finish_animation()
        for row in self._rows_by_id.values():
            row.finish_animations()

    def _stop_row_animation(self) -> None:
        animation = self._row_animation
        self._row_animation = None
        self._row_animation_finished = None
        if animation is not None:
            animation.stop()
            animation.deleteLater()
        self._set_list_bottom_compensation(0)

    def _start_row_animation(
        self,
        animation: QAbstractAnimation,
        on_finished: Callable[[], None],
    ) -> None:
        if self._row_animation is not None:
            self._stop_row_animation()
        self._row_animation = animation
        self._row_animation_finished = on_finished
        animation.setParent(self)
        animation.finished.connect(
            lambda current=animation: self._on_row_animation_finished(current)
        )
        animation.start()

    def _on_row_animation_finished(
        self,
        animation: QAbstractAnimation,
    ) -> None:
        if animation is not self._row_animation:
            return
        self._row_animation = None
        callback = self._row_animation_finished
        self._row_animation_finished = None
        animation.deleteLater()
        if callback is not None:
            callback()

    def _start_completion_animation(
        self,
        row: TodoRow,
        item_id: str,
    ) -> None:
        row.begin_completion()
        natural_height = self._natural_row_height(row)
        row.setFixedHeight(natural_height)

        parallel = QParallelAnimationGroup()
        circle = QVariantAnimation()
        circle.setStartValue(0.0)
        circle.setEndValue(1.0)
        circle.setDuration(theme.COMPLETE_CIRCLE_MS)
        circle.setEasingCurve(QEasingCurve.Type.OutCubic)
        circle.valueChanged.connect(
            lambda value: row.circle.set_completion_progress(float(value))
        )
        label = QVariantAnimation()
        label.setStartValue(0.0)
        label.setEndValue(1.0)
        label.setDuration(theme.COMPLETE_TEXT_MS)
        label.setEasingCurve(QEasingCurve.Type.OutCubic)
        label.valueChanged.connect(
            lambda value: row.label.set_completion_progress(float(value))
        )
        parallel.addAnimation(circle)
        parallel.addAnimation(label)

        pause = QPauseAnimation(theme.COMPLETE_PAUSE_MS)
        collapse = QVariantAnimation()
        collapse.setStartValue(1.0)
        collapse.setEndValue(0.0)
        collapse.setDuration(theme.COMPLETE_COLLAPSE_MS)
        collapse.setEasingCurve(QEasingCurve.Type.InOutCubic)
        collapse.valueChanged.connect(
            lambda value: self._update_completion_collapse(
                row,
                natural_height,
                float(value),
            )
        )

        group = QSequentialAnimationGroup()
        group.addAnimation(parallel)
        group.addAnimation(pause)
        group.addAnimation(collapse)
        self._start_row_animation(
            group,
            lambda: self._finish_completion_animation(item_id),
        )

    def _update_completion_collapse(
        self,
        row: TodoRow,
        natural_height: int,
        progress: float,
    ) -> None:
        height = max(0, round(natural_height * progress))
        row.setFixedHeight(height)
        # 勾选只是重排位置而非减少条目，用底部留白抵消收起高度，避免滚动条先变长再变短。
        self._set_list_bottom_compensation(natural_height - height)

    def _finish_completion_animation(self, item_id: str) -> None:
        self.refresh()
        row = self._rows_by_id.get(item_id)
        if row is not None:
            self._start_row_reveal(
                row,
                theme.COMPLETE_REVEAL_MS,
                compensate_height=True,
            )

    def _start_row_removal(self, row: TodoRow) -> None:
        natural_height = self._natural_row_height(row)
        row.setFixedHeight(natural_height)
        animation = QVariantAnimation()
        animation.setStartValue(1.0)
        animation.setEndValue(0.0)
        animation.setDuration(theme.DELETE_ROW_MS)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(
            lambda value: self._update_row_removal(
                row,
                natural_height,
                float(value),
            )
        )
        self._start_row_animation(animation, self.refresh)

    @staticmethod
    def _update_row_removal(
        row: TodoRow,
        natural_height: int,
        progress: float,
    ) -> None:
        row.set_visual_opacity(progress)
        row.setFixedHeight(max(0, round(natural_height * progress)))

    def _start_row_reveal(
        self,
        row: TodoRow,
        duration: int,
        *,
        keep_visible: bool = False,
        compensate_height: bool = False,
    ) -> None:
        self._list_layout.activate()
        self._list_content.adjustSize()
        target_height = self._natural_row_height(row)
        row.set_visual_opacity(0.0)
        row.setFixedHeight(0)
        if compensate_height:
            self._set_list_bottom_compensation(target_height)

        animation = QVariantAnimation()
        animation.setStartValue(0.0)
        animation.setEndValue(1.0)
        animation.setDuration(duration)
        animation.setEasingCurve(QEasingCurve.Type.OutCubic)
        animation.valueChanged.connect(
            lambda value: self._update_row_reveal(
                row,
                target_height,
                float(value),
                compensate_height=compensate_height,
            )
        )

        def finish() -> None:
            self._set_list_bottom_compensation(0)
            row.setMinimumHeight(0)
            row.setMaximumHeight(16777215)
            row.set_visual_opacity(1.0)
            self._relayout_rows()
            if keep_visible:
                self._scroll_area.ensureWidgetVisible(row)

        self._start_row_animation(animation, finish)

    def _update_row_reveal(
        self,
        row: TodoRow,
        target_height: int,
        progress: float,
        *,
        compensate_height: bool = False,
    ) -> None:
        height = max(0, round(target_height * progress))
        row.set_visual_opacity(progress)
        row.setFixedHeight(height)
        if compensate_height:
            self._set_list_bottom_compensation(target_height - height)

    def _set_list_bottom_compensation(self, height: int) -> None:
        height = max(0, int(height))
        margins = self._list_layout.contentsMargins()
        if margins.bottom() == height:
            return
        self._list_layout.setContentsMargins(
            margins.left(),
            margins.top(),
            margins.right(),
            height,
        )

    def _natural_row_height(self, row: TodoRow) -> int:
        # 行宽是视口宽度减去列表左右内边距；只按视口算会多出右侧 7px，
        # 文本刚好卡在换行临界点时，动画结束重排会跳一行。
        margins = self._list_layout.contentsMargins()
        width = (
            self._scroll_area.viewport().width()
            - margins.left()
            - margins.right()
        )
        if width <= 0:
            width = row.width()
        return max(1, row.heightForWidth(max(1, width)))

    def _toggle_item(self, item_id: str) -> None:
        self._settle_animations()
        self._hide_clear_notice()
        self._commit_active_edit()
        row = self._rows_by_id.get(item_id)
        was_completed = row.item.completed if row is not None else False
        before = self._store.snapshot()
        try:
            updated = self._store.toggle_completed(item_id)
        except (KeyError, OSError, ValueError):
            return
        self._history.record(before)
        if (
            self._animations_enabled
            and not was_completed
            and updated.completed
            and row is not None
        ):
            self._start_completion_animation(row, item_id)
            self._release_input_focus()
            return
        self.refresh()
        self._release_input_focus()

    def _delete_item(self, item_id: str) -> None:
        self._settle_animations()
        self._hide_clear_notice()
        self._commit_active_edit()
        row = self._rows_by_id.get(item_id)
        before = self._store.snapshot()
        try:
            self._store.delete(item_id)
        except (KeyError, OSError, ValueError):
            return
        self._history.record(before)
        if self._animations_enabled and row is not None:
            self._start_row_removal(row)
            self._release_input_focus()
            return
        self.refresh()
        self._release_input_focus()

    def _begin_edit(self, item_id: str) -> None:
        self._settle_animations()
        self._hide_clear_notice()
        self._commit_active_edit()
        row = self._rows_by_id.get(item_id)
        if row is None:
            return
        row.begin_edit()
        self._editing_item_id = item_id
        self._relayout_rows()
        self._scroll_area.ensureWidgetVisible(row)

    def _save_edit(self, item_id: str, text: str) -> None:
        self._settle_animations()
        self._hide_clear_notice()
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

    def _schedule_clear_tip(self) -> None:
        self._hide_clear_tip()
        if self._clear_button.isEnabled() and self.isVisible():
            self._clear_tip_timer.start()

    def _show_clear_tip(self) -> None:
        self._clear_tip_timer.stop()
        if not self._clear_button.isEnabled() or not self.isVisible():
            return
        tip = self.clear_tooltip
        self._position_clear_tip()
        tip.fade_in(self._animations_enabled)
        tip.raise_()

    def _position_clear_tip(self) -> None:
        if self._clear_tip is None:
            return
        button = self._clear_button
        bottom_right = button.mapTo(
            self,
            QPoint(button.width(), button.height()),
        )
        content_left = self._input.geometry().left()
        content_right = self._input.geometry().right() + 1
        x = bottom_right.x() - self._clear_tip.width()
        x = max(content_left, min(x, content_right - self._clear_tip.width()))
        y = bottom_right.y() + theme.TOOLTIP_OFFSET
        y = min(y, self.height() - self._clear_tip.height())
        self._clear_tip.move(x, y)

    def _hide_clear_tip(self, animated: bool = True) -> None:
        self._clear_tip_timer.stop()
        if self._clear_tip is None:
            return
        self._clear_tip.fade_out(self._animations_enabled and animated)

    def _release_input_focus(self) -> None:
        if self._input.hasFocus():
            self._input.clearFocus()

    def _relayout_rows(self) -> None:
        self._sync_row_heights()
        self._list_layout.activate()
        self._list_content.adjustSize()

    def _sync_row_heights(self) -> None:
        """把非编辑中、非动画中的行高固定为当前宽度下的自然高度。

        QVBoxLayout 不会按 heightForWidth 重算行高：窗口变宽后文本换行
        减少，行高却停在旧值，列表里会留下大片空白；变窄时则可能裁切。
        """
        if self._row_animation is not None:
            return
        margins = self._list_layout.contentsMargins()
        width = (
            self._scroll_area.viewport().width()
            - margins.left()
            - margins.right()
        )
        if width <= 0:
            return
        for row in self._rows_by_id.values():
            if row.is_editing():
                continue
            target = row.heightForWidth(width)
            if (
                row.minimumHeight() != target
                or row.maximumHeight() != target
            ):
                row.setFixedHeight(target)

    def _cancel_edit(self, item_id: str) -> None:
        self._settle_animations()
        self._hide_clear_notice()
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
        self._settle_animations()
        self._hide_clear_notice()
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
        if self._animations_enabled:
            row = self._rows_by_id.get(item.id)
            if row is not None:
                # 展开动画从 0 高度长到目标高度；动画途中滚动会停在旧的
                # 最大值上，动画结束后看起来“弹了回去”，所以等结算后再滚。
                self._start_row_reveal(
                    row,
                    theme.ADD_ROW_MS,
                    keep_visible=True,
                )
        else:
            self._scroll_to_new_item()

    def clear_all(self) -> None:
        """清空全部待办；空列表不产生历史，也不写盘。"""
        self._settle_animations()
        self._hide_clear_notice()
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
        self._show_clear_notice()

    def undo(self) -> bool:
        """撤销最近一次列表改动；没有历史时不写盘。"""
        self._settle_animations()
        self._hide_clear_notice()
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
        self._settle_animations()
        self._hide_clear_notice()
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

    def _show_clear_notice(self) -> None:
        self._clear_notice_timer.stop()
        notice = self.clear_notice
        self._position_clear_notice()
        notice.fade_in(self._animations_enabled)
        notice.raise_()
        self._clear_notice_timer.start()

    def _position_clear_notice(self) -> None:
        if self._clear_notice is None:
            return
        preferred = self._clear_notice.sizeHint()
        width = min(self._input.width(), preferred.width())
        height = preferred.height()
        x = self._input.x() + max(0, (self._input.width() - width) // 2)
        self._clear_notice.setGeometry(
            x,
            self._input.y() - theme.NOTICE_GAP - height,
            width,
            height,
        )

    def _hide_clear_notice(self, animated: bool = True) -> None:
        self._clear_notice_timer.stop()
        if self._clear_notice is None:
            return
        self._clear_notice.fade_out(self._animations_enabled and animated)

    def _undo_from_notice(self) -> None:
        self._hide_clear_notice()
        self.undo()

    def _scroll_to_new_item(self) -> None:
        if self._new_item_id is None:
            return
        row = self._rows_by_id.get(self._new_item_id)
        self._new_item_id = None
        if row is not None:
            self._list_layout.activate()
            self._list_content.adjustSize()
            self._scroll_area.ensureWidgetVisible(row)
