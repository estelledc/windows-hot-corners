# 触发角 · Hot Corners for Windows

[![Build](https://github.com/estelledc/windows-hot-corners/actions/workflows/build.yml/badge.svg)](https://github.com/estelledc/windows-hot-corners/actions/workflows/build.yml)
[![Release](https://img.shields.io/github/v/release/estelledc/windows-hot-corners)](https://github.com/estelledc/windows-hot-corners/releases/latest)
[![License: MIT](https://img.shields.io/badge/license-MIT-blue.svg)](LICENSE)
[![Platform](https://img.shields.io/badge/platform-Windows%2010%2F11-blue)](#)
[![Python](https://img.shields.io/badge/python-3.13%2B-blue)](#开发)

给 Windows 补上 macOS 的「触发角」：把鼠标甩到屏幕角落停一下，就能打开任务视图或让显示器黑屏。一个单文件托盘小程序，运行时零第三方依赖。

> **English:** macOS-style hot corners for Windows. Top-right opens Task View (or Show Desktop); bottom-right turns off the display. A tiny, dependency-free tray app with adaptive polling.

![功能示意](assets/overview.svg)

## 功能

| 角落 | 默认动作 | 说明 |
| --- | --- | --- |
| 右上角 | 任务视图 (`Win+Tab`) | Windows 版「调度中心」，含窗口概览与虚拟桌面；托盘里可切换为「显示桌面」(`Win+D`) 或关闭 |
| 右下角 | 关闭显示器 (`SC_MONITORPOWER=2`) | 屏幕立即黑屏，动一下鼠标或按任意键唤醒 |

- **防误触**：命中区 10 px、连续停留 200 ms 才触发；边沿触发，触发后需离开命中区约 18 px 才重新武装；按住左键拖拽时不触发；黑屏后有 3 秒冷却。
- **幂等动作**：Win+Tab 是开关，任务视图已打开时不会重复发送按键，反复甩角会让它保持打开（按 `Esc` 关闭）。
- **托盘菜单**：暂停/恢复、切换两个角的动作、开关开机自启、以管理员重启、查看日志、运行统计（关于）、退出。

## 安装

### 下载成品

从 [Releases](https://github.com/estelledc/windows-hot-corners/releases/latest) 下载 `HotCorners.exe`，双击即可运行（单文件，约 8 MB，无需 Python）。

### 本地安装（开始菜单 + 自启 + 卸载项）

```powershell
python -m pip install -r requirements-build.txt
python scripts/build.py
python scripts/install.py
```

安装脚本会把 exe 复制到 `%LOCALAPPDATA%\Programs\HotCorners\`，创建开始菜单快捷方式 `触发角 Hot Corners`、控制面板卸载项和开机自启。

exe 内嵌 `requireAdministrator` manifest，因此**登录自启时会弹一次 UAC，点「是」后程序即以管理员完整性运行**——这是让 `Win+Tab` 能作用于同样以管理员运行的前台窗口（如 WorkBuddy）的必要条件。以管理员身份运行安装脚本，可在当前会话直接启动高权限实例而不弹 UAC。

卸载：运行安装目录下的 `卸载.bat`，或 `python scripts/install.py --uninstall`。

### 源码运行

```powershell
pythonw src\hot_corners.py        # 无控制台窗口
python src\hot_corners.py --stop  # 停止
```

## 使用

1. 启动后托盘出现图标，右键可查看/修改设置。
2. 鼠标甩到**右上角**停 0.2 秒 → 任务视图；按 `Esc` 退出。
3. 鼠标甩到**右下角**停 0.2 秒 → 显示器关闭；移动鼠标唤醒。
4. 临时停用：托盘「启用触发角」取消勾选。

## 配置

配置文件与日志位于 `%APPDATA%\HotCorners\`：`config.json`、`hotcorners.log`、`hotcorners.pid`。改完配置重启程序生效。

| 键 | 默认值 | 含义 |
| --- | --- | --- |
| `enabled` | `true` | 总开关 |
| `top_right` | `taskview` | `taskview` / `showdesktop` / `none` |
| `bottom_right` | `blackscreen` | `blackscreen` / `none` |
| `hit_px` | `10` | 角落命中区域边长（像素） |
| `dwell_ms` | `200` | 需连续停留的毫秒数 |
| `release_px` | `70` | 重新武装半径上限；实际取 `min(release_px, hit_px + 8)`，默认 18 px |

## 实现原理

纯 Python 标准库 + `ctypes` 调用 Win32 API，无全局钩子、无后台服务：

- `GetPhysicalCursorPos` + `SetTimer` 消息循环做角落检测，进程声明 `PerMonitorV2` DPI 感知
- `SendInput` 模拟 `Win+Tab` / `Win+D`；前台窗口类名用于判断任务视图是否已打开
- `SendMessageTimeoutW(HWND_BROADCAST, WM_SYSCOMMAND, SC_MONITORPOWER, 2)` 关闭显示器
- `Shell_NotifyIconW` 托盘图标、`CreateMutexW` 单实例
- 虚拟屏幕边界取 `SM_*VIRTUALSCREEN`，支持多显示器

**自适应轮询**：鼠标远离右边缘时 150 ms 一次，接近时切到 25 ms；绝大多数唤醒只做一次光标读取加几次整数比较。屏幕边界缓存、结构体复用、拖拽检测与时钟读取都推迟到真正命中角落时执行。空闲时 CPU 约 0.15%、内存约 25 MB、单线程。

## 开发

需要 Python 3.13+（Windows）：

```powershell
python -m pip install -r requirements-build.txt
python scripts/test_logic.py   # 回归测试
python scripts/build.py        # -> dist/HotCorners.exe
```

CI 在 `windows-latest` 上自动跑测试与构建；推送 `v*` 标签会自动把 exe 发布到 Release。详见 [CONTRIBUTING.md](CONTRIBUTING.md) 与 [CHANGELOG.md](CHANGELOG.md)。

遇到问题先看 `%APPDATA%\HotCorners\hotcorners.log`，再提 [Issue](https://github.com/estelledc/windows-hot-corners/issues)。

## 许可证

[MIT](LICENSE) © 2026 estelledc
