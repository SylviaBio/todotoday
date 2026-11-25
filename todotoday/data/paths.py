"""跨平台默认数据文件路径，仅依赖标准库。"""

from __future__ import annotations

import os
import sys
from pathlib import Path

MACOS_APP_DIR = "TodoToday"
WINDOWS_APP_DIR = "TodoToday"
LINUX_APP_DIR = "todotoday"
DATA_FILE_NAME = "todos.json"


def default_data_path() -> Path:
    """返回包含文件名的默认数据路径；不创建目录。"""
    if sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
        return base / MACOS_APP_DIR / DATA_FILE_NAME

    if sys.platform.startswith("win"):
        appdata = os.environ.get("APPDATA")
        base = Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        return base / WINDOWS_APP_DIR / DATA_FILE_NAME

    xdg_data_home = os.environ.get("XDG_DATA_HOME")
    base = Path(xdg_data_home) if xdg_data_home else Path.home() / ".local" / "share"
    return base / LINUX_APP_DIR / DATA_FILE_NAME
