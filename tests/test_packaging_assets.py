import ast
import importlib.util
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERIFIER_PATH = ROOT / "packaging" / "verify_icons.py"
_spec = importlib.util.spec_from_file_location("verify_icons", VERIFIER_PATH)
assert _spec is not None and _spec.loader is not None
verify_icons = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify_icons)


class RepositoryIconsTest(unittest.TestCase):
    def test_all_required_icons_are_present(self) -> None:
        self.assertEqual(verify_icons.problems(), [])

    def test_runtime_directory_only_contains_loaded_png(self) -> None:
        runtime = ROOT / "todotoday" / "assets" / "icons"
        actual = {
            path.relative_to(runtime).as_posix()
            for path in runtime.rglob("*.png")
        }
        self.assertEqual(actual, set(verify_icons.RUNTIME_PNG))

    def test_icns_has_actual_small_and_retina_ostypes(self) -> None:
        frames = verify_icons.icns_frames(
            ROOT / "packaging" / "icons" / "macos" / "todotoday.icns"
        )
        self.assertEqual(frames[(16, 1)], "ic04")
        self.assertEqual(frames[(32, 1)], "ic05")
        self.assertEqual(frames[(16, 2)], "ic11")
        self.assertEqual(frames[(32, 2)], "ic12")
        self.assertTrue(
            verify_icons.REQUIRED_ICNS_FRAMES <= set(frames)
        )

    def test_ico_has_windows_taskbar_sizes(self) -> None:
        sizes = verify_icons.ico_sizes(
            ROOT / "packaging" / "icons" / "app" / "todotoday.ico"
        )
        self.assertEqual(sizes, verify_icons.REQUIRED_ICO_SIZES)

    def test_iconset_has_all_source_files(self) -> None:
        iconset = ROOT / "packaging" / "icons" / "macos" / "TodoToday.iconset"
        self.assertEqual(
            {path.name for path in iconset.glob("*.png")},
            verify_icons.ICONSET_PNG,
        )


