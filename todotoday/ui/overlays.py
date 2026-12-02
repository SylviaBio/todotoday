"""自绘浮层：垃圾桶悬停提示和清空后的撤销提示。"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QFontMetrics, QPainter, QPaintEvent
from PySide6.QtWidgets import QWidget

from todotoday.ui import theme


class HoverTip(QWidget):
    """垃圾桶下方的“清空全部”提示，不使用系统 QToolTip。"""

    TEXT = "清空全部"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("clearTooltip")
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setFont(theme.font_for(theme.FONT_SIZE_TOOLTIP))
        self.setFixedSize(self.sizeHint())

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(
            metrics.horizontalAdvance(self.TEXT)
            + 2 * theme.TOOLTIP_PADDING_HORIZONTAL,
            metrics.height() + 2 * theme.TOOLTIP_PADDING_VERTICAL,
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.ACCENT_DARK)
        painter.drawRoundedRect(
            QRectF(self.rect()),
            theme.TOOLTIP_RADIUS,
            theme.TOOLTIP_RADIUS,
        )
        painter.setPen(theme.TEXT_WHITE)
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            self.TEXT,
        )
