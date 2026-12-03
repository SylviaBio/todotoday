import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, Qt
from PySide6.QtGui import QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QPlainTextEdit, QStackedWidget

from todotoday.app import (
    INITIAL_SIZE,
    MINIMUM_SIZE,
    create_main_window,
    install_shortcuts,
)
from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.floating_window import FloatingWindow
from todotoday.ui.todo_view import TodoView

_APP = QApplication.instance() or QApplication([])


class AppIntegrationTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "todos.json"
        self.store = TodoStore(self.path)
        self.window = create_main_window(self.store, animations_enabled=False)

    def tearDown(self) -> None:
        self.window.close()
        self.window.deleteLater()
        QApplication.processEvents()

    def test_injects_todo_view_and_uses_expected_size(self) -> None:
        view = self.window.content_widget()
        self.assertIsInstance(view, TodoView)
        self.assertIs(view.store, self.store)
        self.assertEqual(self.window.size(), INITIAL_SIZE)
        self.assertEqual(self.window.minimumSize(), MINIMUM_SIZE)
        flags = self.window.windowFlags()
        self.assertTrue(flags & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(flags & Qt.WindowType.WindowStaysOnTopHint)

    def test_injected_store_does_not_touch_default_path(self) -> None:
        with mock.patch("todotoday.app.default_data_path") as default_path:
            window = create_main_window(self.store, animations_enabled=False)
            default_path.assert_not_called()
        window.close()
        window.deleteLater()

    def test_no_store_uses_default_data_path(self) -> None:
        with mock.patch(
            "todotoday.app.default_data_path", return_value=self.path
        ) as default_path:
            window = create_main_window(animations_enabled=False)
            view = window.content_widget()
            self.assertEqual(view.store.path, self.path)
            default_path.assert_called_once()
        window.close()
        window.deleteLater()

    def test_only_ctrl_q_shortcut_is_registered(self) -> None:
        install_shortcuts(_APP, self.window)
        keys = {
            shortcut.key().toString()
            for shortcut in self.window.findChildren(QShortcut)
        }
        self.assertEqual(keys, {"Ctrl+Q"})

    def test_content_margins_add_up_to_design_padding(self) -> None:
        view = self.window.content_widget()
        margins = view.layout().contentsMargins()
        self.assertEqual(
            (
                margins.left(),
                margins.top(),
                margins.right(),
                margins.bottom(),
            ),
            theme.TODO_VIEW_MARGINS,
        )
        self.assertEqual(
            (
                self.window.CONTENT_MARGIN + margins.left(),
                self.window.CONTENT_MARGIN + margins.top(),
                self.window.CONTENT_RIGHT_MARGIN + margins.right(),
                self.window.CONTENT_MARGIN + margins.bottom(),
            ),
            (20, 20, 8, 18),
        )

    def test_scrollbar_and_delete_columns_follow_designed_insets(self) -> None:
        for index in range(30):
            self.store.add(f"item {index}")
        self.window.show()
        view = self.window.content_widget()
        view.refresh()
        QTest.qWait(30)

        scroll = view._scroll_area
        self.assertEqual(
            self.window.width()
            - scroll.mapTo(
                self.window,
                QPoint(scroll.width(), 0),
            ).x(),
            8,
        )
        self.assertEqual(
            self.window.width()
            - view.top_bar.mapTo(
                self.window,
                QPoint(view.top_bar.width(), 0),
            ).x(),
            20,
        )
        self.assertEqual(
            self.window.width()
            - view.input.mapTo(
                self.window,
                QPoint(view.input.width(), 0),
            ).x(),
            20,
        )

        first = self.store.items()[0]
        row = view._rows_by_id[first.id]
        self.assertEqual(
            self.window.width()
            - row.delete_button.mapTo(
                self.window,
                QPoint(row.delete_button.width(), 0),
            ).x(),
            20,
        )
        icon = view.clear_button.icon_rect()
        clear_center = view.clear_button.mapTo(
            self.window,
            QPoint(round(icon.center().x()), 0),
        ).x()
        delete_center = row.delete_button.mapTo(
            self.window,
            QPoint(row.delete_button.width() // 2, 0),
        ).x()
        self.assertEqual(clear_center, delete_center)

    def test_minimum_window_keeps_list_and_input_visible(self) -> None:
        self.window.resize(280, 280)
        self.window.show()
        QApplication.processEvents()
        view = self.window.content_widget()
        pages = view.findChild(QStackedWidget, "todoPages")
        input_line = view.findChild(QPlainTextEdit, "todoInput")
        self.assertGreater(pages.height(), 0)
        self.assertGreater(input_line.height(), 0)
        self.assertLessEqual(input_line.geometry().bottom(), view.height())
        self.assertLess(pages.geometry().bottom(), input_line.geometry().top())

    def test_minimum_window_with_max_input_keeps_list_visible(self) -> None:
        self.window.resize(280, 280)
        self.window.show()
        QApplication.processEvents()
        view = self.window.content_widget()
        view.input.setText("\n".join(f"line {index}" for index in range(10)))
        QTest.qWait(20)

        pages = view.findChild(QStackedWidget, "todoPages")
        input_line = view.findChild(QPlainTextEdit, "todoInput")
        self.assertGreater(pages.height(), 50)
        self.assertGreater(input_line.height(), 0)
        self.assertLessEqual(input_line.geometry().bottom(), view.height())
        self.assertLess(pages.geometry().bottom(), input_line.geometry().top())

    def test_add_from_main_window_persists(self) -> None:
        self.window.show()
        QApplication.processEvents()
        view = self.window.content_widget()
        view.input.setText("from app window")
        QTest.keyClick(view.input, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(view.input.text(), "")
        self.assertEqual(
            [item.text for item in TodoStore(self.path).items()],
            ["from app window"],
        )


if __name__ == "__main__":
    unittest.main()
