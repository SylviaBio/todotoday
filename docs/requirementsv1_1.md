1.基于系统原生的窗口控制，增加关闭、最小化、最大化功能。
保持无边框窗口，提供悬停显示的控件。
注意区分Windows和Mac的语义清晰，遵循系统设置。

2.添加logo
已由claude绘制了图标文件，应用即可。打包在 todotoday-icons 里。

**文件夹结构：**

| 文件夹 | 内容 | 用途 |
| --- | --- | --- |
| app | SVG 母版、9 个尺寸的 PNG（16 到 1024px）、`todotoday.ico` | Windows 和 Qt 窗口图标，铺满画布 |
| macos | SVG、`TodoToday.iconset` 文件夹、`todotoday.icns` | Mac 的 Dock 和 Finder 图标，四周留出透明边距 |
| tray | 彩色小图标（16 到 48px 的 PNG、`.ico`、SVG），以及 `trayTemplate.png` 和 `trayTemplate@2x.png` | 托盘、任务栏、菜单栏 |

注意：todotoday.icns 需要在 Mac 上重新生成一次；<24px的情况需要使用tray小图标

3.压缩程序大小，优化程序启动速度