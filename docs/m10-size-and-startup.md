# M10 体积与启动优化

## 范围

M10 只做两件事：

- 按 Trim B 范围裁剪打包内容；
- 延迟非首屏浮层与 Windows 专用 `ctypes` 导入。

明确不做：

- 不启用 `strip=True`；
- 不裁 `_codecs_*` / `_multibytecodec` / `_decimal` / `_pickle` / `pyexpat` / `_bz2` / `_lzma`；
- 不删除 M9 的 512/1024 图标；
- `optimize` 保持 `0`。

## 体积对比

| 产物 | M9 基线 | M10 | 变化 |
|---|---:|---:|---:|
| `.app` 普通文件合计 | 78.93 MiB | **58.18 MiB** | **−20.75 MiB（−26.3%）** |
| `.dmg` | 30.05 MiB（31,507,096 B） | **22.11 MiB（23,184,596 B）** | **−7.94 MiB（−26.4%）** |

`bash packaging/build_macos.sh` 的输出：

```text
smoke-test: ok
APP size: 58 MiB
DMG size: 22 MiB
APP: dist/TodoToday.app
DMG: dist/TodoToday-1.0.0-macOS-arm64.dmg
```

### 裁剪内容

`packaging/TodoToday.spec` 现在排除：

- `translations/*.qm`
- `imageformats/*`
- `QtNetwork` + `tls` + `networkinformation`
- `libssl` / `libcrypto` / `_ssl` / `_hashlib`
- `QtSvg` + `qsvgicon`
- `QtDBus.abi3.so`（只删 Python 绑定）
- `platforms/minimal`
- `generic/libqtuiotouchplugin`
- Windows 的 `opengl32sw.dll` 软件 OpenGL 回退

### 保留项

- macOS 的 `QtDBus.framework`：QtGui 直接链接 `@rpath/QtDBus`；删整个 framework 会导致启动失败。
- `libqoffscreen`：用于打包后 `--smoke-test` 的无头运行。
- `unicodedata`：`multiline_edit.py` 用它对标点分类。
- M9 的 10 张运行期 PNG：16/20 tray + 24..1024 app。
- `QtCore` / `QtGui` / `QtWidgets` / `shiboken6` / `libpython`。
- `libqcocoa` / `libqmacstyle`（macOS 平台和原生样式）。

## 冷启动对比

测量条件：

- macOS arm64，Python 3.12.2，PySide6 6.12.0；
- 源码态 8 次，中位数；
- 打包态使用同一 spec/模块的临时 instrumented `.app`，前后各 8 次交错运行；
- `show()` + `processEvents()` 作为首帧代理；
- 文件缓存未清空，属于“冷进程、热缓存”；
- 不包含 GPU/vsync 精确呈现。

| 阶段 | 源码态 M9 | 源码态 M10 | 打包态 M9 | 打包态 M10 |
|---|---:|---:|---:|---:|
| 进程进入应用代码前 | ~12.8 ms | ~12.8 ms | 185.5 ms | 175.2 ms |
| 模块导入 | 131.6 ms | 128.0 ms | 56.0 ms | 54.8 ms |
| `QApplication` | 128.0 ms | 122.2 ms | 116.5 ms | 118.8 ms |
| `build_window_icon` | 11.1 ms | 11.6 ms | 11.5 ms | 10.5 ms |
| `create_main_window` | 123.1 ms | 124.9 ms | 122.3 ms | 123.1 ms |
| `show()` | 34.4 ms | 37.0 ms | 43.4 ms | 40.7 ms |
| 首次事件循环空闲 | 126.4 ms | 146.9 ms | 130.0 ms | 139.5 ms |
| 到首帧合计 | 567.4 ms | **574.2 ms** | 484.3 ms | **496.7 ms** |

### 结论

- 体积下降明确：APP **−26.3%**，DMG **−26.4%**。
- 启动的端到端差异在运行噪声内，**没有可宣称的加速**。
- profile 中 `TodoView.__init__` 从约 140 ms 降到约 75 ms，说明延迟浮层确实减少了首屏构建工作；但这部分被首次绘制/调度吸收，最终首帧没有稳定变快。
- 图标加载始终约 10–12 ms，不是启动瓶颈。
- 真正的刚性成本仍是 PyInstaller 启动前开销、`QApplication` 初始化和首帧绘制。

## 打包后自检

`main.py --smoke-test`：

- 使用 `TemporaryDirectory`，不碰真实待办数据；
- 创建窗口并处理首帧；
- 校验 10 个 QIcon 尺寸：`16/20/24/32/48/64/128/256/512/1024`；
- 对每个尺寸执行 `QIcon.pixmap()`；
- 通过输入框添加一条待办，重新读取 JSON；
- 成功输出 `smoke-test: ok` 并返回 0。

实测：

```text
$ .venv/bin/python packaging/smoke_test.py dist/TodoToday.app/Contents/MacOS/TodoToday
smoke-test: ok
packaged smoke-test: ok
```

`build_macos.sh`、`build_windows.ps1` 和 Windows CI 都会在打包后调用 `packaging/smoke_test.py` 执行 smoke；macOS 构建还会检查 APP ≤ 60 MiB、DMG ≤ 24 MiB。

Windows CI 已通过：

```text
smoke-test: ok
packaged smoke-test: ok
APP size: 56.0 MiB
Build installer: success
```

run: [47823256127](https://github.com/SylviaBio/todotoday/actions/runs/47823256127)

## 基准工具

`packaging/bench_startup.py` 可复现源码分段和打包态 smoke wall：

```bash
.venv/bin/python packaging/bench_startup.py \
  --runs 8 \
  --app dist/TodoToday.app \
  --dmg dist/TodoToday-1.0.0-macOS-arm64.dmg \
  --json /tmp/m10-after.json
```

`docs/m10-baseline.json` 保存 M9 基线、M10 结果和测量方法。注意：打包态的 `smoke_wall` 包含建窗、图标检查、数据写入和退出，不能直接当作首帧时间；首帧分段数据来自临时 instrumented 构建。

## 测试

```text
Ran 283 tests in 16.380s
OK
```

新增覆盖：

- `tests/test_overlays.py`：浮层按需创建；
- `tests/test_smoke.py`：`--smoke-test` 子进程返回 0；
- `tests/test_packaging_assets.py`：Trim B 配置、smoke/大小上限接线。

## 限制

- Windows CI 已通过打包、smoke、56.0 MiB 检查和 Inno 安装器构建；仍未做真实 Windows 机器的启动/视觉验收。
- 未清空系统文件缓存，不是严格磁盘冷启动。
- 启动优化没有带来可复现的端到端加速；如果 M10 之后要继续压缩启动时间，应优先分析 `QApplication`、字体数据库和首帧绘制，而不是继续裁体积。
