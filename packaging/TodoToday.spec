# -*- mode: python ; coding: utf-8 -*-
"""TodoToday 打包配置：macOS 生成 .app，Windows 生成目录版 exe。"""
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

VERSION = os.environ.get("VERSION", "1.1.0")
ROOT = os.path.dirname(os.path.abspath(SPECPATH))
ICON_DIR = os.path.join(ROOT, "packaging", "icons")
WINDOWS_ICON = os.path.join(ICON_DIR, "app", "todotoday.ico")
MACOS_ICON = os.path.join(ICON_DIR, "macos", "todotoday.icns")
RUNTIME_APP_PNG = os.path.join(
    ROOT, "todotoday", "assets", "icons", "app", "png"
)
RUNTIME_TRAY_PNG = os.path.join(
    ROOT, "todotoday", "assets", "icons", "tray"
)
# Windows 的 exe 图标只在 Windows 构建时传入；macOS 的 .app 用 BUNDLE.icon。
EXE_ICON = WINDOWS_ICON if sys.platform == "win32" else None
# M10 体积裁剪：只排除运行时确认未使用的 Qt 模块/插件和 OpenSSL。
# macOS 的 QtDBus.framework 被 QtGui 直接链接，不能删除；只删除 Python 绑定。
EXCLUDES = [
    "PySide6.QtNetwork",
    "PySide6.QtDBus",
    "PySide6.QtSvg",
    "ssl",
    "_ssl",
    "hashlib",
    "_hashlib",
]


def _normalized(path):
    return path.replace("\\", "/")


def _drop_binary(dest):
    path = _normalized(dest)
    return (
        "/translations/" in path
        or "/imageformats/" in path
        or "QtNetwork" in path
        or "Qt6Network" in path
        or "/tls/" in path
        or "/networkinformation/" in path
        or "QtSvg" in path
        or "Qt6Svg" in path
        or "opengl32sw" in path
        or "qsvgicon" in path
        or "qminimal" in path
        or "qtuiotouchplugin" in path
        or "libssl" in path
        or "libcrypto" in path
        or "_ssl." in path
        or "_hashlib." in path
        or path.endswith("QtDBus.abi3.so")
        or path.endswith("QtDBus.pyd")
    )


a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (RUNTIME_APP_PNG, "todotoday/assets/icons/app/png"),
        (RUNTIME_TRAY_PNG, "todotoday/assets/icons/tray"),
    ],
    hiddenimports=collect_submodules("todotoday") + ["logging"],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=EXCLUDES,
    noarchive=False,
    optimize=0,
)

# 翻译文件在 datas；二进制/插件在 binaries；分别过滤。
a.binaries = [
    entry for entry in a.binaries if not _drop_binary(entry[0])
]
a.datas = [
    entry
    for entry in a.datas
    if "/translations/" not in _normalized(entry[0])
    and not _drop_binary(entry[0])
]

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TodoToday",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    icon=EXE_ICON,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="TodoToday",
)

if sys.platform == "darwin":
    app = BUNDLE(
        coll,
        name="TodoToday.app",
        icon=MACOS_ICON,
        bundle_identifier="com.sylviabio.todotoday",
        info_plist={
            "CFBundleShortVersionString": VERSION,
            "CFBundleVersion": VERSION,
        },
    )
