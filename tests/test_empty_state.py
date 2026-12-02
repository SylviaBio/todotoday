import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPointF, QSize, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtWidgets import QApplication, QSizePolicy

from todotoday.ui import theme
from todotoday.ui.empty_state import EmptyStateWidget

_APP = QApplication.instance() or QApplication([])


class EmptyStateWidgetTest(unittest.TestCase):
    def test_expanding_size_policy(self) -> None:
        widget = EmptyStateWidget()
        self.assertEqual(
            widget.sizePolicy().horizontalPolicy(),
            QSizePolicy.Policy.Expanding,
        )
        self.assertEqual(
            widget.sizePolicy().verticalPolicy(),
            QSizePolicy.Policy.Expanding,
        )

    def test_line_spacing_and_alignment_follow_theme(self) -> None:
        widget = EmptyStateWidget()
        self.assertEqual(widget.LINE_SPACING, 40)
        self.assertEqual(widget.LINE_SPACING, theme.EMPTY_LINE_SPACING)
        self.assertEqual(widget.HORIZONTAL_MARGIN, 0)
        self.assertEqual(widget.LINE_COLOR.alpha(), 46)
        self.assertEqual(widget.LINE_COLOR.name(), theme.EMPTY_LINE.name())

    def test_size_hint_and_resize(self) -> None:
        widget = EmptyStateWidget()
        self.assertGreater(widget.sizeHint().height(), 0)
        widget.resize(240, 300)
        self.assertEqual(widget.size(), QSize(240, 300))

    def test_paints_at_various_sizes(self) -> None:
        widget = EmptyStateWidget()
        widget.resize(240, 300)
        widget.show()
        QApplication.processEvents()
        self.assertFalse(widget.grab().isNull())
        widget.resize(40, 40)
        QApplication.processEvents()
        self.assertFalse(widget.grab().isNull())
        widget.close()

    def test_left_press_is_ignored_for_window_drag(self) -> None:
        widget = EmptyStateWidget()
        event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            QPointF(10, 10),
            QPointF(10, 10),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        QApplication.sendEvent(widget, event)
        self.assertFalse(event.isAccepted())


if __name__ == "__main__":
    unittest.main()
