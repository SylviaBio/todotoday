import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtGui import QCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QScrollArea, QStackedWidget

from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.todo_row import CompletionCircle, TodoEdit, TodoRow
from todotoday.ui.todo_view import TodoView

_APP = QApplication.instance() or QApplication([])


class TodoRowTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "todos.json"
        self.store = TodoStore(self.path)
        self.view = TodoView(self.store, animations_enabled=False)
        self.view.resize(320, 420)
        self.view.show()
        QApplication.processEvents()

    def tearDown(self) -> None:
        self.view.close()
        self.view.deleteLater()
        QApplication.processEvents()

    def _row_for(self, item_id: str) -> TodoRow:
        for row in self.view.findChildren(TodoRow):
            if row.item.id == item_id:
                return row
        self.fail(f"row not found: {item_id}")

    def test_circle_toggles_completion_sinks_and_persists(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.view.refresh()
        QApplication.processEvents()

        QTest.mouseClick(self._row_for(first.id).circle, Qt.MouseButton.LeftButton)
        QTest.qWait(10)
        self.assertTrue(self.store.get(first.id).completed)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [second.id, first.id],
        )
        row = self._row_for(first.id)
        self.assertTrue(row.circle.is_completed())
        self.assertTrue(row.label.is_completed())
        self.assertEqual(row.label.completion_progress(), 1.0)
        self.assertTrue(TodoStore(self.path).get(first.id).completed)

        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(10)
        self.assertFalse(self.store.get(first.id).completed)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [first.id, second.id],
        )
        row = self._row_for(first.id)
        self.assertFalse(row.circle.is_completed())
        self.assertFalse(row.label.is_completed())
        self.assertEqual(row.label.completion_progress(), 0.0)

    def test_completion_check_is_small_and_centered(self) -> None:
        bounds = CompletionCircle.check_path().boundingRect()
        self.assertAlmostEqual(bounds.center().x(), theme.CIRCLE_SIZE / 2)
        self.assertAlmostEqual(bounds.center().y(), theme.CIRCLE_SIZE / 2)
        self.assertLess(bounds.width(), 7)
        self.assertLess(bounds.height(), 5)
        self.assertLess(theme.CHECK_STROKE_WIDTH, 1.5)

    def test_row_uses_designed_metrics_and_zero_gap(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.view.refresh()
        QApplication.processEvents()
        first_row = self._row_for(first.id)
        second_row = self._row_for(second.id)

        self.assertEqual(first_row.circle.width(), theme.CIRCLE_SIZE)
        self.assertEqual(
            first_row.delete_button.width(),
            theme.DELETE_SIZE,
        )
        self.assertEqual(
            first_row.label.font().pixelSize(),
            theme.FONT_SIZE_BODY,
        )
        self.assertAlmostEqual(first_row.height(), 40, delta=1)
        self.assertEqual(
            second_row.geometry().top() - first_row.geometry().top(),
            first_row.height(),
        )

        circle_pos = first_row.circle.mapTo(first_row, QPoint(0, 0))
        label_pos = first_row.label.mapTo(first_row, QPoint(0, 0))
        delete_pos = first_row.delete_button.mapTo(
            first_row, QPoint(0, 0)
        )
        self.assertEqual(
            label_pos.x() - circle_pos.x(),
            theme.CIRCLE_SIZE + theme.CIRCLE_TEXT_GAP,
        )
        self.assertEqual(
            delete_pos.x() - (label_pos.x() + first_row.label.width()),
            theme.TEXT_DELETE_GAP,
        )
        self.assertEqual(
            circle_pos.y(),
            label_pos.y() + theme.CIRCLE_TOP_OFFSET,
        )

    def _start_edit(self, item_id: str) -> TodoRow:
        row = self._row_for(item_id)
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(15)
        row = self._row_for(item_id)
        self.assertTrue(row.is_editing())
        self.assertIsNotNone(row.editor)
        return row

    def test_click_text_enters_edit_and_only_one_row_edits(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.view.refresh()
        QApplication.processEvents()

        row_first = self._start_edit(first.id)
        self.assertIsNotNone(row_first.editor)
        row_second = self._row_for(second.id)
        QTest.mouseClick(row_second.label, Qt.MouseButton.LeftButton)
        QTest.qWait(20)

        self.assertFalse(self._row_for(first.id).is_editing())
        self.assertTrue(self._row_for(second.id).is_editing())
        self.assertEqual(len(self.view.findChildren(TodoEdit)), 1)
        self.assertEqual(self.store.get(first.id).text, "first")

    def test_click_edit_places_cursor_at_click_point(self) -> None:
        item = self.store.add("hello world this is a long line")
        self.view.refresh()
        QApplication.processEvents()
        row = self._row_for(item.id)

        QTest.mouseClick(
            row.label,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(3, 6),
        )
        QTest.qWait(20)
        editor = self._row_for(item.id).editor
        self.assertIsNotNone(editor)
        self.assertLess(editor.textCursor().position(), 5)

        QTest.keyClick(editor, Qt.Key.Key_Escape)
        QTest.qWait(20)

        row = self._row_for(item.id)
        QTest.mouseClick(
            row.label,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
            QPoint(70, 6),
        )
        QTest.qWait(20)
        editor = self._row_for(item.id).editor
        self.assertIsNotNone(editor)
        position = editor.textCursor().position()
        self.assertGreater(position, 3)
        self.assertLess(position, len(editor.toPlainText()))

    def test_editor_uses_designed_style(self) -> None:
        item = self.store.add("style")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        editor = row.editor
        self.assertIsNotNone(editor)
        self.assertEqual(editor.font().pixelSize(), theme.FONT_SIZE_BODY)
        style = editor.styleSheet().lower()
        self.assertIn(f"background: {theme.EDIT_BACKGROUND.name()}", style)
        self.assertIn(
            f"border: 1px solid {theme.INPUT_BORDER_FOCUS.name()}",
            style,
        )
        self.assertIn(f"border-radius: {theme.EDIT_RADIUS}px", style)
        self.assertEqual(
            editor.height(),
            theme.BODY_LINE_HEIGHT + theme.EDIT_CHROME_HEIGHT,
        )
        self.assertEqual(
            editor.verticalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        self.assertFalse(editor.verticalScrollBar().isVisible())

    def test_enter_saves_in_place(self) -> None:
        item = self.store.add("old")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("new")
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)

        self.assertEqual(self.store.get(item.id).text, "new")
        self.assertIs(self._row_for(item.id), row)
        self.assertFalse(row.is_editing())
        self.assertEqual(row.label.text(), "new")
        self.assertEqual(self._row_for(item.id).label.text(), "new")

    def test_unchanged_text_skips_write(self) -> None:
        item = self.store.add("same")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        with mock.patch.object(
            self.store, "update_text", wraps=self.store.update_text
        ) as update:
            QTest.keyClick(row.editor, Qt.Key.Key_Return)
            QTest.qWait(20)
            update.assert_not_called()
        self.assertFalse(row.is_editing())

    def test_focus_out_saves(self) -> None:
        item = self.store.add("focus")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("focus saved")
        row.editor.clearFocus()
        QTest.qWait(20)
        self.assertEqual(self.store.get(item.id).text, "focus saved")
        self.assertFalse(self._row_for(item.id).is_editing())

    def test_edit_then_circle_click_saves_and_toggles(self) -> None:
        item = self.store.add("edit then complete")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("edited before complete")
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(20)

        updated = self.store.get(item.id)
        self.assertEqual(updated.text, "edited before complete")
        self.assertTrue(updated.completed)
        self.assertFalse(self._row_for(item.id).is_editing())
        self.assertTrue(self._row_for(item.id).circle.is_completed())

    def test_edit_then_delete_click_saves_and_deletes(self) -> None:
        item = self.store.add("edit then delete")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("edited before delete")
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertEqual(self.store.items(), [])
        self.assertEqual(self.view.findChildren(TodoEdit), [])

    def test_escape_cancels_edit(self) -> None:
        item = self.store.add("original")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("cancelled")
        QTest.keyClick(row.editor, Qt.Key.Key_Escape)
        QTest.qWait(20)
        self.assertEqual(self.store.get(item.id).text, "original")
        self.assertEqual(self._row_for(item.id).label.text(), "original")
        self.assertFalse(self._row_for(item.id).is_editing())

    def test_blank_edit_restores_original(self) -> None:
        item = self.store.add("original")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("   ")
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(self.store.get(item.id).text, "original")
        self.assertEqual(self._row_for(item.id).label.text(), "original")
        self.assertFalse(self._row_for(item.id).is_editing())

    def test_control_enter_inserts_newline_and_saves_multiline(self) -> None:
        item = self.store.add("line")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("line")
        QTest.keyClick(
            row.editor,
            Qt.Key.Key_Return,
            Qt.KeyboardModifier.ControlModifier,
        )
        QTest.keyClicks(row.editor, "two")
        QTest.qWait(20)
        self.assertIn("\n", row.editor.text())
        self.assertEqual(self.store.get(item.id).text, "line")
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(self.store.get(item.id).text, "line\ntwo")
        row = self._row_for(item.id)
        self.assertEqual(row.label.text(), "line\ntwo")
        self.assertGreater(row.height(), row.label.fontMetrics().height())

    def test_switch_row_while_editing_saves_first_and_edits_second(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(first.id)
        row.editor.setText("first edited")
        QTest.mouseClick(
            self._row_for(second.id).label,
            Qt.MouseButton.LeftButton,
        )
        QTest.qWait(20)
        self.assertEqual(self.store.get(first.id).text, "first edited")
        self.assertTrue(self._row_for(second.id).is_editing())
        self.assertFalse(self._row_for(first.id).is_editing())

    def test_completed_item_can_be_edited_without_losing_state(self) -> None:
        item = self.store.add("completed")
        self.store.toggle_completed(item.id)
        self.view.refresh()
        QApplication.processEvents()
        row = self._start_edit(item.id)
        row.editor.setText("completed edited")
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)
        updated = self.store.get(item.id)
        self.assertEqual(updated.text, "completed edited")
        self.assertTrue(updated.completed)
        self.assertTrue(self._row_for(item.id).label.is_completed())

    def test_minimum_size_has_no_horizontal_overflow(self) -> None:
        item = self.store.add("A" * 200 + " 一段很长的中文待办内容" * 8)
        self.view.resize(280, 280)
        self.view.refresh()
        QApplication.processEvents()
        scroll = self.view.findChild(QScrollArea, "todoScrollArea")
        row = self._row_for(item.id)
        self.assertEqual(
            scroll.horizontalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        self.assertFalse(scroll.horizontalScrollBar().isVisible())
        self.assertLessEqual(row.width(), scroll.viewport().width())
        self.assertGreater(row.label.width(), 0)
        self.assertLessEqual(row.circle.geometry().right(), row.width())
        self.assertLessEqual(row.delete_button.geometry().right(), row.width())

    def test_completed_style_is_restored_after_reload(self) -> None:
        item = self.store.add("persisted")
        self.store.toggle_completed(item.id)
        other_store = TodoStore(self.path)
        other_view = TodoView(other_store, animations_enabled=False)
        other_view.resize(320, 420)
        other_view.show()
        QApplication.processEvents()
        row = next(iter(other_view.findChildren(TodoRow)))
        self.assertTrue(row.circle.is_completed())
        self.assertTrue(row.label.is_completed())
        other_view.close()
        other_view.deleteLater()
        QApplication.processEvents()

    def test_hover_shows_delete_without_moving_text(self) -> None:
        item = self.store.add("hover me")
        self.view.refresh()
        QApplication.processEvents()
        row = self._row_for(item.id)
        button = row.delete_button
        width_before = row.label.width()
        x_before = row.label.x()

        saved_cursor = QCursor.pos()
        try:
            QCursor.setPos(1000, 1000)
            self.view._sync_delete_hover()
            self.assertFalse(button.is_hovered())

            QCursor.setPos(row.mapToGlobal(row.rect().center()))
            self.view._sync_delete_hover()
            self.assertTrue(button.is_hovered())
            self.assertFalse(
                button.testAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents
                )
            )
            self.assertEqual(row.label.width(), width_before)
            self.assertEqual(row.label.x(), x_before)

            QCursor.setPos(1000, 1000)
            self.view._sync_delete_hover()
            self.assertFalse(button.is_hovered())
            self.assertEqual(row.label.width(), width_before)
            self.assertEqual(row.label.x(), x_before)
        finally:
            QCursor.setPos(saved_cursor)

    def test_only_one_row_shows_delete(self) -> None:
        first = self.store.add("first")
        second = self.store.add("second")
        self.view.refresh()
        QApplication.processEvents()
        first_row = self._row_for(first.id)
        second_row = self._row_for(second.id)

        saved_cursor = QCursor.pos()
        try:
            QCursor.setPos(
                first_row.mapToGlobal(first_row.rect().center())
            )
            self.view._sync_delete_hover()
            self.assertTrue(first_row.delete_button.is_hovered())
            self.assertFalse(second_row.delete_button.is_hovered())

            QCursor.setPos(
                second_row.mapToGlobal(second_row.rect().center())
            )
            self.view._sync_delete_hover()
            self.assertFalse(first_row.delete_button.is_hovered())
            self.assertTrue(second_row.delete_button.is_hovered())

            QCursor.setPos(1000, 1000)
            self.view._sync_delete_hover()
            self.assertFalse(first_row.delete_button.is_hovered())
            self.assertFalse(second_row.delete_button.is_hovered())
        finally:
            QCursor.setPos(saved_cursor)

    def test_delete_click_removes_item_and_returns_to_empty_state(self) -> None:
        item = self.store.add("delete me")
        self.view.refresh()
        QApplication.processEvents()
        row = self._row_for(item.id)
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)
        QTest.qWait(10)
        self.assertEqual(self.store.items(), [])
        pages = self.view.findChild(QStackedWidget, "todoPages")
        self.assertEqual(pages.currentWidget().objectName(), "emptyState")

    def test_completed_item_can_be_deleted(self) -> None:
        item = self.store.add("completed delete")
        self.store.toggle_completed(item.id)
        self.view.refresh()
        QApplication.processEvents()
        row = self._row_for(item.id)
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)
        QTest.qWait(10)
        self.assertEqual(self.store.items(), [])

    def test_offscreen_row_is_not_hovered(self) -> None:
        for index in range(30):
            self.store.add(f"item {index}")
        self.view.resize(280, 280)
        self.view.refresh()
        QApplication.processEvents()
        scroll = self.view.findChild(QScrollArea, "todoScrollArea")
        scroll.verticalScrollBar().setValue(0)
        QApplication.processEvents()

        rows = self.view.findChildren(TodoRow)
        offscreen_row = rows[-1]
        cursor_pos = offscreen_row.mapToGlobal(offscreen_row.rect().center())
        viewport = scroll.viewport()
        self.assertFalse(
            viewport.rect().contains(viewport.mapFromGlobal(cursor_pos))
        )

        saved_cursor = QCursor.pos()
        try:
            QCursor.setPos(cursor_pos)
            self.view._sync_delete_hover()
            self.assertFalse(
                any(row.delete_button.is_hovered() for row in rows)
            )
        finally:
            QCursor.setPos(saved_cursor)


if __name__ == "__main__":
    unittest.main()
