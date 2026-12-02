import os
import unittest
from datetime import date

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont, QPalette
from PySide6.QtWidgets import QApplication

from todotoday.ui import theme
from todotoday.ui.top_bar import ClearButton, TopBar, format_date

_APP = QApplication.instance() or QApplication([])


class TopBarTest(unittest.TestCase):
    def test_formats_date_with_fixed_chinese_weekday(self) -> None:
        self.assertEqual(format_date(date(2026, 12, 2)), "12月2日 周三")
        self.assertEqual(format_date(date(2026, 12, 7)), "12月7日 周一")
        self.assertEqual(format_date(date(2026, 12, 13)), "12月13日 周日")

    def test_refreshes_after_provider_date_changes(self) -> None:
        current = [date(2026, 12, 2)]
        bar = TopBar(today_provider=lambda: current[0])
        label = bar.date_label
        self.assertEqual(label.text(), "12月2日 周三")
        self.assertEqual(label.refresh_timer.interval(), 60_000)
        self.assertTrue(label.refresh_timer.isActive())

        current[0] = date(2026, 12, 3)
        label.refresh_date()
        self.assertEqual(label.text(), "12月3日 周四")
        bar.close()

    def test_header_fonts_and_clear_button_metrics(self) -> None:
        bar = TopBar(today_provider=lambda: date(2026, 12, 2))
        bar.resize(320, 26)
        bar.show()
        QApplication.processEvents()

        self.assertEqual(bar.height(), theme.HEADER_HEIGHT)
        self.assertEqual(bar.date_label.font().pixelSize(), 15)
        self.assertEqual(bar.date_label.font().weight(), QFont.Weight.Medium)
        self.assertEqual(
            bar.date_label.palette().color(QPalette.ColorRole.WindowText),
            theme.TEXT_DATE,
        )

        button = bar.clear_button
        self.assertIsInstance(button, ClearButton)
        self.assertEqual(button.size().width(), theme.CLEAR_BUTTON_SIZE)
        self.assertEqual(button.size().height(), theme.CLEAR_BUTTON_SIZE)
        self.assertEqual(button.text(), "")
        self.assertEqual(button.toolTip(), "")
        self.assertEqual(button.accessibleName(), "清空全部待办")
        self.assertEqual(
            button.mapTo(bar, button.rect().topLeft()).x(),
            bar.width() - theme.CLEAR_BUTTON_SIZE,
        )
        self.assertFalse(button.grab().isNull())
        bar.close()


if __name__ == "__main__":
    unittest.main()
