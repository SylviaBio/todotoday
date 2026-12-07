import ctypes
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSize
from PySide6.QtGui import QIcon, QImage, QPixmap
from PySide6.QtWidgets import QApplication

from todotoday import app_icons
from todotoday.app import (
    configure_application,
    configure_windows_app_id,
    create_main_window,
)
from todotoday.data import TodoStore

_APP = QApplication.instance() or QApplication([])
_ASSET_ROOT = Path(app_icons.__file__).resolve().parent / "assets" / "icons"


def _image_bytes(image: QImage) -> bytes:
    converted = image.convertToFormat(QImage.Format.Format_RGBA8888)
    return converted.constBits().tobytes()


def _icon_pixels(icon: QIcon, size: int) -> bytes:
    return _image_bytes(icon.pixmap(QSize(size, size)).toImage())


def _file_pixels(path: Path) -> bytes:
    return _image_bytes(QPixmap(str(path)).toImage())


class AssetRootTest(unittest.TestCase):
    def test_development_root_is_package_assets(self) -> None:
        self.assertEqual(app_icons.asset_root(), _ASSET_ROOT)
        self.assertTrue(app_icons.asset_root().is_dir())

    def test_frozen_root_uses_meipass(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            with (
                mock.patch.object(sys, "frozen", True, create=True),
                mock.patch.object(sys, "_MEIPASS", tmp, create=True),
            ):
                self.assertEqual(
                    app_icons.asset_root(),
                    Path(tmp) / "todotoday" / "assets" / "icons",
                )


class BuildIconTest(unittest.TestCase):
    def test_app_icon_uses_24_to_1024(self) -> None:
        icon = app_icons.build_app_icon()
        sizes = {size.width() for size in icon.availableSizes()}
        self.assertEqual(sizes, set(app_icons.APP_ICON_SIZES))
        self.assertNotIn(16, sizes)

    def test_small_icon_uses_only_16_and_20(self) -> None:
        icon = app_icons.build_small_icon()
        sizes = {size.width() for size in icon.availableSizes()}
        self.assertEqual(sizes, {16, 20})

    def test_window_icon_combines_small_and_app_sizes(self) -> None:
        icon = app_icons.build_window_icon()
        sizes = {size.width() for size in icon.availableSizes()}
        self.assertEqual(
            sizes,
            {16, 20, 24, 32, 48, 64, 128, 256, 512, 1024},
        )

    def test_small_slots_use_tray_art(self) -> None:
        icon = app_icons.build_window_icon()
        self.assertEqual(
            _icon_pixels(icon, 16),
            _file_pixels(_ASSET_ROOT / "tray" / "tray-color-16.png"),
        )
        self.assertEqual(
            _icon_pixels(icon, 20),
            _file_pixels(_ASSET_ROOT / "tray" / "tray-color-20.png"),
        )

    def test_24_and_32_slots_use_app_art(self) -> None:
        icon = app_icons.build_window_icon()
        self.assertEqual(
            _icon_pixels(icon, 24),
            _file_pixels(_ASSET_ROOT / "app" / "png" / "todotoday-icon-24.png"),
        )
        self.assertEqual(
            _icon_pixels(icon, 32),
            _file_pixels(_ASSET_ROOT / "app" / "png" / "todotoday-icon-32.png"),
        )

    def test_missing_root_returns_null_icon(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            icon = app_icons.build_window_icon(Path(tmp) / "missing")
        self.assertTrue(icon.isNull())

    def test_corrupt_png_is_skipped_without_failing(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tray").mkdir(parents=True)
            (root / "app" / "png").mkdir(parents=True)
            (root / "tray" / "tray-color-16.png").write_bytes(
                (_ASSET_ROOT / "tray" / "tray-color-16.png").read_bytes()
            )
            (root / "tray" / "tray-color-20.png").write_bytes(b"not a png")
            for size in app_icons.APP_ICON_SIZES:
                (root / "app" / "png" / f"todotoday-icon-{size}.png").write_bytes(
                    b"not a png"
                )
            icon = app_icons.build_window_icon(root)
        self.assertEqual(
            {size.width() for size in icon.availableSizes()},
            {16},
        )

    def test_all_corrupt_returns_null_icon(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "tray").mkdir(parents=True)
            (root / "app" / "png").mkdir(parents=True)
            for size in app_icons.SMALL_ICON_SIZES:
                (root / "tray" / f"tray-color-{size}.png").write_bytes(b"bad")
            for size in app_icons.APP_ICON_SIZES:
                (root / "app" / "png" / f"todotoday-icon-{size}.png").write_bytes(b"bad")
            icon = app_icons.build_window_icon(root)
        self.assertTrue(icon.isNull())


class AppWiringTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.store = TodoStore(Path(self._tmp.name) / "todos.json")

    def test_configure_application_sets_name_and_icon(self) -> None:
        icon = configure_application(_APP)
        self.assertFalse(icon.isNull())
        self.assertEqual(_APP.applicationName(), "TodoToday")
        self.assertFalse(_APP.windowIcon().isNull())

    def test_configure_application_sets_linux_desktop_file(self) -> None:
        with mock.patch.object(sys, "platform", "linux"):
            configure_application(_APP)
        self.assertEqual(_APP.desktopFileName(), "todotoday")

    def test_create_main_window_sets_window_icon(self) -> None:
        window = create_main_window(self.store, animations_enabled=False)
        self.addCleanup(window.deleteLater)
        self.assertFalse(window.windowIcon().isNull())
        window.close()

    def test_create_main_window_survives_missing_icons(self) -> None:
        previous = _APP.windowIcon()
        _APP.setWindowIcon(QIcon())
        self.addCleanup(_APP.setWindowIcon, previous)
        with mock.patch("todotoday.app.build_window_icon", return_value=QIcon()):
            window = create_main_window(self.store, animations_enabled=False)
        self.addCleanup(window.deleteLater)
        self.assertTrue(window.windowIcon().isNull())
        window.close()

    def test_windows_app_id_is_set_on_windows(self) -> None:
        windll = mock.MagicMock()
        with (
            mock.patch.object(sys, "platform", "win32"),
            mock.patch.object(ctypes, "windll", windll, create=True),
        ):
            self.assertTrue(configure_windows_app_id())
        setter = windll.shell32.SetCurrentProcessExplicitAppUserModelID
        setter.assert_called_once_with("com.sylviabio.todotoday")

    def test_windows_app_id_is_skipped_elsewhere(self) -> None:
        windll = mock.MagicMock()
        with (
            mock.patch.object(sys, "platform", "darwin"),
            mock.patch.object(ctypes, "windll", windll, create=True),
        ):
            self.assertFalse(configure_windows_app_id())
        windll.shell32.SetCurrentProcessExplicitAppUserModelID.assert_not_called()

    def test_injected_icon_is_reused(self) -> None:
        icon = app_icons.build_window_icon()
        window = create_main_window(
            self.store,
            animations_enabled=False,
            window_icon=icon,
        )
        self.addCleanup(window.deleteLater)
        self.assertEqual(window.windowIcon().cacheKey(), icon.cacheKey())
        window.close()


if __name__ == "__main__":
    unittest.main()