class VerifierFailureTest(unittest.TestCase):
    def test_missing_runtime_icon_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp) / "runtime"
            shutil.copytree(
                ROOT / "todotoday" / "assets" / "icons",
                runtime,
            )
            (runtime / "tray" / "tray-color-16.png").unlink()
            issues = verify_icons.problems(runtime_root=runtime)
        self.assertTrue(
            any("tray-color-16.png" in issue for issue in issues),
            issues,
        )

    def test_extra_runtime_icon_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            runtime = Path(tmp) / "runtime"
            shutil.copytree(
                ROOT / "todotoday" / "assets" / "icons",
                runtime,
            )
            (runtime / "tray" / "tray-color-24.png").write_bytes(b"not used")
            issues = verify_icons.problems(runtime_root=runtime)
        self.assertTrue(
            any("unused runtime icon" in issue for issue in issues),
            issues,
        )

    def test_corrupt_icns_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "icons"
            bad = build / "macos" / "todotoday.icns"
            bad.parent.mkdir(parents=True)
            bad.write_bytes(b"not an icns")
            issues = verify_icons.problems(build_root=build)
        self.assertTrue(
            any("ICNS" in issue for issue in issues),
            issues,
        )

    def test_invalid_ico_header_is_reported(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.ico"
            path.write_bytes(b"bad")
            self.assertEqual(verify_icons.ico_sizes(path), set())


class PackagingIconWiringTest(unittest.TestCase):
    def test_windows_build_uses_tracked_spec(self) -> None:
        text = (ROOT / "packaging" / "build_windows.ps1").read_text()
        self.assertIn("packaging\\TodoToday.spec", text)
        self.assertIn("packaging\\verify_icons.py", text)
        self.assertNotIn("--windowed --name", text)

    def test_inno_setup_icon_exists(self) -> None:
        text = (ROOT / "packaging" / "todotoday.iss").read_text()
        self.assertIn("SetupIconFile=icons\\app\\todotoday.ico", text)
        self.assertTrue(
            (ROOT / "packaging" / "icons" / "app" / "todotoday.ico").is_file()
        )

    def test_windows_ci_uses_spec(self) -> None:
        text = (
            ROOT / ".github" / "workflows" / "build-installers.yml"
        ).read_text()
        self.assertIn(
            "python -m PyInstaller --noconfirm --clean packaging/TodoToday.spec",
            text,
        )
        self.assertNotIn("--windowed --name", text)
        self.assertIn("branches: [main]", text)


class CrossPlatformOutputTest(unittest.TestCase):
    def test_verifier_stdout_is_cp1252_safe(self) -> None:
        env = os.environ.copy()
        env["PYTHONIOENCODING"] = "cp1252"
        result = subprocess.run(
            [sys.executable, str(VERIFIER_PATH)],
            capture_output=True,
            text=True,
            env=env,
            check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn("Icon asset verification passed.", result.stdout)


class M10TrimAndSelfCheckTest(unittest.TestCase):
    def test_spec_uses_trim_b_allowlist(self) -> None:
        text = (ROOT / "packaging" / "TodoToday.spec").read_text()
        for token in (
            "PySide6.QtNetwork",
            "PySide6.QtDBus",
            "PySide6.QtSvg",
            "ssl",
            "_ssl",
            "hashlib",
            "_hashlib",
            "translations",
            "imageformats",
            "networkinformation",
            "qsvgicon",
            "qminimal",
            "qtuiotouchplugin",
            "libssl",
            "libcrypto",
            "QtDBus.abi3.so",
            "Qt6Network",
            "Qt6Svg",
        ):
            self.assertIn(token, text)
        self.assertIn("strip=False", text)
        self.assertIn("optimize=0", text)
        self.assertIn('"logging"', text)

    def test_drop_binary_matches_qt6_windows_dlls(self) -> None:
        text = (ROOT / "packaging" / "TodoToday.spec").read_text()
        tree = ast.parse(text)
        functions = [
            node
            for node in tree.body
            if isinstance(node, ast.FunctionDef)
            and node.name in {"_normalized", "_drop_binary"}
        ]
        self.assertEqual(
            {node.name for node in functions},
            {"_normalized", "_drop_binary"},
        )
        namespace: dict = {}
        exec(
            compile(
                ast.Module(body=functions, type_ignores=[]),
                "<TodoToday.spec>",
                "exec",
            ),
            namespace,
        )
        drop_binary = namespace["_drop_binary"]
        self.assertTrue(drop_binary("PySide6/Qt6Network.dll"))
        self.assertTrue(drop_binary("PySide6/opengl32sw.dll"))
        self.assertTrue(drop_binary("PySide6\\Qt6Svg.dll"))
        self.assertFalse(
            drop_binary(
                "PySide6/Qt/lib/QtDBus.framework/Versions/A/QtDBus"
            )
        )
        self.assertFalse(
            drop_binary(
                "todotoday/assets/icons/app/png/todotoday-icon-24.png"
            )
        )

    def test_macos_build_runs_smoke_and_size_budget(self) -> None:
        text = (ROOT / "packaging" / "build_macos.sh").read_text()
        self.assertIn('"$PYTHON" packaging/smoke_test.py', text)
        self.assertIn("60 * 1024 * 1024", text)
        self.assertIn("24 * 1024 * 1024", text)

    def test_windows_build_and_ci_run_packaged_smoke(self) -> None:
        script = (ROOT / "packaging" / "build_windows.ps1").read_text()
        workflow = (
            ROOT / ".github" / "workflows" / "build-installers.yml"
        ).read_text()
        for text in (script, workflow):
            self.assertIn("smoke_test.py", text)
            self.assertIn("60MB", text)


class SpecIconWiringTest(unittest.TestCase):
    def test_spec_uses_root_joined_icon_paths(self) -> None:
        text = (ROOT / "packaging" / "TodoToday.spec").read_text()
        self.assertIn(
            'ICON_DIR = os.path.join(ROOT, "packaging", "icons")',
            text,
        )
        self.assertIn('icon=EXE_ICON', text)
        self.assertIn('icon=MACOS_ICON', text)
        self.assertIn('sys.platform == "win32"', text)
        self.assertNotIn("datas=[]", text)


if __name__ == "__main__":
    unittest.main()
