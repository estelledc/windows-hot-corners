# -*- coding: utf-8 -*-
"""把 HotCorners.exe 安装成一个正常的 Windows 桌面程序。

建议以管理员身份运行：这样安装后启动的实例即为 HIGH 完整性。
exe 自带 requireAdministrator manifest，因此登录自启会弹一次 UAC 确认，
确认后为 HIGH 完整性，SendInput 才能作用于以管理员运行的前台窗口（否则被 UIPI 拦截）。

用法:  python install.py           安装
       python install.py --uninstall  卸载注册表项/快捷方式/自启并停止进程
"""
import ctypes
import os
import shutil
import subprocess
import sys
import time
import winreg
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "dist", "HotCorners.exe")
INSTALL_DIR = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")),
                           "Programs", "HotCorners")
EXE = os.path.join(INSTALL_DIR, "HotCorners.exe")
PROGRAMS = os.path.join(os.environ.get("APPDATA", ""),
                        r"Microsoft\Windows\Start Menu\Programs")
LNK = os.path.join(PROGRAMS, "触发角 Hot Corners.lnk")
LNK_FALLBACK = os.path.join(PROGRAMS, "触发角 Hot Corners.exe")
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
UNINST_KEY = r"Software\Microsoft\Windows\CurrentVersion\Uninstall\HotCorners"
UNINSTALL_BAT = os.path.join(INSTALL_DIR, "卸载.bat")


# ------------------------------------------------------- 通过 COM 创建 .lnk
class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


def make_shortcut(target, lnk):
    ole32 = ctypes.windll.ole32
    ole32.IIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(GUID)]
    ole32.IIDFromString.restype = ctypes.c_long
    ole32.CLSIDFromString.argtypes = [wintypes.LPCWSTR, ctypes.POINTER(GUID)]
    ole32.CLSIDFromString.restype = ctypes.c_long
    ole32.CoInitializeEx.argtypes = [ctypes.c_void_p, wintypes.DWORD]
    ole32.CoCreateInstance.argtypes = [ctypes.POINTER(GUID), ctypes.c_void_p,
                                       wintypes.DWORD, ctypes.POINTER(GUID),
                                       ctypes.POINTER(ctypes.c_void_p)]
    ole32.CoCreateInstance.restype = ctypes.c_long

    def g(s):
        v = GUID()
        ole32.IIDFromString(s, ctypes.byref(v))
        return v

    ole32.CoInitializeEx(None, 2)
    clsid = g("{00021401-0000-0000-C000-000000000046}")   # CLSID_ShellLink
    iid_sl = g("{000214F9-0000-0000-C000-000000000046}")  # IID_IShellLinkW
    iid_pf = g("{0000010B-0000-0000-C000-000000000046}")  # IID_IPersistFile
    p = ctypes.c_void_p()
    hr = ole32.CoCreateInstance(ctypes.byref(clsid), None, 1,
                                ctypes.byref(iid_sl), ctypes.byref(p))
    if hr != 0 or not p:
        raise RuntimeError("CoCreateInstance failed: %s" % hr)

    def call(ptr, idx, argtypes, *args):
        vt = ctypes.cast(ptr, ctypes.POINTER(ctypes.POINTER(ctypes.c_void_p))).contents
        fn = ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *argtypes)(vt[idx])
        return fn(ptr, *args)

    # IShellLinkW vtable: 3.. = IUnknown + methods
    call(p, 20, (wintypes.LPCWSTR,), target)                 # SetPath
    call(p, 7, (wintypes.LPCWSTR,), "Windows 屏幕触发角")     # SetDescription
    call(p, 9, (wintypes.LPCWSTR,), INSTALL_DIR)             # SetWorkingDirectory
    call(p, 17, (wintypes.LPCWSTR, ctypes.c_int), target, 0) # SetIconLocation
    call(p, 15, (ctypes.c_int,), 1)                          # SetShowCmd
    pf = ctypes.c_void_p()
    hr = call(p, 0, (ctypes.POINTER(GUID), ctypes.POINTER(ctypes.c_void_p)),
              ctypes.byref(iid_pf), ctypes.byref(pf))         # QueryInterface
    if hr != 0 or not pf:
        raise RuntimeError("QueryInterface(IPersistFile) failed: %s" % hr)
    hr = call(pf, 6, (wintypes.LPCWSTR, wintypes.BOOL), lnk, True)  # Save
    if hr != 0:
        raise RuntimeError("IPersistFile::Save failed: %s" % hr)
    call(pf, 2, ())    # Release
    call(p, 2, ())     # Release
    ole32.CoUninitialize()


