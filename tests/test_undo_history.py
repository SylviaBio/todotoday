import unittest
from datetime import datetime, timezone

from todotoday.data import TodoItem
from todotoday.ui.undo_history import UndoHistory


def _item(text: str) -> TodoItem:
    return TodoItem(
        id=text,
        text=text,
        completed=False,
        created_at=datetime(2026, 1, 1, tzinfo=timezone.utc),
    )


def _snapshot(*texts: str) -> tuple[TodoItem, ...]:
    return tuple(_item(text) for text in texts)


class UndoHistoryTest(unittest.TestCase):
    def test_undo_restores_snapshot_and_moves_current_to_redo(self) -> None:
        history = UndoHistory()
        history.record(_snapshot("a"))
        current = _snapshot("a", "b")
        restored: list[tuple[TodoItem, ...]] = []

        changed = history.undo(current, lambda items: restored.append(tuple(items)))

        self.assertTrue(changed)
        self.assertEqual(restored, [_snapshot("a")])
        self.assertFalse(history.can_undo)
        self.assertTrue(history.can_redo)

        redo_restored: list[tuple[TodoItem, ...]] = []
        changed = history.redo(
            _snapshot("a"),
            lambda items: redo_restored.append(tuple(items)),
        )
        self.assertTrue(changed)
        self.assertEqual(redo_restored, [_snapshot("a", "b")])
        self.assertTrue(history.can_undo)
        self.assertFalse(history.can_redo)

    def test_new_record_clears_redo(self) -> None:
        history = UndoHistory()
        history.record(_snapshot("a"))
        history.undo(_snapshot("a", "b"), lambda items: None)
        self.assertTrue(history.can_redo)

        history.record(_snapshot("a", "b", "c"))

        self.assertTrue(history.can_undo)
        self.assertFalse(history.can_redo)

    def test_limit_keeps_newest_snapshots(self) -> None:
        history = UndoHistory(limit=3)
        for index in range(4):
            history.record(_snapshot(f"item-{index}"))

        restored: list[tuple[TodoItem, ...]] = []
        current = _snapshot("current")
        while history.undo(current, lambda items: restored.append(tuple(items))):
            current = tuple(restored[-1])

        self.assertEqual(
            [snapshot[0].text for snapshot in restored],
            ["item-3", "item-2", "item-1"],
        )
        self.assertFalse(history.can_undo)

    def test_empty_stacks_do_nothing(self) -> None:
        history = UndoHistory()
        calls: list[tuple[TodoItem, ...]] = []

        def restore(items) -> None:
            calls.append(tuple(items))

        self.assertFalse(history.undo(_snapshot("a"), restore))
        self.assertFalse(history.redo(_snapshot("a"), restore))
        self.assertEqual(calls, [])

    def test_failed_restore_leaves_stacks_unchanged(self) -> None:
        history = UndoHistory()
        history.record(_snapshot("before"))

        def failing_restore(items) -> None:
            raise OSError("disk full")

        with self.assertRaises(OSError):
            history.undo(_snapshot("after"), failing_restore)

        self.assertTrue(history.can_undo)
        self.assertFalse(history.can_redo)

        restored: list[tuple[TodoItem, ...]] = []
        self.assertTrue(
            history.undo(
                _snapshot("after"),
                lambda items: restored.append(tuple(items)),
            )
        )
        self.assertEqual(restored, [_snapshot("before")])

    def test_invalid_limit_is_rejected(self) -> None:
        for limit in (0, -1):
            with self.subTest(limit=limit):
                with self.assertRaises(ValueError):
                    UndoHistory(limit=limit)


if __name__ == "__main__":
    unittest.main()
