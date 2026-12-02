import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtGui import QCursor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStackedWidget

from todotoday.data import TodoStore
from todotoday.ui.todo_row import TodoRow
from todotoday.ui.todo_view import TodoView

_APP = QApplication.instance() or QApplication([])


class TodoRowTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "todos.json"
        self.store = TodoStore(self.path)
        self.view = TodoView(self.store)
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
        self.assertTrue(row.label._display_font().strikeOut())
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
        self.assertFalse(row.label._display_font().strikeOut())

    def test_completed_style_is_restored_after_reload(self) -> None:
        item = self.store.add("persisted")
        self.store.toggle_completed(item.id)
        other_store = TodoStore(self.path)
        other_view = TodoView(other_store)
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
        QCursor.setPos(1000, 1000)
        QApplication.sendEvent(row, QEvent(QEvent.Type.Leave))
        QApplication.processEvents()
        try:
            self.assertFalse(button.is_hovered())
            self.assertTrue(
                button.testAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents
                )
            )
            QApplication.sendEvent(row, QEvent(QEvent.Type.Enter))
            QApplication.processEvents()
            self.assertTrue(button.is_hovered())
            self.assertFalse(
                button.testAttribute(
                    Qt.WidgetAttribute.WA_TransparentForMouseEvents
                )
            )
            self.assertEqual(row.label.width(), width_before)
            self.assertEqual(row.label.x(), x_before)

            QApplication.sendEvent(row, QEvent(QEvent.Type.Leave))
            QApplication.processEvents()
            self.assertFalse(button.is_hovered())
            self.assertEqual(row.label.width(), width_before)
            self.assertEqual(row.label.x(), x_before)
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


if __name__ == "__main__":
    unittest.main()
