"""M8 独立验收测试：视觉规范锁定、像素级绘制验证与交叉破坏补充用例。

依据 docs/m8-window-controls.md 第 2/5/7 节设计，与开发测试
（test_window_controls.py / test_floating_window.py / test_app_integration.py）
互补，不修改开发测试。全部在 offscreen 平台运行。
"""

import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QPoint, QSize, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from todotoday.app import create_main_window
from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.floating_window import FloatingWindow
from todotoday.ui.window_controls import (
    WindowControls,
    detect_platform,
    normalize_platform,
)

_APP = QApplication.instance() or QApplication([])

BAND_WIDTH = 304  # 320 宽窗口下悬停带宽度


def _diff_pixels(before, after) -> int:
    count = 0
    width = min(before.width(), after.width())
    height = min(before.height(), after.height())
    for x in range(width):
        for y in range(height):
            if before.pixelColor(x, y) != after.pixelColor(x, y):
                count += 1
    return count


class WindowControlsSpecTest(unittest.TestCase):
    """视觉规范常量与平台归一化（docs/m8-window-controls.md 第 2 节）。"""

    def test_window_control_theme_constants_match_spec(self) -> None:
        cases = {
            "WINDOW_CONTROLS_TOP": (theme.WINDOW_CONTROLS_TOP, 8),
            "WINDOW_CONTROLS_HEIGHT": (theme.WINDOW_CONTROLS_HEIGHT, 18),
            "WINDOW_CONTROLS_SIDE_INSET": (theme.WINDOW_CONTROLS_SIDE_INSET, 8),
            "WINDOW_CONTENT_TOP_MARGIN": (theme.WINDOW_CONTENT_TOP_MARGIN, 26),
            "MAC_TRAFFIC_LIGHT_SIZE": (theme.MAC_TRAFFIC_LIGHT_SIZE, 12),
            "MAC_CONTROL_HIT": (theme.MAC_CONTROL_HIT, 18),
            "MAC_CONTROL_GAP": (theme.MAC_CONTROL_GAP, 6),
            "MAC_GROUP_LEFT_INSET": (theme.MAC_GROUP_LEFT_INSET, 4),
            "WINDOWS_CONTROL_WIDTH": (theme.WINDOWS_CONTROL_WIDTH, 30),
            "WINDOWS_CONTROL_HEIGHT": (theme.WINDOWS_CONTROL_HEIGHT, 18),
            "WINDOWS_GROUP_RIGHT_INSET": (theme.WINDOWS_GROUP_RIGHT_INSET, 12),
            "WINDOW_CONTROL_FADE_IN_MS": (theme.WINDOW_CONTROL_FADE_IN_MS, 200),
            "WINDOW_CONTROL_FADE_OUT_MS": (theme.WINDOW_CONTROL_FADE_OUT_MS, 140),
            "WINDOW_CONTROL_ACTIVE_MS": (theme.WINDOW_CONTROL_ACTIVE_MS, 120),
        }
        for name, (actual, expected) in cases.items():
            with self.subTest(name=name):
                self.assertEqual(actual, expected, name)

        color_cases = {
            "TRAFFIC_CLOSE": (theme.TRAFFIC_CLOSE, "#F4B3B3", 255),
            "TRAFFIC_MINIMIZE": (theme.TRAFFIC_MINIMIZE, "#F7E8AA", 255),
            "TRAFFIC_ZOOM": (theme.TRAFFIC_ZOOM, "#BDE1D5", 255),
            "WINDOW_CONTROL_SYMBOL": (theme.WINDOW_CONTROL_SYMBOL, "#2B2D4A", 178),
            "WINDOW_CONTROL_ICON": (theme.WINDOW_CONTROL_ICON, "#5A5C85", 255),
            "WINDOW_CONTROL_ICON_HOVER": (theme.WINDOW_CONTROL_ICON_HOVER, "#2B2D4A", 255),
            "WINDOW_CONTROL_HOVER_BACKGROUND": (
                theme.WINDOW_CONTROL_HOVER_BACKGROUND,
                "#2B2D4A",
                20,
            ),
            "WINDOW_CLOSE_HOVER": (theme.WINDOW_CLOSE_HOVER, "#C42B1C", 255),
        }
        for name, (actual, expected, alpha) in color_cases.items():
            with self.subTest(name=name):
                self.assertEqual(actual.name(QColor.HexRgb).upper(), expected, name)
                self.assertEqual(actual.alpha(), alpha, name)

        self.assertAlmostEqual(
            theme.WINDOW_CONTROL_INACTIVE_OPACITY, 0.55, places=2
        )

    def test_detect_platform_and_normalize(self) -> None:
        for sys_platform, expected in (
            ("darwin", "darwin"),
            ("win32", "windows"),
            ("linux2", "linux"),
        ):
            with mock.patch(
                "todotoday.ui.window_controls.sys.platform", sys_platform
            ):
                with self.subTest(sys_platform=sys_platform):
                    self.assertEqual(detect_platform(), expected)
                    self.assertEqual(normalize_platform(None), expected)

        cases = {
            "macos": "darwin",
            "mac": "darwin",
            "Darwin": "darwin",
            "WIN32": "windows",
            "windows": "windows",
            "linux": "linux",
            "freebsd14": "linux",
        }
        for value, expected in cases.items():
            with self.subTest(value=value):
                self.assertEqual(normalize_platform(value), expected)

    def test_accessible_names_all_kinds_and_platforms(self) -> None:
        for platform in ("darwin", "windows", "linux"):
            controls = WindowControls(platform=platform, animations_enabled=False)
            self.addCleanup(controls.deleteLater)
            with self.subTest(platform=platform):
                self.assertEqual(
                    controls.button("close").accessibleName(), "关闭窗口"
                )
                self.assertEqual(
                    controls.button("minimize").accessibleName(), "最小化窗口"
                )
                maximize = controls.button("maximize")
                self.assertEqual(maximize.accessibleName(), "最大化窗口")
                controls.set_maximized(True)
                self.assertEqual(maximize.accessibleName(), "还原窗口")
                controls.set_maximized(False)
                self.assertEqual(maximize.accessibleName(), "最大化窗口")


