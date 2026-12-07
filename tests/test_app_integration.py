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
from todotoday.ui.empty_state import EmptyStateWidget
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
                self.window.CONTENT_TOP_MARGIN + margins.top(),
                self.window.CONTENT_RIGHT_MARGIN + margins.right(),
                self.window.CONTENT_MARGIN + margins.bottom(),
            ),
            (20, 32, 8, 18),
        )

    def test_window_controls_follow_top_band(self) -> None:
        self.window.show()
        QApplication.processEvents()
        view = self.window.content_widget()
        controls = self.window.controls
        geometry = controls.geometry()
        self.assertEqual(
            (geometry.x(), geometry.y(), geometry.width(), geometry.height()),
            (8, 8, self.window.width() - 16, 18),
        )
        top_bar_y = view.top_bar.mapTo(self.window, QPoint(0, 0)).y()
        self.assertEqual(top_bar_y, 32)
        self.assertGreaterEqual(top_bar_y, geometry.bottom() + 1)
        self.assertEqual(self.window.corner_radius, theme.WINDOW_RADIUS)

    def test_window_controls_platform_injection(self) -> None:
        windows = create_main_window(
            self.store,
            animations_enabled=False,
            platform="windows",
        )
        windows.show()
        QApplication.processEvents()
        self.assertEqual(windows.controls.platform, "windows")
        self.assertEqual(
            windows.controls.button_order,
            ("minimize", "maximize", "close"),
        )
        windows.close()
        windows.deleteLater()
        QApplication.processEvents()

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
        controls = self.window.controls
        self.assertGreater(pages.height(), 50)
        self.assertGreater(input_line.height(), 0)
        self.assertLessEqual(input_line.geometry().bottom(), view.height())
        self.assertLess(pages.geometry().bottom(), input_line.geometry().top())
        self.assertEqual(controls.geometry().width(), 280 - 16)
        self.assertLess(
            controls.geometry().bottom(),
            view.top_bar.mapTo(self.window, QPoint(0, 0)).y(),
        )
        self.assertFalse(
            view._scroll_area.horizontalScrollBar().isVisible()
        )

    def test_v1_lifecycle_add_edit_complete_clear_undo_and_reload(self) -> None:
        self.window.show()
        install_shortcuts(_APP, self.window)
        QApplication.processEvents()
        view = self.window.content_widget()

        for text in ("first", "second"):
            view.input.setText(text)
            QTest.keyClick(view.input, Qt.Key.Key_Return)
            QTest.qWait(20)

        first_id, second_id = [item.id for item in self.store.items()]
        row = view._rows_by_id[first_id]
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertIsNotNone(row.editor)
        row.editor.setPlainText("first edited")
        QTest.keyClick(row.editor, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(self.store.get(first_id).text, "first edited")

        completed_row = view._rows_by_id[first_id]
        QTest.mouseClick(completed_row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertTrue(self.store.get(first_id).completed)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [second_id, first_id],
        )

        QTest.mouseClick(view.clear_button, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertEqual(self.store.items(), [])
        self.assertTrue(view.clear_notice.isVisible())

        view._clear_notice_timer.setInterval(0)
        view._clear_notice_timer.start()
        QTest.qWait(20)
        self.assertFalse(view.clear_notice.isVisible())

        QTest.keyClick(
            self.window,
            Qt.Key.Key_Z,
            Qt.KeyboardModifier.ControlModifier,
        )
        QTest.qWait(20)
        self.assertEqual(
            [item.id for item in self.store.items()],
            [second_id, first_id],
        )
        self.assertTrue(self.store.get(first_id).completed)

        reopened = create_main_window(
            TodoStore(self.path),
            animations_enabled=False,
        )
        reopened.show()
        QApplication.processEvents()
        reopened_view = reopened.content_widget()
        self.assertEqual(
            [item.id for item in reopened_view.store.items()],
            [second_id, first_id],
        )
        self.assertEqual(
            [row.item.text for row in reopened_view._rows_by_id.values()],
            ["second", "first edited"],
        )
        reopened.close()
        reopened.deleteLater()
        QApplication.processEvents()

    def test_corrupt_file_starts_empty_through_app_and_recovers(self) -> None:
        raw = "{not valid json"
        self.path.write_text(raw, encoding="utf-8")

        with mock.patch(
            "todotoday.app.default_data_path",
            return_value=self.path,
        ):
            window = create_main_window(animations_enabled=False)

        window.show()
        QApplication.processEvents()
        view = window.content_widget()
        self.assertEqual(view.store.items(), [])
        empty = view.findChild(EmptyStateWidget)
        self.assertIsNotNone(empty)
        self.assertTrue(empty.isVisible())

        backup = self.path.with_name(f"{self.path.name}.corrupt")
        self.assertTrue(backup.exists())
        self.assertEqual(backup.read_text(encoding="utf-8"), raw)

        view.input.setText("after recovery")
        QTest.keyClick(view.input, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertEqual(
            [item.text for item in TodoStore(self.path).items()],
            ["after recovery"],
        )

        window.close()
        window.deleteLater()
        QApplication.processEvents()

    def test_close_control_cancels_active_edit(self) -> None:
        self.window.show()
        QApplication.processEvents()
        view = self.window.content_widget()
        item = self.store.add("original")
        view.refresh()
        QApplication.processEvents()
        row = view._rows_by_id[item.id]
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertIsNotNone(row.editor)
        row.editor.setPlainText("draft")

        self.window.controls._show_controls()
        QTest.mouseClick(
            self.window.controls.button("close"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()

        self.assertFalse(self.window.isVisible())
        self.assertEqual(self.store.get(item.id).text, "original")
        self.assertIsNone(view._editing_item_id)

    def test_maximize_restore_preserves_long_text_and_columns(self) -> None:
        self.window.show()
        item = self.store.add("很长的中文内容" * 30)
        view = self.window.content_widget()
        view.refresh()
        QApplication.processEvents()
        row = view._rows_by_id[item.id]
        start_geometry = self.window.geometry()
        start_row_width = row.width()
        start_height = row.heightForWidth(row.width())
        scroll = view._scroll_area
        start_right = (
            self.window.width()
            - scroll.mapTo(
                self.window,
                QPoint(scroll.width(), 0),
            ).x()
        )
        view._show_clear_notice()
        QApplication.processEvents()
        start_notice = view.clear_notice.geometry()

        self.window.controls._show_controls()
        QTest.mouseClick(
            self.window.controls.button("maximize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertTrue(self.window.isMaximized())
        self.assertEqual(self.window.corner_radius, 0)
        self.assertFalse(scroll.horizontalScrollBar().isVisible())
        self.assertEqual(
            scroll.verticalScrollBar().width(),
            theme.SCROLLBAR_WIDTH,
        )

        self.window.controls._show_controls()
        QTest.mouseClick(
            self.window.controls.button("maximize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertFalse(self.window.isMaximized())
        self.assertEqual(self.window.corner_radius, theme.WINDOW_RADIUS)
        self.assertEqual(self.window.geometry(), start_geometry)
        row = view._rows_by_id[item.id]
        self.assertEqual(row.width(), start_row_width)
        self.assertEqual(row.heightForWidth(row.width()), start_height)
        self.assertFalse(scroll.horizontalScrollBar().isVisible())
        self.assertEqual(
            self.window.width()
            - scroll.mapTo(
                self.window,
                QPoint(scroll.width(), 0),
            ).x(),
            start_right,
        )
        self.assertEqual(view.clear_notice.geometry(), start_notice)

    def test_edit_survives_minimize_and_maximize(self) -> None:
        self.window.show()
        item = self.store.add("original")
        view = self.window.content_widget()
        view.refresh()
        QApplication.processEvents()
        row = view._rows_by_id[item.id]
        QTest.mouseClick(row.label, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertIsNotNone(row.editor)
        row.editor.setPlainText("draft")

        self.window.controls._show_controls()
        QTest.mouseClick(
            self.window.controls.button("minimize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertTrue(self.window.isMinimized())
        self.assertEqual(self.store.get(item.id).text, "original")
        self.assertEqual(view._editing_item_id, item.id)
        self.assertEqual(row.editor.text(), "draft")

        self.window.showNormal()
        QApplication.processEvents()
        self.window.controls._show_controls()
        QTest.mouseClick(
            self.window.controls.button("maximize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertTrue(self.window.isMaximized())
        self.assertTrue(row.is_editing())
        self.assertEqual(row.editor.text(), "draft")
        self.assertEqual(self.store.get(item.id).text, "original")

        self.window.controls._show_controls()
        QTest.mouseClick(
            self.window.controls.button("maximize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertFalse(self.window.isMaximized())
        self.assertTrue(row.is_editing())
        view.prepare_for_close()
        self.assertEqual(self.store.get(item.id).text, "original")

    def test_completion_animation_survives_minimize(self) -> None:
        animated = create_main_window(
            self.store,
            animations_enabled=True,
        )
        animated.show()
        item = self.store.add("animated")
        view = animated.content_widget()
        view.refresh()
        QApplication.processEvents()
        row = view._rows_by_id[item.id]

        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(30)
        animated.controls._show_controls()
        QTest.mouseClick(
            animated.controls.button("minimize"),
            Qt.MouseButton.LeftButton,
        )
        QTest.qWait(800)
        self.assertTrue(animated.isMinimized())
        self.assertTrue(self.store.get(item.id).completed)
        self.assertFalse(view.row_animation_active)

        animated.showNormal()
        QApplication.processEvents()
        self.assertFalse(animated.isMinimized())
        self.assertTrue(self.store.get(item.id).completed)
        animated.close()
        animated.deleteLater()
        QApplication.processEvents()

    def test_close_during_completion_animation_settles(self) -> None:
        animated = create_main_window(
            self.store,
            animations_enabled=True,
        )
        animated.show()
        item = self.store.add("animated close")
        view = animated.content_widget()
        view.refresh()
        QApplication.processEvents()
        row = view._rows_by_id[item.id]

        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(30)
        self.assertTrue(view.row_animation_active)
        animated.controls._show_controls()
        QTest.mouseClick(
            animated.controls.button("close"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertFalse(animated.isVisible())
        self.assertTrue(self.store.get(item.id).completed)
        self.assertFalse(view.row_animation_active)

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
