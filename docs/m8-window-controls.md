# M8 无边框悬停窗口控制

> 状态：自动化验收通过（2026-12-06），独立测试验收通过（2026-12-07），真机视觉/操作待作者复核。

## 1. 目标与文件分布

在保留无边框、始终置顶、拖动与八向缩放能力的前提下，为外壳增加顶部悬停窗口控制：macOS 使用左侧交通灯语义，Windows/Linux 使用右侧扁平按钮语义。窗口控制属于外壳能力，不读取待办数据，不修改 `todotoday/data/`。

- `todotoday/ui/window_controls.py`：新增 `WindowControls`、平台布局、按钮绘制、悬停淡入淡出和窗口动作信号。
- `todotoday/ui/floating_window.py`：挂载控制层、顶部悬停带、最大化状态、直角绘制、缩放/拖动仲裁和关闭信号。
- `todotoday/ui/theme.py`：新增悬停带尺寸、交通灯颜色、Windows 按钮尺寸、关闭悬停色和动效时长。
- `todotoday/app.py`：把 `platform` 和 `animations_enabled` 传入外壳；连接关闭时取消未提交编辑。
- `todotoday/ui/todo_view.py`：新增只读的 `prepare_for_close()` 收尾入口，不写盘、不保存草稿。
- `tests/test_window_controls.py`、扩展 `tests/test_floating_window.py`、`tests/test_app_integration.py`、必要时 `tests/test_todo_view.py`。
- `tests/test_m8_acceptance.py`：独立测试方验收套件（17 个），覆盖视觉规范锁定、像素级绘制、几何度量和交叉破坏补充，见第 9 节。
- `docs/m8-window-controls.md`：本文件；实现后同步 `docs/architecture.md` 和 `README.md`。

不新增依赖，不接入 Logo/打包资源，不做系统托盘、全屏 Space、窗口位置记忆或 M9/M10。

## 2. 视觉规范

### 2.1 顶部悬停带

- 悬停带从 `y=8` 开始，高 `18px`，左右各内缩 `8px`；顶部 `EDGE_MARGIN=8` 的缩放热区完全不被覆盖。
- 外壳顶部内容边距由 `9px` 改为 `26px`，即 `8 + 18`；`TodoView` 顶部内边距随后从 11px 调整为 6px，顶部栏仍为 26px，不被压缩。
- 悬停带平时无背景、无分割线、完全透明融入顶部 `#BEC3F2` 渐变；只有按钮在悬停时以自绘方式浮现。
- 控制层是 `FloatingWindow` 的绝对定位子控件，不加入布局；显示/隐藏只改变透明度，不改变任何几何。
- 默认 320×420 不变；真机检查后 `TodoView` 顶部内边距取 6px，顶部栏距窗口顶边 32px、距控制带 6px。280×280 下列表可视高度约 60px，仍保留可见列表区，不横向滚动：

```text
280 - 26 - 9 - 6 - 9 - 26 - 16 - 14 - 114 = 60
```

### 2.2 macOS

- 位于悬停带左侧，顺序固定为 `关闭 → 最小化 → 最大化/还原`。
- 交通灯直径 `12px`，命中区 `18×18px`，间距 `6px`；整组宽 `66px`，距窗口左缘 `12px`。
- 关闭 `#F4B3B3`、最小化 `#F7E8AA`、最大化 `#BDE1D5`。
- 鼠标进入整组时才显示内部细线符号：
  - 关闭：`×`
  - 最小化：`−`
  - 最大化：左上、右下两枚向外实心三角形；还原：同方向、同宽的两枚向内实心三角形
- `×` 和 `−` 使用 `#2B2D4A`、约 70% 不透明度、1.4px 圆头线并加大跨度；缩放图标为两个实心三角形，中间留对角线细缝；整组移出后与圆点一起淡出。
- 窗口失焦/非激活时，整组颜色柔和降到约 55% 不透明度；重新激活恢复。
- 绿色按钮只做 `showMaximized()` / `showNormal()` 切换，**不调用 `showFullScreen()`**。

### 2.3 Windows / Linux

