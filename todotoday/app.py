"""组装根：创建应用、主窗口、数据仓库和快捷键。"""

from __future__ import annotations

import sys

from PySide6.QtCore import QSize
from PySide6.QtGui import QGuiApplication, QIcon, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication

from todotoday.app_icons import build_window_icon
from todotoday.data import TodoStore, default_data_path
from todotoday.ui.floating_window import FloatingWindow
from todotoday.ui.todo_view import TodoView
from todotoday.ui.undo_shortcuts import UndoRedoShortcuts

INITIAL_SIZE = QSize(320, 420)
# 最小尺寸需容纳顶部栏、四行输入框和仍可见的列表区。
MINIMUM_SIZE = QSize(280, 280)


def create_main_window(
    store: TodoStore | None = None,
    *,
    animations_enabled: bool = True,
    platform: str | None = None,
    window_icon: QIcon | None = None,
) -> FloatingWindow:
    if store is None:
        store = TodoStore(default_data_path())

    window = FloatingWindow(
        platform=platform,
        animations_enabled=animations_enabled,
    )
    window.setWindowTitle("TodoToday")
    if window_icon is None:
        window_icon = build_window_icon()
    if not window_icon.isNull():
        window.setWindowIcon(window_icon)
    window.resize(INITIAL_SIZE)
    window.setMinimumSize(MINIMUM_SIZE)
    view = TodoView(store, animations_enabled=animations_enabled)
    window.set_content_widget(view)
    window.closing.connect(view.prepare_for_close)
    _center_on_primary_screen(window)
    return window


def install_shortcuts(app: QApplication, window: FloatingWindow) -> None:
    # 显式 Ctrl+Q：Qt 在 macOS 上映射为 Cmd+Q，Windows/Linux 上为 Ctrl+Q。
    # Esc 不再退出应用；输入框内由 TodoInput 自行清空并失焦。
    quit_shortcut = QShortcut(QKeySequence("Ctrl+Q"), window)
    quit_shortcut.activated.connect(app.quit)

    view = window.content_widget()
    if isinstance(view, TodoView):
        UndoRedoShortcuts(app, window, view)


def configure_windows_app_id() -> bool:
    """在 Windows 上设置任务栏 AppUserModelID；失败时静默跳过。"""
    if sys.platform != "win32":
        return False
    try:
        import ctypes

        set_app_id = ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID
        set_app_id.argtypes = [ctypes.c_wchar_p]
        set_app_id.restype = ctypes.c_long
        set_app_id("com.sylviabio.todotoday")
    except (AttributeError, OSError):
        return False
    return True


def configure_application(app: QApplication) -> QIcon:
    """设置应用级元数据和图标，并返回本次加载的窗口图标。"""
    app.setApplicationName("TodoToday")
    app.setApplicationDisplayName("TodoToday")
    if sys.platform.startswith("linux"):
        app.setDesktopFileName("todotoday")
    icon = build_window_icon()
    if not icon.isNull():
        app.setWindowIcon(icon)
    return icon


def main(argv: list[str] | None = None) -> int:
    configure_windows_app_id()
    app = QApplication(argv if argv is not None else sys.argv)
    window_icon = configure_application(app)
    window = create_main_window(window_icon=window_icon)
    install_shortcuts(app, window)
    window.show()
    return app.exec()


def _center_on_primary_screen(window: FloatingWindow) -> None:
    screen = QGuiApplication.primaryScreen()
    if screen is None:
        return
    area = screen.availableGeometry()
    window.move(
        area.center().x() - window.width() // 2,
        area.center().y() - window.height() // 2,
    )
