import os
import sys
import unittest
from pathlib import Path
from unittest import mock

from todotoday.data.paths import default_data_path


class DefaultDataPathTest(unittest.TestCase):
    def test_macos_returns_full_file_path(self) -> None:
        with (
            mock.patch.object(sys, "platform", "darwin"),
            mock.patch.object(Path, "home", return_value=Path("/Users/test")),
        ):
            self.assertEqual(
                default_data_path(),
                Path("/Users/test/Library/Application Support/TodoToday/todos.json"),
            )

    def test_windows_uses_appdata(self) -> None:
        with (
            mock.patch.object(sys, "platform", "win32"),
            mock.patch.dict(
                os.environ,
                {"APPDATA": "C:/Users/test/AppData/Roaming"},
                clear=False,
            ),
        ):
            self.assertEqual(
                default_data_path(),
                Path("C:/Users/test/AppData/Roaming/TodoToday/todos.json"),
            )

    def test_windows_falls_back_without_appdata(self) -> None:
        with (
            mock.patch.object(sys, "platform", "win32"),
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch.object(Path, "home", return_value=Path("/home/test")),
        ):
            self.assertEqual(
                default_data_path(),
                Path("/home/test/AppData/Roaming/TodoToday/todos.json"),
            )

    def test_linux_uses_xdg_data_home(self) -> None:
        with (
            mock.patch.object(sys, "platform", "linux"),
            mock.patch.dict(
                os.environ,
                {"XDG_DATA_HOME": "/home/test/.local/share/custom"},
                clear=False,
            ),
        ):
            self.assertEqual(
                default_data_path(),
                Path("/home/test/.local/share/custom/todotoday/todos.json"),
            )

    def test_linux_falls_back_when_xdg_missing(self) -> None:
        with (
            mock.patch.object(sys, "platform", "linux"),
            mock.patch.dict(os.environ, {}, clear=True),
            mock.patch.object(Path, "home", return_value=Path("/home/test")),
        ):
            self.assertEqual(
                default_data_path(),
                Path("/home/test/.local/share/todotoday/todos.json"),
            )

    def test_linux_falls_back_when_xdg_empty(self) -> None:
        with (
            mock.patch.object(sys, "platform", "linux"),
            mock.patch.dict(os.environ, {"XDG_DATA_HOME": ""}, clear=True),
            mock.patch.object(Path, "home", return_value=Path("/home/test")),
        ):
            self.assertEqual(
                default_data_path(),
                Path("/home/test/.local/share/todotoday/todos.json"),
            )


if __name__ == "__main__":
    unittest.main()
