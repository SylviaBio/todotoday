"""顶部栏：当天日期和自绘清空按钮。"""

from __future__ import annotations

from datetime import date
from typing import Callable

from PySide6.QtCore import QEvent, QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import (
    QColor,
    QMouseEvent,
    QPainter,
    QPainterPath,
    QPalette,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QWidget,
)

from todotoday.ui import theme

_WEEKDAYS = ("周一", "周二", "周三", "周四", "周五", "周六", "周日")


def format_date(day: date) -> str:
    """按固定中文星期映射格式化日期，不依赖系统 locale。"""
    return f"{day.month}月{day.day}日 {_WEEKDAYS[day.weekday()]}"


class DateLabel(QLabel):
    """显示当天日期，并每 60 秒检查一次是否跨日。"""

    REFRESH_INTERVAL_MS = 60_000

    def __init__(
        self,
        today_provider: Callable[[], date] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("todayLabel")
        self._today_provider = today_provider or date.today
        self.setFont(
            theme.font_for(
                theme.FONT_SIZE_DATE,
                theme.FONT_WEIGHT_MEDIUM,
            )
        )
        palette = self.palette()
        palette.setColor(QPalette.ColorRole.WindowText, theme.TEXT_DATE)
        self.setPalette(palette)
        self.setAlignment(
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter
        )
        self.setFixedHeight(theme.HEADER_HEIGHT)
        self.refresh_date()

        self._timer = QTimer(self)
        self._timer.setInterval(self.REFRESH_INTERVAL_MS)
        self._timer.timeout.connect(self.refresh_date)
        self._timer.start()

    @property
    def refresh_timer(self) -> QTimer:
        return self._timer

    def refresh_date(self) -> None:
        text = format_date(self._today_provider())
        if text != self.text():
            self.setText(text)


class ClearButton(QAbstractButton):
    """右侧清空全部按钮；图标由细线矢量绘制。"""

    hover_entered = Signal()
    hover_left = Signal()

    SIZE = theme.CLEAR_BUTTON_SIZE

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("clearAllButton")
        self.setFixedSize(self.SIZE, self.SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAccessibleName("清空全部待办")
        self.setSizePolicy(
            QSizePolicy.Policy.Fixed,
            QSizePolicy.Policy.Fixed,
        )

    def sizeHint(self) -> QSize:
        return QSize(self.SIZE, self.SIZE)

    def enterEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.update()
        if self.isEnabled():
            self.hover_entered.emit()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.update()
        self.hover_left.emit()
        super().leaveEvent(event)

    def changeEvent(self, event: QEvent) -> None:
        if event.type() == QEvent.Type.EnabledChange:
            self.update()
        super().changeEvent(event)

    def _icon_pen(self, color: QColor) -> QPen:
        pen = QPen(color, 1.4)
        pen.setCapStyle(Qt.PenCapStyle.RoundCap)
        pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
        return pen

    def paintEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        if self.isEnabled():
            color = (
                theme.ACCENT_DARK
                if self.underMouse()
                else theme.ICON_TRASH
            )
        else:
            color = theme.ICON_DISABLED

        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(self._icon_pen(color))
        painter.setBrush(Qt.BrushStyle.NoBrush)

        lid = QPainterPath()
        lid.moveTo(10.5, 7.8)
        lid.lineTo(11.5, 5.8)
        lid.lineTo(14.5, 5.8)
        lid.lineTo(15.5, 7.8)
        painter.drawPath(lid)

        painter.drawLine(QPointF(7.3, 8.0), QPointF(18.7, 8.0))

        body = QPainterPath()
        body.moveTo(9.0, 10.3)
        body.lineTo(9.9, 19.4)
        body.quadTo(10.0, 20.2, 10.8, 20.2)
        body.lineTo(15.2, 20.2)
        body.quadTo(16.0, 20.2, 16.1, 19.4)
        body.lineTo(17.0, 10.3)
        painter.drawPath(body)

        painter.drawLine(QPointF(12.0, 12.8), QPointF(12.3, 17.8))
        painter.drawLine(QPointF(14.0, 12.8), QPointF(13.7, 17.8))


class TopBar(QWidget):
    """26px 顶部栏；中间空白区域让鼠标事件继续冒泡以拖动窗口。"""

    def __init__(
        self,
        today_provider: Callable[[], date] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("topBar")
        self.setFixedHeight(theme.HEADER_HEIGHT)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Fixed,
        )

        self._date_label = DateLabel(today_provider, self)
        self._clear_button = ClearButton(self)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._date_label, 0)
        layout.addStretch(1)
        layout.addWidget(self._clear_button, 0)

    @property
    def date_label(self) -> DateLabel:
        return self._date_label

    @property
    def clear_button(self) -> ClearButton:
        return self._clear_button

    def mousePressEvent(self, event: QMouseEvent) -> None:
        # 不拦截：空白处按下继续冒泡到 FloatingWindow 执行拖动。
        event.ignore()
