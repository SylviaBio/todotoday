"""顶部悬停窗口控制：平台布局、自绘图标和淡入淡出。"""

from __future__ import annotations

import sys

from PySide6.QtCore import (
    QEasingCurve,
    QEvent,
    QPointF,
    QRect,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QAbstractButton, QWidget

from todotoday.ui import theme

Platform = str


def detect_platform() -> str:
    """把 ``sys.platform`` 归一化为 darwin/windows/linux。"""
    if sys.platform == "darwin":
        return "darwin"
    if sys.platform.startswith("win"):
        return "windows"
    return "linux"


def normalize_platform(platform: str | None) -> str:
    if platform is None:
        return detect_platform()
    value = platform.lower()
    if value in ("darwin", "macos", "mac"):
        return "darwin"
    if value.startswith("win"):
        return "windows"
    return "linux"


class WindowControlButton(QAbstractButton):
    """一颗无焦点、自绘图标的窗口控制按钮。"""

    def __init__(
        self,
        kind: str,
        platform: str,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._kind = kind
        self._platform = platform
        self._group_opacity = 0.0
        self._active_factor = 1.0
        self._group_hovered = False
        self._hovered = False
        self._clickable = False
        self._maximized = False

        size = (
            QSize(theme.MAC_CONTROL_HIT, theme.MAC_CONTROL_HIT)
            if platform == "darwin"
            else QSize(theme.WINDOWS_CONTROL_WIDTH, theme.WINDOWS_CONTROL_HEIGHT)
        )
        self.setObjectName(f"windowControl_{kind}")
        self.setFixedSize(size)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setMouseTracking(True)
        self._update_accessible_name()

    @property
    def kind(self) -> str:
        return self._kind

    @property
    def platform(self) -> str:
        return self._platform

    def group_opacity(self) -> float:
        return self._group_opacity

    def active_factor(self) -> float:
        return self._active_factor

    def is_group_hovered(self) -> bool:
        return self._group_hovered

    def is_clickable(self) -> bool:
        return self._clickable

    def set_group_opacity(self, opacity: float) -> None:
        opacity = max(0.0, min(1.0, float(opacity)))
        if opacity != self._group_opacity:
            self._group_opacity = opacity
            self.update()

    def set_active_factor(self, factor: float) -> None:
        factor = max(0.0, min(1.0, float(factor)))
        if factor != self._active_factor:
            self._active_factor = factor
            self.update()

    def set_group_hovered(self, hovered: bool) -> None:
        hovered = bool(hovered)
        if hovered != self._group_hovered:
            self._group_hovered = hovered
            self.update()

    def set_hovered(self, hovered: bool) -> None:
        hovered = bool(hovered)
        if hovered != self._hovered:
            self._hovered = hovered
            self.update()

    def set_clickable(self, clickable: bool) -> None:
        self._clickable = bool(clickable)

    def set_maximized(self, maximized: bool) -> None:
        maximized = bool(maximized)
        if maximized != self._maximized:
            self._maximized = maximized
            self._update_accessible_name()
            self.update()

    def _update_accessible_name(self) -> None:
        if self._kind == "close":
            name = "关闭窗口"
        elif self._kind == "minimize":
            name = "最小化窗口"
        elif self._maximized:
            name = "还原窗口"
        else:
            name = "最大化窗口"
        self.setAccessibleName(name)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if not self._clickable:
            event.ignore()
            return
        super().mousePressEvent(event)

    def mouseReleaseEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if not self._clickable:
            event.ignore()
            return
        super().mouseReleaseEvent(event)

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        opacity = self._group_opacity * self._active_factor
        if opacity <= 0.0:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(opacity)
        if self._platform == "darwin":
            self._paint_traffic_light(painter)
        else:
            self._paint_windows_control(painter)

    def _paint_traffic_light(self, painter: QPainter) -> None:
        color = {
            "close": theme.TRAFFIC_CLOSE,
            "minimize": theme.TRAFFIC_MINIMIZE,
            "maximize": theme.TRAFFIC_ZOOM,
        }[self._kind]
        if self._hovered:
            color = color.lighter(106)
        size = theme.MAC_TRAFFIC_LIGHT_SIZE
        x = (self.width() - size) / 2.0
        y = (self.height() - size) / 2.0
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QRectF(x, y, size, size))
        if self._group_hovered:
            self._paint_mac_symbol(painter)

    def _paint_mac_symbol(self, painter: QPainter) -> None:
        if self._kind in ("close", "minimize"):
            pen = QPen(theme.WINDOW_CONTROL_SYMBOL, 1.4)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
            painter.setPen(pen)
            painter.setBrush(Qt.BrushStyle.NoBrush)
            if self._kind == "close":
                painter.drawLine(QPointF(6.8, 6.8), QPointF(11.2, 11.2))
                painter.drawLine(QPointF(11.2, 6.8), QPointF(6.8, 11.2))
            else:
                painter.drawLine(QPointF(6.6, 9.0), QPointF(11.4, 9.0))
            return

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.WINDOW_CONTROL_SYMBOL)
        if self._maximized:
            self._paint_restore_triangles(painter)
        else:
            self._paint_zoom_triangles(painter)

    @staticmethod
    def _paint_zoom_triangles(painter: QPainter) -> None:
        # 与原生 macOS 一致：左上/右下两枚直角三角形，中间留对角线细缝。
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(5.6, 5.6),
                    QPointF(10.2, 5.6),
                    QPointF(5.6, 10.2),
                ]
            )
        )
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(12.4, 12.4),
                    QPointF(7.8, 12.4),
                    QPointF(12.4, 7.8),
                ]
            )
        )

    @staticmethod
    def _paint_restore_triangles(painter: QPainter) -> None:
        # 还原状态使用与放大状态同宽的内向三角形，而不是细箭头。
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(8.4, 8.4),
                    QPointF(4.2, 7.4),
                    QPointF(7.4, 4.2),
                ]
            )
        )
        painter.drawPolygon(
            QPolygonF(
                [
                    QPointF(9.6, 9.6),
                    QPointF(13.8, 10.6),
                    QPointF(10.6, 13.8),
                ]
            )
        )

    def _paint_windows_control(self, painter: QPainter) -> None:
        close_hovered = self._kind == "close" and self._hovered
        if self._hovered:
            painter.fillRect(
                self.rect(),
                theme.WINDOW_CLOSE_HOVER
                if close_hovered
                else theme.WINDOW_CONTROL_HOVER_BACKGROUND,
            )
        if close_hovered:
            color = QColor("#FFFFFF")
        elif self._hovered:
            color = theme.WINDOW_CONTROL_ICON_HOVER
        else:
            color = theme.WINDOW_CONTROL_ICON
        pen = QPen(color, 1.2)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        center_x = self.width() / 2.0
        center_y = self.height() / 2.0
        if self._kind == "minimize":
            painter.drawLine(
                QPointF(center_x - 5.0, center_y),
                QPointF(center_x + 5.0, center_y),
            )
        elif self._kind == "close":
            painter.drawLine(
                QPointF(center_x - 3.0, center_y - 3.0),
                QPointF(center_x + 3.0, center_y + 3.0),
            )
            painter.drawLine(
                QPointF(center_x + 3.0, center_y - 3.0),
                QPointF(center_x - 3.0, center_y + 3.0),
            )
        elif self._maximized:
            painter.drawRect(QRectF(center_x - 5.0, center_y - 4.0, 7.0, 7.0))
            painter.drawRect(QRectF(center_x - 2.0, center_y - 1.0, 7.0, 7.0))
        else:
            painter.drawRect(QRectF(center_x - 4.0, center_y - 4.0, 8.0, 8.0))

    def sizeHint(self) -> QSize:
        return self.size()


