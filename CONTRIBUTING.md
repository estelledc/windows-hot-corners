# Contributing

Thanks for your interest in improving Hot Corners. It is a small, dependency-free Windows utility — please keep it that way.

## Development setup

```powershell
python -m pip install -r requirements-build.txt
python scripts/test_logic.py     # logic regression tests, no real mouse/actions
python scripts/build.py          # builds dist/HotCorners.exe
python scripts/install.py        # installs to %LOCALAPPDATA%\Programs\HotCorners
```

For plain-source development (no packaging), run:

```powershell
pythonw src\hot_corners.py
```

Use `python src\hot_corners.py --stop` to stop a running instance.

## Project layout

| Path | Purpose |
| --- | --- |
| `src/hot_corners.py` | Entire application: Win32 interop, corner detection, tray UI |
| `scripts/make_icon.py` | Generates `assets/app.ico` (Pillow) |
| `scripts/build.py` | PyInstaller one-file build |
| `scripts/install.py` | Install / uninstall (registry, Start Menu, autostart) |
| `scripts/test_logic.py` | State-machine regression tests |
| `version_info.txt` | Windows version resource |
| `.github/workflows/build.yml` | CI: test, build, release |

Runtime data lives in `%APPDATA%\HotCorners\` (`config.json`, `hotcorners.log`, `hotcorners.pid`).

## Guidelines

- Standard library only at runtime. Build-time dependencies go in `requirements-build.txt`.
- Keep the polling loop cheap: no allocations, no filesystem access, no registry reads in `tick()`.
- Any change to corner detection must keep `scripts/test_logic.py` green and ideally add a case there.
- Use `ctypes` with explicit `argtypes`/`restype`; keep 64-bit struct layouts in mind.
- Commit messages: short imperative summary, e.g. `Add top-left corner action`.
- Open an issue before large features (multi-monitor per-screen corners, extra actions, GUI settings).

## Adding a corner action

1. Add a label in `TOP_LABELS` / `BOTTOM_LABELS` and a branch in `HotCorners._fire`.
2. Extend the tray menu cycle in `_show_menu` if needed.
3. Document it in `README.md` and `CHANGELOG.md`.

By submitting a pull request you agree that your contributions are licensed under the [MIT License](LICENSE).
