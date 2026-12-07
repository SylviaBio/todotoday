import gc
import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QPointF, QRect, QSize, Qt
from PySide6.QtGui import QMouseEvent, QShortcut
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QWidget

from todotoday.app import install_shortcuts
from todotoday.ui import theme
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
        self.window.setMinimumSize(280, 280)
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
        self.assertEqual(self.window.minimumSize(), QSize(280, 280))
        self.assertEqual(
            flags & Qt.WindowType.WindowType_Mask,
            Qt.WindowType.Window,
        )
        self.assertTrue(
            self.window.testAttribute(
                Qt.WidgetAttribute.WA_TranslucentBackground
            )
        )

    def test_gradient_keeps_fixed_top_band_and_stops(self) -> None:
        stops = self.window._background_gradient().stops()
        self.assertAlmostEqual(stops[0][0], 0.0)
        self.assertAlmostEqual(stops[1][0], 120 / 420)
        self.assertAlmostEqual(stops[2][0], 0.60)
        self.assertAlmostEqual(stops[3][0], 1.0)
        self.assertEqual(
            [color.name() for _, color in stops],
            [
                theme.WINDOW_GRADIENT_TOP.name(),
                theme.WINDOW_GRADIENT_TOP_FIXED.name(),
                theme.WINDOW_GRADIENT_MIDDLE.name(),
                theme.WINDOW_GRADIENT_BOTTOM.name(),
            ],
        )

        short_stops = FloatingWindow._gradient_stops(200)
        self.assertAlmostEqual(short_stops[1][0], 0.59)

    def test_round_corners_are_transparent_and_border_is_visible(self) -> None:
        image = self.window.grab().toImage()
        self.assertEqual(image.pixelColor(0, 0).alpha(), 0)
        self.assertEqual(image.pixelColor(1, 1).alpha(), 0)
        self.assertEqual(
            image.pixelColor(self.window.width() // 2, 0).name(),
            theme.WINDOW_BORDER.name(),
        )
        self.assertGreater(
            image.pixelColor(self.window.width() // 2, 1).alpha(),
            0,
        )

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
            QSize(280, 280),
        )
        self.assertEqual(result, QRect(140, 240, 280, 280))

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
        self.assertEqual(self.window.size(), QSize(280, 280))
        self.assertEqual(self.window.geometry().topLeft(), start.topLeft())

    def test_manual_resize_left_top_moves_origin(self) -> None:
        start = self.window.geometry()
        press_global = self.window.mapToGlobal(QPoint(0, 0))
        _press(self.window, press_global)
        _move(self.window, press_global + QPoint(40, 40))
        _release(self.window, press_global + QPoint(40, 40))
        QApplication.processEvents()
        self.assertEqual(
            self.window.geometry(),
            QRect(
                start.x() + 40,
                start.y() + 40,
                start.width() - 40,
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
        self.assertEqual(
            geometry.topLeft(),
            QPoint(9, self.window.CONTENT_TOP_MARGIN),
        )
        self.assertEqual(
            geometry.size(),
            QSize(
                320 - 17,
                420 - self.window.CONTENT_TOP_MARGIN - 9,
            ),
        )
        self.assertGreaterEqual(geometry.left(), self.window.EDGE_MARGIN + 1)

    def test_removing_content(self) -> None:
        content = QWidget()
        self.window.set_content_widget(content)
        self.window.set_content_widget(None)
        self.assertIsNone(self.window.content_widget())

    def test_shell_leave_hides_controls_even_without_child_leave(self) -> None:
        self.window.move(500, 500)
        QApplication.processEvents()
        controls = self.window.controls
        controls._show_controls()
        controls.finish_animations()
        self.assertEqual(controls.group_opacity(), 1.0)
        QApplication.sendEvent(self.window, QEvent(QEvent.Type.Leave))
        controls.finish_animations()
        self.assertEqual(controls.group_opacity(), 0.0)

    def test_top_edge_and_blank_band_do_not_trigger_controls(self) -> None:
        controls = self.window.controls
        controls.resize(304, 18)
        controls.set_band_geometry(
            8,
            8,
            self.window.width() - 16,
            18,
        )
        self.assertNotEqual(
            self.window._edges_at(QPoint(4, 17)),
            Qt.Edge(0),
        )
        self.assertEqual(self.window._edges_at(QPoint(160, 3)), Qt.Edge.TopEdge)
        self.assertGreater(controls.geometry().top(), 7)
        self.assertEqual(controls.geometry().left(), 8)

        blank = QPointF(160, 12)
        event = QMouseEvent(
            QEvent.Type.MouseButtonPress,
            blank,
            QPointF(self.window.mapToGlobal(QPoint(160, 17))),
            Qt.MouseButton.LeftButton,
            Qt.MouseButton.LeftButton,
            Qt.KeyboardModifier.NoModifier,
        )
        controls.mousePressEvent(event)
        self.assertFalse(event.isAccepted())

        self.window._manual_drag = False
        _press(
            self.window,
            QPoint(
                self.window.x() + 160,
                self.window.y() + 17,
            ),
        )
        self.assertTrue(self.window._manual_drag)
        _release(
            self.window,
            QPoint(
                self.window.x() + 160,
                self.window.y() + 17,
            ),
        )

    def test_button_click_does_not_start_drag_or_resize(self) -> None:
        controls = self.window.controls
        controls._show_controls()
        closed = []
        self.window.closing.connect(lambda: closed.append(True))
        QTest.mouseClick(
            controls.button("close"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertEqual(closed, [True])
        self.assertFalse(self.window._manual_drag)
        self.assertFalse(self.window._manual_resize)

    def test_maximize_uses_square_corners_and_disables_resize_and_drag(self) -> None:
        controls = self.window.controls
        controls._show_controls()
        QTest.mouseClick(
            controls.button("maximize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()

        self.assertTrue(self.window.isMaximized())
        self.assertFalse(self.window.isFullScreen())
        self.assertEqual(self.window.corner_radius, 0)
        self.assertTrue(self.window.controls.maximized)
        self.assertEqual(
            self.window.controls.button("maximize").accessibleName(),
            "还原窗口",
        )
        self.assertEqual(self.window._edges_at(QPoint(1, 1)), Qt.Edge(0))
        self.assertEqual(self.window._edges_at(QPoint(100, 100)), Qt.Edge(0))

        geometry = self.window.geometry()
        center = geometry.center()
        _press(self.window, center)
        _move(self.window, center + QPoint(40, 30))
        _release(self.window, center + QPoint(40, 30))
        QApplication.processEvents()
        self.assertEqual(self.window.geometry(), geometry)
        self.assertFalse(self.window._manual_drag)

        controls._show_controls()
        QTest.mouseClick(
            controls.button("maximize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertFalse(self.window.isMaximized())
        self.assertEqual(self.window.corner_radius, theme.WINDOW_RADIUS)
        self.assertFalse(self.window.controls.maximized)
        self.assertNotEqual(self.window._edges_at(QPoint(1, 1)), Qt.Edge(0))

    def test_maximize_restores_normal_geometry_and_flags(self) -> None:
        start = self.window.geometry()
        flags = self.window.windowFlags()
        self.window.toggle_maximized()
        QApplication.processEvents()
        self.assertTrue(self.window.isMaximized())
        self.assertEqual(
            self.window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint,
            flags & Qt.WindowType.WindowStaysOnTopHint,
        )

        self.window.toggle_maximized()
        QApplication.processEvents()
        self.assertFalse(self.window.isMaximized())
        self.assertEqual(self.window.geometry(), start)
        self.assertEqual(
            self.window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint,
            flags & Qt.WindowType.WindowStaysOnTopHint,
        )

    def test_control_buttons_minimize_and_close(self) -> None:
        controls = self.window.controls
        controls._show_controls()
        QTest.mouseClick(
            controls.button("minimize"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertTrue(self.window.isMinimized())

        self.window.showNormal()
        QApplication.processEvents()
        self.assertFalse(self.window.isMinimized())

        closed = []
        self.window.closing.connect(lambda: closed.append(True))
        controls._show_controls()
        QTest.mouseClick(
            controls.button("close"),
            Qt.MouseButton.LeftButton,
        )
        QApplication.processEvents()
        self.assertEqual(closed, [True])
        self.assertFalse(self.window.isVisible())

    def test_only_quit_shortcut_is_explicit_and_persists(self) -> None:
        install_shortcuts(_APP, self.window)
        gc.collect()
        shortcuts = self.window.findChildren(QShortcut)
        keys = {shortcut.key().toString() for shortcut in shortcuts}
        self.assertIn("Ctrl+Q", keys)
        self.assertNotIn("Esc", keys)


if __name__ == "__main__":
    unittest.main()