class WindowControls(QWidget):
    """顶部悬停控制层；按钮只发出动作信号，不直接操作窗口。"""

    close_requested = Signal()
    minimize_requested = Signal()
    maximize_restore_requested = Signal()

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        platform: str | None = None,
        animations_enabled: bool = True,
    ) -> None:
        super().__init__(parent)
        self._platform = normalize_platform(platform)
        self._animations_enabled = bool(animations_enabled)
        self._group_opacity = 0.0
        self._target_opacity = 0.0
        self._active_factor = 1.0
        self._target_active = 1.0
        self._group_hovered = False
        self._maximized = False

        self.setObjectName("windowControls")
        self.setFixedHeight(theme.WINDOW_CONTROLS_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)
        self.setAutoFillBackground(False)

        order = (
            ("close", "minimize", "maximize")
            if self._platform == "darwin"
            else ("minimize", "maximize", "close")
        )
        self._buttons: dict[str, WindowControlButton] = {}
        for kind in order:
            button = WindowControlButton(kind, self._platform, self)
            button.clicked.connect(
                lambda checked=False, current=kind: self._on_clicked(current)
            )
            button.installEventFilter(self)
            self._buttons[kind] = button
        self._order = order

        self._hide_timer = QTimer(self)
        self._hide_timer.setSingleShot(True)
        self._hide_timer.setInterval(70)
        self._hide_timer.timeout.connect(self._hide_if_outside)

        self._fade = QVariantAnimation(self)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.valueChanged.connect(self._set_group_opacity)

        self._active = QVariantAnimation(self)
        self._active.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._active.valueChanged.connect(self._set_active_factor)

        self._layout_buttons()
        self._apply_opacity(0.0)

    @property
    def platform(self) -> str:
        return self._platform

    @property
    def button_order(self) -> tuple[str, ...]:
        return self._order

    @property
    def maximized(self) -> bool:
        return self._maximized

    def button(self, kind: str) -> WindowControlButton:
        return self._buttons[kind]

    def set_band_geometry(self, x: int, y: int, width: int, height: int) -> None:
        self.setGeometry(x, y, width, height)
        self._layout_buttons()

    def button_rects(self) -> dict[str, QRect]:
        return {kind: button.geometry() for kind, button in self._buttons.items()}

    def group_opacity(self) -> float:
        return self._group_opacity

    def symbols_visible(self) -> bool:
        return self._group_hovered and self._group_opacity > 0.0

    def set_maximized(self, maximized: bool) -> None:
        maximized = bool(maximized)
        if maximized == self._maximized:
            return
        self._maximized = maximized
        for button in self._buttons.values():
            button.set_maximized(maximized)
        self.update()

    def set_window_active(self, active: bool) -> None:
        if self._platform != "darwin":
            return
        target = 1.0 if active else theme.WINDOW_CONTROL_INACTIVE_OPACITY
        self._target_active = target
        if not self._animations_enabled:
            self._active.stop()
            self._set_active_factor(target)
            return
        if self._active.state() == QVariantAnimation.State.Running:
            self._active.stop()
        self._active.setStartValue(self._active_factor)
        self._active.setEndValue(target)
        self._active.setDuration(theme.WINDOW_CONTROL_ACTIVE_MS)
        self._active.start()

    def handle_shell_leave(self) -> None:
        """外壳离开时补一次检查，兜住 macOS 漏发的子控件 leaveEvent。"""
        self._hide_if_outside()

    def finish_animations(self) -> None:
        self._hide_timer.stop()
        self._fade.stop()
        self._active.stop()
        self._set_group_opacity(self._target_opacity)
        self._set_active_factor(self._target_active)

    def enterEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self._show_controls()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self._schedule_hide()
        super().leaveEvent(event)

    def eventFilter(self, watched, event) -> bool:  # noqa: ANN001 - Qt 事件
        if watched in self._buttons.values():
            if event.type() == QEvent.Type.Enter:
                self._buttons[watched.kind].set_hovered(True)
                self._show_controls()
            elif event.type() == QEvent.Type.Leave:
                self._buttons[watched.kind].set_hovered(False)
                self._schedule_hide()
        return super().eventFilter(watched, event)

    def mousePressEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        # 空白处不消费：继续冒泡给 FloatingWindow 执行拖动/缩放。
        event.ignore()

    def resizeEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        super().resizeEvent(event)
        self._layout_buttons()

    def _layout_buttons(self) -> None:
        if self._platform == "darwin":
            x = theme.MAC_GROUP_LEFT_INSET
            for kind in self._order:
                button = self._buttons[kind]
                button.setGeometry(
                    x,
                    0,
                    theme.MAC_CONTROL_HIT,
                    theme.MAC_CONTROL_HIT,
                )
                x += theme.MAC_CONTROL_HIT + theme.MAC_CONTROL_GAP
            return

        total = 3 * theme.WINDOWS_CONTROL_WIDTH
        x = self.width() - theme.WINDOWS_GROUP_RIGHT_INSET - total
        for kind in self._order:
            button = self._buttons[kind]
            button.setGeometry(
                x,
                0,
                theme.WINDOWS_CONTROL_WIDTH,
                theme.WINDOWS_CONTROL_HEIGHT,
            )
            x += theme.WINDOWS_CONTROL_WIDTH

    def _show_controls(self) -> None:
        self._hide_timer.stop()
        self._group_hovered = True
        for button in self._buttons.values():
            button.set_group_hovered(True)
            button.set_clickable(True)
        self._target_opacity = 1.0
        if not self._animations_enabled:
            self._fade.stop()
            self._set_group_opacity(1.0)
            return
        if self._fade.state() == QVariantAnimation.State.Running:
            self._fade.stop()
        self._fade.setStartValue(self._group_opacity)
        self._fade.setEndValue(1.0)
        self._fade.setDuration(theme.WINDOW_CONTROL_FADE_IN_MS)
        self._fade.start()

    def _schedule_hide(self) -> None:
        if self._group_hovered:
            self._hide_timer.start()

    def _hide_if_outside(self) -> None:
        if self.rect().contains(self.mapFromGlobal(QCursor.pos())):
            return
        self._hide_controls()

    def _hide_controls(self) -> None:
        self._hide_timer.stop()
        self._group_hovered = False
        for button in self._buttons.values():
            button.set_group_hovered(False)
            button.set_clickable(False)
            button.set_hovered(False)
        self._target_opacity = 0.0
        if not self._animations_enabled:
            self._fade.stop()
            self._set_group_opacity(0.0)
            return
        if self._fade.state() == QVariantAnimation.State.Running:
            self._fade.stop()
        self._fade.setStartValue(self._group_opacity)
        self._fade.setEndValue(0.0)
        self._fade.setDuration(theme.WINDOW_CONTROL_FADE_OUT_MS)
        self._fade.start()

    def _set_group_opacity(self, value: float) -> None:
        self._apply_opacity(float(value))

    def _apply_opacity(self, opacity: float) -> None:
        opacity = max(0.0, min(1.0, opacity))
        self._group_opacity = opacity
        for button in self._buttons.values():
            button.set_group_opacity(opacity)

    def _set_active_factor(self, value: float) -> None:
        self._active_factor = max(0.0, min(1.0, float(value)))
        for button in self._buttons.values():
            button.set_active_factor(self._active_factor)

    def _on_clicked(self, kind: str) -> None:
        if kind == "close":
            self.close_requested.emit()
        elif kind == "minimize":
            self.minimize_requested.emit()
        else:
            self.maximize_restore_requested.emit()