class WindowControlsPaintTest(unittest.TestCase):
    """像素级绘制验收：三色交通灯、符号可见性、非激活变淡、关闭红悬停。"""

    def _controls(self, platform: str) -> WindowControls:
        controls = WindowControls(platform=platform, animations_enabled=False)
        controls.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        controls.set_band_geometry(8, 8, BAND_WIDTH, theme.WINDOW_CONTROLS_HEIGHT)
        controls.show()
        QApplication.processEvents()
        self.addCleanup(controls.deleteLater)
        QApplication.processEvents()
        return controls

    def _force_no_hover(self, controls: WindowControls) -> None:
        # 排除物理光标触发 enterEvent 的干扰，强制确定态。
        controls._hide_controls()
        controls._apply_opacity(1.0)
        QApplication.processEvents()

    def _force_hover(self, controls: WindowControls) -> None:
        controls._show_controls()
        controls.finish_animations()
        QApplication.processEvents()

    def assertColorClose(
        self, actual: QColor, expected_hex: str, tol: int = 6
    ) -> None:
        expected = QColor(expected_hex)
        for label, a, b in (
            ("red", actual.red(), expected.red()),
            ("green", actual.green(), expected.green()),
            ("blue", actual.blue(), expected.blue()),
        ):
            self.assertLessEqual(abs(a - b), tol, label)

    def test_macos_traffic_light_colors_and_symbols(self) -> None:
        controls = self._controls("darwin")
        self._force_no_hover(controls)
        image = controls.grab().toImage()

        # 无组悬停：只有圆点颜色，内部符号不可见（规范 2.2）。
        centers = {"close": (13, 9), "minimize": (37, 9), "maximize": (61, 9)}
        expected = {
            "close": theme.TRAFFIC_CLOSE,
            "minimize": theme.TRAFFIC_MINIMIZE,
            "maximize": theme.TRAFFIC_ZOOM,
        }
        for kind, (x, y) in centers.items():
            pixel = image.pixelColor(x, y)
            with self.subTest(kind=kind):
                self.assertAlmostEqual(pixel.alphaF(), 1.0, places=2)
                self.assertColorClose(pixel, expected[kind].name(QColor.HexRgb))

        # 组悬停：关闭中心出现深色 ×；缩放三角形区域被加深。
        self._force_hover(controls)
        image = controls.grab().toImage()
        hover_close = image.pixelColor(13, 9)
        self.assertLess(hover_close.red(), 200, "关闭符号应在组悬停时可见")
        self.assertColorClose(
            hover_close, theme.WINDOW_CONTROL_SYMBOL.name(QColor.HexRgb), tol=60
        )
        zoom_triangle = image.pixelColor(59, 7)
        self.assertLess(zoom_triangle.red(), 200, "缩放三角形应在组悬停时可见")

        # 最大化/还原图标即时切换（规范 2.4）。
        maximize_image = controls.button("maximize").grab().toImage()
        controls.set_maximized(True)
        QApplication.processEvents()
        restore_image = controls.button("maximize").grab().toImage()
        self.assertGreater(_diff_pixels(maximize_image, restore_image), 0)

    def test_macos_inactive_group_alpha_matches_spec(self) -> None:
        controls = self._controls("darwin")
        self._force_hover(controls)
        # 圆点上部 (13,5) 不在 × 符号笔画上，反映纯圆点透明度。
        active = controls.grab().toImage().pixelColor(13, 5)
        self.assertAlmostEqual(active.alphaF(), 1.0, places=1)

        controls.set_window_active(False)
        controls.finish_animations()
        QApplication.processEvents()
        inactive = controls.grab().toImage().pixelColor(13, 5)
        self.assertAlmostEqual(
            inactive.alphaF(),
            theme.WINDOW_CONTROL_INACTIVE_OPACITY,
            delta=0.02,
        )
        self.assertColorClose(inactive, "#F4B3B3", tol=8)

        controls.set_window_active(True)
        controls.finish_animations()
        QApplication.processEvents()
        restored = controls.grab().toImage().pixelColor(13, 5)
        self.assertAlmostEqual(restored.alphaF(), 1.0, places=1)

    def test_hidden_group_paints_nothing(self) -> None:
        controls = self._controls("darwin")
        self._force_no_hover(controls)
        controls._apply_opacity(0.0)
        QApplication.processEvents()
        image = controls.grab().toImage()
        for x, y in ((13, 9), (37, 9), (61, 9), (150, 9)):
            with self.subTest(point=(x, y)):
                self.assertAlmostEqual(image.pixelColor(x, y).alphaF(), 0.0)

    def test_windows_flat_button_icons_and_close_red_hover(self) -> None:
        controls = self._controls("windows")
        self._force_no_hover(controls)
        image = controls.grab().toImage()

        # 常态图标 #5A5C85；1.2px 细线跨像素边界，覆盖约 60%。
        minimize_line = image.pixelColor(217, 9)
        self.assertColorClose(minimize_line, "#5A5C85")
        self.assertAlmostEqual(minimize_line.alphaF(), 0.6, delta=0.15)
        maximize_edge = image.pixelColor(247, 5)
        self.assertColorClose(maximize_edge, "#5A5C85")
        maximize_inside = image.pixelColor(244, 9)
        self.assertAlmostEqual(maximize_inside.alphaF(), 0.0, places=2)
        close_bg = image.pixelColor(264, 2)
        self.assertAlmostEqual(close_bg.alphaF(), 0.0, places=2)

        # 关闭悬停：Windows 语义红底 + 白色图标（规范 2.3）。
        self._force_hover(controls)
        controls.button("close").set_hovered(True)
        QApplication.processEvents()
        image = controls.grab().toImage()
        hover_bg = image.pixelColor(264, 2)
        self.assertColorClose(hover_bg, "#C42B1C", tol=2)
        self.assertAlmostEqual(hover_bg.alphaF(), 1.0, places=2)
        hover_icon = image.pixelColor(277, 9)
        self.assertGreaterEqual(
            min(hover_icon.red(), hover_icon.green(), hover_icon.blue()),
            230,
            "关闭悬停图标应变白",
        )

        # 还原（双方框）与最大化（单方框）图标可区分。
        controls.button("close").set_hovered(False)
        maximize_image = controls.button("maximize").grab().toImage()
        controls.set_maximized(True)
        QApplication.processEvents()
        restore_image = controls.button("maximize").grab().toImage()
        self.assertGreater(_diff_pixels(maximize_image, restore_image), 0)