- 位于悬停带右侧，顺序固定为 `最小化 → 最大化/还原 → 关闭`。
- 单颗按钮 `30×18px`，三颗连续排列，整组宽 `90px`，距窗口右缘 `20px`。
- 图标使用 14px 扁平细线：
  - 最小化：横线
  - 最大化：单方框
  - 还原：两个错位方框
  - 关闭：`×`
- 常态图标 `#5A5C85`；单颗悬停图标 `#2B2D4A`，背景 `rgba(43, 45, 74, 0.08)`。
- 关闭按钮悬停使用 Windows 语义红色 `#C42B1C`，图标转白；移出立即恢复透明。
- Linux 沿用 Windows 的右侧布局、顺序和图标语义，不额外做桌面环境分支。

### 2.4 出现、消失与状态

| 状态 | 规范 |
|---|---|
| 进入悬停带 | 200ms `OutCubic` 淡入到 1.0 |
| 离开悬停带 | 140ms `OutCubic` 淡出到 0 |
| 窗口激活变化 | 120ms `OutCubic` 在 1.0 / 0.55 间过渡（macOS 圆点） |
| 最大化/还原 | 图标即时切换，不做缩放或旋转动画 |
| 动画关闭 | `animations_enabled=False` 时直接到达终态 |

所有透明度由 `paintEvent()` 的 `painter.setOpacity()` 控制，不使用 `QGraphicsOpacityEffect`。

## 3. 核心实现

### 3.1 平台注入

新增统一平台键：

```text
"darwin" | "windows" | "linux"
```

- `detect_platform()` 只在默认值缺失时读取 `sys.platform` 并归一化。
- `WindowControls(..., platform="darwin")` 可独立测试三种布局，不依赖当前操作系统。
- `FloatingWindow(..., platform=None, animations_enabled=True)` 把平台和动画开关传给控制层。
- `create_main_window(..., platform=None)` 透传参数，便于应用级测试。
- 绘制和布局代码不直接读取 `sys.platform`。

### 3.2 `WindowControls`

- 透明容器，绝对定位在悬停带内；内部放置三个 `WindowControlButton`。
- 按钮是 `QAbstractButton` 子类，自绘图标，设置 `Qt.FocusPolicy.NoFocus`，避免点击窗口控制时让行内编辑失焦并触发保存。
- 每个按钮保存 `group_opacity`、`hovered`、`active`、`maximized`，painter 不依赖图形效果。
- 容器安装事件过滤器，统一处理：
  - 容器/按钮进入：取消隐藏计时，开始淡入；
  - 容器/按钮离开：检查全局指针是否仍在悬停带内，避免在按钮间移动时误淡出；
  - 隐藏状态下点击按钮：不触发动作，事件继续冒泡给外壳拖动。
- `FloatingWindow.leaveEvent()` 额外同步调用控制层的 `handle_shell_leave()`：鼠标快速甩出窗口时，即使子控件在 macOS 上漏收 `leaveEvent`，也强制检查淡出，按钮不残留。
- 暴露测试接口：`platform`、`button_order`、`button_rects()`、`group_opacity()`、`symbols_visible()`、`is_maximized()`。
- 信号：`close_requested`、`minimize_requested`、`maximize_restore_requested`。

### 3.3 外壳集成

- `FloatingWindow` 在 `__init__` 创建 `WindowControls`，在 `resizeEvent`、`showEvent` 和最大化状态变化时重设几何并 `raise_()`。
- 布局边距改为 `(9, 26, 8, 9)`：左/右/下不变，仅顶部为悬停带预留空间。
- 悬停带空白区的鼠标按下必须 `event.ignore()`，让事件继续冒泡到 `FloatingWindow`，保持原有拖动路径。
- 控制层左右内缩 8px，窗口左/右 8px 的侧边缩放热区不被覆盖；控制层顶部从 8px 开始，顶部缩放热区不被覆盖。
- 控制按钮未显示时不响应点击，避免“看不见但被点到”的误关闭。

### 3.4 关闭、最小化、最大化/还原

- 关闭：按钮发出 `close_requested`，外壳调用 `window.close()`；`closeEvent` 先发出 `closing` 信号，`app.py` 连接 `TodoView.prepare_for_close()`：
  - 结算正在进行的行动画；
  - 取消未提交的行内编辑，不写盘；
  - 停止悬停/提示条计时器并隐藏浮层；
  - 保持输入框文字和列表不变。
