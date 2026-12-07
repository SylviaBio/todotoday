"""M9 图标资源校验：运行时 PNG、Windows ICO、macOS ICNS。

只依赖标准库，供本地构建和 CI 在 PyInstaller 之前调用。
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RUNTIME_ICONS = ROOT / "todotoday" / "assets" / "icons"
BUILD_ICONS = ROOT / "packaging" / "icons"

RUNTIME_PNG = {
    "app/png/todotoday-icon-24.png": 24,
    "app/png/todotoday-icon-32.png": 32,
    "app/png/todotoday-icon-48.png": 48,
    "app/png/todotoday-icon-64.png": 64,
    "app/png/todotoday-icon-128.png": 128,
    "app/png/todotoday-icon-256.png": 256,
    "app/png/todotoday-icon-512.png": 512,
    "app/png/todotoday-icon-1024.png": 1024,
    "tray/tray-color-16.png": 16,
    "tray/tray-color-20.png": 20,
}

ICONSET_PNG = {
    "icon_16x16.png",
    "icon_16x16@2x.png",
    "icon_32x32.png",
    "icon_32x32@2x.png",
    "icon_128x128.png",
    "icon_128x128@2x.png",
    "icon_256x256.png",
    "icon_256x256@2x.png",
    "icon_512x512.png",
    "icon_512x512@2x.png",
}

# 当前 macOS iconutil 实际输出的是 ic04/ic05 作为 16/32 帧；
# icp4/icp5 是其他工具常见的等价 OSType，一并识别。
ICNS_TYPE_FRAMES = {
    "icp4": (16, 1),
    "ic04": (16, 1),
    "icp5": (32, 1),
    "ic05": (32, 1),
    "icp6": (64, 1),
    "ic06": (64, 1),
    "ic07": (128, 1),
    "ic08": (256, 1),
    "ic09": (512, 1),
    "ic10": (1024, 1),
    "ic11": (16, 2),
    "ic12": (32, 2),
    "ic13": (128, 2),
    "ic14": (256, 2),
}

REQUIRED_ICNS_FRAMES = {
    (16, 1),
    (32, 1),
    (128, 1),
    (256, 1),
    (512, 1),
    (1024, 1),
    (16, 2),
    (32, 2),
    (128, 2),
    (256, 2),
}

REQUIRED_ICO_SIZES = {16, 24, 32, 48, 64, 128, 256}


def png_size(path: Path) -> tuple[int, int] | None:
    """读取 PNG 的 IHDR；不是有效 PNG 时返回 None。"""
    try:
        data = path.read_bytes()
    except OSError:
        return None
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return struct.unpack(">II", data[16:24])


def ico_sizes(path: Path) -> set[int]:
    try:
        data = path.read_bytes()
    except OSError:
        return set()
    if len(data) < 6:
        return set()
    reserved, kind, count = struct.unpack("<HHH", data[:6])
    if reserved != 0 or kind != 1 or count == 0:
        return set()
    sizes: set[int] = set()
    for index in range(count):
        offset = 6 + index * 16
        if offset + 16 > len(data):
            break
        width = data[offset]
        sizes.add(256 if width == 0 else width)
    return sizes


def icns_frames(path: Path) -> dict[tuple[int, int], str]:
    """返回 {(逻辑边长, 倍率): OSType}，忽略 info/TOC 等元数据块。"""
    try:
        data = path.read_bytes()
    except OSError:
        return {}
    if len(data) < 8 or data[:4] != b"icns":
        return {}
    declared = struct.unpack(">I", data[4:8])[0]
    if declared != len(data):
        return {}
    frames: dict[tuple[int, int], str] = {}
    offset = 8
    while offset + 8 <= len(data):
        otype, length = struct.unpack(">4sI", data[offset : offset + 8])
        name = otype.decode("ascii", "replace")
        if length < 8 or offset + length > len(data):
            return {}
        if name in ICNS_TYPE_FRAMES:
            frames.setdefault(ICNS_TYPE_FRAMES[name], name)
        offset += length
    return frames


def problems(
    runtime_root: Path | None = None,
    build_root: Path | None = None,
) -> list[str]:
    runtime = RUNTIME_ICONS if runtime_root is None else runtime_root
    build = BUILD_ICONS if build_root is None else build_root
    issues: list[str] = []

    actual_runtime = {
        path.relative_to(runtime).as_posix()
        for path in runtime.rglob("*.png")
    } if runtime.is_dir() else set()
    expected_runtime = set(RUNTIME_PNG)
    # Keep verifier output ASCII-only: Windows CI redirects stdout with cp1252.
    for name in sorted(expected_runtime - actual_runtime):
        issues.append(f"missing runtime icon: {name}")
    for name in sorted(actual_runtime - expected_runtime):
        issues.append(f"unused runtime icon: {name}")

    for name, expected in RUNTIME_PNG.items():
        actual = png_size(runtime / name)
        if actual != (expected, expected):
            issues.append(
                f"PNG size mismatch: {name}, expected {expected}px, got {actual}"
            )

    ico = build / "app" / "todotoday.ico"
    actual_ico = ico_sizes(ico)
    if not actual_ico:
        issues.append(f"ICO missing or invalid: {ico}")
    else:
        for size in sorted(REQUIRED_ICO_SIZES - actual_ico):
            issues.append(f"ICO missing {size}px frame: {ico}")

    icns = build / "macos" / "todotoday.icns"
    frames = icns_frames(icns)
    if not frames:
        issues.append(f"ICNS missing or invalid: {icns}")
    else:
        for size, scale in sorted(REQUIRED_ICNS_FRAMES - set(frames)):
            issues.append(f"ICNS missing {size}px@{scale}x frame: {icns}")

    iconset = build / "macos" / "TodoToday.iconset"
    actual_iconset = {path.name for path in iconset.glob("*.png")}
    for name in sorted(ICONSET_PNG - actual_iconset):
        issues.append(f"iconset missing: {name}")

    return issues


def main() -> int:
    issues = problems()
    if issues:
        print("Icon asset verification failed:", file=sys.stderr)
        for issue in issues:
            print(f"  - {issue}", file=sys.stderr)
        return 1
    print("Icon asset verification passed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
