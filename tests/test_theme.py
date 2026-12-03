import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

from todotoday.ui import theme

_APP = QApplication.instance() or QApplication([])


class ThemeTest(unittest.TestCase):
    def test_body_font_uses_fallback_families_and_regular_weight(self) -> None:
        font = theme.font_for(theme.FONT_SIZE_BODY)
        self.assertEqual(font.families(), list(theme.FONT_FAMILIES))
        self.assertEqual(font.pixelSize(), 16)
        self.assertEqual(font.weight(), QFont.Weight.Normal)

    def test_item_text_is_softer_than_the_shared_primary_text(self) -> None:
        self.assertGreater(
            theme.TEXT_ITEM.lightness(),
            theme.TEXT_PRIMARY.lightness(),
        )

    def test_medium_weight_is_available_for_date_and_notice(self) -> None:
        font = theme.font_for(
            theme.FONT_SIZE_DATE,
            theme.FONT_WEIGHT_MEDIUM,
        )
        self.assertEqual(font.pixelSize(), 14)
        self.assertEqual(font.weight(), QFont.Weight.Medium)
        self.assertNotEqual(font.weight(), QFont.Weight.Bold)


if __name__ == "__main__":
    unittest.main()
