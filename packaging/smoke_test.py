"""Run a packaged TodoToday executable with --smoke-test."""

from __future__ import annotations

import os
import subprocess
import sys


def main(argv: list[str] | None = None) -> int:
    args = list(sys.argv if argv is None else argv)
    if len(args) != 2:
        print("usage: smoke_test.py <TodoToday executable>", file=sys.stderr)
        return 2
    env = os.environ.copy()
    env["QT_QPA_PLATFORM"] = "offscreen"
    try:
        result = subprocess.run(
            [args[1], "--smoke-test"],
            env=env,
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        print(f"packaged smoke-test failed: {exc}", file=sys.stderr)
        return 1
    if result.stdout:
        print(result.stdout, end="")
    if result.returncode != 0:
        if result.stderr:
            print(result.stderr, file=sys.stderr, end="")
        print(
            f"packaged smoke-test failed: exit {result.returncode}",
            file=sys.stderr,
        )
        return 1
    print("packaged smoke-test: ok")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
