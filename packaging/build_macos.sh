#!/usr/bin/env bash
# 构建 macOS .app 与 .dmg（未签名/未公证，仅用于本地或内部安装）。
set -euo pipefail

cd "$(dirname "$0")/.."

VERSION="${VERSION:-1.0.0}"
export VERSION
APP_NAME="TodoToday"
DMG_NAME="${APP_NAME}-${VERSION}-macOS-$(uname -m).dmg"
DIST="dist"
BUILD="build"

if [ -x ".venv/bin/python" ]; then
  PYTHON=".venv/bin/python"
elif command -v python3.12 >/dev/null 2>&1; then
  PYTHON="python3.12"
elif command -v python3 >/dev/null 2>&1; then
  PYTHON="python3"
else
  PYTHON="python"
fi

"$PYTHON" -m pip install -q -r packaging/requirements-build.txt
"$PYTHON" packaging/verify_icons.py

rm -rf "$BUILD" "$DIST"
mkdir -p "$BUILD/pyinstaller-cache"
export PYINSTALLER_CONFIG_DIR="$PWD/$BUILD/pyinstaller-cache"

"$PYTHON" -m PyInstaller --noconfirm --clean packaging/TodoToday.spec

ICNS="$DIST/$APP_NAME.app/Contents/Resources/todotoday.icns"
if [ ! -f "$ICNS" ]; then
  echo "missing app icon: $ICNS" >&2
  exit 1
fi
plutil -extract CFBundleIconFile raw "$DIST/$APP_NAME.app/Contents/Info.plist"

QT_QPA_PLATFORM=offscreen "$DIST/$APP_NAME.app/Contents/MacOS/$APP_NAME" --smoke-test

APP_BYTES=$(du -sk "$DIST/$APP_NAME.app" | awk '{print $1 * 1024}')
APP_LIMIT=$((60 * 1024 * 1024))
if [ "$APP_BYTES" -gt "$APP_LIMIT" ]; then
  echo "APP size ${APP_BYTES} bytes exceeds 60 MiB limit" >&2
  exit 1
fi
echo "APP size: $((APP_BYTES / 1024 / 1024)) MiB"

STAGING="$BUILD/dmg"
mkdir -p "$STAGING"
cp -R "$DIST/$APP_NAME.app" "$STAGING/"
ln -s /Applications "$STAGING/Applications"

# 用 makehybrid + convert 生成 DMG：不挂载临时卷，沙箱/无 GUI 环境也能构建。
RAW_DMG="$BUILD/$APP_NAME-raw.dmg"
hdiutil makehybrid -hfs -hfs-volume-name "$APP_NAME" -o "$RAW_DMG" "$STAGING" >/dev/null
hdiutil convert "$RAW_DMG" -format UDZO -o "$DIST/$DMG_NAME" >/dev/null

DMG_BYTES=$(stat -f%z "$DIST/$DMG_NAME")
DMG_LIMIT=$((24 * 1024 * 1024))
if [ "$DMG_BYTES" -gt "$DMG_LIMIT" ]; then
  echo "DMG size ${DMG_BYTES} bytes exceeds 24 MiB limit" >&2
  exit 1
fi
echo "DMG size: $((DMG_BYTES / 1024 / 1024)) MiB"

echo "APP: $DIST/$APP_NAME.app"
echo "DMG: $DIST/$DMG_NAME"
