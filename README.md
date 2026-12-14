# 触发角 · Hot Corners for Windows

[![Build](https://github.com/estelledc/windows-hot-corners/actions/workflows/build.yml/badge.svg)](https://github.com/estelledc/windows-hot-corners/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/estelledc/windows-hot-corners)](https://github.com/estelledc/windows-hot-corners/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-blue)](#)
[![Python](https://img.shields.io/badge/python-3.13%2B-blue)](#从源码构建)

> **English:** macOS-style hot corners for Windows. Move the pointer to the **top-right corner** to open Task View (or Show Desktop), or to the **bottom-right corner** to turn off the display. A tiny, dependency-free tray app with adaptive polling.

![功能示意](assets/overview.svg)

## 这是什么

给 Windows 补上 macOS 的「触发角」。把鼠标甩到屏幕角落停一下即可触发动作，无需快捷键、无需额外软件。程序只有一个托盘图标，**运行时零第三方依赖**，空闲时 CPU 占用约 0.15%。

| 角落 | 默认动作 | 说明 |
| --- | --- | --- |
| 右上角 | 任务视图 (`Win+Tab`) | Windows 版「调度中心」，含窗口概览与虚拟桌面；托盘里可切换为「显示桌面」(`Win+D`) 或关闭 |
| 右下角 | 关闭显示器 (`SC_MONITORPOWER=2`) | 屏幕立即黑屏，动一下鼠标或按任意键唤醒 |

**防误触设计**：角落命中区 10 px、连续停留 200 ms 才触发；触发后必须离开 70 px 才重新武装（边沿触发，不会连发）；按住左键拖拽时不触发；黑屏后有 3 秒冷却，避免唤醒瞬间又黑一次。

系统托盘右键菜单可：暂停/恢复、切换两个角的动作、开关开机自启、查看日志、查看运行统计（关于）、退出。

## 下载与安装

### 方式 A：直接下载成品（推荐）

从 [Releases](https://github.com/estelledc/windows-hot-corners/releases/latest) 下载 `HotCorners.exe`，双击即可运行（单文件，约 8 MB，无需 Python）。

### 方式 B：本地安装（开始菜单 + 自启 + 卸载项）

```powershell
python -m pip install -r requirements-build.txt
python scripts/build.py
python scripts/install.py
```

安装脚本会把 exe 复制到 `%LOCALAPPDATA%\Programs\HotCorners\`，创建开始菜单快捷方式 `触发角 Hot Corners`、控制面板卸载项和开机自启（均为当前用户）。**exe 自带 `requireAdministrator` manifest**：登录自启时会弹一次 UAC 确认，确认后程序以 HIGH 完整性运行，Win+Tab 才能作用于同样以管理员运行的前台窗口。以管理员身份运行安装脚本可在当前会话直接启动 HIGH 实例、不弹 UAC。卸载运行安装目录下的 `卸载.bat`，或 `python scripts/install.py --uninstall`。

### 方式 C：源码运行

```powershell
pythonw src\hot_corners.py        # 无控制台窗口
python src\hot_corners.py --stop  # 停止
```

## 使用

1. 启动后托盘出现图标，右键可查看/修改设置。
2. 鼠标甩到**右上角**停 0.2 秒 → 任务视图；按 `Esc` 退出任务视图。
3. 鼠标甩到**右下角**停 0.2 秒 → 显示器关闭；移动鼠标唤醒。
4. 想临时停用：托盘「启用触发角」取消勾选。

## 配置

配置文件与日志位于 `%APPDATA%\HotCorners\`：`config.json`、`hotcorners.log`、`hotcorners.pid`。改完配置重启程序生效。

| 键 | 默认值 | 含义 |
| --- | --- | --- |
| `enabled` | `true` | 总开关 |
| `top_right` | `taskview` | `taskview` / `showdesktop` / `none` |
| `bottom_right` | `blackscreen` | `blackscreen` / `none` |
| `hit_px` | `10` | 角落命中区域边长（像素） |
| `dwell_ms` | `200` | 需连续停留的毫秒数 |
| `release_px` | `70` | 触发后需离开多远才重新武装 |

## 实现原理

纯 Python 标准库 + `ctypes` 调用 Win32 API，无全局钩子、无后台服务、无注册表轮询：

- `GetCursorPos` + `SetTimer` 消息循环做角落检测
- `SendInput` 模拟 `Win+Tab` / `Win+D`
- `SendMessageTimeoutW(HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2)` 关闭显示器
- `Shell_NotifyIconW` 托盘图标、`CreateMutexW` 单实例
- 虚拟屏幕边界取 `SM_*VIRTUALSCREEN`，支持多显示器

**自适应轮询**：鼠标远离右边缘时 150 ms 一次，接近右边缘时自动切到 25 ms；绝大多数唤醒只做一次 `GetCursorPos` 加几次整数比较就返回。屏幕边界缓存、结构体复用、拖拽检测与时钟读取都推迟到真正命中角落时才执行。

## 性能

同样 10 秒采样、鼠标静止（v1.1.0 对比 v1.0.0）：

| 指标 | v1.0.0 | v1.1.0 |
| --- | --- | --- |
| CPU 占用 | 0.4687% | **0.1562%** (−66.7%) |
| 内存 | 39.5 MB | **25.3 MB** (−36%) |
| 空闲唤醒 | 250 次/10 s | **约 67 次/10 s** |
| 线程数 | 1 | 1 |

## 常见问题

**只能触发一次，之后就没反应了？** v1.1.3 已修复。真因是 **Win+Tab 是开关**：第 1 次打开任务视图、第 2 次又把它关掉，所以反复甩角看起来像"闪一下就没了"。现在动作是幂等的——任务视图已打开时不会再发按键，反复触发会让它保持打开（按 Esc 关闭）。此前 v1.1.2 还修过两个状态机问题：运行时校准会挪走命中区、重新武装要求 70px 过大。日志新增 `动作结果: 任务视图已打开/未打开`，可直接区分"没检测到"和"动作没生效"。

**只有某个程序在前台时不触发（例如 WorkBuddy）？** 这是 Windows 的 **UIPI**：若该程序以管理员（HIGH 完整性）运行，而触发角程序是 MEDIUM 完整性，`SendInput` 注入的 Win+Tab 会被系统丢弃（`SendInput` 仍返回成功）。日志里会有 `动作结果: 任务视图切换中 | 自身=MEDIUM, 前台=HIGH(admin) | UIPI: ...`。解决：v1.2.0 起 exe 自带 `requireAdministrator` manifest，登录自启时确认一次 UAC 即可；也可托盘「以管理员重启」。托盘「关于」与启动日志都会显示当前完整性级别。

**系统缩放 / 浏览器放大后右上角不触发？** 显示缩放变化会让「屏幕尺寸」与「鼠标坐标」落到不同的坐标空间。v1.1.1 起程序声明 `PerMonitorV2` DPI 感知、统一使用物理坐标，并在分辨率/缩放变化时立即刷新边界并重置触发状态。`触发 ... | dpi=... | 前台=...` 一行可用于判断是检测问题还是动作问题；若日志出现 `边缘不可达提示`，说明鼠标停在角落带但够不到命中区（仅诊断，不改变行为）。

**右下角不黑屏？** 部分配备现代待机的笔记本会忽略 `SC_MONITORPOWER` 广播。查看 `%APPDATA%\HotCorners\hotcorners.log` 是否有 `触发 bottom -> blackscreen`；有记录说明程序已触发，属系统电源策略限制。

**右上角没反应？** 合成 `Win+Tab` 在极少数环境会被系统忽略，可在托盘切换为「显示桌面」，或检查日志中 SendInput 的返回值提示。

**Defender / 杀软报毒？** PyInstaller 单文件 exe 常被启发式误报，可从源码自行构建，或把安装目录加入白名单。

**进程里有两个 `HotCorners.exe`？** 正常：一个是 onefile 模式的解包父进程，一个是实际应用。

## 从源码构建

需要 Python 3.13+（Windows）：

```powershell
python -m pip install -r requirements-build.txt
python scripts/test_logic.py   # 回归测试
python scripts/build.py        # -> dist/HotCorners.exe
```

CI 在 `windows-latest` 上自动跑测试与构建；推送 `v*` 标签会自动把 exe 发布到 Release。详见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [CHANGELOG.md](CHANGELOG.md)。

## 许可证

[MIT](LICENSE) © 2026 estelledc
