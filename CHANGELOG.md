# Changelog

All notable changes to this project are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [1.2.0] - 2026-12-14

### Fixed
- **"Works in every app except WorkBuddy": UIPI.** Measured integrity levels: WorkBuddy `HIGH(admin)` (RID 12288), HotCorners.exe `MEDIUM` (8192), Chrome / Settings / explorer `MEDIUM`. Windows UIPI silently drops `SendInput` events from a MEDIUM process when the foreground window belongs to a HIGH-integrity process — `SendInput` still returns 4, so no error was logged. This is why only the admin-level app failed, and why earlier diagnostics (launched from WorkBuddy's own admin terminal, thus HIGH) always succeeded.
  - `scripts/build.py` builds with `--uac-admin`, embedding a `requireAdministrator` manifest. Logon autostart therefore prompts once for UAC and then runs HIGH; running `scripts/install.py` from an admin shell launches a HIGH instance immediately with no prompt. (A Scheduled Task with `/RL HIGHEST` was tried first but `schtasks.exe` is blocked by this machine's program blacklist.)
  - Tray gains **「以管理员重启（修复高权限窗口）」** (`ShellExecuteW` with `runas`) for one-click elevation when running MEDIUM (e.g. source mode).
  - Startup log, tray "About" and the `动作结果` line now report integrity levels, and append an explicit `UIPI: ...` hint when the foreground is higher integrity than the app.
  - `autostart_enabled()` / `set_autostart()` unchanged (HKCU Run); uninstall unchanged.

### Added
- `integrity_rid()` / `integrity_label()` / `foreground_pid()` diagnostics using `OpenProcessToken` + `GetTokenInformation(TokenIntegrityLevel)`.

## [1.1.3] - 2026-12-14

### Fixed
- **Actual root cause of "works once, then never again": `Win+Tab` is a toggle.** Measured on this machine: 1st `Win+Tab` opens Task View (`XamlExplorerHostIslandWindow`), 2nd closes it, 3rd opens it again. Logs showed 11 triggers in 16 s with the foreground always WorkBuddy — detection was fine and the key injection worked, but every repeated corner flick flipped Task View back off, so it looked like "nothing happens".
  - `taskview_visible()` identifies Task View via the **foreground window class** `XamlExplorerHostIslandWindow`. Measured: `FindWindowW` returns a hidden cached XAML island and `EnumWindows` cannot see the live one at all, so both were wrong predicates and the first idempotency attempt did nothing. A short `TASKVIEW_OPEN_GRACE_S = 0.8` window also covers the race between sending `Win+Tab` and the UI actually switching.
  - The action is now idempotent: if Task View is already open, no key is sent. Triggering the corner repeatedly now keeps it open instead of toggling it off.
  - Tray "About" shows the idempotent-skip counter; the log records `动作结果: 任务视图已打开/未打开` after the action so "detected but no visible effect" is finally distinguishable (the previous `前台=` line was logged *before* the action).
- Added `EDGE_SLACK_PX = 16` of x-direction tolerance to the hit zone (y stays strictly at the edge), covering cursors that stop a few pixels short of the cached right edge (`边缘不可达提示: x=2548, 命中区 x>=2550` in the wild). The re-arm hysteresis is still measured from the nominal corner, so the extra tolerance cannot push the re-arm zone away again.
- Verified no cursor clipping and no coordinate-space mismatch: `GetClipCursor` = full `0,0,2560,1440`, and a relative mouse push reaches `(2559,0)` while Chrome is maximized.

### Added
- `scripts/test_logic.py`: 18 cases, including idempotent Task View action, skip counter and x-slack coverage.

## [1.1.2] - 2026-12-14

### Fixed
- **"Works once, then never again"**: two independent state-machine bugs reproduced and fixed.
  - The v1.1.1 adaptive edge calibration could rewrite the active right edge (e.g. `2560 -> 2530`) during ordinary cursor movement near the corner, permanently moving the hit zone away from the real screen corner. Calibration is removed entirely; the hit zone is now derived from the cached screen bounds and is never mutated at runtime. A throttled `边缘不可达提示` diagnostic line replaces it for troubleshooting, without changing behaviour.
  - Re-arming required moving 70 px away from the screen edge. A user hovering in the corner area could therefore only trigger once. The hysteresis is now measured from the **outer edge of the hit zone** and capped at `hit_px + 8` (18 px by default), so a short pull-back re-arms the corner while a still cursor cannot machine-gun the action.
- Action cooldown shortened from 1 s to 0.4 s (the `armed` flag already prevents repeats); blackout keeps its 3 s cooldown.
- Hit zone no longer has an upper x bound and tolerates 2 px of overshoot, so cursor coordinates slightly beyond cached bounds are still a valid corner.
- `WM_DISPLAYCHANGE` / `WM_SETTINGCHANGE` now also resets arm / dwell / cooldown state, so no stale state survives a resolution or scaling change.

### Added
- `scripts/test_logic.py`: regression cases for repeated triggers after a short pull-back, no permanent boundary shift, overshoot tolerance, and absence of calibration state.
- `scripts/diagnose_repeat.py`: standalone reproduction of both failure paths without moving the real mouse.
- Tray "About" dialog shows the effective re-arm radius.

## [1.1.1] - 2026-12-14

### Fixed
- Hot corners could appear "dead" after display scaling / zoom changed: `GetSystemMetrics` and cursor coordinates may end up in different coordinate spaces, so the pointer never reaches the cached right edge.
  - Process now opts into `PerMonitorV2` DPI awareness (with `PerMonitor` / `SystemAware` fallbacks) before creating any window.
  - Uses `GetPhysicalCursorPos` together with physical screen metrics; falls back to a self-consistent logical-coordinate pair when DPI awareness is unavailable.
  - Adaptive edge calibration: when the cursor repeatedly reaches the corner band but stops short of the cached right edge, the effective right edge is recalibrated (only within 200 px of the edge, so ordinary movement cannot cause false calibration); refreshed with the periodic bounds refresh.
- Trigger log now records DPI mode, coordinate space and the foreground window (title / class / pid), making "detected but action had no visible effect" issues diagnosable.

### Added
- `scripts/test_logic.py`: cases for coordinate-space offset, edge calibration and false-calibration guard; output is ASCII-safe for Windows CI.

## [1.1.0] - 2026-12-14

### Changed
- Adaptive polling: 150 ms when the cursor is far from the right edge, 25 ms when approaching it, instead of a fixed 40 ms timer.
- Fast path in the corner detector: most wakeups now do one `GetCursorPos` plus a few integer comparisons.
- Cached virtual-screen bounds (refreshed every 64 wakeups or on display-change messages), reused `POINT` struct, scalar state instead of per-tick dicts.
- Drag check and clock read now happen only when a corner is actually hit.
- `subprocess` is imported lazily, reducing resident memory.

### Added
- Runtime statistics (wakeups / triggers / timer switches / CPU time) in the tray "About" dialog.
- `scripts/test_logic.py`: regression tests for the corner-detection state machine.
- `scripts/build.py`: one-command build.
- GitHub Actions workflow: test + build on push, publish exe on `v*` tags.

### Performance
- Idle CPU: 0.4687% -> 0.1562% (-66.7%); memory: 39.5 MB -> 25.3 MB (-36%); idle wakeups: 250 -> ~67 per 10 s.

### Fixed
- Installer could fail with `WinError 32` when the PyInstaller onefile bootloader still held the exe handle; now kills all instances, waits and retries the copy.

## [1.0.0] - 2026-12-14

### Added
- macOS-style hot corners for Windows: top-right -> Task View (or Show Desktop), bottom-right -> turn off the display.
- Edge-triggered corners with dwell time, release radius, drag suppression and cooldown.
- System tray menu: pause, switch actions, autostart, log, about, exit.
- Standalone single-file exe with custom icon and version resource, Start Menu shortcut and uninstall entry.
