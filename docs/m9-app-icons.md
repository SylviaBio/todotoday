# M9 应用图标

## 目标

把 `todotoday-icons` 的设计资源接入运行期与打包流程：

- macOS：`.app` 的 Dock/Finder 图标使用 `todotoday.icns`。
- Windows：exe、安装器和任务栏使用 `todotoday.ico`。
- Linux：运行时 QIcon 提供多尺寸 PNG，不新增安装脚本。
- 16/20px 小尺寸使用 tray 彩色小图，24px 起使用 app 大图。
- 图标缺失或损坏时不影响应用启动。

## 资源布局

```text
todotoday/assets/icons/                 # 运行期，只放真正加载的文件
  app/png/
    todotoday-icon-24.png
    todotoday-icon-32.png
    ... 48/64/128/256/512/1024
  tray/
    tray-color-16.png
    tray-color-20.png

packaging/icons/                        # 构建期，不进入运行期 payload
  app/todotoday.ico
  app/png/todotoday-icon-16.png         # 未使用的 app 小图归档
  macos/todotoday.icns
  macos/TodoToday.iconset/              # icns 源，10 个 PNG
  source/                               # SVG 母版
  tray/tray-color-24.png
  tray/tray-color-32.png
  tray/tray-color-48.png
  tray/tray-color.ico
  tray/trayTemplate.png
  tray/trayTemplate@2x.png

docs/assets/todotoday-icons-preview.png # 设计预览，仅文档
```

运行时只保留 `app_icon_sizes = 24..1024` 和 `small_icon_sizes = 16/20`，其余 PNG 归档在 `packaging/icons/`。`FloatingWindow` 不直接读图标文件，图标统一由 `app.py` 注入。

## 运行期加载

`todotoday/app_icons.py`：

- `asset_root()`：
  - 开发态：`todotoday/assets/icons`；
  - PyInstaller 冻结态：`sys._MEIPASS/todotoday/assets/icons`。
- `build_window_icon()`：16/20 取 `tray/tray-color-*.png`，24 及以上取 `app/png/todotoday-icon-*.png`。
- 每个 PNG 先 `QPixmap(path)` 解码，`isNull()` 为真就跳过，再 `addPixmap()`；全部失败时返回空 `QIcon`。

`todotoday/app.py`：

- `configure_application()` 设置应用名、显示名、图标；Linux 额外设置 `setDesktopFileName("todotoday")`。
- `main()` 只加载一次图标，通过 `create_main_window(window_icon=icon)` 注入窗口，避免重复读盘。
- Windows 在创建 QApplication 前设置 `SetCurrentProcessExplicitAppUserModelID("com.sylviabio.todotoday")`，失败静默跳过。

`create_main_window()` 在未注入图标时自行加载，保证测试和直接调用方也有图标；`FloatingWindow` 保持纯 UI。

## macOS `.icns`

`packaging/icons/macos/todotoday.icns` 由 `iconutil` 从 `TodoToday.iconset` 重新生成。重新生成前，源 `.icns` 缺少 16/32 帧；生成后实际 OSType 为：

- `ic04`：16px
- `ic05`：32px
- `ic07`：128px
- `ic08`：256px
- `ic09`：512px
- `ic10`：1024px
- `ic11`：16px @2x
- `ic12`：32px @2x
- `ic13`：128px @2x
- `ic14`：256px @2x

生成命令：

```bash
cd packaging/icons/macos
iconutil -c icns TodoToday.iconset -o todotoday.icns
iconutil -c iconset todotoday.icns -o /tmp/todotoday-check.iconset
```

`packaging/verify_icons.py` 会按实际帧检查；同时兼容 `icp4`/`icp5` 这类等价 OSType，但测试明确记录当前 `iconutil` 输出的 `ic04`/`ic05`/`ic11`/`ic12`。

## 打包

`packaging/TodoToday.spec`：

- 所有资源路径用 `os.path.join(ROOT, ...)`，不依赖当前目录。
- `datas` 只收集 `todotoday/assets/icons/app/png` 和 `tray`。
- `EXE.icon` 仅在 `sys.platform == "win32"` 时传 `.ico`，其他平台为 `None`。
- macOS `BUNDLE.icon` 指向 `packaging/icons/macos/todotoday.icns`。

macOS：

- `packaging/build_macos.sh` 先运行 `verify_icons.py`，构建后检查 `Contents/Resources/todotoday.icns` 和 `CFBundleIconFile`。
- `.app` 的数据目录通过 PyInstaller 的 `Frameworks/todotoday -> ../Resources/todotoday` 链接保持可读。

Windows：

- `packaging/build_windows.ps1` 和 `.github/workflows/build-installers.yml` 统一调用 `packaging/TodoToday.spec`，不再使用 CLI 的 `--windowed --name`。
- Inno Setup 使用 `SetupIconFile=icons\app\todotoday.ico`；`UninstallDisplayIcon` 仍指向带图标的 exe。

Linux：

- 只做运行时 QIcon + `setDesktopFileName("todotoday")`。
- 不新增 `packaging/linux/install.sh`、`.desktop` 或 hicolor 安装流程；桌面启动器图标留到后续 Linux 打包任务。

## 兜底

- 缺文件、损坏 PNG、空 QIcon：跳过 `setWindowIcon()`，应用继续启动。
- Windows `SetCurrentProcessExplicitAppUserModelID` 失败：静默忽略。
- 构建期：`verify_icons.py` 校验 PNG 尺寸、ICO 帧、ICNS 帧和 iconset 完整性；缺资源时构建失败，避免发布无图标安装包。

## 测试

新增/扩展：

- `tests/test_app_icons.py`：资源路径、冻结态、多尺寸选择、16/20 与 24/32 像素来源、损坏 PNG、全缺失兜底、图标注入、Windows AppUserModelID。
- `tests/test_packaging_assets.py`：运行时文件集合、ICO 帧、ICNS OSType、iconset、spec/Inno/CI 路径一致性。
- 全量测试：`Ran 277 tests ... OK`。

## 本地试打（2026-12-07）

```bash
bash packaging/build_macos.sh
```

结果：

- `图标资源校验通过。`
- PyInstaller 成功生成 `dist/TodoToday.app`。
- `plutil -extract CFBundleIconFile raw .../Info.plist` 输出 `todotoday.icns`。
- `Contents/Resources/todotoday.icns` 存在，约 187KB。
- `Contents/Resources/todotoday/assets/icons` 只含 8 个 app PNG + 2 个 tray PNG。
- `TodoToday.app` 约 79MB；`TodoToday-1.0.0-macOS-arm64.dmg` 约 30MB。
- `hdiutil convert` 出现 deprecation warning，不影响产物。

Windows 安装器未在真实 Windows 上构建；spec、Inno 和 CI 路径由自动化测试覆盖，真机验收待补。

## 非目标

- 不新增系统托盘常驻功能、托盘菜单或 `QSystemTrayIcon`。
- 不添加 Linux 安装器/桌面文件。
- 不改动 `window_controls.py`、`top_bar.py`、`todo_row.py` 的自绘 UI 图标。
- 不处理 macOS 签名、公证或 DMG 卷图标。
