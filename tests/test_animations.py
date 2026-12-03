import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QEvent, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QGraphicsOpacityEffect

from todotoday.data import TodoStore
from todotoday.ui import theme
from todotoday.ui.todo_row import TodoRow
from todotoday.ui.todo_view import TodoView

_APP = QApplication.instance() or QApplication([])


class CompletionMotionTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "todos.json"
        self.store = TodoStore(self.path)
        self.first = self.store.add("first")
        self.second = self.store.add("second")
        self.view = TodoView(self.store, animations_enabled=True)
        self.view.resize(320, 420)
        self.view.show()
        QApplication.processEvents()

    def tearDown(self) -> None:
        self.view.close()
        self.view.deleteLater()
        QApplication.processEvents()

    def _rows(self) -> list[TodoRow]:
        return sorted(
            self.view.findChildren(TodoRow),
            key=lambda row: row.y(),
        )

    def test_completion_persists_first_then_animates_progress(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)

        self.assertTrue(self.store.get(self.first.id).completed)
        self.assertTrue(TodoStore(self.path).get(self.first.id).completed)
        self.assertTrue(self.view.history.can_undo)
        self.assertTrue(self.view.row_animation_active)
        self.assertIs(self.view._rows_by_id[self.first.id], row)

        QTest.qWait(40)
        self.assertGreater(row.circle.completion_progress(), 0.0)
        self.assertLess(row.circle.completion_progress(), 1.0)
        self.assertGreater(row.label.completion_progress(), 0.0)
        self.assertLess(row.label.completion_progress(), 1.0)
        self.assertEqual(row.height(), 40)
        self.assertEqual(self.view.findChildren(QGraphicsOpacityEffect), [])

        self.view.finish_animations()
        self.assertFalse(self.view.row_animation_active)
        rows = self._rows()
        self.assertEqual([row.item.id for row in rows], [self.second.id, self.first.id])
        completed = self.view._rows_by_id[self.first.id]
        self.assertTrue(completed.item.completed)
        self.assertEqual(completed.label.completion_progress(), 1.0)
        self.assertEqual(completed.circle.completion_progress(), 1.0)

    def test_latest_checked_item_sinks_below_existing_completed(self) -> None:
        self.view._toggle_item(self.second.id)
        QTest.qWait(650)
        self.assertEqual(
            [row.item.id for row in self._rows()],
            [self.first.id, self.second.id],
        )

        self.view._toggle_item(self.first.id)
        QTest.qWait(650)
        self.assertEqual(
            [row.item.id for row in self._rows()],
            [self.second.id, self.first.id],
        )

    def test_completion_sinks_and_reveals_after_sequence(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(650)

        self.assertFalse(self.view.row_animation_active)
        rows = self._rows()
        self.assertEqual(
            [item.item.id for item in rows],
            [self.second.id, self.first.id],
        )
        completed = rows[-1]
        self.assertTrue(completed.item.completed)
        self.assertEqual(completed.visual_opacity(), 1.0)
        self.assertEqual(completed.height(), 40)
        self.assertEqual(completed.label.completion_progress(), 1.0)

    def test_repeating_circle_settles_and_toggles_back_immediately(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(30)
        self.assertTrue(self.view.row_animation_active)

        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertFalse(self.store.get(self.first.id).completed)
        self.assertFalse(self.view.row_animation_active)
        self.assertEqual(
            self.view._rows_by_id[self.first.id].item.completed,
            False,
        )

        QTest.qWait(500)
        self.assertFalse(self.store.get(self.first.id).completed)
        self.assertEqual(len(self._rows()), 2)

    def test_clicking_another_row_settles_old_animation(self) -> None:
        first_row = self.view._rows_by_id[self.first.id]
        second_row = self.view._rows_by_id[self.second.id]
        QTest.mouseClick(first_row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(30)

        QTest.mouseClick(second_row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(20)
        self.assertTrue(self.store.get(self.first.id).completed)
        self.assertTrue(self.store.get(self.second.id).completed)
        self.assertTrue(self.view.row_animation_active)

        self.view.finish_animations()
        self.assertFalse(self.view.row_animation_active)
        self.assertEqual(
            [row.item.id for row in self._rows()],
            [self.first.id, self.second.id],
        )

    def test_undo_interrupts_completion_and_settles(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(30)
        self.assertTrue(self.view.row_animation_active)

        self.assertTrue(self.view.undo())
        self.assertFalse(self.store.get(self.first.id).completed)
        self.assertFalse(self.view.row_animation_active)
        self.assertEqual(
            self.view._rows_by_id[self.first.id].item.completed,
            False,
        )

        QTest.qWait(500)
        self.assertFalse(self.store.get(self.first.id).completed)

    def test_add_persists_then_reveals_new_row(self) -> None:
        self.view.input.setText("third")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)

        items = self.store.items()
        self.assertEqual([item.text for item in items], ["first", "second", "third"])
        self.assertEqual(
            [item.text for item in TodoStore(self.path).items()],
            ["first", "second", "third"],
        )
        new_row = self.view._rows_by_id[items[-1].id]
        self.assertTrue(self.view.row_animation_active)
        self.assertLess(new_row.visual_opacity(), 1.0)

        QTest.qWait(40)
        self.assertGreater(new_row.visual_opacity(), 0.0)
        self.assertLess(new_row.visual_opacity(), 1.0)
        self.assertLess(new_row.height(), 40)

        QTest.qWait(180)
        self.assertFalse(self.view.row_animation_active)
        self.assertEqual(new_row.height(), 40)
        self.assertEqual(new_row.visual_opacity(), 1.0)

    def test_natural_row_height_uses_row_content_width(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        viewport_width = self.view._scroll_area.viewport().width()
        row_width = row.width()
        self.assertEqual(
            viewport_width - row_width,
            theme.LIST_CONTENT_RIGHT_PADDING,
        )

        boundary_text = None
        for char in ("W", "m", "a", "i", "测", "0"):
            for count in range(1, 300):
                text = char * count
                row.label.setText(text)
                if (
                    row.heightForWidth(viewport_width)
                    != row.heightForWidth(row_width)
                ):
                    boundary_text = text
                    break
            if boundary_text is not None:
                break
        self.assertIsNotNone(boundary_text)

        # 自然高度必须按行实际宽度计算；按视口宽度会多算 7px，
        # 恰好卡在换行临界点的文本在动画结束重排时会跳一行。
        self.assertEqual(
            self.view._natural_row_height(row),
            row.heightForWidth(row_width),
        )

    def test_delete_persists_then_fades_and_collapses(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)

        self.assertIsNone(self.store.get(self.first.id))
        self.assertIsNone(TodoStore(self.path).get(self.first.id))
        self.assertTrue(self.view.undo)
        self.assertTrue(self.view.history.can_undo)
        self.assertTrue(self.view.row_animation_active)

        QTest.qWait(40)
        self.assertLess(row.visual_opacity(), 1.0)
        self.assertLess(row.height(), 40)

        QTest.qWait(120)
        self.assertFalse(self.view.row_animation_active)
        self.assertNotIn(self.first.id, self.view._rows_by_id)
        self.assertEqual(len(self._rows()), 1)

    def test_add_interrupts_previous_reveal(self) -> None:
        self.view.input.setText("third")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        QTest.qWait(20)
        self.view.input.setText("fourth")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        QTest.qWait(20)

        self.assertEqual(
            [item.text for item in self.store.items()],
            ["first", "second", "third", "fourth"],
        )
        self.assertEqual(len(self._rows()), 4)
        self.view.finish_animations()
        self.assertEqual(
            [row.height() for row in self._rows()],
            [40, 40, 40, 40],
        )

    def test_delete_undo_interrupts_and_restores(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        row.set_delete_hovered(True)
        QTest.mouseClick(row.delete_button, Qt.MouseButton.LeftButton)
        QTest.qWait(30)
        self.assertTrue(self.view.row_animation_active)

        self.assertTrue(self.view.undo())
        self.assertIsNotNone(self.store.get(self.first.id))
        self.assertFalse(self.view.row_animation_active)
        self.assertIn(self.first.id, self.view._rows_by_id)

    def test_delete_hover_delay_and_emphasis(self) -> None:
        self.view._hover_timer.stop()
        row = self.view._rows_by_id[self.first.id]
        button = row.delete_button
        width = button.width()

        row.set_delete_hovered(True)
        self.assertTrue(button.is_hovered())
        QTest.qWait(150)
        self.assertEqual(button.hover_opacity(), 0.0)
        QTest.qWait(120)
        self.assertGreater(button.hover_opacity(), 0.0)
        self.assertLess(button.hover_opacity(), theme.ROW_HOVER_OPACITY)
        QTest.qWait(160)
        self.assertAlmostEqual(
            button.hover_opacity(),
            theme.ROW_HOVER_OPACITY,
        )

        QApplication.sendEvent(button, QEvent(QEvent.Type.Enter))
        QTest.qWait(50)
        self.assertGreater(button.hover_opacity(), theme.ROW_HOVER_OPACITY)
        self.assertLess(button.hover_opacity(), 1.0)
        QTest.qWait(80)
        self.assertAlmostEqual(button.hover_opacity(), 1.0)

        QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
        QTest.qWait(50)
        self.assertGreater(button.hover_opacity(), theme.ROW_HOVER_OPACITY)
        self.assertLess(button.hover_opacity(), 1.0)
        QTest.qWait(80)
        self.assertAlmostEqual(
            button.hover_opacity(),
            theme.ROW_HOVER_OPACITY,
        )

        row.set_delete_hovered(False)
        self.assertFalse(button.is_hovered())
        QTest.qWait(30)
        self.assertGreater(button.hover_opacity(), 0.0)
        self.assertLess(button.hover_opacity(), theme.ROW_HOVER_OPACITY)
        QTest.qWait(80)
        self.assertLess(button.hover_opacity(), 0.01)
        self.assertEqual(button.width(), width)
        self.assertEqual(width, 24)

    def test_leaving_row_cancels_pending_delete_hover_delay(self) -> None:
        self.view._hover_timer.stop()
        row = self.view._rows_by_id[self.first.id]
        button = row.delete_button

        row.set_delete_hovered(True)
        QTest.qWait(100)
        row.set_delete_hovered(False)
        self.assertFalse(button.is_hovered())
        QTest.qWait(150)
        self.assertEqual(button.hover_opacity(), 0.0)
        QTest.qWait(220)
        self.assertEqual(button.hover_opacity(), 0.0)

    def test_tooltip_fades_in_and_out(self) -> None:
        self.view._clear_tip_timer.setInterval(0)
        QApplication.sendEvent(
            self.view.clear_button,
            QEvent(QEvent.Type.Enter),
        )
        QTest.qWait(30)
        tip = self.view.clear_tooltip
        self.assertTrue(tip.isVisible())
        self.assertGreater(tip.opacity(), 0.0)
        self.assertLess(tip.opacity(), 1.0)

        QTest.qWait(130)
        self.assertEqual(tip.opacity(), 1.0)
        QApplication.sendEvent(
            self.view.clear_button,
            QEvent(QEvent.Type.Leave),
        )
        QTest.qWait(30)
        self.assertTrue(tip.isVisible())
        self.assertGreater(tip.opacity(), 0.0)
        self.assertLess(tip.opacity(), 1.0)
        QTest.qWait(100)
        self.assertFalse(tip.isVisible())
        self.assertEqual(tip.opacity(), 0.0)

    def test_clear_notice_fades_in_and_out_with_history_intact(self) -> None:
        expected = self.store.items()
        self.view.clear_all()
        notice = self.view.clear_notice
        self.assertTrue(notice.isVisible())
        QTest.qWait(30)
        self.assertGreater(notice.opacity(), 0.0)
        self.assertLess(notice.opacity(), 1.0)
        self.assertEqual(notice.text_label.opacity(), notice.opacity())
        self.assertEqual(notice.undo_button.opacity(), notice.opacity())

        QTest.qWait(200)
        self.assertEqual(notice.opacity(), 1.0)
        self.view._hide_clear_notice()
        QTest.qWait(30)
        self.assertTrue(notice.isVisible())
        self.assertGreater(notice.opacity(), 0.0)
        self.assertLess(notice.opacity(), 1.0)
        QTest.qWait(150)
        self.assertFalse(notice.isVisible())
        self.assertTrue(self.view.history.can_undo)

        self.assertTrue(self.view.undo())
        self.assertEqual(self.store.items(), expected)

    def test_uncomplete_is_immediate_without_collapse(self) -> None:
        self.store.set_completed(self.first.id, True)
        self.view.refresh()
        QApplication.processEvents()
        row = self.view._rows_by_id[self.first.id]
        self.assertEqual(row.circle.completion_progress(), 1.0)

        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QApplication.processEvents()
        self.assertFalse(self.store.get(self.first.id).completed)
        self.assertFalse(self.view.row_animation_active)
        self.assertFalse(self.view._rows_by_id[self.first.id].item.completed)
        self.assertEqual(
            self.view._rows_by_id[self.first.id]
            .circle.completion_progress(),
            0.0,
        )


if __name__ == "__main__":
    unittest.main()
