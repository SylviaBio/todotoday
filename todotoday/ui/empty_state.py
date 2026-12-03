"""列表为空时铺满可见区域的淡横线占位控件。"""

from __future__ import annotations

from PySide6.QtCore import QSize
from PySide6.QtGui import QMouseEvent, QPaintEvent, QPainter, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from todotoday.ui import theme


class EmptyStateWidget(QWidget):
    """自绘占位横线；随控件高度铺满，不创建大量子控件。"""

    LINE_SPACING = theme.EMPTY_LINE_SPACING
    VERTICAL_MARGIN = theme.EMPTY_LINE_TOP_MARGIN
    HORIZONTAL_MARGIN = 0
    RIGHT_MARGIN = theme.EMPTY_STATE_RIGHT_MARGIN
    LINE_COLOR = theme.EMPTY_LINE

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("emptyState")
        self.setSizePolicy(
            QSizePolicy.Policy.Expanding,
            QSizePolicy.Policy.Expanding,
        )
        self.setMinimumSize(0, 0)

    def sizeHint(self) -> QSize:
        return QSize(200, 160)

    def mousePressEvent(self, event: QMouseEvent) -> None:
        # 不拦截左键：事件会冒泡到 FloatingWindow，复用外壳的拖动逻辑。
        event.ignore()

    def paintEvent(self, event: QPaintEvent) -> None:
        width = self.width()
        height = self.height()
        if width <= 0 or height <= 0:
            return

        painter = QPainter(self)
        pen = QPen(self.LINE_COLOR)
        pen.setWidth(1)
        pen.setCosmetic(True)
        painter.setPen(pen)

        left = self.HORIZONTAL_MARGIN
        right = width - self.RIGHT_MARGIN
        if right <= left:
            return
        y = self.VERTICAL_MARGIN
        while y < height - self.VERTICAL_MARGIN:
            painter.drawLine(left, y, right, y)
            y += self.LINE_SPACING
