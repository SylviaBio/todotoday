import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect

from todotoday.ui import theme
from todotoday.ui.window_controls import WindowControls

_APP = QApplication.instance() or QApplication([])


class WindowControlsTest(unittest.TestCase):
    def _controls(self, platform="darwin", animations=False):
        controls = WindowControls(
            platform=platform,
            animations_enabled=animations,
        )
        controls.set_band_geometry(8, 8, 320 - 16, theme.WINDOW_CONTROLS_HEIGHT)
        controls.show()
        QApplication.processEvents()
        self.addCleanup(self._destroy, controls)
        return controls

    @staticmethod
    def _destroy(controls):
        controls.close()
        controls.deleteLater()
        QApplication.processEvents()

    def test_macos_layout_and_order(self) -> None:
        controls = self._controls("darwin")
        self.assertEqual(
            controls.button_order,
            ("close", "minimize", "maximize"),
        )
        rects = controls.button_rects()
        self.assertEqual([rects[kind].x() for kind in controls.button_order], [4, 28, 52])
        self.assertEqual(
            [rects[kind].width() for kind in controls.button_order],
            [18, 18, 18],
        )
        self.assertEqual(rects["close"].y(), 0)
        self.assertEqual(sum(rect.width() for rect in rects.values()), 54)

    def test_windows_layout_and_order(self) -> None:
        for platform in ("windows", "linux"):
            with self.subTest(platform=platform):
                controls = self._controls(platform)
                self.assertEqual(
                    controls.button_order,
                    ("minimize", "maximize", "close"),
                )
                rects = controls.button_rects()
                self.assertEqual(
                    [rects[kind].x() for kind in controls.button_order],
                    [202, 232, 262],
                )
                self.assertEqual(
                    [rects[kind].width() for kind in controls.button_order],
                    [30, 30, 30],
                )
                self.assertEqual(rects["close"].right() + 1, 292)

    def test_platform_normalization(self) -> None:
        self.assertEqual(self._controls("win32").platform, "windows")
        self.assertEqual(self._controls("macos").platform, "darwin")
        self.assertEqual(self._controls("linux2").platform, "linux")

    def test_controls_are_not_focusable_and_have_no_graphics_effect(self) -> None:
        controls = self._controls()
        self.assertEqual(
            [button.focusPolicy() for button in controls._buttons.values()],
            [Qt.FocusPolicy.NoFocus] * 3,
        )
        self.assertEqual(controls.findChildren(QGraphicsOpacityEffect), [])

    def test_hover_fades_group_in_and_out(self) -> None:
        controls = self._controls(animations=True)
        self.assertEqual(controls.group_opacity(), 0.0)
        controls._show_controls()
        QTest.qWait(40)
        self.assertGreater(controls.group_opacity(), 0.0)
        self.assertLess(controls.group_opacity(), 1.0)
        controls.finish_animations()
        self.assertEqual(controls.group_opacity(), 1.0)
        self.assertTrue(controls.symbols_visible())

        controls._hide_controls()
        QTest.qWait(30)
        self.assertLess(controls.group_opacity(), 1.0)
        controls.finish_animations()
        self.assertEqual(controls.group_opacity(), 0.0)
        self.assertFalse(controls.symbols_visible())

    def test_reenter_during_fade_out_restores_group(self) -> None:
        controls = self._controls(animations=True)
        controls._show_controls()
        controls.finish_animations()
        self.assertEqual(controls.group_opacity(), 1.0)
        controls._hide_controls()
        QTest.qWait(20)
        controls._show_controls()
        controls.finish_animations()
        self.assertEqual(controls.group_opacity(), 1.0)
        self.assertTrue(controls.symbols_visible())

    def test_animations_disabled_reaches_final_state_immediately(self) -> None:
        controls = self._controls(animations=False)
        controls._show_controls()
        self.assertEqual(controls.group_opacity(), 1.0)
        self.assertTrue(controls.symbols_visible())
        controls._hide_controls()
        self.assertEqual(controls.group_opacity(), 0.0)
        self.assertFalse(controls.symbols_visible())

    def test_hidden_controls_click_is_ignored(self) -> None:
        controls = self._controls(animations=False)
        clicked = []
        controls.close_requested.connect(lambda: clicked.append(True))
        close = controls.button("close")
        controls._hide_controls()

        for event_type in (
            QEvent.Type.MouseButtonPress,
            QEvent.Type.MouseButtonRelease,
        ):
            event = QMouseEvent(
                event_type,
                QPointF(9, 9),
                QPointF(9, 9),
                Qt.MouseButton.LeftButton,
                Qt.MouseButton.LeftButton,
                Qt.KeyboardModifier.NoModifier,
            )
            QApplication.sendEvent(close, event)
        self.assertEqual(clicked, [])

        controls._show_controls()
        QTest.mouseClick(close, Qt.MouseButton.LeftButton)
        self.assertEqual(clicked, [True])

    def test_buttons_emit_their_actions(self) -> None:
        controls = self._controls("windows", animations=False)
        controls._show_controls()
        actions = []
        controls.close_requested.connect(lambda: actions.append("close"))
        controls.minimize_requested.connect(lambda: actions.append("minimize"))
        controls.maximize_restore_requested.connect(
            lambda: actions.append("maximize")
        )
        for kind in ("minimize", "maximize", "close"):
            QTest.mouseClick(
                controls.button(kind),
                Qt.MouseButton.LeftButton,
            )
        self.assertEqual(actions, ["minimize", "maximize", "close"])

    def test_macos_inactive_factor(self) -> None:
        controls = self._controls("darwin", animations=False)
        controls.set_window_active(False)
        self.assertAlmostEqual(controls._active_factor, 0.55)
        controls.set_window_active(True)
        self.assertAlmostEqual(controls._active_factor, 1.0)
        windows = self._controls("windows", animations=False)
        windows.set_window_active(False)
        self.assertAlmostEqual(windows._active_factor, 1.0)

    def test_maximized_accessible_name_changes(self) -> None:
        controls = self._controls()
        maximize = controls.button("maximize")
        self.assertEqual(maximize.accessibleName(), "最大化窗口")
        controls.set_maximized(True)
        self.assertEqual(maximize.accessibleName(), "还原窗口")
        controls.set_maximized(False)
        self.assertEqual(maximize.accessibleName(), "最大化窗口")

    def test_band_geometry_keeps_buttons_inside(self) -> None:
        controls = self._controls("windows", animations=False)
        controls.set_band_geometry(8, 8, 304, 18)
        for kind, rect in controls.button_rects().items():
            self.assertGreaterEqual(rect.left(), 8, kind)
            self.assertLessEqual(rect.right(), 8 + 304, kind)
            self.assertEqual(rect.y(), 0, kind)

    def test_paint_smoke(self) -> None:
        controls = self._controls("darwin", animations=False)
        controls._show_controls()
        QApplication.processEvents()
        self.assertFalse(controls.grab().isNull())
        self.assertFalse(controls.button("close").grab().isNull())

    def test_button_hit_points_are_centered(self) -> None:
        controls = self._controls("darwin", animations=False)
        rect = controls.button_rects()["close"]
        self.assertEqual(rect.center(), QPoint(12, 8))


if __name__ == "__main__":
    unittest.main()
