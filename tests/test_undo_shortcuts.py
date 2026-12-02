import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from todotoday.app import create_main_window, install_shortcuts
from todotoday.data import TodoStore
from todotoday.ui.todo_row import TodoEdit, TodoRow
from todotoday.ui.todo_view import TodoView

_APP = QApplication.instance() or QApplication([])


class UndoRedoShortcutsTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "todos.json"
        self.store = TodoStore(self.path)
        self.window = create_main_window(self.store)
        self.window.resize(320, 420)
        install_shortcuts(_APP, self.window)
        self.window.show()
        QApplication.processEvents()
        self.view = self.window.content_widget()
        self.assertIsInstance(self.view, TodoView)
        self.input = self.view.input

    def tearDown(self) -> None:
        self.window.close()
        self.window.deleteLater()
        QApplication.processEvents()

    def _add(self, text: str) -> None:
        self.input.setText(text)
        QTest.keyClick(self.input, Qt.Key.Key_Return)
        QTest.qWait(20)

    def _undo(self, target=None) -> None:
        QTest.keyClick(
            target or self.input,
            Qt.Key.Key_Z,
            Qt.KeyboardModifier.ControlModifier,
        )
        QTest.qWait(20)

    def _redo_with_shift(self, target=None) -> None:
        QTest.keyClick(
            target or self.input,
            Qt.Key.Key_Z,
            Qt.KeyboardModifier.ControlModifier
            | Qt.KeyboardModifier.ShiftModifier,
        )
        QTest.qWait(20)

    def _redo_with_y(self, target=None) -> None:
        QTest.keyClick(
            target or self.input,
            Qt.Key.Key_Y,
            Qt.KeyboardModifier.ControlModifier,
        )
        QTest.qWait(20)

    def test_after_add_empty_input_undoes_and_redoes_list(self) -> None:
        self._add("one")
        self.assertTrue(self.input.hasFocus())
        self.assertFalse(self.input.document().isUndoAvailable())
        self.assertFalse(self.input.document().isRedoAvailable())

        self._undo()
        self.assertEqual(self.store.items(), [])
        self.assertTrue(self.view.history.can_redo)

        self._redo_with_y()
        self.assertEqual([item.text for item in self.store.items()], ["one"])

    def test_both_redo_keys_work_for_list(self) -> None:
        self._add("one")
        self._undo()
        self._redo_with_shift()
        self.assertEqual([item.text for item in self.store.items()], ["one"])

        self._undo()
        self.assertEqual(self.store.items(), [])
        self._redo_with_y()
        self.assertEqual([item.text for item in self.store.items()], ["one"])

    def test_typing_in_input_undoes_text_not_list(self) -> None:
        self._add("keep")
        QTest.keyClicks(self.input, "draft")
        QTest.qWait(20)
        self.assertTrue(self.input.document().isUndoAvailable())

        self._undo()
        self.assertEqual(self.input.text(), "")
        self.assertEqual([item.text for item in self.store.items()], ["keep"])

        self._redo_with_y()
        self.assertEqual(self.input.text(), "draft")
        self.assertEqual([item.text for item in self.store.items()], ["keep"])

        self._undo()
        self.assertEqual(self.input.text(), "")
        self._redo_with_shift()
        self.assertEqual(self.input.text(), "draft")
        self.assertEqual([item.text for item in self.store.items()], ["keep"])

    def test_typing_in_row_editor_undoes_text_not_list(self) -> None:
        self._add("one")
        row = self.view.findChildren(TodoRow)[0]
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        row = self.view.findChildren(TodoRow)[0]
        editor = row.editor
        self.assertIsInstance(editor, TodoEdit)

        QTest.keyClicks(editor, " more")
        QTest.qWait(20)
        self.assertEqual(editor.text(), "one more")
        self.assertEqual(self.store.items()[0].text, "one")

        self._undo(editor)
        self.assertEqual(editor.text(), "one")
        self.assertEqual([item.text for item in self.store.items()], ["one"])

        self._redo_with_y(editor)
        self.assertEqual(editor.text(), "one more")
        self.assertEqual([item.text for item in self.store.items()], ["one"])

        QTest.keyClick(editor, Qt.Key.Key_Escape)
        QTest.qWait(20)
        self.assertEqual(self.store.items()[0].text, "one")

    def test_editor_history_blocks_list_redo_while_typing(self) -> None:
        self._add("one")
        self._add("two")
        self._undo()
        self.assertEqual([item.text for item in self.store.items()], ["one"])
        self.assertTrue(self.view.history.can_redo)

        QTest.keyClicks(self.input, "draft")
        QTest.qWait(20)
        self._redo_with_shift()

        self.assertEqual([item.text for item in self.store.items()], ["one"])
        self.assertEqual(self.input.text(), "draft")
        self.assertTrue(self.view.history.can_redo)

    def test_no_focus_routes_to_list(self) -> None:
        self._add("one")
        self.input.clearFocus()
        self.window.setFocus()
        QApplication.processEvents()

        self._undo(self.window)
        self.assertEqual(self.store.items(), [])
        self.assertTrue(self.view.history.can_redo)

    def test_non_editor_focus_routes_to_list(self) -> None:
        self._add("one")
        self._add("two")
        self.view.clear_button.setFocus()
        QApplication.processEvents()

        self._undo()
        self.assertEqual([item.text for item in self.store.items()], ["one"])

    def test_clear_all_undo_redo_via_shortcuts(self) -> None:
        self._add("one")
        self._add("two")
        QTest.mouseClick(
            self.view.clear_button, Qt.MouseButton.LeftButton
        )
        QTest.qWait(20)
        self.assertEqual(self.store.items(), [])

        self._undo(self.window)
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["one", "two"],
        )

        self._redo_with_y(self.window)
        self.assertEqual(self.store.items(), [])

    def test_empty_stacks_do_nothing_and_do_not_write(self) -> None:
        self.assertFalse(self.path.exists())
        self._undo()
        self._redo_with_shift()
        self._redo_with_y()
        self.assertEqual(self.store.items(), [])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