- 最小化：调用 `window.showMinimized()`；不提交编辑，不改变 store；恢复后置顶 flags 和列表状态保持。
- 最大化：`toggle_maximized()` 保存当前 normal geometry，调用 `showMaximized()`；不进入全屏。
- 最大化状态：
  - `paintEvent()` 使用 `radius=0`，直接铺满矩形，不绘制外描边，消除圆角透明缝隙；
  - `_edges_at()` 返回空，禁用四边/四角缩放，光标恢复箭头；
  - `mousePressEvent()` 在最大化时完成边缘检查后直接返回：不调用 `startSystemMove()`，也不进入手写 `self.move()` 拖动，避免把铺满屏幕的窗口拖出屏幕边缘；
  - 最大/还原按钮切换图标和可访问名称。
- 还原：`showNormal()` 后恢复保存的 geometry，重新绘制 28px 圆角和 1px 描边，恢复边缘缩放和拖动；`WindowStaysOnTopHint` 不变。
- `changeEvent()` 处理 `WindowStateChange` 和 `ActivationChange`，同步按钮图标、圆角、缩放状态和 macOS 非激活透明度。
- `finish_animations()` 同时结算控制层淡入淡出，供确定性测试使用。

### 3.5 顶部三方热区仲裁

鼠标按下优先级固定为：

1. 顶部/侧边 8px 边缘缩放；
2. 可见的窗口控制按钮；
3. 悬停带空白区 → 外壳拖动；
4. 其余内容区按原行为处理。

控制层从 `y=8` 开始、左右内缩 8px，天然避开顶部和侧边缩放区；按钮隐藏时点击透传为拖动。最大化状态下只保留控制按钮和内容交互，不走窗口拖动/缩放。

## 4. 关键取舍与依据

- 使用固定 18px 悬停带，而不是把按钮塞进 26px 顶部栏：日期和垃圾桶不移动、不压缩，悬停显示只改变透明度，不引起布局抖动。
- 控制层绝对定位，不进入 `QVBoxLayout`：避免出现/消失时列表跳动。
- 使用三个无焦点自绘按钮，而不是单个大控件：每个按钮有独立命中区、可访问名称和悬停态；仍然共享整组透明度。
- 平台参数注入而不是在绘制代码中分支 `sys.platform`：三种布局可以在 Linux CI 上测试。
- 关闭通过外壳信号和内容收尾方法连接：外壳不感知 `TodoView`，同时保证未提交编辑被取消。
- 最大化不调用 `showFullScreen()`：避免 macOS 把便签放进独立全屏 Space。
- 最大化不绘制圆角/外描边：避免最大化时四角透出桌面。
- 最大化禁止所有外壳拖动：铺满屏幕的窗口被拖偏后很难恢复，直接禁用比引入“拖拽还原”新行为更稳。
- 不让窗口控制获得焦点：点击最小化/最大化/关闭时，行内编辑不会因焦点丢失而自动保存。

## 5. 验收与测试项

### 自动（offscreen）

- 三种平台布局、按钮顺序、左右位置、尺寸、命中区和可访问名称。
- macOS 三色、内部符号仅组悬停可见、非激活透明度；Windows/Linux 图标和关闭红色悬停。
- 淡入 200ms、淡出 140ms、动画关闭时同步；不使用 `QGraphicsOpacityEffect`。
- 控制层几何：`y=8`、`height=18`、左右内缩 8px；顶部 `EDGE_MARGIN` 和侧边缩放区不被覆盖。
- 控制层空白区点击走拖动；隐藏按钮点击不触发窗口动作；按钮点击不开始拖动/缩放。
- 顶部栏仍为 26px；外壳顶部边距 26px、`TodoView` 顶部内边距 6px；280×280 下列表、顶部栏、4 行输入框可见且无横向滚动。
- 最大化后圆角为 0、不可边缘缩放、不可拖动、图标切换；还原后 28px 圆角、原 geometry、顶部置顶 flags、边缘缩放和拖动恢复。
- 最小化调用正确；关闭调用 `window.close()` 并发出 `closing`。
- 关闭时未提交行内编辑不落盘；`prepare_for_close()` 结算动画且不产生历史。
- 窗口 `leaveEvent` 会同步通知控制层淡出，快速甩出时不残留按钮。
- 原有 202 个测试继续通过；仅更新受顶部边距影响的极少数几何断言。

