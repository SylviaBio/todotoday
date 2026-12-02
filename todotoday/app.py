"""组装根：创建应用、主窗口、数据仓库和快捷键。"""

from __future__ import annotations

import sys

from PySide6.QtCore import QSize
from PySide6.QtGui import QGuiApplication, QKeySequence, QShortcut
from PySide6.QtWidgets import QApplication

from todotoday.data import TodoStore, default_data_path
from todotoday.ui.floating_window import FloatingWindow
from todotoday.ui.todo_view import TodoView
from todotoday.ui.undo_shortcuts import UndoRedoShortcuts

INITIAL_SIZE = QSize(320, 420)
# M3：240x200 可容纳底部输入框和列表区。
MINIMUM_SIZE = QSize(240, 200)

# M1 占位色，M6 设计规范统一替换。
M1_BACKGROUND = "#FFF8E1"
M1_BORDER = "#E6D9B8"


def create_main_window(store: TodoStore | None = None) -> FloatingWindow:
    if store is None:
        store = TodoStore(default_data_path())

    window = FloatingWindow()
    window.setWindowTitle("TodoToday")
    window.resize(INITIAL_SIZE)
    window.setMinimumSize(MINIMUM_SIZE)
    window.setStyleSheet(
        f"#floatingWindow {{ background-color: {M1_BACKGROUND}; "
        f"border: 1px solid {M1_BORDER}; }}"
    )
    window.set_content_widget(TodoView(store))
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


def main(argv: list[str] | None = None) -> int:
    app = QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName("TodoToday")
    window = create_main_window()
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
