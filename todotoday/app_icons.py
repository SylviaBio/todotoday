"""运行期应用图标定位与多尺寸 QIcon 组装。"""

from __future__ import annotations

import sys
from pathlib import Path

from PySide6.QtGui import QIcon, QPixmap

APP_ICON_SIZES = (24, 32, 48, 64, 128, 256, 512, 1024)
SMALL_ICON_SIZES = (16, 20)


def asset_root() -> Path:
    """返回图标资源根目录，兼容开发态与 PyInstaller 打包态。

    PyInstaller 在目录版和 macOS .app 中都会提供 ``sys._MEIPASS``；
    ``datas`` 的目标目录是 ``todotoday/assets/icons``。
    """
    if getattr(sys, "frozen", False) and getattr(sys, "_MEIPASS", None):
        return Path(sys._MEIPASS) / "todotoday" / "assets" / "icons"
    return Path(__file__).resolve().parent / "assets" / "icons"


def app_icon_paths(root: Path | None = None) -> list[Path]:
    base = asset_root() if root is None else root
    return [
        base / "app" / "png" / f"todotoday-icon-{size}.png"
        for size in APP_ICON_SIZES
    ]


def small_icon_paths(root: Path | None = None) -> list[Path]:
    base = asset_root() if root is None else root
    return [
        base / "tray" / f"tray-color-{size}.png"
        for size in SMALL_ICON_SIZES
    ]


def _build_icon(paths: list[Path]) -> QIcon:
    """逐张解码后加入 QIcon；损坏或缺文件时跳过，不抛异常。"""
    icon = QIcon()
    for path in paths:
        pixmap = QPixmap(str(path))
        if not pixmap.isNull():
            icon.addPixmap(pixmap)
    return icon


def build_app_icon(root: Path | None = None) -> QIcon:
    """24px 及以上的应用图标。"""
    return _build_icon(app_icon_paths(root))


def build_small_icon(root: Path | None = None) -> QIcon:
    """仅 16/20px 槽位使用的小图标。"""
    return _build_icon(small_icon_paths(root))


def build_window_icon(root: Path | None = None) -> QIcon:
    """窗口/任务栏图标：<24px 用 tray 图，24px 起用 app 图。"""
    return _build_icon(small_icon_paths(root) + app_icon_paths(root))
