import os
import tempfile
import unittest
from pathlib import Path

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QElapsedTimer, QEvent, Qt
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

    def test_new_row_scrolls_into_view_after_reveal(self) -> None:
        for index in range(20):
            self.store.add(f"bulk {index}")
        self.view.refresh()
        QApplication.processEvents()

        scroll = self.view._scroll_area
        scroll.verticalScrollBar().setValue(0)
        QApplication.processEvents()
        self.assertGreater(scroll.verticalScrollBar().maximum(), 0)

        self.view.input.setText("new one")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        QTest.qWait(400)

        new_row = next(
            row
            for row in self.view.findChildren(TodoRow)
            if row.item.text == "new one"
        )
        position = new_row.mapTo(
            scroll.viewport(),
            new_row.rect().topLeft(),
        )
        self.assertGreaterEqual(position.y(), 0)
        self.assertLessEqual(
            position.y() + new_row.height(),
            scroll.viewport().height(),
        )

    def test_add_keeps_scroll_until_new_row_reveals(self) -> None:
        for index in range(20):
            self.store.add(f"bulk {index}")
        self.view.refresh()
        QApplication.processEvents()

        scroll = self.view._scroll_area
        bar = scroll.verticalScrollBar()
        bar.setValue(200)
        QApplication.processEvents()
        start = bar.value()
        self.assertGreater(start, 0)

        seen_values: list[int] = []
        seen_maxima: list[int] = []
        bar.valueChanged.connect(seen_values.append)
        bar.rangeChanged.connect(lambda _min, maximum: seen_maxima.append(maximum))

        self.view.input.setText("middle add")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)

        # 同步阶段和动画期间都不应先掉回顶部，结束后一次直接滚到底部。
        self.assertEqual(bar.value(), start)
        QTest.qWait(60)
        self.assertEqual(bar.value(), start)

        QTest.qWait(300)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertTrue(all(value >= start for value in seen_values))
        self.assertTrue(all(maximum > 0 for maximum in seen_maxima))
        new_row = next(
            row
            for row in self.view.findChildren(TodoRow)
            if row.item.text == "middle add"
        )
        position = new_row.mapTo(scroll.viewport(), new_row.rect().topLeft())
        self.assertGreaterEqual(position.y(), 0)
        self.assertLessEqual(
            position.y() + new_row.height(),
            scroll.viewport().height(),
        )

    def test_add_at_bottom_adjusts_without_jumping_to_top(self) -> None:
        for index in range(20):
            self.store.add(f"bulk {index}")
        self.view.refresh()
        QApplication.processEvents()

        bar = self.view._scroll_area.verticalScrollBar()
        bar.setValue(bar.maximum())
        QApplication.processEvents()
        start = bar.value()
        self.assertGreater(start, 0)

        seen_values: list[int] = []
        bar.valueChanged.connect(seen_values.append)

        self.view.input.setText("bottom add")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        self.assertEqual(bar.value(), start)
        QTest.qWait(60)
        self.assertEqual(bar.value(), start)

        QTest.qWait(300)
        self.assertGreater(bar.value(), start)
        self.assertEqual(bar.value(), bar.maximum())
        self.assertTrue(all(value >= start for value in seen_values))

    def test_toggle_and_delete_in_middle_keep_scroll_position(self) -> None:
        for index in range(20):
            self.store.add(f"bulk {index}")
        self.view.refresh()
        QApplication.processEvents()

        bar = self.view._scroll_area.verticalScrollBar()
        bar.setValue(200)
        QApplication.processEvents()
        start = bar.value()
        self.assertGreater(start, 0)

        seen_values: list[int] = []
        seen_ranges: list[tuple[int, int]] = []
        bar.valueChanged.connect(seen_values.append)
        bar.rangeChanged.connect(
            lambda minimum, maximum: seen_ranges.append((minimum, maximum))
        )

        start_maximum = bar.maximum()
        middle_id = self.store.items()[8].id
        self.view._toggle_item(middle_id)
        QTest.qWait(700)
        self.assertEqual(bar.value(), start)
        self.assertEqual(bar.maximum(), start_maximum)
        self.assertEqual(seen_ranges, [])
        self.assertEqual(
            self.view._list_layout.contentsMargins().bottom(),
            0,
        )

        next_id = self.store.items()[8].id
        self.view._delete_item(next_id)
        QTest.qWait(250)
        self.assertEqual(bar.value(), start)
        self.assertEqual(seen_values, [])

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

    def test_add_during_completion_animation_keeps_input_focus(self) -> None:
        row = self.view._rows_by_id[self.first.id]
        QTest.mouseClick(row.circle, Qt.MouseButton.LeftButton)
        QTest.qWait(100)
        self.assertTrue(self.view.row_animation_active)

        self.view.input.setFocus()
        QApplication.processEvents()
        self.assertIs(QApplication.focusWidget(), self.view.input)

        self.view.input.setText("third")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        self.assertIs(QApplication.focusWidget(), self.view.input)
        QTest.qWait(50)
        self.assertIs(QApplication.focusWidget(), self.view.input)

        # 动画期间连续回车也应保持输入框焦点，便于连续录入。
        self.view.input.setText("fourth")
        QTest.keyClick(self.view.input, Qt.Key.Key_Return)
        QTest.qWait(50)
        self.assertIs(QApplication.focusWidget(), self.view.input)
        QTest.qWait(200)
        self.assertIs(QApplication.focusWidget(), self.view.input)
        self.assertEqual(
            [item.text for item in self.store.items()],
            ["second", "third", "fourth", "first"],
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
        # 悬停延迟期内不应有任何透明度变化。
        self.assertEqual(button.hover_opacity(), 0.0)

        # 用等待状态代替固定 sleep，避免机器负载高时 150/120ms 采样超时误报。
        elapsed = QElapsedTimer()
        elapsed.start()
        self.assertTrue(
            self._wait_hover_opacity(button, lambda value: value > 0.0)
        )
        self.assertGreaterEqual(elapsed.elapsed(), 150)
        self.assertTrue(
            self._wait_hover_opacity(
                button,
                lambda value: value >= theme.ROW_HOVER_OPACITY - 1e-6,
            )
        )
        self.assertAlmostEqual(
            button.hover_opacity(),
            theme.ROW_HOVER_OPACITY,
            delta=1e-3,
        )

        QApplication.sendEvent(button, QEvent(QEvent.Type.Enter))
        self.assertTrue(
            self._wait_hover_opacity(
                button,
                lambda value: value > theme.ROW_HOVER_OPACITY,
            )
        )
        self.assertTrue(
            self._wait_hover_opacity(
                button,
                lambda value: value >= 1.0 - 1e-6,
            )
        )
        self.assertAlmostEqual(button.hover_opacity(), 1.0, delta=1e-3)

        QApplication.sendEvent(button, QEvent(QEvent.Type.Leave))
        self.assertTrue(
            self._wait_hover_opacity(
                button,
                lambda value: value <= theme.ROW_HOVER_OPACITY + 1e-6,
            )
        )
        self.assertAlmostEqual(
            button.hover_opacity(),
            theme.ROW_HOVER_OPACITY,
            delta=1e-3,
        )

        row.set_delete_hovered(False)
        self.assertFalse(button.is_hovered())
        self.assertTrue(
            self._wait_hover_opacity(
                button,
                lambda value: value <= 0.001,
            )
        )
        self.assertLess(button.hover_opacity(), 0.01)
        self.assertEqual(button.width(), width)
        self.assertEqual(width, 24)

    @staticmethod
    def _wait_hover_opacity(
        button,
        condition,
        timeout_ms: int = 2000,
    ) -> bool:
        waited = 0
        while waited <= timeout_ms:
            if condition(button.hover_opacity()):
                return True
            QTest.qWait(10)
            waited += 10
        return condition(button.hover_opacity())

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
        tip = self.view.clear_tooltip
        faded: list[float] = []
        tip._fade.valueChanged.connect(
            lambda value: faded.append(float(value))
        )

        self.view._clear_tip_timer.setInterval(0)
        QApplication.sendEvent(
            self.view.clear_button,
            QEvent(QEvent.Type.Enter),
        )
        self.assertTrue(self._wait(tip.isVisible))
        self.assertTrue(self._wait(lambda: tip.opacity() >= 1.0))
        self.assertEqual(tip.opacity(), 1.0)
        self.assertTrue(
            any(0.0 < value < 1.0 for value in faded),
            "淡入应存在中间帧",
        )

        QApplication.sendEvent(
            self.view.clear_button,
            QEvent(QEvent.Type.Leave),
        )
        self.assertTrue(self._wait(lambda: not tip.isVisible()))
        self.assertEqual(tip.opacity(), 0.0)
        self.assertGreaterEqual(
            sum(1 for value in faded if 0.0 < value < 1.0),
            2,
        )

    @staticmethod
    def _wait(condition, timeout_ms: int = 2000) -> bool:
        waited = 0
        while waited <= timeout_ms:
            if condition():
                return True
            QTest.qWait(10)
            waited += 10
        return condition()

    def test_clear_notice_fades_in_and_out_with_history_intact(self) -> None:
        expected = self.store.items()
        self.view.clear_all()
        notice = self.view.clear_notice
        self.assertTrue(notice.isVisible())
        self.assertTrue(self._wait(lambda: notice.opacity() >= 1.0))
        self.assertEqual(notice.opacity(), 1.0)
        self.assertEqual(notice.text_label.opacity(), notice.opacity())
        self.assertEqual(notice.undo_button.opacity(), notice.opacity())

        self.view._hide_clear_notice()
        self.assertTrue(self._wait(lambda: not notice.isVisible()))
        self.assertEqual(notice.opacity(), 0.0)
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
