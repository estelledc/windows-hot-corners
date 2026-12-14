# -*- coding: utf-8 -*-
"""一键构建 Windows 单文件 exe：python scripts/build.py

依赖见 requirements-build.txt（仅构建时需要；最终 exe 不依赖 Python）。
"""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src", "hot_corners.py")
ICON = os.path.join(ROOT, "assets", "app.ico")
VER = os.path.join(ROOT, "version_info.txt")
DIST = os.path.join(ROOT, "dist")
BUILD = os.path.join(ROOT, "build")
OUT = os.path.join(DIST, "HotCorners.exe")


def main():
    if not os.path.isfile(ICON):
        subprocess.run([sys.executable, os.path.join(ROOT, "scripts", "make_icon.py")], check=True)
    os.makedirs(DIST, exist_ok=True)
    os.makedirs(BUILD, exist_ok=True)
    cmd = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--uac-admin",  # 需要 HIGH 完整性，否则 UIPI 会丢弃对管理员窗口的按键注入
        "--icon=" + ICON,
        "--version-file=" + VER,
        "--name=HotCorners",
        "--distpath=" + DIST,
        "--workpath=" + os.path.join(BUILD, "work"),
        "--specpath=" + BUILD,
        SRC,
    ]
    print(">", " ".join(cmd))
    subprocess.run(cmd, check=True, cwd=ROOT)
    print("\nBuilt:", OUT, "(%d bytes)" % os.path.getsize(OUT))


if __name__ == "__main__":
    main()