class WindowControlsGeometryTest(unittest.TestCase):
    """外壳集成下的悬停带几何：三热区互不遮挡（规范 2.1 / 3.5）。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = TodoStore(Path(self._tmp.name) / "todos.json")

    def _window(self, platform: str = "darwin") -> FloatingWindow:
        window = create_main_window(
            self.store, animations_enabled=False, platform=platform
        )
        window.show()
        QApplication.processEvents()
        self.addCleanup(self._close_window, window)
        return window

    @staticmethod
    def _close_window(window: FloatingWindow) -> None:
        window.close()
        window.deleteLater()
        QApplication.processEvents()

    def assertBandInvariants(self, window: FloatingWindow) -> None:
        band = window.controls.geometry()
        inset = theme.WINDOW_CONTROLS_SIDE_INSET
        self.assertEqual(band.top(), theme.WINDOW_CONTROLS_TOP)
        self.assertEqual(band.height(), theme.WINDOW_CONTROLS_HEIGHT)
        self.assertEqual(band.left(), inset)
        self.assertEqual(band.width(), window.width() - 2 * inset)
        self.assertEqual(band.right(), window.width() - inset - 1)
        # 顶部/左右 8px 缩放热区不被控制层覆盖。
        self.assertGreaterEqual(band.top(), FloatingWindow.EDGE_MARGIN)
        self.assertGreaterEqual(band.left(), FloatingWindow.EDGE_MARGIN)
        self.assertLessEqual(band.right(), window.width() - 1 - FloatingWindow.EDGE_MARGIN)
        for rect in window.controls.button_rects().values():
            self.assertGreaterEqual(rect.left(), 0)
            self.assertLessEqual(rect.right(), band.width() - 1)

    def test_macos_group_metrics_match_spec(self) -> None:
        window = self._window("darwin")
        self.assertEqual(window.width(), 320)
        self.assertBandInvariants(window)
        rects = window.controls.button_rects()
        close_rect = rects["close"].translated(window.controls.geometry().topLeft())
        maximize_rect = rects["maximize"].translated(
            window.controls.geometry().topLeft()
        )
        self.assertEqual(close_rect.left(), 12)
        self.assertEqual(close_rect.top(), 8)
        self.assertEqual(close_rect.size(), QSize(18, 18))
        self.assertEqual(maximize_rect.right() - close_rect.left() + 1, 66)

    def test_windows_group_metrics_match_spec(self) -> None:
        window = self._window("windows")
        self.assertBandInvariants(window)
        rects = window.controls.button_rects()
        top_left = window.controls.geometry().topLeft()
        close_rect = rects["close"].translated(top_left)
        minimize_rect = rects["minimize"].translated(top_left)
        # 整组宽 90px，距窗口右缘 20px，按钮 30×18。
        self.assertEqual(minimize_rect.left(), 210)
        self.assertEqual(close_rect.right() + 1, 300)
        self.assertEqual(
            window.width() - (close_rect.right() + 1), 20
        )
        self.assertEqual(close_rect.right() - minimize_rect.left() + 1, 90)
        for rect in rects.values():
            self.assertEqual(rect.size().width(), 30)
            self.assertEqual(rect.size().height(), 18)

    def test_band_geometry_holds_at_minimum_window(self) -> None:
        window = self._window("darwin")
        window.resize(280, 280)
        QApplication.processEvents()
        self.assertEqual(window.size(), QSize(280, 280))
        self.assertBandInvariants(window)
        rects = window.controls.button_rects()
        top_left = window.controls.geometry().topLeft()
        close_rect = rects["close"].translated(top_left)
        self.assertEqual(close_rect.left(), 12)

        window2 = self._window("windows")
        window2.resize(280, 280)
        QApplication.processEvents()
        self.assertBandInvariants(window2)
        rects = window2.controls.button_rects()
        top_left = window2.controls.geometry().topLeft()
        close_rect = rects["close"].translated(top_left)
        self.assertEqual(window2.width() - (close_rect.right() + 1), 20)


class CrossBreakingTest(unittest.TestCase):
    """交叉破坏补充用例：M8 文档第 7 节之外的真机盲区补自动化。"""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = TodoStore(Path(self._tmp.name) / "todos.json")
        self.window = create_main_window(self.store, animations_enabled=False)
        self.window.show()
        QApplication.processEvents()
        self.view = self.window.content_widget()
        self.addCleanup(self._cleanup_window)

    def _cleanup_window(self) -> None:
        self.window.close()
        self.window.deleteLater()
        QApplication.processEvents()

    def _add_via_input(self, text: str) -> None:
        self.view.input.setText(text)
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        QApplication.processEvents()

    def _show_controls(self) -> None:
        self.window.controls._show_controls()
        self.window.controls.finish_animations()
        QApplication.processEvents()

    def test_maximize_from_minimum_window_restores_everything(self) -> None:
        self.window.resize(280, 280)
        QApplication.processEvents()
        start_geometry = self.window.geometry()
        start_band = self.window.controls.geometry()

        self.window.toggle_maximized()
        QApplication.processEvents()
        self.assertTrue(self.window.isMaximized())
        self.assertEqual(self.window.corner_radius, 0)
        self.assertEqual(
            self.window._edges_at(QPoint(1, 1)), Qt.Edge(0), "最大化后应禁用缩放"
        )
        self.assertGreater(
            self.window.controls.geometry().width(), start_band.width()
        )

        self.window.toggle_maximized()
        QApplication.processEvents()
        self.assertFalse(self.window.isMaximized())
        self.assertEqual(self.window.geometry(), start_geometry)
        self.assertEqual(self.window.corner_radius, theme.WINDOW_RADIUS)
        self.assertNotEqual(
            self.window._edges_at(QPoint(1, 1)),
            Qt.Edge(0),
            "还原后应恢复边缘缩放",
        )
        self.assertEqual(self.window.controls.geometry(), start_band)

    def test_maximize_then_minimize_then_show_normal(self) -> None:
        start_geometry = self.window.geometry()
        flags = self.window.windowFlags()

        self.window.toggle_maximized()
        QApplication.processEvents()
        self.window.showMinimized()
        QApplication.processEvents()
        self.assertTrue(self.window.isMinimized())

        self.window.showNormal()
        QApplication.processEvents()
        self.assertFalse(self.window.isMinimized())
        self.assertFalse(self.window.isMaximized())
        self.assertEqual(self.window.geometry(), start_geometry)
        self.assertEqual(
            self.window.windowFlags() & Qt.WindowType.WindowStaysOnTopHint,
            flags & Qt.WindowType.WindowStaysOnTopHint,
        )
        self.assertNotEqual(self.window._edges_at(QPoint(1, 1)), Qt.Edge(0))

    def test_rapid_maximize_toggles_remain_stable(self) -> None:
        start_geometry = self.window.geometry()
        for expected_maximized in (True, False, True, False):
            self.window.toggle_maximized()
            QApplication.processEvents()
            with self.subTest(expected_maximized=expected_maximized):
                self.assertEqual(
                    self.window.isMaximized(), expected_maximized
                )
                self.assertEqual(
                    self.window.corner_radius,
                    0 if expected_maximized else theme.WINDOW_RADIUS,
                )
        self.assertEqual(self.window.geometry(), start_geometry)

    def test_close_keeps_input_text_and_list(self) -> None:
        self._add_via_input("kept item")
        self.view.input.setText("unsent draft")
        self._show_controls()
        closed = []
        self.window.closing.connect(lambda: closed.append(True))

        self.window.controls.button("close").click()
        QApplication.processEvents()

        self.assertEqual(closed, [True])
        self.assertFalse(self.window.isVisible())
        self.assertEqual(self.view.input.text(), "unsent draft")
        self.assertEqual(
            [item.text for item in self.store.items()], ["kept item"]
        )

    def test_close_with_pending_clear_notice_hides_overlays(self) -> None:
        self._add_via_input("to be cleared")
        self.view.clear_all()
        QApplication.processEvents()
        self.assertTrue(self.view.clear_notice.isVisible())

        self.window.controls._show_controls()
        self.window.controls.button("close").click()
        QApplication.processEvents()

        self.assertFalse(self.window.isVisible())
        self.assertFalse(self.view.clear_notice.isVisible())
        self.assertFalse(self.view._clear_notice_timer.isActive())
        self.assertFalse(self.view._clear_tip_timer.isActive())
        self.assertFalse(self.view._hover_timer.isActive())
        self.assertEqual(self.store.items(), [])

    def test_undo_with_visible_controls_keeps_controls_stable(self) -> None:
        self._add_via_input("first")
        self._add_via_input("second")
        self._show_controls()
        controls = self.window.controls
        band_before = controls.geometry()
        opacity_before = controls.group_opacity()

        self.assertTrue(self.view.undo())
        QApplication.processEvents()

        self.assertEqual(
            [item.text for item in self.store.items()], ["first"]
        )
        self.assertEqual(controls.geometry(), band_before)
        self.assertAlmostEqual(controls.group_opacity(), opacity_before)
        self.assertTrue(controls.isVisible())
        self.assertEqual(controls.group_opacity(), 1.0)

    def test_delete_row_while_controls_visible_keeps_band_clear(self) -> None:
        self._add_via_input("first")
        self._add_via_input("second")
        self._show_controls()
        controls = self.window.controls
        band_before = controls.geometry()
        items = self.store.items()

        self.store.delete(items[0].id)
        self.view.refresh()
        QApplication.processEvents()

        self.assertEqual(
            [item.text for item in self.store.items()], ["second"]
        )
        self.assertEqual(controls.geometry(), band_before)
        self.assertEqual(controls.group_opacity(), 1.0)
        rows = list(self.view._rows_by_id.values())
        self.assertEqual(len(rows), 1)
        # 内容行不得进入顶部悬停带（y < 26）。
        self.assertGreaterEqual(
            rows[0].mapTo(self.window, QPoint(0, 0)).y(),
            theme.WINDOW_CONTENT_TOP_MARGIN,
        )


if __name__ == "__main__":
    unittest.main()
