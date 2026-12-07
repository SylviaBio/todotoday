"""视觉主题：集中维护颜色、字体、尺寸和间距常量。"""

from __future__ import annotations

import math

from PySide6.QtGui import QColor, QFont

# ---- 字体 ---------------------------------------------------------

FONT_FAMILIES = ("PingFang SC", "Microsoft YaHei UI", "sans-serif")

FONT_SIZE_BODY = 16
FONT_SIZE_DATE = 14
FONT_SIZE_INPUT = 14
FONT_SIZE_NOTICE = 14
FONT_SIZE_TOOLTIP = 12

FONT_WEIGHT_REGULAR = QFont.Weight.Normal
FONT_WEIGHT_MEDIUM = QFont.Weight.Medium

BODY_LINE_HEIGHT = 22


def font_for(
    pixel_size: int,
    weight: QFont.Weight = QFont.Weight.Normal,
) -> QFont:
    """按统一字体族和字重构造字体。"""
    font = QFont()
    font.setFamilies(list(FONT_FAMILIES))
    font.setPixelSize(pixel_size)
    font.setWeight(weight)
    return font


# ---- 颜色 ---------------------------------------------------------

WINDOW_GRADIENT_TOP = QColor("#BEC3F2")
WINDOW_GRADIENT_TOP_FIXED = QColor("#D8D9F5")
WINDOW_GRADIENT_MIDDLE = QColor("#F3F0EC")
WINDOW_GRADIENT_BOTTOM = QColor("#FAF7F0")
WINDOW_BORDER = QColor("#E2E0EC")

TEXT_PRIMARY = QColor("#26283F")
TEXT_ITEM = QColor("#34364F")
TEXT_COMPLETED = QColor("#A5A5B8")
TEXT_DATE = QColor("#44476F")
TEXT_PLACEHOLDER = QColor("#6B6C86")
TEXT_WHITE = QColor("#FFFFFF")

ACCENT_DARK = QColor("#2B2D4A")
ICON_MUTED = QColor("#8588B4")
ICON_TRASH = QColor("#5A5C85")
ICON_DISABLED = QColor("#A5A5B8")

INPUT_BACKGROUND = QColor("#FCFBF8")
INPUT_BORDER = QColor("#DFDFF0")
INPUT_BORDER_FOCUS = QColor("#8588B4")
SELECTION_BACKGROUND = QColor("#E3E5F8")
EDIT_BACKGROUND = QColor("#FFFFFF")

NOTICE_UNDO_TEXT = QColor("#BEC3F2")
EMPTY_LINE = QColor(133, 136, 180, 46)
SCROLLBAR_HANDLE = QColor(133, 136, 180, 71)
SCROLLBAR_HANDLE_HOVER = QColor(133, 136, 180, 122)


# ---- 窗口控制 -----------------------------------------------------

WINDOW_CONTROLS_TOP = 8
WINDOW_CONTROLS_HEIGHT = 18
WINDOW_CONTROLS_SIDE_INSET = 8
WINDOW_CONTENT_TOP_MARGIN = 26

TRAFFIC_CLOSE = QColor("#FF5F57")
TRAFFIC_MINIMIZE = QColor("#FEBC2E")
TRAFFIC_ZOOM = QColor("#28C840")
WINDOW_CONTROL_SYMBOL = QColor(43, 45, 74, 178)
WINDOW_CONTROL_ICON = QColor("#5A5C85")
WINDOW_CONTROL_ICON_HOVER = QColor("#2B2D4A")
WINDOW_CONTROL_HOVER_BACKGROUND = QColor(43, 45, 74, 20)
WINDOW_CLOSE_HOVER = QColor("#C42B1C")

MAC_TRAFFIC_LIGHT_SIZE = 12
MAC_CONTROL_HIT = 18
MAC_CONTROL_GAP = 6
MAC_GROUP_LEFT_INSET = 4

WINDOWS_CONTROL_WIDTH = 30
WINDOWS_CONTROL_HEIGHT = 18
WINDOWS_GROUP_RIGHT_INSET = 12

WINDOW_CONTROL_FADE_IN_MS = 140
WINDOW_CONTROL_FADE_OUT_MS = 100
WINDOW_CONTROL_ACTIVE_MS = 120
WINDOW_CONTROL_INACTIVE_OPACITY = 0.55


# ---- 外壳与布局 ---------------------------------------------------

WINDOW_RADIUS = 28
WINDOW_BORDER_WIDTH = 1
WINDOW_GRADIENT_TOP_HEIGHT = 120.0
WINDOW_GRADIENT_TOP_MAX = 0.59
WINDOW_GRADIENT_MIDDLE_STOP = 0.60
TODO_VIEW_MARGINS = (11, 11, 0, 9)