### 手动（macOS 真机）

- 320×420 下悬停带平时完全不可见；鼠标进入轻柔浮现，移出淡出，日期/垃圾桶不位移。
- 快速从悬停带向上甩出窗口，按钮立即淡出、不残留。
- 左侧三颗交通灯颜色和顺序正确；整组悬停显示 `×`、`−`、斜向双三角；失焦变淡。
- 关闭、最小化、最大化/还原均生效；绿色按钮不进入全屏 Space。
- 最大化时四角无透明缝隙、无边缘缩放、不可拖动；还原后原位置、圆角、描边、边缘缩放和拖动恢复。
- 行内编辑中点击最小化/最大化，草稿不丢失且不保存；点击关闭，草稿按取消处理。
- 280×280 下顶部按钮、日期/垃圾桶、4 行输入和列表互不遮挡。
- 顶部三处热区：边缘缩放、空白拖动、按钮点击互不误触。

### Windows/Linux

- 通过平台注入自动化覆盖布局、顺序、图标和关闭悬停语义。
- 如有真实 Windows/Linux 环境，补充一次真机视觉检查；不阻塞 macOS 主验收。

## 6. 实施步骤（按 commit）

1. `M8: document window controls`：只新增 `docs/m8-window-controls.md`，记录视觉规范、平台语义、交叉用例和提交拆分。
2. `M8: add window controls widget`：新增 `window_controls.py` 和主题常量；实现三平台注入、按钮绘制、命中区、悬停淡入淡出和单元测试；暂不接入外壳。
3. `M8: integrate top hover controls`：`FloatingWindow` 挂载控制层，增加 26px 顶部内容边距、绝对定位、空白区拖动透传和顶部/侧边缩放仲裁；`app.py` 透传平台与动画开关；更新受影响几何断言；真机预览后将 `TODO_VIEW_MARGINS` 顶部定为 6px。
4. `M8: add close and minimize actions`：接通关闭/最小化、`closing` 信号与 `TodoView.prepare_for_close()`；验证未提交编辑取消、按钮无焦点、列表状态不变。
5. `M8: add maximize and restore`：实现 `showMaximized()`/`showNormal()` 切换、直角绘制、禁用边缘缩放和拖动、geometry 恢复、图标和置顶 flags 测试。
6. `M8: cover control edge cases`：补 3 个破坏性交叉用例（长文本/布局、编辑或动效中操作、顶部三方热区）及最小窗口布局测试。
7. `M8: record acceptance and docs`：更新 `docs/architecture.md`、`README.md` 的窗口控制说明，记录 M8 验收结果；不修改 `packaging/` 或 Logo 资源。

每步结束运行：

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py" -v
```

## 7. 交叉破坏用例

### 用例 1：最大化/还原 × 长文本与布局

- 准备一条临界长文本，记录正常状态下的 `row.width()`、`row.heightForWidth(row.width())`、5px 滚动条位置和右侧内容列。
- 最大化后确认无横向滚动、直角、无圆角缝隙、边缘缩放和拖动关闭。
- 还原后确认 28px 圆角、8px 边缘缩放、行高/宽度、滚动条列、浮层位置全部恢复。
- 手动重复一次窗口缩放和长列表滚动，确认没有残余固定高度或错位。

### 用例 2：编辑/动效进行中 × 窗口控制

- 行内编辑中输入草稿，点击最小化：窗口最小化、store 不变；恢复后编辑仍在或状态干净，不崩溃。
- 编辑中点击最大化：布局重排、编辑框高度同步；再点击关闭：草稿按取消处理，不写盘。
- 勾选完成动画播放到一半时点击最小化/最大化：无异常、无幽灵行、无旧回调；结算后 store 与界面一致。
- 关闭时动画回调和计时器全部停止，不出现对象已删除异常。

### 用例 3：顶部三方热区仲裁

- 在 `y < 8` 的顶部边缘按下拖动：进入缩放，不触发窗口控制。
- 在悬停带空白区按下拖动：移动窗口，不触发缩放或关闭。
- 鼠标进入悬停带：按钮淡入；点击按钮只执行对应动作，不开始拖动。
- 按钮隐藏时点击其位置：事件透传为拖动，不误触关闭。
- 在左侧/右侧 8px 边缘按下：进入侧边缩放，不被控制层遮挡。

## 8. 后续视觉微调

Commit 3 真机预览后将 `TodoView` 顶部内边距定为 6px，日期距窗口顶边 32px；保持 `FloatingWindow` 顶部 26px 不变，不改按钮位置。


## 9. 验收记录

- 分支：`m8-window-controls`
- 自动化：`QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py"`，247 个测试全部通过；其中原有 202 个、开发新增 28 个、独立验收新增 17 个。
- 专项：`tests/test_window_controls.py` 覆盖三平台布局、按钮顺序、命中区、淡入淡出、非激活透明度、隐藏点击和最大化图标；`tests/test_app_integration.py` 覆盖长文本最大化/还原、编辑/动效中操作、关闭取消草稿、最小窗口。
- 视觉预览：macOS 下检查了隐形悬停带、交通灯、日期距顶 32px 的实际比例；Windows 布局用平台注入渲染检查。
- 真机手动验收：待作者按第 5 节清单完成（关闭/最小化/最大化、跨应用激活变淡、顶部热区手感和全屏 Space 排除）。

