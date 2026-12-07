import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.todo_view import TodoView

_APP = QApplication.instance() or QApplication([])


class ClearTooltipTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = TodoStore(Path(self._tmp.name) / "todos.json")
        self.store.add("one")
        self.view = TodoView(self.store, animations_enabled=False)
        self.view.resize(320, 420)
        self.view.show()
        QApplication.processEvents()

    def tearDown(self) -> None:
        self.view.close()
        self.view.deleteLater()
        QApplication.processEvents()

    def _show_tooltip(self) -> None:
        self.view._clear_tip_timer.setInterval(0)
        QApplication.sendEvent(
            self.view.clear_button,
            QEvent(QEvent.Type.Enter),
        )
        QTest.qWait(20)

    def test_hover_waits_for_delay_then_shows_and_leave_hides(self) -> None:
        tip = self.view.clear_tooltip
        button = self.view.clear_button
        self.assertEqual(
            self.view._clear_tip_timer.interval(),
            theme.TOOLTIP_DELAY_MS,
        )
        self.assertTrue(self.view._clear_tip_timer.isSingleShot())
        self.assertFalse(tip.isVisible())

        QApplication.sendEvent(button, QEvent(QEvent.Type.Enter))
        self.assertFalse(tip.isVisible())
        QTest.qWait(theme.TOOLTIP_DELAY_MS + 60)
        self.assertTrue(tip.isVisible())
        self.assertFalse(self.view._clear_tip_timer.isActive())

        QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
        QApplication.processEvents()
        self.assertFalse(tip.isVisible())

    def test_tooltip_is_below_button_right_aligned_and_follows_resize(self) -> None:
        self._show_tooltip()
        tip = self.view.clear_tooltip
        button = self.view.clear_button
        self.assertTrue(tip.isVisible())

        bottom = button.mapTo(
            self.view,
            QPoint(0, button.height()),
        ).y()
        self.assertEqual(tip.y(), bottom + theme.TOOLTIP_OFFSET)
        self.assertEqual(
            tip.geometry().right() + 1,
            button.mapTo(
                self.view,
                QPoint(button.width(), 0),
            ).x(),
        )
        self.assertTrue(self.view.rect().contains(tip.geometry()))

        self.view.resize(280, 280)
        QApplication.processEvents()
        self.assertTrue(tip.isVisible())
        self.assertEqual(
            tip.geometry().right() + 1,
            button.mapTo(
                self.view,
                QPoint(button.width(), 0),
            ).x(),
        )
        self.assertTrue(self.view.rect().contains(tip.geometry()))

    def test_disabled_clear_button_never_shows_tooltip(self) -> None:
        self.store.clear()
        self.view.refresh()
        QApplication.processEvents()
        button = self.view.clear_button
        self.assertFalse(button.isEnabled())

        self.view._clear_tip_timer.setInterval(0)
        QApplication.sendEvent(button, QEvent(QEvent.Type.Enter))
        QTest.qWait(20)
        self.assertFalse(self.view.clear_tooltip.isVisible())
        self.assertFalse(self.view._clear_tip_timer.isActive())

    def test_clicking_clear_button_hides_tooltip_immediately(self) -> None:
        self._show_tooltip()
        self.assertTrue(self.view.clear_tooltip.isVisible())
        QTest.mouseClick(self.view.clear_button, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        self.assertFalse(self.view.clear_tooltip.isVisible())
        self.assertEqual(self.store.items(), [])

    def test_overlays_are_created_only_on_demand(self) -> None:
        self.assertIsNone(self.view._clear_tip)
        self.assertIsNone(self.view._clear_notice)

        self.view._hide_clear_tip(animated=False)
        self.view._hide_clear_notice(animated=False)
        self.view._position_clear_tip()
        self.view._position_clear_notice()
        self.view.finish_animations()
        self.view.resize(300, 400)
        QApplication.processEvents()
        self.assertIsNone(self.view._clear_tip)
        self.assertIsNone(self.view._clear_notice)

        self.assertIsNotNone(self.view.clear_tooltip)
        self.assertIsNotNone(self.view.clear_notice)

    def test_hover_tip_uses_designed_text_and_font(self) -> None:
        tip = self.view.clear_tooltip
        self.assertEqual(tip.TEXT, "清空全部")
        self.assertEqual(tip.font().pixelSize(), theme.FONT_SIZE_TOOLTIP)
        self.assertGreater(tip.width(), tip.fontMetrics().horizontalAdvance(tip.TEXT))
        self.assertFalse(tip.grab().isNull())




class ClearNoticeTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = TodoStore(Path(self._tmp.name) / "todos.json")
        self.first = self.store.add("first")
        self.second = self.store.add("second")
        self.view = TodoView(self.store, animations_enabled=False)
        self.view.resize(320, 420)
        self.view.show()
        QApplication.processEvents()

    def tearDown(self) -> None:
        self.view.close()
        self.view.deleteLater()
        QApplication.processEvents()

    def _clear_all(self) -> None:
        QTest.mouseClick(self.view.clear_button, Qt.MouseButton.LeftButton)
        QTest.qWait(20)

    def test_clear_shows_styled_notice_above_input(self) -> None:
        notice = self.view.clear_notice
        self.assertFalse(notice.isVisible())
        self._clear_all()
        self.assertTrue(notice.isVisible())

        input_geometry = self.view.input.geometry()
        self.assertLess(notice.width(), input_geometry.width())
        self.assertEqual(notice.width(), notice.sizeHint().width())
        self.assertEqual(
            notice.x(),
            input_geometry.x()
            + (input_geometry.width() - notice.width()) // 2,
        )
        self.assertEqual(
            input_geometry.y() - (notice.y() + notice.height()),
            theme.NOTICE_GAP,
        )
        self.assertTrue(self.view.rect().contains(notice.geometry()))

        self.assertEqual(notice.text_label.text(), "已清空")
        self.assertEqual(notice.text_label.font().pixelSize(), 14)
        self.assertEqual(
            notice.text_label.color().name(),
            theme.TEXT_WHITE.name(),
        )
        self.assertEqual(notice.undo_button.text(), "撤销")
        self.assertEqual(notice.undo_button.font().pixelSize(), 14)
        self.assertEqual(
            notice.undo_button.font().weight(),
            theme.FONT_WEIGHT_MEDIUM,
        )
        self.assertEqual(
            notice.undo_button.focusPolicy(),
            Qt.FocusPolicy.NoFocus,
        )
        self.assertEqual(
            self.view._clear_notice_timer.interval(),
            theme.NOTICE_LIFETIME_MS,
        )
        self.assertTrue(self.view._clear_notice_timer.isSingleShot())
        self.assertTrue(self.view._clear_notice_timer.isActive())

    def test_undo_button_restores_items_and_hides_notice(self) -> None:
        expected = self.store.items()
        self._clear_all()
        notice = self.view.clear_notice

        QTest.mouseClick(notice.undo_button, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertFalse(notice.isVisible())
        self.assertEqual(self.store.items(), expected)
        self.assertTrue(self.view.history.can_redo)

    def test_undo_hides_notice_immediately(self) -> None:
        expected = self.store.items()
        self._clear_all()
        notice = self.view.clear_notice
        self.assertTrue(notice.isVisible())

        self.assertTrue(self.view.undo())
        self.assertFalse(notice.isVisible())
        self.assertEqual(self.store.items(), expected)

    def test_timeout_hides_notice_but_keeps_undo_history(self) -> None:
        expected = self.store.items()
        self._clear_all()
        notice = self.view.clear_notice

        self.view._clear_notice_timer.setInterval(0)
        self.view._clear_notice_timer.start()
        QTest.qWait(20)
        self.assertFalse(notice.isVisible())
        self.assertTrue(self.view.history.can_undo)

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.items(), expected)

    def test_new_add_hides_notice(self) -> None:
        self._clear_all()
        notice = self.view.clear_notice
        self.assertTrue(notice.isVisible())

        self.view.input.setText("new")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.assertFalse(notice.isVisible())
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["new"],
        )

    def test_notice_repositions_at_minimum_with_four_line_input(self) -> None:
        self.view.resize(280, 280)
        self.view.input.setText(
            "\n".join(f"line {index}" for index in range(10))
        )
        QTest.qWait(30)
        self.assertEqual(self.view.input.height(), 114)

        self._clear_all()
        notice = self.view.clear_notice
        input_geometry = self.view.input.geometry()
        self.assertTrue(notice.isVisible())
        self.assertLess(notice.width(), input_geometry.width())
        self.assertEqual(
            notice.x(),
            input_geometry.x()
            + (input_geometry.width() - notice.width()) // 2,
        )
        self.assertEqual(
            input_geometry.y() - (notice.y() + notice.height()),
            theme.NOTICE_GAP,
        )
        self.assertTrue(self.view.rect().contains(notice.geometry()))

        self.view.resize(320, 420)
        QApplication.processEvents()
        resized_input = self.view.input.geometry()
        self.assertEqual(
            notice.x(),
            resized_input.x()
            + (resized_input.width() - notice.width()) // 2,
        )
        self.assertTrue(self.view.rect().contains(notice.geometry()))


if __name__ == "__main__":
    unittest.main()
