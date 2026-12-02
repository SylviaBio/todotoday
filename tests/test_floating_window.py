import gc
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent, QShortcut
from PySide6.QtWidgets import QApplication, QWidget

from todotoday.app import install_shortcuts
from todotoday.ui.floating_window import FloatingWindow


_APP = QApplication.instance() or QApplication([])


class _ManualMoveWindow(FloatingWindow):
    """强制覆盖原生移动不可用的分支。"""

    def start_window_move(self) -> bool:
        return False


def _send_mouse_global(
    widget: QWidget,
    event_type: QEvent.Type,
    global_pos: QPoint,
    *,
    buttons: Qt.MouseButton,
    button: Qt.MouseButton = Qt.MouseButton.NoButton,
) -> None:
    local_pos = widget.mapFromGlobal(global_pos)
    event = QMouseEvent(
        event_type,
        QPointF(local_pos),
        QPointF(global_pos),
        button,
        buttons,
        Qt.KeyboardModifier.NoModifier,
    )
    QApplication.sendEvent(widget, event)


def _press(widget: QWidget, global_pos: QPoint) -> None:
    _send_mouse_global(
        widget,
        QEvent.Type.MouseButtonPress,
        global_pos,
        buttons=Qt.MouseButton.LeftButton,
        button=Qt.MouseButton.LeftButton,
    )


def _move(widget: QWidget, global_pos: QPoint) -> None:
    _send_mouse_global(
        widget,
        QEvent.Type.MouseMove,
        global_pos,
        buttons=Qt.MouseButton.LeftButton,
    )


def _release(widget: QWidget, global_pos: QPoint) -> None:
    _send_mouse_global(
        widget,
        QEvent.Type.MouseButtonRelease,
        global_pos,
        buttons=Qt.MouseButton.NoButton,
        button=Qt.MouseButton.LeftButton,
    )


class FloatingWindowTest(unittest.TestCase):
    def setUp(self) -> None:
        self.window = _ManualMoveWindow()
        self.window.resize(320, 420)
        self.window.setMinimumSize(240, 200)
        self.window.move(100, 100)
        self.window.show()
        QApplication.processEvents()

    def tearDown(self) -> None:
        self.window.hide()
        self.window.deleteLater()
        QApplication.processEvents()

    def test_flags_and_initial_limits(self) -> None:
        flags = self.window.windowFlags()
        self.assertTrue(flags & Qt.WindowType.FramelessWindowHint)
        self.assertTrue(flags & Qt.WindowType.WindowStaysOnTopHint)
        self.assertEqual(self.window.size(), QSize(320, 420))
        self.assertEqual(self.window.minimumSize(), QSize(240, 200))

    def test_edge_hit_regions(self) -> None:
        width, height = self.window.width(), self.window.height()
        cases = {
            QPoint(0, 0): Qt.Edge.LeftEdge | Qt.Edge.TopEdge,
            QPoint(width - 1, height - 1): Qt.Edge.RightEdge | Qt.Edge.BottomEdge,
            QPoint(width // 2, 0): Qt.Edge.TopEdge,
            QPoint(width - 1, height // 2): Qt.Edge.RightEdge,
            QPoint(width // 2, height // 2): Qt.Edge(0),
            QPoint(self.window.EDGE_MARGIN, height // 2): Qt.Edge(0),
        }
        for pos, expected in cases.items():
            with self.subTest(pos=pos):
                self.assertEqual(self.window._edges_at(pos), expected)

    def test_resize_helper_clamps_to_minimum(self) -> None:
        start = QRect(100, 100, 320, 420)
        result = FloatingWindow._resized_geometry(
            start,
            QPoint(1000, 1000),
            Qt.Edge.LeftEdge | Qt.Edge.TopEdge,
            QSize(240, 200),
        )
        self.assertEqual(result, QRect(180, 320, 240, 200))

    def test_manual_resize_bottom_right(self) -> None:
        start = self.window.geometry()
        press_global = self.window.mapToGlobal(
            QPoint(self.window.width() - 1, self.window.height() - 1)
        )
        _press(self.window, press_global)
        _move(self.window, press_global + QPoint(40, 30))
        _release(self.window, press_global + QPoint(40, 30))
        QApplication.processEvents()
        self.assertEqual(
            self.window.geometry(),
            QRect(start.topLeft(), QSize(start.width() + 40, start.height() + 30)),
        )

    def test_manual_resize_respects_minimum(self) -> None:
        start = self.window.geometry()
        press_global = self.window.mapToGlobal(
            QPoint(self.window.width() - 1, self.window.height() - 1)
        )
        _press(self.window, press_global)
        _move(self.window, press_global - QPoint(1000, 1000))
        _release(self.window, press_global - QPoint(1000, 1000))
        QApplication.processEvents()
        self.assertEqual(self.window.size(), QSize(240, 200))
        self.assertEqual(self.window.geometry().topLeft(), start.topLeft())

    def test_manual_resize_left_top_moves_origin(self) -> None:
        start = self.window.geometry()
        press_global = self.window.mapToGlobal(QPoint(0, 0))
        _press(self.window, press_global)
        _move(self.window, press_global + QPoint(50, 40))
        _release(self.window, press_global + QPoint(50, 40))
        QApplication.processEvents()
        self.assertEqual(
            self.window.geometry(),
            QRect(
                start.x() + 50,
                start.y() + 40,
                start.width() - 50,
                start.height() - 40,
            ),
        )

    def test_manual_drag_fallback(self) -> None:
        start = self.window.geometry()
        press_global = self.window.mapToGlobal(QPoint(160, 210))
        _press(self.window, press_global)
        _move(self.window, press_global + QPoint(60, 40))
        _release(self.window, press_global + QPoint(60, 40))
        QApplication.processEvents()
        self.assertEqual(self.window.geometry(), start.translated(60, 40))

    def test_content_is_inside_resize_margins(self) -> None:
        content = QWidget()
        self.window.set_content_widget(content)
        QApplication.processEvents()
        self.assertIs(self.window.content_widget(), content)
        geometry = content.geometry()
        self.assertEqual(geometry.topLeft(), QPoint(9, 9))
        self.assertEqual(geometry.size(), QSize(320 - 18, 420 - 18))
        self.assertGreaterEqual(geometry.left(), self.window.EDGE_MARGIN + 1)

    def test_removing_content(self) -> None:
        content = QWidget()
        self.window.set_content_widget(content)
        self.window.set_content_widget(None)
        self.assertIsNone(self.window.content_widget())

    def test_only_quit_shortcut_is_explicit_and_persists(self) -> None:
        install_shortcuts(_APP, self.window)
        gc.collect()
        shortcuts = self.window.findChildren(QShortcut)
        keys = {shortcut.key().toString() for shortcut in shortcuts}
        self.assertIn("Ctrl+Q", keys)
        self.assertNotIn("Esc", keys)


if __name__ == "__main__":
    unittest.main()