def create_start_menu_entry():
    os.makedirs(PROGRAMS, exist_ok=True)
    try:
        make_shortcut(EXE, LNK)
        return "开始菜单快捷方式: " + LNK
    except Exception as e:
        shutil.copy2(EXE, LNK_FALLBACK)
        return "快捷方式降级为直接放置 exe (%s): %s" % (e, LNK_FALLBACK)


# ------------------------------------------------------- 注册表
def is_admin():
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except Exception:
        return False


def set_run(value):
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if value is None:
            try:
                winreg.DeleteValue(k, "HotCorners")
            except FileNotFoundError:
                pass
        else:
            winreg.SetValueEx(k, "HotCorners", 0, winreg.REG_SZ, value)


def set_uninstall_entry(on):
    if on:
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, UNINST_KEY, 0, winreg.KEY_SET_VALUE) as k:
            winreg.SetValueEx(k, "DisplayName", 0, winreg.REG_SZ, "触发角 Hot Corners")
            winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, "1.2.0")
            winreg.SetValueEx(k, "Publisher", 0, winreg.REG_SZ, "WorkBuddy")
            winreg.SetValueEx(k, "DisplayIcon", 0, winreg.REG_SZ, EXE + ",0")
            winreg.SetValueEx(k, "InstallLocation", 0, winreg.REG_SZ, INSTALL_DIR)
            winreg.SetValueEx(k, "UninstallString", 0, winreg.REG_SZ, '"%s"' % UNINSTALL_BAT)
            winreg.SetValueEx(k, "NoModify", 0, winreg.REG_DWORD, 1)
            winreg.SetValueEx(k, "NoRepair", 0, winreg.REG_DWORD, 1)
    else:
        try:
            winreg.DeleteKey(winreg.HKEY_CURRENT_USER, UNINST_KEY)
        except FileNotFoundError:
            pass


def write_uninstall_bat():
    content = """@echo off
chcp 65001 >nul
echo Uninstalling Hot Corners...
taskkill /IM HotCorners.exe /F >nul 2>&1
reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Run" /v HotCorners /f >nul 2>&1
reg delete "HKCU\\Software\\Microsoft\\Windows\\CurrentVersion\\Uninstall\\HotCorners" /f >nul 2>&1
del "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\触发角 Hot Corners.lnk" >nul 2>&1
del "%APPDATA%\\Microsoft\\Windows\\Start Menu\\Programs\\触发角 Hot Corners.exe" >nul 2>&1
echo Done. You may now delete this folder: %~dp0
pause
"""
    with open(UNINSTALL_BAT, "w", encoding="utf-8-sig") as f:
        f.write(content)


def stop_old_instance():
    pidfile = os.path.join(os.environ.get("APPDATA", ""), "HotCorners", "hotcorners.pid")
    try:
        with open(pidfile) as f:
            pid = int(f.read().strip())
        subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
        print("stopped old instance pid", pid)
    except Exception:
        pass
    # onefile 模式还有一个 bootloader 父进程，它会占用 exe 文件句柄
    subprocess.run(["taskkill", "/IM", "HotCorners.exe", "/F"], capture_output=True)
    time.sleep(1.0)


def install():
    if not os.path.isfile(SRC):
        raise SystemExit("找不到打包结果: " + SRC)
    stop_old_instance()
    os.makedirs(INSTALL_DIR, exist_ok=True)
    for attempt in range(6):
        try:
            shutil.copy2(SRC, EXE)
            break
        except PermissionError:
            if attempt == 5:
                raise
            time.sleep(0.5)
    write_uninstall_bat()
    print(create_start_menu_entry())
    set_uninstall_entry(True)
    set_run('"%s"' % EXE)
    # 独立进程启动（脱离安装脚本）；安装脚本若为 admin，实例即为 HIGH
    subprocess.Popen([EXE], creationflags=0x00000008, close_fds=True)
    print("installed:", EXE)
    print("autostart:", '"%s"' % EXE)
    print("instance integrity:", "HIGH(admin)" if is_admin() else "MEDIUM (UAC prompt on start)")


def uninstall():
    stop_old_instance()
    subprocess.run(["taskkill", "/IM", "HotCorners.exe", "/F"], capture_output=True)
    set_run(None)
    set_uninstall_entry(False)
    for p in (LNK, LNK_FALLBACK):
        try:
            os.remove(p)
        except FileNotFoundError:
            pass
    print("uninstalled registry entries and shortcuts; folder kept:", INSTALL_DIR)


if __name__ == "__main__":
    (uninstall if "--uninstall" in sys.argv else install)()
