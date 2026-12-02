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
        self.view = TodoView(self.store)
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
            self.view.input.geometry().right() + 1,
        )
        self.assertTrue(self.view.rect().contains(tip.geometry()))

        self.view.resize(280, 280)
        QApplication.processEvents()
        self.assertTrue(tip.isVisible())
        self.assertEqual(
            tip.geometry().right() + 1,
            self.view.input.geometry().right() + 1,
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

    def test_hover_tip_uses_designed_text_and_font(self) -> None:
        tip = self.view.clear_tooltip
        self.assertEqual(tip.TEXT, "清空全部")
        self.assertEqual(tip.font().pixelSize(), theme.FONT_SIZE_TOOLTIP)
        self.assertGreater(tip.width(), tip.fontMetrics().horizontalAdvance(tip.TEXT))
        self.assertFalse(tip.grab().isNull())


if __name__ == "__main__":
    unittest.main()
