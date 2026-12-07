"""无边框、始终置顶的通用浮窗外壳，不包含任何待办业务逻辑。"""

from __future__ import annotations

from PySide6.QtCore import QEvent, QPoint, QRect, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QBrush,
    QColor,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPen,
)
from PySide6.QtWidgets import QVBoxLayout, QWidget

from todotoday.ui import theme
from todotoday.ui.window_controls import WindowControls


class FloatingWindow(QWidget):
    """可拖动、可手写缩放、可放入任意内容控件的浮窗外壳。

    缩放完全由本项目实现：macOS 的 Cocoa 平台不支持
    QWindow.startSystemResize()，三端统一走手写路径。
    移动优先使用 QWindow.startSystemMove()，失败时退回手写拖动。
    """

    #: 鼠标距窗口边缘多少像素内算作缩放区域。
    EDGE_MARGIN = 8
    #: 内容区相对窗口的左/右/下内边距，保证内容不会盖住缩放区域。
    CONTENT_MARGIN = 9
    #: 顶部为悬停窗口控制预留的固定高度（8px 边缘 + 18px 控制带）。
    CONTENT_TOP_MARGIN = theme.WINDOW_CONTENT_TOP_MARGIN
    #: 右侧为列表滚动条留出的固定空间；仍不进入 8px 缩放热区。
    CONTENT_RIGHT_MARGIN = 8

    closing = Signal()

    _CURSORS = {
        Qt.Edge.LeftEdge: Qt.CursorShape.SizeHorCursor,
        Qt.Edge.RightEdge: Qt.CursorShape.SizeHorCursor,
        Qt.Edge.TopEdge: Qt.CursorShape.SizeVerCursor,
        Qt.Edge.BottomEdge: Qt.CursorShape.SizeVerCursor,
        Qt.Edge.LeftEdge | Qt.Edge.TopEdge: Qt.CursorShape.SizeFDiagCursor,
        Qt.Edge.RightEdge | Qt.Edge.BottomEdge: Qt.CursorShape.SizeFDiagCursor,
        Qt.Edge.RightEdge | Qt.Edge.TopEdge: Qt.CursorShape.SizeBDiagCursor,
        Qt.Edge.LeftEdge | Qt.Edge.BottomEdge: Qt.CursorShape.SizeBDiagCursor,
    }

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        platform: str | None = None,
        animations_enabled: bool = True,
    ) -> None:
        super().__init__(parent)
        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setMouseTracking(True)
        self.setObjectName("floatingWindow")

        self._content: QWidget | None = None
        self._layout = QVBoxLayout(self)
        self._layout.setContentsMargins(
            self.CONTENT_MARGIN,
            self.CONTENT_TOP_MARGIN,
            self.CONTENT_RIGHT_MARGIN,
            self.CONTENT_MARGIN,
        )
        self._layout.setSpacing(0)

        self._manual_drag = False
        self._drag_offset = QPoint()
        self._manual_resize = False
        self._resize_edges = Qt.Edge(0)
        self._resize_origin_global = QPoint()
        self._resize_origin_geometry = QRect()
        self._cursor: Qt.CursorShape | None = None
        self._normal_geometry: QRect | None = None

        self._controls = WindowControls(
            self,
            platform=platform,
            animations_enabled=animations_enabled,
        )
        self._controls.close_requested.connect(self.close)
        self._controls.minimize_requested.connect(self.showMinimized)
        self._controls.maximize_restore_requested.connect(
            self.toggle_maximized
        )
        self._controls.show()
        self._update_controls_geometry()
        self._sync_controls()

    # ---- 内容插槽 -------------------------------------------------

    def set_content_widget(self, widget: QWidget | None) -> None:
        """放入内容控件；外壳接管其所有权，替换时销毁旧控件。"""
        if widget is self._content:
            return
        if self._content is not None:
            old = self._content
            self._layout.removeWidget(old)
            old.hide()
            old.deleteLater()
            self._content = None
        if widget is not None:
            self._layout.addWidget(widget, 1)
            self._content = widget
            widget.show()
            self._controls.raise_()

    def content_widget(self) -> QWidget | None:
        return self._content

    @property
    def controls(self) -> WindowControls:
        return self._controls

    @property
    def is_maximized(self) -> bool:
        return self.isMaximized()

    @property
    def corner_radius(self) -> int:
        return 0 if self.isMaximized() else theme.WINDOW_RADIUS

    # ---- 背景绘制 -------------------------------------------------

    @staticmethod
    def _gradient_stops(height: int) -> list[tuple[float, QColor]]:
        """返回随窗口高度换算的渐变色标。"""
        safe_height = max(1, height)
        fixed_stop = min(
            theme.WINDOW_GRADIENT_TOP_HEIGHT / safe_height,
            theme.WINDOW_GRADIENT_TOP_MAX,
        )
        return [
            (0.0, theme.WINDOW_GRADIENT_TOP),
            (fixed_stop, theme.WINDOW_GRADIENT_TOP_FIXED),
            (theme.WINDOW_GRADIENT_MIDDLE_STOP, theme.WINDOW_GRADIENT_MIDDLE),
            (1.0, theme.WINDOW_GRADIENT_BOTTOM),
        ]

    def _background_gradient(self) -> QLinearGradient:
        gradient = QLinearGradient(0.0, 0.0, 0.0, float(self.height()))
        for position, color in self._gradient_stops(self.height()):
            gradient.setColorAt(position, color)
        return gradient

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)

        radius = self.corner_radius
        if radius <= 0:
            painter.fillRect(self.rect(), QBrush(self._background_gradient()))
            return

        fill_path = QPainterPath()
        fill_path.addRoundedRect(QRectF(self.rect()), radius, radius)
        painter.fillPath(fill_path, QBrush(self._background_gradient()))

        inset = theme.WINDOW_BORDER_WIDTH / 2.0
        border_path = QPainterPath()
        border_path.addRoundedRect(
            QRectF(self.rect()).adjusted(inset, inset, -inset, -inset),
            radius - inset,
            radius - inset,
        )
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(
            QPen(theme.WINDOW_BORDER, theme.WINDOW_BORDER_WIDTH)
        )
        painter.drawPath(border_path)

    # ---- 移动 -----------------------------------------------------

    def start_window_move(self) -> bool:
        """请求系统级窗口移动；平台不支持时返回 False，由调用方兜底。"""
        if self.isMaximized():
            return False
        handle = self.windowHandle()
        return bool(handle and handle.startSystemMove())

    # ---- 事件处理 -------------------------------------------------

    def mousePressEvent(self, event: QMouseEvent) -> None:
        if event.button() != Qt.MouseButton.LeftButton:
            super().mousePressEvent(event)
            return

        if self.isMaximized():
            # 最大化窗口不参与拖动或缩放，避免被拖离屏幕边缘。
            event.accept()
            return

        edges = self._edges_at(event.position().toPoint())
        if edges:
            self._manual_resize = True
            self._resize_edges = edges
            self._resize_origin_global = event.globalPosition().toPoint()
            self._resize_origin_geometry = self.geometry()
            event.accept()
            return

        if self.start_window_move():
            event.accept()
            return

        self._manual_drag = True
        self._drag_offset = event.globalPosition().toPoint() - self.geometry().topLeft()
        event.accept()

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self.isMaximized():
            self._manual_drag = False
            self._manual_resize = False
            self._set_cursor(Qt.CursorShape.ArrowCursor)
            super().mouseMoveEvent(event)
            return

        if self._manual_resize:
            if not (event.buttons() & Qt.MouseButton.LeftButton):
                self._manual_resize = False
            else:
                delta = event.globalPosition().toPoint() - self._resize_origin_global
                geometry = self._resized_geometry(
                    self._resize_origin_geometry,
                    delta,
                    self._resize_edges,
                    self.minimumSize(),
                )
                self.setGeometry(geometry)
                event.accept()
                return

        if self._manual_drag:
            if event.buttons() & Qt.MouseButton.LeftButton:
                self.move(event.globalPosition().toPoint() - self._drag_offset)
                event.accept()
                return
            self._manual_drag = False

        self._update_hover_cursor(event.position().toPoint())
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        if event.button() == Qt.MouseButton.LeftButton and (
            self._manual_drag or self._manual_resize
        ):
            self._manual_drag = False
            self._manual_resize = False
            self._resize_edges = Qt.Edge(0)
            self._update_hover_cursor(event.position().toPoint())
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件类型
        self._controls.handle_shell_leave()
        if not self._manual_drag and not self._manual_resize:
            self._set_cursor(Qt.CursorShape.ArrowCursor)
        super().leaveEvent(event)

    # ---- 缩放计算 -------------------------------------------------

    def _edges_at(self, pos: QPoint) -> Qt.Edge:
        """返回鼠标位置命中的边/角；窗口中心返回空 flags。"""
        if self.isMaximized():
            return Qt.Edge(0)
        edges = Qt.Edge(0)
        margin = self.EDGE_MARGIN
        if pos.x() < margin:
            edges |= Qt.Edge.LeftEdge
        elif pos.x() >= self.width() - margin:
            edges |= Qt.Edge.RightEdge
        if pos.y() < margin:
            edges |= Qt.Edge.TopEdge
        elif pos.y() >= self.height() - margin:
            edges |= Qt.Edge.BottomEdge
        return edges

    @staticmethod
    def _resized_geometry(
        start: QRect, delta: QPoint, edges: Qt.Edge, minimum: QSize
    ) -> QRect:
        """按拖拽增量和最小尺寸计算新的窗口 geometry。"""
        left, top = start.left(), start.top()
        right, bottom = start.right(), start.bottom()
        min_width = max(1, minimum.width())
        min_height = max(1, minimum.height())

        if edges & Qt.Edge.LeftEdge:
            left = min(left + delta.x(), right - min_width + 1)
        if edges & Qt.Edge.RightEdge:
            right = max(right + delta.x(), left + min_width - 1)
        if edges & Qt.Edge.TopEdge:
            top = min(top + delta.y(), bottom - min_height + 1)
        if edges & Qt.Edge.BottomEdge:
            bottom = max(bottom + delta.y(), top + min_height - 1)

        return QRect(QPoint(left, top), QPoint(right, bottom))

    def _update_hover_cursor(self, pos: QPoint) -> None:
        if self.isMaximized() or not self.rect().contains(pos):
            self._set_cursor(Qt.CursorShape.ArrowCursor)
            return
        cursor = self._CURSORS.get(self._edges_at(pos), Qt.CursorShape.ArrowCursor)
        self._set_cursor(cursor)


    # ---- 窗口状态 -------------------------------------------------

    def toggle_maximized(self) -> None:
        """最大化/还原；不使用 showFullScreen。"""
        if self.isMaximized():
            self.showNormal()
            if self._normal_geometry is not None:
                self.setGeometry(self._normal_geometry)
                self._normal_geometry = None
        else:
            self._normal_geometry = self.geometry()
            self.showMaximized()
        self._sync_controls()
        self.update()

    def _sync_controls(self) -> None:
        self._controls.set_maximized(self.isMaximized())
        self._controls.set_window_active(self.isActiveWindow())
        self._update_controls_geometry()
        self._set_cursor(Qt.CursorShape.ArrowCursor)

    def _update_controls_geometry(self) -> None:
        inset = theme.WINDOW_CONTROLS_SIDE_INSET
        width = max(0, self.width() - 2 * inset)
        self._controls.set_band_geometry(
            inset,
            theme.WINDOW_CONTROLS_TOP,
            width,
            theme.WINDOW_CONTROLS_HEIGHT,
        )
        self._controls.raise_()

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().resizeEvent(event)
        self._update_controls_geometry()

    def showEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().showEvent(event)
        self._update_controls_geometry()
        self._sync_controls()

    def changeEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().changeEvent(event)
        if event.type() == QEvent.Type.WindowStateChange:
            self._manual_drag = False
            self._manual_resize = False
            self._sync_controls()
            self.update()
        elif event.type() == QEvent.Type.ActivationChange:
            self._controls.set_window_active(self.isActiveWindow())

    def closeEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.closing.emit()
        self._controls.handle_shell_leave()
        super().closeEvent(event)

    def finish_animations(self) -> None:
        self._controls.finish_animations()

    def _set_cursor(self, cursor: Qt.CursorShape) -> None:
        if cursor != self._cursor:
            self.setCursor(cursor)
            self._cursor = cursor