### 独立测试方自动化验收（2026-12-07）

- 测试方：GLM（独立测试，与开发分离）；分支 `m8-window-controls`（HEAD `11d8df8`）
- 命令：`QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -p "test_*.py"`
- 结果：**247 个测试全部通过**（原 230 + 新增 17），约 16.3s，0 失败；不修改任何开发测试
- 缺口分析与补充：开发测试对绘制仅做到 smoke 级（`grab()` 非空）与逻辑标志位断言，新增 `tests/test_m8_acceptance.py` 分四组补齐：
  1. **视觉规范锁定（4 个）**：第 2 节 23 项常量逐项断言（三色交通灯、符号 `#2B2D4A`/70%、关闭红 `#C42B1C`、淡入 200ms/淡出 140ms/激活 120ms、非激活 0.55 等）；`detect_platform()`/`normalize_platform()` 全量映射；三平台可访问名称（关闭/最小化/最大化/还原）。
  2. **像素级绘制（4 个）**：offscreen 下按坐标采样——圆点中心精确命中三色且 alpha=1.0；`×`、`−` 与斜向双三角仅组悬停可见（无悬停时中心保持纯圆点色）；非激活 alpha≈0.55、重新激活恢复 1.0；隐藏态完全透明；Windows 关闭悬停红底 `#C42B1C` 精确命中且图标变白、常态图标 `#5A5C85`、悬停背景透明、最大化/还原图标逐像素可区分。
  3. **几何度量（3 个）**：macOS 整组距窗口左缘 12px、组宽 66px、命中区 18×18；Windows 组宽 90px、距右缘 20px、按钮 30×18；320×420 与 280×280 下悬停带 y=8、高 18、左右内缩 8px，顶部/侧边 8px 缩放热区无遮挡。
  4. **交叉破坏补充（7 个）**：280×280 最小窗口 × 最大化/还原（几何、圆角、边缘缩放、悬停带全恢复）；最大化→最小化→showNormal 序列（状态与置顶 flags 一致）；快速连点最大化 4 次（终态与 geometry 精确）；关闭保持输入框草稿与列表（第 3.4 节声明首次自动化）；清空提示条挂起时关闭（悬停/提示/提示条三个计时器全部停止）；M5 撤销 × 控制层可见；M4 删除 × 控制层可见（行重建后内容不进入 y<26 控制带）。
- 疑点排查后排除（无缺陷）：最大化还原偏移 1px 实为初始居中坐标即 `(239,189)`，往返几何精确一致；`cygwin` 平台归一化为 linux 符合 `win` 前缀规则。
- 采样方法说明：子控件单独 `grab()` 会被填充不透明底色，像素断言统一在控制层容器级 `grab()` 采样，并用 `_hide_controls()`/`_show_controls()` 强制确定态，排除物理光标触发 `enterEvent` 的干扰。
- 剩余：真机手动清单仍待作者完成（见第 5 节）。
