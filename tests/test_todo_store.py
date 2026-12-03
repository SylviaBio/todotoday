import json
import subprocess
import sys
import tempfile
import unittest
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

from todotoday.data import TodoItem, TodoStore

UTC = timezone.utc
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def _item_dict(
    item_id: str = "id-1",
    text: str = "text",
    completed: bool = False,
    created_at: str = "2026-01-01T00:00:00+00:00",
) -> dict[str, object]:
    return {
        "id": item_id,
        "text": text,
        "completed": completed,
        "created_at": created_at,
    }


class TodoStoreTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.path = Path(self._tmp.name) / "data" / "nested" / "todos.json"
        self.store = TodoStore(self.path)

    def _reload(self, path: Path | None = None) -> TodoStore:
        return TodoStore(path or self.path)

    def _ids(self, store: TodoStore | None = None) -> list[str]:
        return [item.id for item in (store or self.store).items()]

    def _assert_no_temp_files(self, directory: Path | None = None) -> None:
        directory = directory or self.path.parent
        if not directory.exists():
            return
        leftovers = [
            path.name for path in directory.iterdir() if path.name.endswith(".tmp")
        ]
        self.assertEqual(leftovers, [])

    # ---- 基础流程 -------------------------------------------------

    def test_missing_file_starts_empty_and_first_save_creates_parents(self) -> None:
        self.assertFalse(self.path.exists())
        self.assertFalse(self.path.parent.exists())
        self.assertEqual(self.store.items(), [])
        self.assertEqual(self.store.snapshot(), ())

        item = self.store.add("  first  ")
        self.assertEqual(item.text, "first")
        self.assertTrue(self.path.exists())
        self.assertTrue(self.path.parent.exists())
        self.assertEqual(self._ids(), [item.id])
        self._assert_no_temp_files()

    def test_add_strips_text_and_assigns_unique_utc_ids(self) -> None:
        first = self.store.add("  a  ")
        second = self.store.add("b")

        self.assertEqual(first.text, "a")
        self.assertFalse(first.completed)
        self.assertNotEqual(first.id, second.id)
        uuid.UUID(first.id)
        self.assertEqual(first.created_at.utcoffset(), timedelta(0))
        self.assertLess(first.created_at, second.created_at)
        self.assertEqual(self._ids(), [first.id, second.id])
        self.assertEqual(self._reload().snapshot(), self.store.snapshot())

    def test_add_rejects_blank_text_without_writing(self) -> None:
        for text in ("", "   ", "\n\t", None):
            with self.subTest(text=repr(text)):
                with self.assertRaises(ValueError):
                    self.store.add(text)
        self.assertEqual(self.store.items(), [])
        self.assertFalse(self.path.exists())

    def test_update_text_strips_and_rejects_blank(self) -> None:
        item = self.store.add("old")
        updated = self.store.update_text(item.id, "  new  ")
        self.assertEqual(updated.text, "new")
        self.assertEqual(updated.id, item.id)
        self.assertEqual(updated.created_at, item.created_at)
        self.assertEqual(self.store.get(item.id).text, "new")

        before = self.store.snapshot()
        for text in ("", "   ", "\n"):
            with self.subTest(text=repr(text)):
                with self.assertRaises(ValueError):
                    self.store.update_text(item.id, text)
        with self.assertRaises(KeyError):
            self.store.update_text("missing", "valid")
        self.assertEqual(self.store.snapshot(), before)
        self.assertEqual(self._reload().get(item.id).text, "new")

    def test_completion_and_toggle(self) -> None:
        first = self.store.add("a")
        second = self.store.add("b")

        done = self.store.set_completed(first.id, True)
        self.assertTrue(done.completed)
        self.assertTrue(self.store.get(first.id).completed)
        self.assertEqual(self._ids(), [second.id, first.id])

        self.assertTrue(self.store.set_completed(first.id, True).completed)
        self.assertFalse(self.store.set_completed(first.id, False).completed)

        toggled = self.store.toggle_completed(second.id)
        self.assertTrue(toggled.completed)
        self.assertTrue(self._reload().get(second.id).completed)

        with self.assertRaises(KeyError):
            self.store.toggle_completed("missing")
        with self.assertRaises(KeyError):
            self.store.set_completed("missing", True)
        with self.assertRaises(ValueError):
            self.store.set_completed(first.id, 1)

    def test_sorting_and_toggle_returns_to_creation_order(self) -> None:
        a = self.store.add("a")
        b = self.store.add("b")
        c = self.store.add("c")
        d = self.store.add("d")

        self.store.set_completed(b.id, True)
        self.store.set_completed(d.id, True)
        self.assertEqual(self._ids(), [a.id, c.id, b.id, d.id])

        self.store.toggle_completed(d.id)
        self.assertEqual(self._ids(), [a.id, c.id, d.id, b.id])

        self.store.toggle_completed(b.id)
        self.assertEqual(self._ids(), [a.id, b.id, c.id, d.id])
        self.assertEqual(self._reload().items(), self.store.items())

    def test_latest_completed_sinks_to_bottom_and_survives_reload(self) -> None:
        a = self.store.add("a")
        b = self.store.add("b")
        c = self.store.add("c")

        self.store.set_completed(c.id, True)
        self.assertEqual(self._ids(), [a.id, b.id, c.id])
        self.store.set_completed(a.id, True)
        self.assertEqual(self._ids(), [b.id, c.id, a.id])
        self.assertEqual(self._reload().items(), self.store.items())

        self.store.toggle_completed(b.id)
        self.assertEqual(self._ids(), [c.id, a.id, b.id])
        self.assertEqual(self._reload().items(), self.store.items())

    def test_delete_and_clear(self) -> None:
        first = self.store.add("a")
        second = self.store.add("b")

        self.store.delete(first.id)
        self.assertIsNone(self.store.get(first.id))
        self.assertEqual(self._ids(), [second.id])
        with self.assertRaises(KeyError):
            self.store.delete(first.id)

        self.store.delete(second.id)
        self.assertEqual(self.store.items(), [])
        self.store.clear()
        self.assertEqual(self.store.items(), [])
        self.assertEqual(self._reload().items(), [])
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["items"], [])
        self.store.clear()

    def test_reload_round_trip_preserves_fields_and_order(self) -> None:
        a = self.store.add("a")
        b = self.store.add("b")
        c = self.store.add("c")
        self.store.update_text(b.id, "B")
        self.store.set_completed(a.id, True)

        before = self.store.snapshot()
        reloaded = self._reload()
        self.assertEqual(reloaded.snapshot(), before)
        self.assertEqual(reloaded.items(), self.store.items())
        self.assertEqual(reloaded.get(c.id).text, "c")

    def test_json_schema_and_no_temp_leftovers(self) -> None:
        self.store.add("中文")
        payload = json.loads(self.path.read_text(encoding="utf-8"))
        self.assertEqual(payload["version"], 1)
        self.assertIsInstance(payload["items"], list)
        self.assertEqual(len(payload["items"]), 1)
        self.assertEqual(
            set(payload["items"][0]),
            {"id", "text", "completed", "created_at"},
        )
        self.assertEqual(payload["items"][0]["text"], "中文")
        self.assertIsInstance(payload["items"][0]["completed"], bool)
        created = datetime.fromisoformat(payload["items"][0]["created_at"])
        self.assertEqual(created.utcoffset(), timedelta(0))
        self._assert_no_temp_files()

    # ---- M5 恢复接口 ----------------------------------------------

    def test_snapshot_restore_for_undo(self) -> None:
        a = self.store.add("a")
        b = self.store.add("b")
        c = self.store.add("c")
        before = self.store.snapshot()

        self.store.update_text(b.id, "B")
        self.store.delete(a.id)
        self.store.toggle_completed(c.id)
        self.store.restore(before)

        self.assertEqual(self.store.snapshot(), before)
        self.assertEqual(self._reload().snapshot(), before)

    def test_restore_rejects_invalid_items_without_changing_state(self) -> None:
        self.store.add("keep")
        before_snapshot = self.store.snapshot()
        before_bytes = self.path.read_bytes()
        now = datetime.now(UTC)
        duplicate_a = TodoItem("dup", "one", False, now)
        duplicate_b = TodoItem("dup", "two", False, now)
        blank = TodoItem("blank", "x", False, now)
        object.__setattr__(blank, "text", "   ")

        invalid_cases = [
            [duplicate_a, duplicate_b],
            [blank],
            ["not an item"],
            None,
        ]
        for items in invalid_cases:
            with self.subTest(items=items):
                with self.assertRaises(ValueError):
                    self.store.restore(items)
                self.assertEqual(self.store.snapshot(), before_snapshot)
                self.assertEqual(self.path.read_bytes(), before_bytes)

    def test_restore_strips_text_and_normalizes_time(self) -> None:
        item = TodoItem(
            id="keep-id",
            text="x",
            completed=False,
            created_at=datetime(2026, 1, 1, 8, 0, 0),
        )
        object.__setattr__(item, "text", "  trimmed  ")
        self.store.restore([item])
        restored = self.store.snapshot()[0]
        self.assertEqual(restored.id, "keep-id")
        self.assertEqual(restored.text, "trimmed")
        self.assertEqual(restored.created_at.utcoffset(), timedelta(0))

    # ---- 损坏文件 -------------------------------------------------

    def _corrupt_store(
        self, raw: str | bytes, case: str
    ) -> tuple[TodoStore, Path, Path]:
        path = Path(self._tmp.name) / "corrupt" / case / "todos.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        if isinstance(raw, bytes):
            path.write_bytes(raw)
        else:
            path.write_text(raw, encoding="utf-8")
        original = path.read_bytes()

        store = TodoStore(path)
        backup = path.with_name(f"{path.name}.corrupt")
        self.assertFalse(path.exists())
        self.assertTrue(backup.exists())
        self.assertEqual(backup.read_bytes(), original)
        self.assertEqual(store.items(), [])
        self.assertEqual(store.snapshot(), ())
        self._assert_no_temp_files(path.parent)
        return store, path, backup

    def test_valid_empty_document_loads_without_backup(self) -> None:
        path = Path(self._tmp.name) / "valid-empty" / "todos.json"
        path.parent.mkdir(parents=True)
        path.write_text('{"version": 1, "items": []}', encoding="utf-8")
        store = TodoStore(path)
        self.assertEqual(store.items(), [])
        self.assertTrue(path.exists())
        self.assertFalse(path.with_name("todos.json.corrupt").exists())

    def test_corrupt_files_are_backed_up_and_recovered(self) -> None:
        cases = {
            "invalid-json": "{not json",
            "missing-version": json.dumps({"items": []}),
            "unsupported-version": json.dumps({"version": 2, "items": []}),
            "string-version": json.dumps({"version": "1", "items": []}),
            "items-not-list": json.dumps({"version": 1, "items": {}}),
            "item-not-object": json.dumps({"version": 1, "items": ["x"]}),
            "missing-field": json.dumps(
                {"version": 1, "items": [{"id": "x", "text": "y", "completed": False}]}
            ),
            "wrong-completed-type": json.dumps(
                {"version": 1, "items": [_item_dict(completed="false")]}
            ),
            "duplicate-id": json.dumps(
                {"version": 1, "items": [_item_dict(), _item_dict(text="other")]}
            ),
            "blank-text": json.dumps(
                {"version": 1, "items": [_item_dict(text="   ")]}
            ),
            "bad-created-at": json.dumps(
                {"version": 1, "items": [_item_dict(created_at="not-a-date")]}
            ),
            "empty-id": json.dumps(
                {"version": 1, "items": [_item_dict(item_id="   ")]}
            ),
        }
        for case, raw in cases.items():
            with self.subTest(case=case):
                self._corrupt_store(raw, case)

    def test_invalid_utf8_is_backed_up(self) -> None:
        self._corrupt_store(b"\xff\xfe\x00", "invalid-utf8")

    def test_repeated_corruption_does_not_overwrite_backup(self) -> None:
        path = Path(self._tmp.name) / "repeat" / "todos.json"
        path.parent.mkdir(parents=True)
        path.write_text("{bad", encoding="utf-8")
        TodoStore(path)
        first_backup = path.with_name("todos.json.corrupt")
        first_bytes = first_backup.read_bytes()

        path.write_text("{worse", encoding="utf-8")
        TodoStore(path)
        second_backup = path.with_name("todos.json.corrupt.1")
        self.assertTrue(first_backup.exists())
        self.assertTrue(second_backup.exists())
        self.assertEqual(first_backup.read_bytes(), first_bytes)
        self.assertEqual(second_backup.read_bytes(), b"{worse")

    def test_recovered_store_can_save_again(self) -> None:
        store, path, _ = self._corrupt_store("{bad", "recover")
        item = store.add("after recovery")
        self.assertTrue(path.exists())
        self.assertEqual(self._reload(path).get(item.id).text, "after recovery")

    # ---- 写入失败与子进程强退 -------------------------------------

    def test_save_failure_rolls_back_memory_and_keeps_old_file(self) -> None:
        item = self.store.add("before")
        before_snapshot = self.store.snapshot()
        before_bytes = self.path.read_bytes()

        with mock.patch(
            "todotoday.data.store.os.replace", side_effect=OSError("disk full")
        ):
            with self.assertRaises(OSError):
                self.store.add("after")

        self.assertEqual(self.store.snapshot(), before_snapshot)
        self.assertEqual(self.store.items(), [item])
        self.assertEqual(self.path.read_bytes(), before_bytes)
        self._assert_no_temp_files()

        later = self.store.add("later")
        self.assertEqual(self._reload().get(later.id).text, "later")

    def test_subprocess_kill_does_not_lose_saved_data(self) -> None:
        parent_item = self.store.add("parent")
        child_code = (
            "import sys, time\n"
            "from pathlib import Path\n"
            "from todotoday.data import TodoStore\n"
            "store = TodoStore(Path(sys.argv[1]))\n"
            "store.add('来自子进程')\n"
            "print('saved', flush=True)\n"
            "time.sleep(60)\n"
        )
        proc = subprocess.Popen(
            [sys.executable, "-c", child_code, str(self.path)],
            cwd=PROJECT_ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
        try:
            line = proc.stdout.readline()
            if line.strip() != "saved":
                proc.kill()
                _, stderr = proc.communicate(timeout=10)
                self.fail(f"子进程未完成保存: {stderr}")
            proc.kill()
            proc.communicate(timeout=10)
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.communicate(timeout=10)

        reloaded = self._reload()
        reloaded_items = reloaded.items()
        self.assertEqual(
            [item.text for item in reloaded_items],
            ["parent", "来自子进程"],
        )
        self.assertEqual(
            self._ids(reloaded),
            [parent_item.id, reloaded_items[1].id],
        )
        json.loads(self.path.read_text(encoding="utf-8"))
        self._assert_no_temp_files()

    def test_add_succeeds_when_existing_created_at_is_datetime_max(
        self,
    ) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(
            json.dumps(
                {
                    "version": 1,
                    "items": [
                        {
                            "id": "max-item",
                            "text": "max timestamp",
                            "completed": False,
                            "created_at": "9999-12-31T23:59:59.999999+00:00",
                        }
                    ],
                }
            ),
            encoding="utf-8",
        )
        store = self._reload()
        added = store.add("after max")
        self.assertEqual(
            [item.text for item in store.items()],
            ["max timestamp", "after max"],
        )
        self.assertEqual(self._reload().get(added.id).text, "after max")

    def test_unreadable_path_starts_empty_without_crashing(self) -> None:
        dir_path = Path(self._tmp.name) / "as_dir"
        dir_path.mkdir()
        dir_store = TodoStore(dir_path)
        self.assertEqual(dir_store.items(), [])
        self.assertTrue(dir_path.is_dir())

        self.store.add("existing")
        with mock.patch.object(
            Path, "read_text", side_effect=PermissionError("denied")
        ):
            unreadable_store = TodoStore(self.path)
        self.assertEqual(unreadable_store.items(), [])
        self.assertTrue(self.path.exists())
        self.assertFalse(
            self.path.with_name(f"{self.path.name}.corrupt").exists()
        )

    def test_startup_cleans_stale_temp_files_only(self) -> None:
        self.store.add("keep me")
        stale = self.path.with_name(f".{self.path.name}.stale123.tmp")
        stale.write_text("partial", encoding="utf-8")
        unrelated = self.path.with_name(".other.tmp")
        unrelated.write_text("other", encoding="utf-8")

        reloaded = self._reload()
        self.assertEqual([item.text for item in reloaded.items()], ["keep me"])
        self.assertFalse(stale.exists())
        self.assertTrue(unrelated.exists())

    def test_data_layer_does_not_import_pyside6(self) -> None:
        code = (
            "import sys\n"
            "import todotoday.data\n"
            "assert 'PySide6' not in sys.modules, sorted(sys.modules)\n"
        )
        result = subprocess.run(
            [sys.executable, "-c", code],
            cwd=PROJECT_ROOT,
            capture_output=True,
            text=True,
            timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