HEADER_HEIGHT = 26
HEADER_LIST_GAP = 16
LIST_INPUT_GAP = 14


# ---- 任务行与空状态 -----------------------------------------------

ROW_VERTICAL_PADDING = 8
CIRCLE_SIZE = 20
CIRCLE_BORDER_WIDTH = 1.5
CHECK_COLOR = QColor(255, 255, 255, 205)
CHECK_STROKE_WIDTH = 1.2
CIRCLE_TEXT_GAP = 12
CIRCLE_TOP_OFFSET = 1
TEXT_DELETE_GAP = 8
DELETE_SIZE = 24
DELETE_ICON_SIZE = 12

EMPTY_LINE_SPACING = 40
EMPTY_LINE_TOP_MARGIN = 18
LIST_CONTENT_RIGHT_PADDING = 7


# ---- 滚动条、输入与编辑 -------------------------------------------

SCROLLBAR_WIDTH = 5
SCROLLBAR_RADIUS = 2
SCROLLBAR_MIN_HANDLE = 24
LIST_RIGHT_GUTTER = SCROLLBAR_WIDTH + LIST_CONTENT_RIGHT_PADDING
EMPTY_STATE_RIGHT_MARGIN = LIST_RIGHT_GUTTER

INPUT_RADIUS = 12
INPUT_PADDING_VERTICAL = 12
INPUT_PADDING_HORIZONTAL = 14
INPUT_LINE_HEIGHT = 22
INPUT_CHROME_HEIGHT = 26

EDIT_RADIUS = 8
EDIT_PADDING_VERTICAL = 4
EDIT_PADDING_HORIZONTAL = 6
# 内边距与边框共 10px，另留 1px 吸收文档行高取整。
EDIT_CHROME_HEIGHT = 11


# ---- 顶部、悬停提示与清空提示 -------------------------------------

CLEAR_BUTTON_SIZE = 26
CLEAR_BUTTON_RADIUS = 6
TRASH_ICON_SIZE = 20
TRASH_VIEWBOX = 24
TRASH_STROKE_WIDTH = 1.6

TOOLTIP_DELAY_MS = 400
TOOLTIP_OFFSET = 6
TOOLTIP_RADIUS = 8
TOOLTIP_PADDING_VERTICAL = 6
TOOLTIP_PADDING_HORIZONTAL = 10

NOTICE_GAP = 14
NOTICE_PADDING_VERTICAL = 10
NOTICE_PADDING_HORIZONTAL = 14
NOTICE_CONTENT_GAP = 16
NOTICE_LIFETIME_MS = 5000
NOTICE_FADE_IN_MS = 180
NOTICE_FADE_OUT_MS = 140


# ---- 动效 ---------------------------------------------------------

COMPLETE_CIRCLE_MS = 150
COMPLETE_TEXT_MS = 200
COMPLETE_PAUSE_MS = 40
COMPLETE_COLLAPSE_MS = 180
COMPLETE_REVEAL_MS = 150
DELETE_ROW_MS = 120
ADD_ROW_MS = 140
ROW_HOVER_DELAY_MS = 200
ROW_HOVER_IN_MS = 140
ROW_HOVER_OUT_MS = 80
ROW_HOVER_EMPHASIS_MS = 100
ROW_HOVER_OPACITY = 0.65
OVERLAY_IN_MS = 120
OVERLAY_OUT_MS = 90


def rgba(color: QColor) -> str:
    """返回 Qt 样式表可用的不透明/半透明颜色。"""
    return (
        f"rgba({color.red()}, {color.green()}, {color.blue()}, "
        f"{color.alpha()})"
    )


SCROLLBAR_STYLE = f"""
QScrollBar:vertical {{
    width: {SCROLLBAR_WIDTH}px;
    margin: 0;
    border: none;
    background: transparent;
}}
QScrollBar::handle:vertical {{
    min-height: {SCROLLBAR_MIN_HANDLE}px;
    border-radius: {SCROLLBAR_RADIUS}px;
    background: {rgba(SCROLLBAR_HANDLE)};
}}
QScrollBar::handle:vertical:hover {{
    background: {rgba(SCROLLBAR_HANDLE_HOVER)};
}}
QScrollBar::handle:vertical:disabled {{
    background: transparent;
}}
QScrollBar::add-line:vertical,
QScrollBar::sub-line:vertical {{
    height: 0;
    border: none;
    background: transparent;
}}
QScrollBar::add-page:vertical,
QScrollBar::sub-page:vertical {{
    background: transparent;
}}
"""
