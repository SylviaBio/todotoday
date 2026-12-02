"""自绘浮层：垃圾桶悬停提示和清空后的撤销提示。"""

from __future__ import annotations

from PySide6.QtCore import QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QFontMetrics,
    QPainter,
    QPaintEvent,
    QPalette,
)
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QWidget,
)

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


class ClearNotice(QWidget):
    """清空全部后叠加在输入框上方的“已清空 · 撤销”提示条。"""

    undo_requested = Signal()

    TEXT = "已清空"
    UNDO_TEXT = "撤销"

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("clearNotice")
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

        self._label = QLabel(self.TEXT, self)
        self._label.setFont(theme.font_for(theme.FONT_SIZE_NOTICE))
        palette = self._label.palette()
        palette.setColor(QPalette.ColorRole.WindowText, theme.TEXT_WHITE)
        self._label.setPalette(palette)
        self._label.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )

        self._undo_button = QPushButton(self.UNDO_TEXT, self)
        self._undo_button.setObjectName("clearNoticeUndo")
        self._undo_button.setFlat(True)
        self._undo_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self._undo_button.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self._undo_button.setFont(
            theme.font_for(
                theme.FONT_SIZE_NOTICE,
                theme.FONT_WEIGHT_MEDIUM,
            )
        )
        self._undo_button.setAccessibleName("撤销清空")
        self._undo_button.setStyleSheet(
            f"""
QPushButton#clearNoticeUndo {{
    background: transparent;
    border: none;
    padding: 0;
    color: {theme.NOTICE_UNDO_TEXT.name()};
}}
QPushButton#clearNoticeUndo:hover {{
    color: {theme.TEXT_WHITE.name()};
}}
"""
        )
        self._undo_button.clicked.connect(self.undo_requested.emit)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(
            theme.NOTICE_PADDING_HORIZONTAL,
            theme.NOTICE_PADDING_VERTICAL,
            theme.NOTICE_PADDING_HORIZONTAL,
            theme.NOTICE_PADDING_VERTICAL,
        )
        layout.setSpacing(0)
        layout.addWidget(self._label, 0)
        layout.addStretch(1)
        layout.addWidget(self._undo_button, 0)

    @property
    def text_label(self) -> QLabel:
        return self._label

    @property
    def undo_button(self) -> QPushButton:
        return self._undo_button

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.ACCENT_DARK)
        painter.drawRoundedRect(
            QRectF(self.rect()),
            theme.NOTICE_RADIUS,
            theme.NOTICE_RADIUS,
        )
