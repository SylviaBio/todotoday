"""Reproducible M10 size/startup baseline and comparison helper.

Source mode measures the application's startup segments in-process.
Packaged mode measures the total wall time of the packaged ``--smoke-test``
run; it does not expose in-process segments (the production entrypoint has no
benchmark hook).
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import statistics
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

SOURCE_HARNESS = r'''
import json
import tempfile
import time
from pathlib import Path

T0 = time.perf_counter()

from PySide6.QtWidgets import QApplication

from todotoday.app import create_main_window
from todotoday.app_icons import build_window_icon
from todotoday.data import TodoStore

T_IMPORTS = time.perf_counter()
app = QApplication([])
T_QAPP = time.perf_counter()
tmp = tempfile.TemporaryDirectory()
store = TodoStore(Path(tmp.name) / "todos.json")
icon = build_window_icon()
T_ICON = time.perf_counter()
window = create_main_window(
    store, animations_enabled=True, window_icon=icon
)
T_WINDOW = time.perf_counter()
window.show()
T_SHOW = time.perf_counter()
app.processEvents()
T_IDLE = time.perf_counter()
app.processEvents()
T_IDLE2 = time.perf_counter()
print("BENCH:" + json.dumps({
    "imports": T_IMPORTS - T0,
    "qapp": T_QAPP - T_IMPORTS,
    "icon": T_ICON - T_QAPP,
    "window": T_WINDOW - T_ICON,
    "show": T_SHOW - T_WINDOW,
    "idle": T_IDLE - T_SHOW,
    "idle2": T_IDLE2 - T_SHOW,
    "internal_total": T_IDLE - T0,
    "icon_sizes": sorted(size.width() for size in icon.availableSizes()),
}))
window.close()
app.processEvents()
tmp.cleanup()
'''


def _summary(values: list[float]) -> dict[str, float]:
    ordered = sorted(values)
    p95_index = max(0, int(round((len(ordered) - 1) * 0.95)))
    return {
        "min": ordered[0],
        "median": statistics.median(ordered),
        "p95": ordered[p95_index],
        "max": ordered[-1],
    }


def _git_commit() -> str:
    try:
        return subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=ROOT,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        return ""


def _pyside_version() -> str:
    try:
        import PySide6

        return PySide6.__version__
    except ImportError:
        return ""


def _source_runs(runs: int, qpa: str) -> list[dict]:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = qpa
    env["PYTHONPATH"] = str(ROOT)
    samples = []
    with tempfile.TemporaryDirectory(prefix="todotoday-bench-") as tmp:
        harness = Path(tmp) / "source_harness.py"
        harness.write_text(SOURCE_HARNESS)
        for _ in range(runs):
            started = time.perf_counter()
            result = subprocess.run(
                [sys.executable, str(harness)],
                cwd=ROOT,
                env=env,
                capture_output=True,
                text=True,
                check=False,
            )
            wall = time.perf_counter() - started
            line = next(
                (
                    item
                    for item in result.stdout.splitlines()
                    if item.startswith("BENCH:")
                ),
                None,
            )
            if result.returncode != 0 or line is None:
                raise RuntimeError(
                    f"source benchmark failed:\n{result.stderr[-2000:]}"
                )
            sample = json.loads(line[6:])
            sample["process_wall"] = wall
            samples.append(sample)
    return samples


def _packaged_runs(executable: Path, runs: int) -> list[dict]:
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    samples = []
    for _ in range(runs):
        started = time.perf_counter()
        result = subprocess.run(
            [str(executable), "--smoke-test"],
            cwd=ROOT,
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
        wall = time.perf_counter() - started
        if result.returncode != 0:
            raise RuntimeError(
                f"packaged smoke-test failed:\n{result.stderr[-2000:]}"
            )
        samples.append({"process_wall": wall})
    return samples


def _regular_size(path: Path) -> int:
    if path.is_file():
        return path.stat().st_size
    total = 0
    for root, _dirs, names in os.walk(path, followlinks=False):
        for name in names:
            item = Path(root) / name
            if not item.is_symlink() and item.is_file():
                total += item.stat().st_size
    return total


def _resolve_app_executable(value: str) -> Path:
    path = Path(value)
    if path.is_dir() and path.suffix == ".app":
        return path / "Contents" / "MacOS" / path.stem
    return path


def _print_summary(name: str, summary: dict[str, float]) -> None:
    print(
        f"{name:12s} median={summary['median'] * 1000:7.1f} ms "
        f"p95={summary['p95'] * 1000:7.1f} ms "
        f"min={summary['min'] * 1000:7.1f} ms"
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runs", type=int, default=8)
    parser.add_argument("--json", type=Path, default=None)
    parser.add_argument("--app", default="dist/TodoToday.app")
    parser.add_argument("--dmg", default=None)
    parser.add_argument(
        "--qpa",
        default="cocoa" if sys.platform == "darwin" else "offscreen",
    )
    parser.add_argument("--skip-source", action="store_true")
    parser.add_argument("--skip-packaged", action="store_true")
    args = parser.parse_args(argv)
    if args.runs < 1:
        parser.error("--runs must be positive")

    report: dict = {
        "schema": 1,
        "measured_at_utc": datetime.now(timezone.utc).isoformat(),
        "platform": platform.platform(),
        "python": platform.python_version(),
        "pyside6": _pyside_version(),
        "commit": _git_commit(),
        "runs": args.runs,
    }

    app = Path(args.app)
    if app.exists():
        report["app_bytes"] = _regular_size(app)
    if args.dmg:
        dmg = Path(args.dmg)
        if dmg.exists():
            report["dmg_bytes"] = dmg.stat().st_size

    if not args.skip_source:
        samples = _source_runs(args.runs, args.qpa)
        report["source"] = {
            "samples": samples,
            "process_wall": _summary([s["process_wall"] for s in samples]),
            **{
                key: _summary([s[key] for s in samples])
                for key in (
                    "imports",
                    "qapp",
                    "icon",
                    "window",
                    "show",
                    "idle",
                    "internal_total",
                )
            },
        }
        print("source")
        for key in ("imports", "qapp", "icon", "window", "show", "idle"):
            _print_summary(key, report["source"][key])
        _print_summary("total", report["source"]["internal_total"])

    executable = _resolve_app_executable(args.app)
    if not args.skip_packaged and executable.is_file():
        samples = _packaged_runs(executable, args.runs)
        report["packaged"] = {
            "samples": samples,
            "smoke_wall": _summary([s["process_wall"] for s in samples]),
        }
        print("packaged")
        _print_summary("smoke_wall", report["packaged"]["smoke_wall"])

    if "app_bytes" in report:
        print(f"app_bytes={report['app_bytes']} ({report['app_bytes'] / 1048576:.2f} MiB)")
    if "dmg_bytes" in report:
        print(f"dmg_bytes={report['dmg_bytes']} ({report['dmg_bytes'] / 1048576:.2f} MiB)")

    if args.json:
        args.json.parent.mkdir(parents=True, exist_ok=True)
        args.json.write_text(json.dumps(report, indent=2) + "\n")
        print(f"json: {args.json}")
    else:
        print(json.dumps(report, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
