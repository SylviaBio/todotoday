import os
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea, QStackedWidget, QWidget

from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.empty_state import EmptyStateWidget
from todotoday.ui.floating_window import FloatingWindow
from todotoday.ui.todo_row import TodoEdit, TodoRow
from todotoday.ui.todo_view import TodoView
from todotoday.ui.top_bar import format_date
from todotoday.ui.wrapping_label import WrappingLabel

_APP = QApplication.instance() or QApplication([])


class _ManualDragWindow(FloatingWindow):
    def start_window_move(self) -> bool:
        return False


def _send_mouse_global(
    widget,
    event_type: QEvent.Type,
    global_pos: QPoint,
    *,
    buttons: Qt.MouseButton,
    button: Qt.MouseButton = Qt.MouseButton.NoButton,
) -> None:
    local_pos = widget.mapFromGlobal(global_pos)
    event = QMouseEvent(
        event_type,
        QPointF(local_pos),
        QPointF(global_pos),
        button,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(widget, event)


class TodoViewTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "todos.json"
        self.store = TodoStore(self.path)
        self.view = TodoView(self.store, animations_enabled=False)
        self.view.resize(320, 420)
        self.view.show()
        QApplication.processEvents()

        self.pages = self.view.findChild(QStackedWidget, "todoPages")
        self.scroll = self.view.findChild(QScrollArea, "todoScrollArea")
        self.empty = self.view.findChild(EmptyStateWidget)
        self.input = self.view.input

    def tearDown(self) -> None:
        self.view.close()
        self.view.deleteLater()
        QApplication.processEvents()

    def _add(self, text: str) -> None:
        self.input.setText(text)
        QTest.keyClick(self.input, Qt.Key.Key_Return)
        QTest.qWait(20)

    def _start_edit(self, item_id: str) -> TodoRow:
        row = self._row_for(item_id)
        self.assertIsNotNone(row)
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(15)
        row = self._row_for(item_id)
        self.assertIsNotNone(row)
        self.assertTrue(row.is_editing())
        return row

    def _row_for(self, item_id: str) -> TodoRow | None:
        for row in self.view.findChildren(TodoRow):
            if row.item.id == item_id:
                return row
        return None

    def _row_texts(self) -> list[str]:
        return [row.item.text for row in self.view.findChildren(TodoRow)]

    # ---- 空状态与布局 ---------------------------------------------

    def test_empty_state_is_shown_and_fills_list_area(self) -> None:
        self.assertIs(self.pages.currentWidget(), self.empty)
        self.assertTrue(self.empty.isVisible())
        self.assertFalse(self.scroll.isVisible())

        self.view.resize(280, 280)
        QApplication.processEvents()
        self.assertGreater(self.empty.width(), 0)
        self.assertGreater(self.empty.height(), 0)
        self.assertGreaterEqual(self.empty.height(), self.pages.height() - 2)
        self.assertGreater(self.input.height(), 0)
        self.assertLessEqual(self.input.geometry().bottom(), self.view.height())

    def test_header_shows_date_and_uses_designed_gaps(self) -> None:
        top_bar = self.view.top_bar
        self.assertEqual(top_bar.height(), theme.HEADER_HEIGHT)
        self.assertEqual(
            top_bar.date_label.text(),
            format_date(date.today()),
        )
        self.assertEqual(
            self.pages.geometry().top()
            - (top_bar.geometry().top() + top_bar.height()),
            theme.HEADER_LIST_GAP,
        )
        self.assertEqual(
            self.input.geometry().top()
            - (self.pages.geometry().top() + self.pages.height()),
            theme.LIST_INPUT_GAP,
        )
        self.assertEqual(top_bar.geometry().left(), self.input.geometry().left())

    def test_clear_icon_aligns_with_row_delete_when_scrollbar_visible(self) -> None:
        for index in range(30):
            self.store.add(f"item {index}")
        self.view.refresh()
        QTest.qWait(30)
        scroll_bar = self.scroll.verticalScrollBar()
        self.assertTrue(scroll_bar.isVisible())
        self.assertEqual(
            self.scroll.verticalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAlwaysOn,
        )
        self.assertEqual(scroll_bar.width(), theme.SCROLLBAR_WIDTH)

        button = self.view.clear_button
        first_row = self._row_for(self.store.items()[0].id)
        self.assertIsNotNone(first_row)
        icon = button.icon_rect()
        clear_center = button.mapTo(
            self.view,
            QPoint(round(icon.center().x()), 0),
        ).x()
        delete_center = first_row.delete_button.mapTo(
            self.view,
            QPoint(first_row.delete_button.width() // 2, 0),
        ).x()
        self.assertEqual(clear_center, delete_center)

    def test_scrollbar_space_stays_reserved_when_content_changes(self) -> None:
        for index in range(2):
            self.store.add(f"few {index}")
        self.view.refresh()
        QTest.qWait(30)
        scroll_bar = self.scroll.verticalScrollBar()
        self.assertTrue(scroll_bar.isVisible())
        self.assertEqual(scroll_bar.maximum(), 0)
        self.assertEqual(scroll_bar.width(), theme.SCROLLBAR_WIDTH)

        button = self.view.clear_button
        row = self._row_for(self.store.items()[0].id)
        icon = button.icon_rect()
        clear_center = button.mapTo(
            self.view,
            QPoint(round(icon.center().x()), 0),
        ).x()
        delete_center = row.delete_button.mapTo(
            self.view,
            QPoint(row.delete_button.width() // 2, 0),
        ).x()

        for index in range(30):
            self.store.add(f"many {index}")
        self.view.refresh()
        QTest.qWait(30)
        self.assertGreater(scroll_bar.maximum(), 0)
        self.assertEqual(scroll_bar.width(), theme.SCROLLBAR_WIDTH)

        row = self._row_for(self.store.items()[0].id)
        self.assertEqual(
            button.mapTo(
                self.view,
                QPoint(round(icon.center().x()), 0),
            ).x(),
            clear_center,
        )
        self.assertEqual(
            row.delete_button.mapTo(
                self.view,
                QPoint(row.delete_button.width() // 2, 0),
            ).x(),
            delete_center,
        )

    def test_minimum_size_keeps_list_and_input_visible(self) -> None:
        self.view.resize(280, 280)
        QApplication.processEvents()
        self.assertGreater(self.pages.height(), 0)
        self.assertGreater(self.input.height(), 0)
        self.assertLess(self.pages.geometry().bottom(), self.input.geometry().top())

    # ---- 添加与持久化 ---------------------------------------------

    def test_add_via_return_persists_and_clears_input(self) -> None:
        self._add("  buy milk  ")
        items = self.store.items()
        self.assertEqual(len(items), 1)
        self.assertEqual(items[0].text, "buy milk")
        self.assertEqual(self.input.text(), "")
        self.assertIs(self.pages.currentWidget(), self.scroll)
        self.assertFalse(self.empty.isVisible())

        row = self._row_for(items[0].id)
        self.assertIsNotNone(row)
        self.assertEqual(row.item.text, "buy milk")
        self.assertEqual(TodoStore(self.path).items()[0].text, "buy milk")

    def test_multiline_submit_clears_and_resets_height(self) -> None:
        one_line_height = self.input.height()
        self.input.setText("first\nsecond\nthird")
        QTest.qWait(20)
        self.assertGreater(self.input.height(), one_line_height)

        QTest.keyClick(self.input, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(self.store.items()[0].text, "first\nsecond\nthird")
        self.assertEqual(self.input.text(), "")
        self.assertEqual(self.input.height(), one_line_height)

        row = self.view.findChildren(TodoRow)[0]
        label = row.findChild(WrappingLabel)
        self.assertGreater(
            label.heightForWidth(label.width()),
            label.fontMetrics().height(),
        )

    def test_blank_input_does_not_add(self) -> None:
        for text in ("", "   ", "\n\t"):
            with self.subTest(text=repr(text)):
                self._add(text)
        self.assertEqual(self.store.items(), [])
        self.assertIs(self.pages.currentWidget(), self.empty)
        self.assertFalse(self.view.history.can_undo)

    def test_input_escape_clears_text_and_releases_focus(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        self.input.setText("abc")
        QTest.keyClick(self.input, Qt.Key.Key_Escape)
        QApplication.processEvents()
        self.assertEqual(self.input.text(), "")
        self.assertFalse(self.input.hasFocus())
        self.assertEqual(self.store.items(), [])

    def test_reload_view_displays_persisted_items(self) -> None:
        self._add("persisted")
        new_store = TodoStore(self.path)
        other_view = TodoView(new_store, animations_enabled=False)
        other_view.resize(320, 420)
        other_view.show()
        QApplication.processEvents()
        texts = [row.item.text for row in other_view.findChildren(TodoRow)]
        self.assertEqual(texts, ["persisted"])
        other_view.close()
        other_view.deleteLater()
        QApplication.processEvents()

    # ---- 长文本与滚动 ---------------------------------------------

    def test_long_text_wraps_without_horizontal_scrollbar(self) -> None:
        long_text = "A" * 300 + " " + "很长的中文内容" * 20
        self._add(long_text)
        row = self.view.findChildren(TodoRow)[0]
        label = row.findChild(WrappingLabel)
        self.assertIsNotNone(label)
        self.assertEqual(
            self.scroll.horizontalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        self.assertFalse(self.scroll.horizontalScrollBar().isVisible())
        narrow_height = label.heightForWidth(120)
        wide_height = label.heightForWidth(400)
        self.assertGreater(narrow_height, wide_height)
        self.assertGreater(row.height(), label.fontMetrics().height() * 2)

        self.view.resize(220, 420)
        QApplication.processEvents()
        self.assertFalse(self.scroll.horizontalScrollBar().isVisible())

    def test_refresh_keeps_scroll_position(self) -> None:
        for index in range(30):
            self.store.add(f"item {index}")
        self.view.refresh()
        QApplication.processEvents()
        bar = self.scroll.verticalScrollBar()
        self.assertGreater(bar.maximum(), 0)
        bar.setValue(120)
        QApplication.processEvents()

        seen_values: list[int] = []
        bar.valueChanged.connect(seen_values.append)

        self.view.refresh()
        self.assertEqual(bar.value(), 120)
        QApplication.processEvents()
        self.assertEqual(bar.value(), 120)
        self.assertGreater(bar.maximum(), 0)
        self.assertEqual(seen_values, [])

    def test_row_height_follows_width_after_resize(self) -> None:
        item = self.store.add("很长的中文待办内容" * 30)
        self.view.refresh()
        QApplication.processEvents()
        row = self._row_for(item.id)
        self.assertIsNotNone(row)

        heights = []
        for width in (320, 620, 480, 280, 360):
            self.view.resize(width, 420)
            QApplication.processEvents()
            self.assertEqual(
                row.height(),
                row.heightForWidth(row.width()),
                msg=f"width={width}",
            )
            self.assertGreaterEqual(
                row.height() + 1,
                row.label.heightForWidth(row.label.width())
                + 2 * theme.ROW_VERTICAL_PADDING,
                msg=f"width={width}",
            )
            heights.append(row.height())

        self.assertGreater(heights[0], heights[1])

    def test_many_items_scroll_and_input_stays_at_bottom(self) -> None:
        for index in range(30):
            self.store.add(f"item {index}")
        self.view.refresh()
        QApplication.processEvents()

        scroll_bar = self.scroll.verticalScrollBar()
        self.assertGreater(scroll_bar.maximum(), 0)
        self.assertEqual(scroll_bar.width(), theme.SCROLLBAR_WIDTH)
        self.assertEqual(scroll_bar.styleSheet(), theme.SCROLLBAR_STYLE)
        self.assertTrue(self.input.isVisible())
        self.assertNotEqual(self.input.parentWidget(), self.scroll.widget())
        self.assertLess(
            self.pages.geometry().bottom(),
            self.input.geometry().top(),
        )

    def test_new_incomplete_item_is_scrolled_into_view(self) -> None:
        seeded = [self.store.add(f"item {index}") for index in range(30)]
        for item in seeded[15:]:
            self.store.set_completed(item.id, True)
        self.view.resize(300, 280)
        self.view.refresh()
        QApplication.processEvents()
        self.assertGreater(self.scroll.verticalScrollBar().maximum(), 0)

        self._add("new item")
        row = self._row_for(self.store.items()[15].id)
        self.assertIsNotNone(row)
        QTest.qWait(30)
        position = row.mapTo(self.scroll.viewport(), QPoint(0, 0))
        visible_area = QRect(position, row.size())
        self.assertTrue(self.scroll.viewport().rect().intersects(visible_area))

    # ---- 排序与页面切换 -------------------------------------------

    def test_rows_follow_store_order(self) -> None:
        first = self.store.add("unfinished 1")
        completed = self.store.add("completed")
        last = self.store.add("unfinished 2")
        self.store.set_completed(completed.id, True)
        self.view.refresh()
        QApplication.processEvents()
        self.assertEqual(
            self._row_texts(),
            [item.text for item in self.store.items()],
        )

    def test_refresh_switches_between_empty_and_list(self) -> None:
        item = self.store.add("one")
        self.view.refresh()
        self.assertIs(self.pages.currentWidget(), self.scroll)
        self.store.clear()
        self.view.refresh()
        QApplication.processEvents()
        self.assertIs(self.pages.currentWidget(), self.empty)
        self.assertIsNone(self._row_for(item.id))

    # ---- 撤销与重做 -----------------------------------------------

    def test_undo_redo_add_restores_item_and_persists(self) -> None:
        self._add("one")
        original = self.store.items()[0]
        self.assertTrue(self.view.history.can_undo)

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.items(), [])
        self.assertEqual(TodoStore(self.path).items(), [])
        self.assertIs(self.pages.currentWidget(), self.empty)
        self.assertFalse(self.view.history.can_undo)
        self.assertTrue(self.view.history.can_redo)

        self.assertTrue(self.view.redo())
        restored = self.store.items()[0]
        self.assertEqual(restored, original)
        self.assertEqual(TodoStore(self.path).items()[0], original)
        self.assertIs(self.pages.currentWidget(), self.scroll)

    def test_undo_redo_edit_persists(self) -> None:
        item = self.store.add("old")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("new")
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(self.store.get(item.id).text, "new")

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.get(item.id).text, "old")
        self.assertEqual(TodoStore(self.path).get(item.id).text, "old")
        self.assertTrue(self.view.history.can_redo)

        self.assertTrue(self.view.redo())
        self.assertEqual(self.store.get(item.id).text, "new")
        self.assertEqual(TodoStore(self.path).get(item.id).text, "new")

    def test_unchanged_edit_does_not_create_history(self) -> None:
        item = self.store.add("same")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)

        self.assertFalse(self.view.history.can_undo)
        self.assertFalse(self.view.undo())
        self.assertEqual(self.store.get(item.id).text, "same")

    def test_undo_redo_toggle_restores_order_and_persists(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.view.refresh()
        QApplication.processEvents()
        QTest.mouseClick(self._row_for(first.id).circle, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertTrue(self.store.get(first.id).completed)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [second.id, first.id],
        )

        self.assertTrue(self.view.undo())
        self.assertFalse(self.store.get(first.id).completed)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [first.id, second.id],
        )
        self.assertFalse(TodoStore(self.path).get(first.id).completed)

        self.assertTrue(self.view.redo())
        self.assertTrue(self.store.get(first.id).completed)
        self.assertTrue(TodoStore(self.path).get(first.id).completed)

    def test_undo_redo_delete_restores_item_and_persists(self) -> None:
        item = self.store.add("delete")
        self.view.refresh()
        QApplication.processEvents()
        row = self._row_for(item.id)
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertEqual(self.store.items(), [])
        self.assertIs(self.pages.currentWidget(), self.empty)

        self.assertTrue(self.view.undo())
        restored = self.store.items()[0]
        self.assertEqual(restored, item)
        self.assertEqual(TodoStore(self.path).items()[0], item)
        self.assertIs(self.pages.currentWidget(), self.scroll)

        self.assertTrue(self.view.redo())
        self.assertEqual(self.store.items(), [])
        self.assertEqual(TodoStore(self.path).items(), [])

    def test_new_change_clears_redo(self) -> None:
        self._add("one")
        self._add("two")
        self.assertTrue(self.view.undo())
        self.assertEqual([item.text for item in self.store.items()], ["one"])
        self.assertTrue(self.view.history.can_redo)

        self._add("three")

        self.assertFalse(self.view.history.can_redo)
        self.assertFalse(self.view.redo())
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["one", "three"],
        )

    def test_empty_history_does_not_write(self) -> None:
        with mock.patch.object(
            self.store, "restore", wraps=self.store.restore
        ) as restore:
            self.assertFalse(self.view.undo())
            self.assertFalse(self.view.redo())
            restore.assert_not_called()
        self.assertFalse(self.path.exists())

    def test_failed_restore_keeps_history_for_retry(self) -> None:
        self._add("one")
        item = self.store.items()[0]
        with mock.patch.object(
            self.store,
            "restore",
            side_effect=OSError("disk full"),
        ):
            self.assertFalse(self.view.undo())
        self.assertEqual(self.store.items(), [item])
        self.assertTrue(self.view.history.can_undo)

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.items(), [])

    # ---- 清空全部 -------------------------------------------------

    def test_clear_button_is_disabled_when_empty(self) -> None:
        self.assertFalse(self.view.clear_button.isEnabled())
        self._add("one")
        self.assertTrue(self.view.clear_button.isEnabled())
        self.view.clear_all()
        self.assertFalse(self.view.clear_button.isEnabled())

    def test_clear_all_removes_everything_and_undo_restores(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.store.set_completed(second.id, True)
        self.view.refresh()
        QApplication.processEvents()
        expected = self.store.items()

        QTest.mouseClick(
            self.view.clear_button, Qt.MouseButton.LeftButton
        )
        QTest.qWait(20)

        self.assertEqual(self.store.items(), [])
        self.assertEqual(TodoStore(self.path).items(), [])
        self.assertIs(self.pages.currentWidget(), self.empty)
        self.assertEqual(self._row_texts(), [])
        self.assertFalse(self.view.clear_button.isEnabled())

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.items(), expected)
        self.assertEqual(TodoStore(self.path).items(), expected)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [first.id, second.id],
        )
        self.assertFalse(self.store.get(first.id).completed)
        self.assertTrue(self.store.get(second.id).completed)
        self.assertIs(self.pages.currentWidget(), self.scroll)
        self.assertTrue(self.view.clear_button.isEnabled())

        self.assertTrue(self.view.redo())
        self.assertEqual(self.store.items(), [])
        self.assertEqual(TodoStore(self.path).items(), [])
        self.assertIs(self.pages.currentWidget(), self.empty)
        self.assertFalse(self.view.clear_button.isEnabled())

    def test_clear_all_commits_active_edit_first(self) -> None:
        item = self.store.add("original")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("edited")

        QTest.mouseClick(
            self.view.clear_button, Qt.MouseButton.LeftButton
        )
        QTest.qWait(20)

        self.assertEqual(self.store.items(), [])
        self.assertEqual(self.view.findChildren(TodoEdit), [])
        self.assertIs(self.pages.currentWidget(), self.empty)

        self.assertTrue(self.view.undo())
        restored = self.store.items()[0]
        self.assertEqual(restored.text, "edited")
        self.assertIs(self.pages.currentWidget(), self.scroll)

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.get(item.id).text, "original")

    def test_clear_all_on_empty_list_does_not_create_history(self) -> None:
        self.assertFalse(self.path.exists())
        self.view.clear_all()
        self.assertFalse(self.view.history.can_undo)
        self.assertFalse(self.path.exists())

    def test_clear_button_fits_at_minimum_size(self) -> None:
        self.store.add("long " + "A" * 200)
        self.view.resize(280, 280)
        self.view.refresh()
        QApplication.processEvents()

        button = self.view.clear_button
        self.assertTrue(button.isVisible())
        self.assertTrue(button.isEnabled())
        self.assertGreater(button.height(), 0)
        button_right = button.mapTo(
            self.view, QPoint(button.width(), 0)
        ).x()
        self.assertLessEqual(button_right, self.view.width())
        self.assertGreater(self.pages.height(), 50)
        self.assertLess(button.geometry().bottom(), self.pages.geometry().top())
        self.assertLessEqual(
            self.input.geometry().bottom(),
            self.view.height(),
        )
        self.assertFalse(self.scroll.horizontalScrollBar().isVisible())

    def test_prepare_for_close_cancels_edit_without_writing(self) -> None:
        item = self.store.add("original")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        self.assertIsNotNone(row.editor)
        row.editor.setText("draft")
        before = self.store.snapshot()

        self.view.prepare_for_close()

        self.assertEqual(self.store.snapshot(), before)
        self.assertEqual(self.store.get(item.id).text, "original")
        self.assertIsNone(self.view._editing_item_id)
        self.assertFalse(self.view.history.can_undo)
        self.assertFalse(row.is_editing())

    # ---- 输入焦点 -------------------------------------------------

    def test_click_empty_state_releases_input_focus(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        self.assertTrue(self.input.hasFocus())

        QTest.mouseClick(self.empty, Qt.MouseButton.LeftButton)
        QApplication.processEvents()

        self.assertFalse(self.input.hasFocus())

    def test_click_blank_list_releases_input_focus(self) -> None:
        self.store.add("one")
        self.view.refresh()
        QApplication.processEvents()
        self.input.setFocus()
        QApplication.processEvents()
        self.assertTrue(self.input.hasFocus())

        content = self.view.findChild(QWidget, "todoListContent")
        self.assertIsNotNone(content)
        QTest.mouseClick(
            content,
            Qt.MouseButton.LeftButton,
            pos=QPoint(5, max(1, content.height() - 5)),
        )
        QApplication.processEvents()

        self.assertFalse(self.input.hasFocus())

    def test_toggle_and_delete_release_input_focus(self) -> None:
        item = self.store.add("one")
        self.view.refresh()
        QApplication.processEvents()

        self.input.setFocus()
        QApplication.processEvents()
        row = self._row_for(item.id)
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertFalse(self.input.hasFocus())

        self.input.setFocus()
        QApplication.processEvents()
        row = self._row_for(item.id)
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertFalse(self.input.hasFocus())

    # ---- 拖动事件冒泡 ---------------------------------------------

    def _drag_view(self, view: TodoView, target_factory) -> None:
        shell = _ManualDragWindow()
        shell.resize(320, 420)
        shell.move(100, 100)
        shell.set_content_widget(view)
        shell.show()
        QApplication.processEvents()

        target = target_factory(view)
        start = shell.pos()
        press_global = target.mapToGlobal(
            QPoint(target.width() // 2, target.height() // 2)
        )
        _send_mouse_global(
            target,
            QEvent.Type.MouseButtonPress,
            press_global,
            buttons=Qt.MouseButton.LeftButton,
            button=Qt.MouseButton.LeftButton,
        )
        target_global = press_global + QPoint(60, 40)
        _send_mouse_global(
            target,
            QEvent.Type.MouseMove,
            target_global,
            buttons=Qt.MouseButton.LeftButton,
        )
        _send_mouse_global(
            target,
            QEvent.Type.MouseButtonRelease,
            target_global,
            buttons=Qt.MouseButton.NoButton,
            button=Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        moved = shell.pos()

        shell.close()
        shell.deleteLater()
        QApplication.processEvents()
        self.assertNotEqual(moved, start)

    def test_empty_state_press_moves_window(self) -> None:
        store = TodoStore(Path(self._tmp.name) / "drag-empty.json")
        view = TodoView(store, animations_enabled=False)
        view.resize(320, 420)
        self._drag_view(
            view,
            lambda current: current.findChild(EmptyStateWidget),
        )

    def test_header_blank_area_press_moves_window(self) -> None:
        store = TodoStore(Path(self._tmp.name) / "drag-header.json")
        view = TodoView(store, animations_enabled=False)
        view.resize(320, 420)
        self._drag_view(view, lambda current: current.top_bar)

    def test_blank_list_area_press_moves_window(self) -> None:
        store = TodoStore(Path(self._tmp.name) / "drag-row.json")
        store.add("draggable row")
        view = TodoView(store, animations_enabled=False)
        view.resize(320, 420)
        self._drag_view(
            view,
            lambda current: current.findChild(
                QScrollArea, "todoScrollArea"
            ).viewport(),
        )


if __name__ == "__main__":
    unittest.main()
