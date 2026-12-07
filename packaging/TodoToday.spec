# -*- mode: python ; coding: utf-8 -*-
"""TodoToday 打包配置：macOS 生成 .app，Windows 生成目录版 exe。"""
import os
import sys

from PyInstaller.utils.hooks import collect_submodules

VERSION = os.environ.get("VERSION", "1.0.0")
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

a = Analysis(
    [os.path.join(ROOT, "main.py")],
    pathex=[ROOT],
    binaries=[],
    datas=[
        (RUNTIME_APP_PNG, "todotoday/assets/icons/app/png"),
        (RUNTIME_TRAY_PNG, "todotoday/assets/icons/tray"),
    ],
    hiddenimports=collect_submodules("todotoday"),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)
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
