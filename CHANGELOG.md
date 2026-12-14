# Changelog

All notable changes to this project are documented here. Format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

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
