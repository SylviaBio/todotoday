import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtWidgets import QApplication

from todotoday.ui.wrapping_label import WrappingLabel

_APP = QApplication.instance() or QApplication([])


class WrappingLabelTest(unittest.TestCase):
    def test_text_round_trip(self) -> None:
        label = WrappingLabel("hello")
        self.assertEqual(label.text(), "hello")
        label.setText("world")
        self.assertEqual(label.text(), "world")

    def test_long_unbroken_text_wraps_narrower(self) -> None:
        label = WrappingLabel("A" * 240)
        narrow = label.heightForWidth(120)
        wide = label.heightForWidth(480)
        line_height = label.fontMetrics().height()
        self.assertGreater(narrow, wide)
        self.assertGreater(narrow, line_height * 2)
        self.assertEqual(label.hasHeightForWidth(), True)

    def test_long_chinese_text_wraps(self) -> None:
        label = WrappingLabel("这是一段很长的中文待办内容，用来验证换行是否正常工作。" * 6)
        narrow = label.heightForWidth(100)
        wide = label.heightForWidth(400)
        self.assertGreater(narrow, wide)
        self.assertGreater(narrow, label.fontMetrics().height() * 2)

    def test_set_text_updates_height(self) -> None:
        label = WrappingLabel("短")
        short = label.heightForWidth(120)
        label.setText("A" * 240)
        self.assertGreater(label.heightForWidth(120), short)

    def test_minimum_size_hint_is_one_line(self) -> None:
        label = WrappingLabel("A" * 240)
        hint = label.minimumSizeHint()
        self.assertEqual(hint.width(), 0)
        self.assertGreaterEqual(hint.height(), label.fontMetrics().height())

    def test_paint_and_resize_do_not_crash(self) -> None:
        label = WrappingLabel("A" * 240)
        height = label.heightForWidth(120)
        label.resize(120, height)
        label.show()
        QApplication.processEvents()
        pixmap = label.grab()
        self.assertFalse(pixmap.isNull())
        self.assertEqual(label.width(), 120)
        label.close()

    def test_explicit_newline_preserves_text_and_increases_height(self) -> None:
        label = WrappingLabel("第一行\n第二行")
        self.assertEqual(label.text(), "第一行\n第二行")
        single = WrappingLabel("第一行").heightForWidth(300)
        self.assertGreater(label.heightForWidth(300), single)

    def test_consecutive_empty_lines_add_height(self) -> None:
        one_blank = WrappingLabel("a\n\nb").heightForWidth(300)
        no_blank = WrappingLabel("a\nb").heightForWidth(300)
        self.assertGreater(one_blank, no_blank)

    def test_crlf_and_cr_are_normalized(self) -> None:
        label = WrappingLabel("a\r\nb\rc")
        self.assertEqual(label.text(), "a\nb\nc")
        self.assertEqual(label.heightForWidth(300), WrappingLabel("a\nb\nc").heightForWidth(300))

    def test_multiline_text_paints_without_crash(self) -> None:
        label = WrappingLabel("a\n\nb\r\nc")
        label.resize(220, label.heightForWidth(220))
        label.show()
        QApplication.processEvents()
        self.assertFalse(label.grab().isNull())
        label.close()


if __name__ == "__main__":
    unittest.main()
