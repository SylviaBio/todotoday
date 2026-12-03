import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import Qt
from PySide6.QtGui import QInputMethodEvent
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
        self.window = create_main_window(self.store, animations_enabled=False)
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

    def test_focused_empty_input_does_not_undo_list(self) -> None:
        self._add("one")
        self.assertTrue(self.input.hasFocus())
        self.assertFalse(self.input.document().isUndoAvailable())
        self.assertFalse(self.input.document().isRedoAvailable())

        # 焦点在空输入框：文字历史为空就停下，不动列表。
        self._undo()
        self.assertEqual([item.text for item in self.store.items()], ["one"])
        self.assertFalse(self.view.history.can_redo)

        # 移开焦点后才由列表撤销。
        self.input.clearFocus()
        self.window.setFocus()
        QApplication.processEvents()
        self._undo(self.window)
        self.assertEqual(self.store.items(), [])
        self.assertTrue(self.view.history.can_redo)

        self._redo_with_y(self.window)
        self.assertEqual([item.text for item in self.store.items()], ["one"])

    def test_both_redo_keys_work_for_list(self) -> None:
        self._add("one")
        self.input.clearFocus()
        self.window.setFocus()
        QApplication.processEvents()

        self._undo(self.window)
        self._redo_with_shift(self.window)
        self.assertEqual([item.text for item in self.store.items()], ["one"])

        self._undo(self.window)
        self.assertEqual(self.store.items(), [])
        self._redo_with_y(self.window)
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

    def test_exhausted_row_editor_stops_before_list(self) -> None:
        self._add("one")
        row = self.view.findChildren(TodoRow)[0]
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        row = self.view.findChildren(TodoRow)[0]
        editor = row.editor
        self.assertIsInstance(editor, TodoEdit)

        QTest.keyClicks(editor, " more")
        QTest.qWait(20)
        self._undo(editor)
        self.assertEqual(editor.text(), "one")

        # 编辑框文字历史用尽：不能把整条条目回滚。
        self._undo(editor)
        self.assertEqual(editor.text(), "one")
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["one"],
        )

        QTest.keyClick(editor, Qt.Key.Key_Escape)
        QTest.qWait(20)
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["one"],
        )

    def test_editor_history_blocks_list_redo_while_typing(self) -> None:
        self._add("one")
        self._add("two")
        self.input.clearFocus()
        self.window.setFocus()
        QApplication.processEvents()
        self._undo(self.window)
        self.assertEqual([item.text for item in self.store.items()], ["one"])
        self.assertTrue(self.view.history.can_redo)

        self.input.setFocus()
        QApplication.processEvents()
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

    def test_typing_english_undoes_last_word(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        QTest.keyClicks(self.input, "write my paper. and check it")
        QTest.qWait(20)

        self._undo()
        self.assertEqual(self.input.text(), "write my paper. and check")

        self._redo_with_y()
        self.assertEqual(
            self.input.text(),
            "write my paper. and check it",
        )

    def test_ime_commit_then_digits_undo_only_digits(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        commit = QInputMethodEvent()
        commit.setCommitString("我要")
        QApplication.sendEvent(self.input, commit)
        QTest.keyClicks(self.input, "123")
        QTest.qWait(20)
        self.assertEqual(self.input.text(), "我要123")

        self._undo()
        self.assertEqual(self.input.text(), "我要")

        self._redo_with_y()
        self.assertEqual(self.input.text(), "我要123")

    def test_clear_all_releases_focus_and_undo_restores_list(self) -> None:
        self._add("item")
        QTest.keyClicks(self.input, "1")
        QTest.qWait(20)
        self.assertTrue(self.input.hasFocus())

        QTest.mouseClick(
            self.view.clear_button, Qt.MouseButton.LeftButton
        )
        QTest.qWait(20)
        self.assertEqual(self.store.items(), [])
        self.assertFalse(self.input.hasFocus())
        self.assertEqual(self.input.text(), "1")

        self._undo(self.window)
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["item"],
        )
        self.assertEqual(self.input.text(), "1")

        self._redo_with_y(self.window)
        self.assertEqual(self.store.items(), [])

    def test_text_history_exhausted_stops_before_list(self) -> None:
        self._add("item")
        QTest.keyClicks(self.input, "1")
        QTest.qWait(20)

        self._undo()
        self.assertEqual(self.input.text(), "")
        self.assertTrue(self.input.document().isRedoAvailable())
        self.assertFalse(self.input.document().isUndoAvailable())
        self.assertEqual(len(self.store.items()), 1)

        # 文字历史用尽：再撤销也不能删掉列表条目。
        self._undo()
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["item"],
        )
        self.assertFalse(self.view.history.can_redo)

        # 移开焦点后，撤销才落到列表。
        self.input.clearFocus()
        self.window.setFocus()
        QApplication.processEvents()
        self._undo(self.window)
        self.assertEqual(self.store.items(), [])

        self._redo_with_y(self.window)
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["item"],
        )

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

    def test_clear_notice_timeout_keeps_list_undo_shortcut(self) -> None:
        self._add("one")
        QTest.mouseClick(
            self.view.clear_button, Qt.MouseButton.LeftButton
        )
        QTest.qWait(20)
        notice = self.view.clear_notice
        self.assertTrue(notice.isVisible())

        self.view._clear_notice_timer.setInterval(0)
        self.view._clear_notice_timer.start()
        QTest.qWait(20)
        self.assertFalse(notice.isVisible())
        self.assertTrue(self.view.history.can_undo)

        self._undo(self.window)
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["one"],
        )

    def test_empty_stacks_do_nothing_and_do_not_write(self) -> None:
        self.assertFalse(self.path.exists())
        self._undo()
        self._redo_with_shift()
        self._redo_with_y()
        self.assertEqual(self.store.items(), [])
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()
