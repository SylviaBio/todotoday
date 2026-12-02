import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QMimeData, Qt
from PySide6.QtGui import QInputMethodEvent, QPalette
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QStackedWidget

from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.todo_view import TodoInput, TodoView

_APP = QApplication.instance() or QApplication([])


class TodoInputTest(unittest.TestCase):
    def setUp(self) -> None:
        self.input = TodoInput()
        self.input.resize(240, 120)
        self.input.show()
        QApplication.processEvents()
        self.one_line_height = self.input.height()
        self.line_height = self.input.fontMetrics().lineSpacing()

    def tearDown(self) -> None:
        self.input.close()
        self.input.deleteLater()
        QApplication.processEvents()

    def _set_lines(self, count: int) -> int:
        self.input.setText("\n".join(f"line {index}" for index in range(count)))
        QTest.qWait(15)
        return self.input.height()

    def test_input_uses_visual_theme(self) -> None:
        self.assertEqual(self.one_line_height, 48)
        self.assertEqual(self.input.font().pixelSize(), theme.FONT_SIZE_INPUT)
        self.assertEqual(
            self.input.palette().color(
                QPalette.ColorRole.PlaceholderText
            ),
            theme.TEXT_PLACEHOLDER,
        )
        self.assertEqual(
            self.input.verticalScrollBar().styleSheet(),
            theme.SCROLLBAR_STYLE,
        )
        self.assertIn(
            f"border-radius: {theme.INPUT_RADIUS}px",
            self.input.styleSheet(),
        )

    def test_default_is_one_line(self) -> None:
        self.assertEqual(self.input.height(), self.one_line_height)
        self.assertEqual(self.input.verticalScrollBar().maximum(), 0)

    def test_height_grows_then_caps_at_four_lines(self) -> None:
        heights = {count: self._set_lines(count) for count in (1, 2, 3, 4, 5, 10)}
        self.assertEqual(heights[1], self.one_line_height)
        self.assertLess(heights[1], heights[2])
        self.assertLess(heights[2], heights[3])
        self.assertLess(heights[3], heights[4])
        self.assertEqual(heights[4], heights[5])
        self.assertEqual(heights[4], heights[10])
        self.assertGreater(self.input.verticalScrollBar().maximum(), 0)
        self.assertEqual(
            self.input.verticalScrollBar().width(),
            theme.SCROLLBAR_WIDTH,
        )

    def test_four_lines_do_not_need_internal_scroll(self) -> None:
        self._set_lines(4)
        self.assertEqual(self.input.verticalScrollBar().maximum(), 0)

    def test_long_line_wraps_without_horizontal_scroll(self) -> None:
        self.input.resize(140, 120)
        QApplication.processEvents()
        self.input.setText("A" * 300)
        QTest.qWait(15)
        self.assertGreater(self.input.height(), self.one_line_height)
        self.assertEqual(
            self.input.horizontalScrollBarPolicy(),
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff,
        )
        self.assertFalse(self.input.horizontalScrollBar().isVisible())
        self.assertGreater(self.input.verticalScrollBar().maximum(), 0)

    def test_width_change_rewraps_and_changes_height(self) -> None:
        self.input.setText("A" * 80)
        self.input.resize(420, 120)
        QTest.qWait(15)
        wide_height = self.input.height()
        self.input.resize(140, 120)
        QTest.qWait(15)
        self.assertGreater(self.input.height(), wide_height)

    def test_enter_emits_submit_without_inserting_newline(self) -> None:
        calls: list[None] = []
        self.input.returnPressed.connect(lambda: calls.append(None))
        self.input.setText("hello")
        QTest.keyClick(self.input, Qt.Key.Key_Return)
        QTest.qWait(10)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.input.text(), "hello")
        self.assertNotIn("\n", self.input.text())
        self.assertEqual(self.input.height(), self.one_line_height)

    def test_control_enter_inserts_newline_without_submit(self) -> None:
        calls: list[None] = []
        self.input.returnPressed.connect(lambda: calls.append(None))
        self.input.setText("hello")
        QTest.keyClick(
            self.input,
            Qt.Key.Key_Return,
            Qt.KeyboardModifier.ControlModifier,
        )
        QTest.qWait(15)
        self.assertEqual(calls, [])
        self.assertEqual(self.input.text(), "hello\n")
        self.assertGreater(self.input.height(), self.one_line_height)

    def test_paste_preserves_and_normalizes_newlines(self) -> None:
        source = QMimeData()
        source.setText("a\r\nb\rc")
        self.input.setText("")
        self.input.insertFromMimeData(source)
        QTest.qWait(15)
        self.assertEqual(self.input.text(), "a\nb\nc")
        self.assertGreater(self.input.height(), self.one_line_height)

    def test_escape_clears_resets_height_and_releases_focus(self) -> None:
        self.input.setText("a\nb\nc")
        QTest.qWait(15)
        self.input.setFocus()
        QApplication.processEvents()
        QTest.keyClick(self.input, Qt.Key.Key_Escape)
        QApplication.processEvents()
        self.assertEqual(self.input.text(), "")
        self.assertEqual(self.input.height(), self.one_line_height)
        self.assertFalse(self.input.hasFocus())

    def test_undo_groups_english_typing_by_word(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        QTest.keyClicks(self.input, "write my paper. and check it")
        QTest.qWait(15)
        self.assertEqual(
            self.input.text(),
            "write my paper. and check it",
        )

        self.input.undo()
        self.assertEqual(self.input.text(), "write my paper. and check")

        self.input.redo()
        self.assertEqual(
            self.input.text(),
            "write my paper. and check it",
        )

    def test_new_input_has_no_initial_undo_history(self) -> None:
        self.assertFalse(self.input.document().isUndoAvailable())
        self.assertEqual(self.input.document().availableUndoSteps(), 0)

    def test_each_character_updates_text_and_word_undo_merges(self) -> None:
        changes: list[str] = []
        self.input.textChanged.connect(
            lambda: changes.append(self.input.toPlainText())
        )

        for typed in ("abc", "123"):
            with self.subTest(typed=typed):
                self.input.clear()
                self.input.setFocus()
                QApplication.processEvents()
                changes.clear()
                expected = ""
                for char in typed:
                    expected += char
                    QTest.keyClicks(self.input, char)
                    QApplication.processEvents()
                    self.assertEqual(self.input.toPlainText(), expected)
                    self.assertEqual(changes[-1], expected)
                    self.assertEqual(
                        self.input.document().availableUndoSteps(),
                        1,
                    )

                self.input.undo()
                self.assertEqual(self.input.text(), "")

    def test_undo_keeps_contractions_and_decimals_together(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        QTest.keyClicks(self.input, "don't stop")
        QTest.qWait(15)
        self.input.undo()
        self.assertEqual(self.input.text(), "don't")
        self.input.redo()
        self.assertEqual(self.input.text(), "don't stop")

        self.input.clear()
        QTest.keyClicks(self.input, "3.14 is pi")
        QTest.qWait(15)
        self.input.undo()
        self.assertEqual(self.input.text(), "3.14 is")

    def test_placeholder_hidden_during_ime_preedit(self) -> None:
        self.input.setFocus()
        QApplication.processEvents()
        preedit = QInputMethodEvent("wo", [])
        QApplication.sendEvent(self.input, preedit)
        QApplication.processEvents()
        self.assertEqual(self.input.placeholderText(), "")
        self.assertEqual(self.input.text(), "")

        commit = QInputMethodEvent()
        commit.setCommitString("我要")
        QApplication.sendEvent(self.input, commit)
        QApplication.processEvents()
        self.assertEqual(self.input.text(), "我要")
        self.assertEqual(
            self.input.placeholderText(),
            TodoInput.PLACEHOLDER_TEXT,
        )

        self.input.clear()
        self.assertEqual(
            self.input.placeholderText(),
            TodoInput.PLACEHOLDER_TEXT,
        )

    def test_four_line_input_keeps_list_visible_at_minimum_size(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            store = TodoStore(Path(tmp) / "todos.json")
            view = TodoView(store, animations_enabled=False)
            view.resize(280, 280)
            view.show()
            QApplication.processEvents()
            view.input.setText("\n".join(f"line {index}" for index in range(10)))
            QTest.qWait(20)

            pages = view.findChild(QStackedWidget, "todoPages")
            self.assertEqual(
                view.input.height(),
                4 * theme.INPUT_LINE_HEIGHT + theme.INPUT_CHROME_HEIGHT,
            )
            self.assertEqual(view.input.height(), 114)
            self.assertGreater(pages.height(), 50)
            self.assertLessEqual(
                view.input.geometry().bottom(),
                view.height(),
            )
            self.assertLess(
                pages.geometry().bottom(),
                view.input.geometry().top(),
            )
            view.close()
            view.deleteLater()
            QApplication.processEvents()


if __name__ == "__main__":
    unittest.main()
