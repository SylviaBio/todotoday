"""自绘浮层：垃圾桶悬停提示和清空后的撤销提示。"""

from __future__ import annotations

from PySide6.QtCore import (
    QEasingCurve,
    QRectF,
    QSize,
    Qt,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import QFontMetrics, QPainter, QPaintEvent
from PySide6.QtWidgets import QAbstractButton, QHBoxLayout, QWidget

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
        self._opacity = 0.0
        self._fade_target = 0.0
        self._fade = QVariantAnimation(self)
        self._fade.setEasingCurve(QEasingCurve.Type.OutCubic)
        self._fade.valueChanged.connect(
            lambda value: self.set_opacity(float(value))
        )
        self._fade.finished.connect(self._on_fade_finished)

    def opacity(self) -> float:
        return self._opacity

    def set_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._opacity:
            return
        self._opacity = opacity
        self.update()

    def fade_in(self, animated: bool = True) -> None:
        self._fade_target = 1.0
        if not self.isVisible():
            self.show()
        if not animated:
            self._fade.stop()
            self.set_opacity(1.0)
            return
        self._run_fade(1.0, theme.OVERLAY_IN_MS)

    def fade_out(self, animated: bool = True) -> None:
        self._fade_target = 0.0
        if not animated:
            self._fade.stop()
            self.set_opacity(0.0)
            self.hide()
            return
        if not self.isVisible():
            return
        self._run_fade(0.0, theme.OVERLAY_OUT_MS)

    def finish_animation(self) -> None:
        self._fade.stop()
        self.set_opacity(self._fade_target)
        if self._fade_target <= 0:
            self.hide()

    def _run_fade(self, target: float, duration: int) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._opacity)
        self._fade.setEndValue(target)
        self._fade.setDuration(duration)
        self._fade.start()

    def _on_fade_finished(self) -> None:
        if self._fade_target <= 0:
            self.hide()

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
        painter.setOpacity(self._opacity)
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


class _NoticeLabel(QWidget):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._text = text
        self._opacity = 1.0
        self.setFont(theme.font_for(theme.FONT_SIZE_NOTICE))
        self.setAttribute(
            Qt.WidgetAttribute.WA_TransparentForMouseEvents,
            True,
        )

    def text(self) -> str:
        return self._text

    def color(self):
        return theme.TEXT_WHITE

    def opacity(self) -> float:
        return self._opacity

    def set_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._opacity:
            return
        self._opacity = opacity
        self.update()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(
            metrics.horizontalAdvance(self._text),
            metrics.height(),
        )

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setOpacity(self._opacity)
        painter.setPen(theme.TEXT_WHITE)
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter,
            self._text,
        )


class _NoticeUndoButton(QAbstractButton):
    def __init__(self, text: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("clearNoticeUndo")
        self.setText(text)
        self._opacity = 1.0
        self.setFont(
            theme.font_for(
                theme.FONT_SIZE_NOTICE,
                theme.FONT_WEIGHT_MEDIUM,
            )
        )
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setAccessibleName("撤销清空")

    def opacity(self) -> float:
        return self._opacity

    def set_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._opacity:
            return
        self._opacity = opacity
        self.update()

    def sizeHint(self) -> QSize:
        metrics = QFontMetrics(self.font())
        return QSize(
            metrics.horizontalAdvance(self.text()),
            metrics.height(),
        )

    def enterEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event) -> None:  # noqa: ANN001 - Qt 事件
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setOpacity(self._opacity)
        painter.setPen(
            theme.TEXT_WHITE
            if self.underMouse()
            else theme.NOTICE_UNDO_TEXT
        )
        painter.drawText(
            self.rect(),
            Qt.AlignmentFlag.AlignCenter,
            self.text(),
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
        self._opacity = 0.0
        self._fade_target = 0.0
        self._fade = QVariantAnimation(self)
        self._fade.setEasingCurve(QEasingCurve.Type.InOutCubic)
        self._fade.valueChanged.connect(
            lambda value: self.set_opacity(float(value))
        )
        self._fade.finished.connect(self._on_fade_finished)

        self._label = _NoticeLabel(self.TEXT, self)
        self._undo_button = _NoticeUndoButton(self.UNDO_TEXT, self)
        self._label.set_opacity(0.0)
        self._undo_button.set_opacity(0.0)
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
        layout.addSpacing(theme.NOTICE_CONTENT_GAP)
        layout.addWidget(self._undo_button, 0)

    @property
    def text_label(self) -> _NoticeLabel:
        return self._label

    @property
    def undo_button(self) -> _NoticeUndoButton:
        return self._undo_button

    def opacity(self) -> float:
        return self._opacity

    def set_opacity(self, opacity: float) -> None:
        opacity = min(1.0, max(0.0, float(opacity)))
        if opacity == self._opacity:
            return
        self._opacity = opacity
        self._label.set_opacity(opacity)
        self._undo_button.set_opacity(opacity)
        self.update()

    def fade_in(self, animated: bool = True) -> None:
        self._fade_target = 1.0
        if not self.isVisible():
            self.show()
        if not animated:
            self._fade.stop()
            self.set_opacity(1.0)
            return
        self._run_fade(1.0, theme.NOTICE_FADE_IN_MS)

    def fade_out(self, animated: bool = True) -> None:
        self._fade_target = 0.0
        if not animated:
            self._fade.stop()
            self.set_opacity(0.0)
            self.hide()
            return
        if not self.isVisible():
            return
        self._run_fade(0.0, theme.NOTICE_FADE_OUT_MS)

    def finish_animation(self) -> None:
        self._fade.stop()
        self.set_opacity(self._fade_target)
        if self._fade_target <= 0:
            self.hide()

    def _run_fade(self, target: float, duration: int) -> None:
        self._fade.stop()
        self._fade.setStartValue(self._opacity)
        self._fade.setEndValue(target)
        self._fade.setDuration(duration)
        self._fade.start()

    def _on_fade_finished(self) -> None:
        if self._fade_target <= 0:
            self.hide()

    def paintEvent(self, event: QPaintEvent) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setOpacity(self._opacity)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme.ACCENT_DARK)
        radius = min(self.width(), self.height()) / 2.0
        painter.drawRoundedRect(
            QRectF(self.rect()),
            radius,
            radius,
        )
