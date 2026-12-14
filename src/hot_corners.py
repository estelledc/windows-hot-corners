# -*- coding: utf-8 -*-
"""
Windows 触发角 (Hot Corners)

右上角 -> 任务视图 / 显示桌面（可在托盘菜单切换）
右下角 -> 关闭显示器（黑屏，动一下鼠标即唤醒）

纯标准库实现（ctypes 调 Win32 API），无第三方依赖。
"""
import ctypes
import json
import os
import sys
import time
import traceback
from ctypes import wintypes

# ---------------------------------------------------------------- 基础环境
user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

APP_NAME = "触发角 Hot Corners"
APP_VERSION = "1.2.0"
IS_FROZEN = getattr(sys, "frozen", False)

APP_DIR = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "HotCorners")
CONFIG_PATH = os.path.join(APP_DIR, "config.json")
LOG_PATH = os.path.join(APP_DIR, "hotcorners.log")
PID_PATH = os.path.join(APP_DIR, "hotcorners.pid")
os.makedirs(APP_DIR, exist_ok=True)

DEFAULTS = {
    "enabled": True,
    "top_right": "taskview",      # taskview | showdesktop | none
    "bottom_right": "blackscreen",  # blackscreen | none
    "hit_px": 10,                 # 角落命中区域边长(像素)
    "dwell_ms": 200,              # 停留多久才触发(毫秒)
    "release_px": 70,             # 触发后需离开多远才重新武装
}

TOP_LABELS = {"taskview": "任务视图 (Win+Tab)", "showdesktop": "显示桌面 (Win+D)", "none": "关闭"}
BOTTOM_LABELS = {"blackscreen": "关闭显示器 (黑屏)", "none": "关闭"}


def log(msg):
    try:
        with open(LOG_PATH, "a", encoding="utf-8") as f:
            f.write("%s  %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except Exception:
        pass


def out(msg):
    """控制台输出（打包成无窗口 exe 时 print 不可用，降级为日志）"""
    try:
        print(msg)
    except Exception:
        log(msg)


def load_config():
    cfg = dict(DEFAULTS)
    try:
        with open(CONFIG_PATH, "r", encoding="utf-8") as f:
            cfg.update(json.load(f))
    except Exception:
        pass
    return cfg


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        log("save_config failed: %s" % e)


# ---------------------------------------------------------------- Win32 定义
LRESULT = ctypes.c_ssize_t
ULONG_PTR = ctypes.c_size_t
HWND_MESSAGE = wintypes.HWND(-3)

WM_DESTROY = 0x0002
WM_TIMER = 0x0113
WM_SETTINGCHANGE = 0x001A
WM_DISPLAYCHANGE = 0x007E
WM_COMMAND = 0x0111
WM_APP = 0x8000
WM_TRAY = WM_APP + 1
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
WM_NULL = 0x0000

NIM_ADD = 0
NIM_DELETE = 2
NIF_MESSAGE = 0x01
NIF_ICON = 0x02
NIF_TIP = 0x04
IDI_APPLICATION = 32512

MF_STRING = 0x0000
MF_CHECKED = 0x0008
MF_SEPARATOR = 0x0800
MF_GRAYED = 0x0001
TPM_RETURNCMD = 0x0100
TPM_RIGHTBUTTON = 0x0002

HWND_BROADCAST = wintypes.HWND(0xFFFF)
WM_SYSCOMMAND = 0x0112
SC_MONITORPOWER = 0xF170
SMTO_ABORTIFHUNG = 0x0002

INPUT_KEYBOARD = 1
KEYEVENTF_KEYUP = 0x0002
VK_TAB = 0x09
VK_D = 0x44
VK_LWIN = 0x5B
VK_LBUTTON = 0x01

SM_XVIRTUALSCREEN = 76
SM_YVIRTUALSCREEN = 77
SM_CXVIRTUALSCREEN = 78
SM_CYVIRTUALSCREEN = 79

# 自适应轮询：远离右边缘时低频，接近右边缘时高频
IDLE_MS = 150
ACTIVE_MS = 25
NEAR_MIN_PX = 120
RELEASE_CAP_PX = 8     # 重新武装滞回上限：相对命中区外扩，过大会导致"只触发一次"
EDGE_HINT_PX = 64      # 仅用于诊断日志：鼠标停在角落带却够不到命中区时提示
EDGE_OVER_PX = 2       # 允许坐标略微超出屏幕边界
EDGE_SLACK_PX = 16     # x 方向额外余量：某些窗口/缩放下鼠标差几像素够不到右边缘
ACTION_COOLDOWN_S = 0.4    # 触发后最短间隔；armed 标志已负责防连发，这里只做双保险
TASKVIEW_CLASS = "XamlExplorerHostIslandWindow"
TASKVIEW_OPEN_GRACE_S = 0.8  # Win+Tab 发出后 UI 切换有延迟，此窗口内不再重复发送

ID_ENABLE = 1
ID_TOP = 2
ID_BOTTOM = 3
ID_AUTOSTART = 4
ID_LOG = 5
ID_EXIT = 6
ID_ABOUT = 7
ID_ELEVATE = 8

RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
RUN_NAME = "HotCorners"


class GUID(ctypes.Structure):
    _fields_ = [("Data1", wintypes.DWORD), ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD), ("Data4", ctypes.c_ubyte * 8)]


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("hWnd", wintypes.HWND),
        ("uID", wintypes.UINT),
        ("uFlags", wintypes.UINT),
        ("uCallbackMessage", wintypes.UINT),
        ("hIcon", wintypes.HICON),
        ("szTip", ctypes.c_wchar * 128),
        ("dwState", wintypes.DWORD),
        ("dwStateMask", wintypes.DWORD),
        ("szInfo", ctypes.c_wchar * 256),
        ("uTimeout", wintypes.UINT),
        ("szInfoTitle", ctypes.c_wchar * 64),
        ("dwInfoFlags", wintypes.DWORD),
        ("guidItem", GUID),
        ("hBalloonIcon", wintypes.HICON),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [("wVk", wintypes.WORD), ("wScan", wintypes.WORD),
                ("dwFlags", wintypes.DWORD), ("time", wintypes.DWORD),
                ("dwExtraInfo", ULONG_PTR)]


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [("dx", wintypes.LONG), ("dy", wintypes.LONG),
                ("mouseData", wintypes.DWORD), ("dwFlags", wintypes.DWORD),
                ("time", wintypes.DWORD), ("dwExtraInfo", ULONG_PTR)]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [("uMsg", wintypes.DWORD), ("wParamL", wintypes.WORD),
                ("wParamH", wintypes.WORD)]


class INPUTUNION(ctypes.Union):
    _fields_ = [("ki", KEYBDINPUT), ("mi", MOUSEINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _fields_ = [("type", wintypes.DWORD), ("u", INPUTUNION)]


WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT,
                             wintypes.WPARAM, wintypes.LPARAM)


class WNDCLASSEXW(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT), ("style", wintypes.UINT),
        ("lpfnWndProc", WNDPROC), ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int), ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON), ("hCursor", ctypes.c_void_p),
        ("hbrBackground", wintypes.HBRUSH), ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR), ("hIconSm", wintypes.HICON),
    ]


user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.SendMessageTimeoutW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                       wintypes.LPARAM, wintypes.UINT, wintypes.UINT,
                                       ctypes.c_void_p]
user32.SendMessageTimeoutW.restype = LRESULT
user32.LoadIconW.argtypes = [wintypes.HINSTANCE, ctypes.c_void_p]
user32.LoadIconW.restype = wintypes.HICON
user32.RegisterClassExW.argtypes = [ctypes.POINTER(WNDCLASSEXW)]
user32.RegisterClassExW.restype = wintypes.WORD
user32.CreateWindowExW.argtypes = [wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                   wintypes.DWORD, ctypes.c_int, ctypes.c_int,
                                   ctypes.c_int, ctypes.c_int, wintypes.HWND,
                                   wintypes.HMENU, wintypes.HINSTANCE, ctypes.c_void_p]
user32.CreateWindowExW.restype = wintypes.HWND
user32.SetTimer.argtypes = [wintypes.HWND, ctypes.c_size_t, wintypes.UINT, ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.KillTimer.argtypes = [wintypes.HWND, ctypes.c_size_t]
user32.DefWindowProcW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.GetMessageW.argtypes = [ctypes.POINTER(wintypes.MSG), wintypes.HWND,
                               wintypes.UINT, wintypes.UINT]
user32.GetMessageW.restype = wintypes.BOOL
user32.TranslateMessage.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.argtypes = [ctypes.POINTER(wintypes.MSG)]
user32.DispatchMessageW.restype = LRESULT
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.DestroyWindow.argtypes = [wintypes.HWND]
user32.DestroyMenu.argtypes = [wintypes.HMENU]
user32.CreatePopupMenu.restype = wintypes.HMENU
user32.CreatePopupMenu.argtypes = []
user32.AppendMenuW.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_size_t, wintypes.LPCWSTR]
user32.AppendMenuW.restype = wintypes.BOOL
user32.TrackPopupMenu.argtypes = [wintypes.HMENU, wintypes.UINT, ctypes.c_int,
                                  ctypes.c_int, ctypes.c_int, wintypes.HWND, ctypes.c_void_p]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.MessageBoxW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT]
user32.MessageBoxW.restype = ctypes.c_int
shell32.Shell_NotifyIconW.argtypes = [wintypes.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = wintypes.BOOL
shell32.ExtractIconW.argtypes = [wintypes.HINSTANCE, wintypes.LPCWSTR, wintypes.UINT]
shell32.ExtractIconW.restype = ctypes.c_void_p
shell32.ShellExecuteW.argtypes = [wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR,
                                  wintypes.LPCWSTR, wintypes.LPCWSTR, ctypes.c_int]
shell32.ShellExecuteW.restype = wintypes.HINSTANCE
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
advapi32.OpenProcessToken.argtypes = [wintypes.HANDLE, wintypes.DWORD,
                                      ctypes.POINTER(wintypes.HANDLE)]
advapi32.GetTokenInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p,
                                         wintypes.DWORD, ctypes.POINTER(wintypes.DWORD)]
advapi32.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
advapi32.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
advapi32.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wintypes.DWORD]
advapi32.GetSidSubAuthority.restype = ctypes.POINTER(wintypes.DWORD)
kernel32.GetModuleHandleW.argtypes = [wintypes.LPCWSTR]
kernel32.GetModuleHandleW.restype = wintypes.HINSTANCE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, wintypes.BOOL, wintypes.LPCWSTR]
kernel32.CreateMutexW.restype = wintypes.HANDLE

# DPI / 物理坐标：避免显示缩放后 GetSystemMetrics 与光标坐标处于不同坐标系
try:
    user32.GetPhysicalCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
    user32.GetPhysicalCursorPos.restype = wintypes.BOOL
    HAS_PHYSICAL_CURSOR = True
except AttributeError:
    HAS_PHYSICAL_CURSOR = False
try:
    user32.SetProcessDpiAwarenessContext.argtypes = [ctypes.c_void_p]
    user32.SetProcessDpiAwarenessContext.restype = wintypes.BOOL
except AttributeError:
    pass
user32.GetForegroundWindow.restype = wintypes.HWND
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
DPI_MODE = "Unaware"


# ---------------------------------------------------------------- 动作
def enable_dpi_awareness():
    """必须在创建任何窗口前调用：让屏幕尺寸与光标坐标统一到物理坐标系。

    DPI-unaware 进程在缩放变化后，GetSystemMetrics 与 GetCursorPos 可能落在
    不同的坐标空间，导致"鼠标到不了右上角"，这是热角类工具最常见失效原因。
    """
    global DPI_MODE
    try:
        if user32.SetProcessDpiAwarenessContext(ctypes.c_void_p(-4)):  # PER_MONITOR_AWARE_V2
            DPI_MODE = "PerMonitorV2"
            return DPI_MODE
    except Exception:
        pass
    try:
        shcore = ctypes.WinDLL("shcore", use_last_error=True)
        if shcore.SetProcessDpiAwareness(2) == 0:  # PER_MONITOR_AWARE
            DPI_MODE = "PerMonitor"
            return DPI_MODE
    except Exception:
        pass
    try:
        if user32.SetProcessDPIAware():
            DPI_MODE = "System"
    except Exception:
        pass
    return DPI_MODE


def foreground_info():
    """触发时的现场信息，用于定位"动作没生效"类问题"""
    try:
        hwnd = user32.GetForegroundWindow()
        title = ctypes.create_unicode_buffer(256)
        cls = ctypes.create_unicode_buffer(128)
        pid = wintypes.DWORD()
        user32.GetWindowTextW(hwnd, title, 256)
        user32.GetClassNameW(hwnd, cls, 128)
        user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
        return "%s [%s] pid=%s" % (title.value or "?", cls.value or "?", pid.value)
    except Exception:
        return "?"


INTEGRITY_LABELS = {0: "?", 4096: "LOW", 8192: "MEDIUM", 8448: "MEDIUM+",
                    12288: "HIGH(admin)", 16384: "SYSTEM"}
RID_HIGH = 12288


def integrity_label(rid):
    return INTEGRITY_LABELS.get(rid, hex(rid))


def integrity_rid(pid):
    """进程完整性 RID。UIPI 禁止低完整性进程向高完整性前台窗口注入输入。"""
    try:
        ph = kernel32.OpenProcess(0x1000, False, pid)
        if not ph:
            return 0
        tok = wintypes.HANDLE()
        if not advapi32.OpenProcessToken(ph, 0x0008, ctypes.byref(tok)):
            return 0
        buf = ctypes.create_string_buffer(128)
        ln = wintypes.DWORD()
        if not advapi32.GetTokenInformation(tok, 25, buf, 128, ctypes.byref(ln)):
            return 0
        sid = ctypes.cast(buf, ctypes.POINTER(ctypes.c_void_p))[0]
        n = advapi32.GetSidSubAuthorityCount(ctypes.c_void_p(sid))[0]
        return advapi32.GetSidSubAuthority(ctypes.c_void_p(sid), n - 1)[0]
    except Exception:
        return 0


def foreground_pid():
    try:
        pid = wintypes.DWORD()
        user32.GetWindowThreadProcessId(user32.GetForegroundWindow(), ctypes.byref(pid))
        return pid.value
    except Exception:
        return 0


def send_win_key(vk):
    """模拟 Win+<vk>，用于任务视图 / 显示桌面"""
    def ki(vk_, flags):
        it = INPUT()
        it.type = INPUT_KEYBOARD
        it.u.ki = KEYBDINPUT(vk_, 0, flags, 0, 0)
        return it
    arr = (INPUT * 4)(ki(VK_LWIN, 0), ki(vk, 0), ki(vk, KEYEVENTF_KEYUP),
                      ki(VK_LWIN, KEYEVENTF_KEYUP))
    sent = user32.SendInput(4, arr, ctypes.sizeof(INPUT))
    if sent != 4:
        log("SendInput 只发送了 %s/4 个事件, err=%s" % (sent, ctypes.get_last_error()))


def foreground_class():
    """前台窗口类名。任务视图是 XAML island 窗口，FindWindowW/EnumWindows
    都拿不到它（属于另一个输入桌面），只有前台窗口能可靠识别。"""
    try:
        hwnd = user32.GetForegroundWindow()
        cls = ctypes.create_unicode_buffer(128)
        user32.GetClassNameW(hwnd, cls, 128)
        return cls.value or ""
    except Exception:
        return ""


def taskview_visible():
    """Win+Tab 是 toggle：任务视图已打开时再发一次会把它关掉。"""
    return foreground_class() == TASKVIEW_CLASS


def app_icon():
    """打包成 exe 后使用程序自身图标，源码模式回退到系统默认图标"""
    if IS_FROZEN:
        h = shell32.ExtractIconW(None, sys.executable, 0)
        if h and h > 1:
            return h
    return user32.LoadIconW(None, ctypes.c_void_p(IDI_APPLICATION))


def blackout():
    """广播 SC_MONITORPOWER=2 关闭显示器；移动鼠标或按键即唤醒"""
    res = user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SYSCOMMAND,
                                     SC_MONITORPOWER, 2, SMTO_ABORTIFHUNG,
                                     1000, None)
    if res == 0:
        log("SendMessageTimeoutW 返回 0, err=%s" % ctypes.get_last_error())


# ---------------------------------------------------------------- 自启 / 停止
def autostart_enabled():
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY) as k:
            val, _ = winreg.QueryValueEx(k, RUN_NAME)
            return bool(val)
    except Exception:
        return False


def set_autostart(on):
    import winreg
    if IS_FROZEN:
        cmd = '"%s"' % sys.executable
    else:
        pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
        if not os.path.isfile(pyw):
            pyw = sys.executable
        cmd = '"%s" "%s"' % (pyw, os.path.abspath(__file__))
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE) as k:
        if on:
            winreg.SetValueEx(k, RUN_NAME, 0, winreg.REG_SZ, cmd)
        else:
            try:
                winreg.DeleteValue(k, RUN_NAME)
            except FileNotFoundError:
                pass


def stop_existing():
    import subprocess  # 仅 --stop 时需要，延迟加载以减小常驻开销
    try:
        with open(PID_PATH, "r") as f:
            pid = int(f.read().strip())
    except Exception:
        out("没有找到运行中的实例（PID 文件不存在）")
        return
    taskout = subprocess.run(["tasklist", "/FI", "PID eq %d" % pid, "/NH"],
                             capture_output=True, text=True).stdout
    allowed = ("pythonw.exe", "python.exe", "HotCorners.exe", "触发角.exe")
    if not any(name.lower() in taskout.lower() for name in allowed):
        out("PID %d 已不是本程序，未做任何操作" % pid)
        return
    subprocess.run(["taskkill", "/PID", str(pid), "/F"], capture_output=True)
    try:
        os.remove(PID_PATH)
    except Exception:
        pass
    out("已停止触发角 (PID %d)" % pid)


# ---------------------------------------------------------------- 主程序
class HotCorners:
    def __init__(self, cfg):
        self.cfg = cfg
        self.hwnd = None
        self.nid = None
        # 标量状态替代字典/每 tick 新建对象
        self.armed_top = True
        self.armed_bottom = True
        self.enter_top = 0.0
        self.enter_bottom = 0.0
        self.cooldown_top = 0.0
        self.cooldown_bottom = 0.0
        self.point = wintypes.POINT()
        self.bounds = self._bounds()
        self.near_px = max(NEAR_MIN_PX, int(cfg["release_px"]) + 30)
        # aware 进程用物理坐标（与 GetSystemMetrics 一致）；unaware 时退回逻辑坐标
        self.use_physical = HAS_PHYSICAL_CURSOR and DPI_MODE != "Unaware"
        self.get_cursor = user32.GetPhysicalCursorPos if self.use_physical else user32.GetCursorPos
        # 只记录"鼠标够不到命中区"的诊断信息，绝不改写屏幕边界
        self.edge_hint_at = 0.0
        self.taskview_requested_at = 0.0
        self.il = integrity_rid(os.getpid())
        self.interval = 0
        self.stats = {"ticks": 0, "fast": 0, "triggers": 0, "switches": 0, "skips": 0}
        self.wndproc = WNDPROC(self._wndproc)  # 保持引用，防止被 GC

    # ---- 角落检测
    def _bounds(self):
        x = user32.GetSystemMetrics(SM_XVIRTUALSCREEN)
        y = user32.GetSystemMetrics(SM_YVIRTUALSCREEN)
        w = user32.GetSystemMetrics(SM_CXVIRTUALSCREEN)
        h = user32.GetSystemMetrics(SM_CYVIRTUALSCREEN)
        return x, y, x + w, y + h

    def _set_interval(self, ms):
        """仅在需要改变档位时重建定时器"""
        if self.interval == ms:
            return
        if self.interval:
            user32.KillTimer(self.hwnd, 1)
        if not user32.SetTimer(self.hwnd, 1, ms, None):
            log("SetTimer 失败: %s" % ctypes.get_last_error())
            return
        self.interval = ms
        self.stats["switches"] += 1

    def tick(self):
        cfg = self.cfg
        p = self.point  # 复用结构体，避免每次唤醒分配
        if not self.get_cursor(ctypes.byref(p)):
            return
        ticks = self.stats["ticks"] + 1
        self.stats["ticks"] = ticks
        # 屏幕布局变化：低频惰性刷新（每 64 次唤醒一次，4 次 GetSystemMetrics）
        if ticks & 63 == 0:
            self.bounds = self._bounds()

        if not cfg["enabled"]:
            self._set_interval(IDLE_MS)
            return

        x, y = p.x, p.y
        left, top, right, bottom = self.bounds
        hit = int(cfg["hit_px"])
        # 滞回半径相对"命中区外沿"计算，并限制上限。旧实现直接用 70px 距右边界，
        # 触发后在角落附近小范围移动永远无法重新武装 —— 表现为"只用一次就失效"。
        release = min(int(cfg["release_px"]), hit + RELEASE_CAP_PX)
        dwell = float(cfg["dwell_ms"])

        # 快速路径：远离右边缘 -> 降频、重新武装、立即返回
        # near_px > release，因此此时必然已离开滞回区，可安全重置状态
        if x < right - self.near_px:
            self._set_interval(IDLE_MS)
            self.armed_top = True
            self.armed_bottom = True
            self.enter_top = 0.0
            self.enter_bottom = 0.0
            return

        self._set_interval(ACTIVE_MS)
        self.stats["fast"] += 1

        # 命中区不设 x 上界：缩放下光标坐标可能略超缓存的屏幕边界；
        # x 方向额外放 slack，覆盖"差几像素够不到右边缘"的情形（y 仍严格贴边）
        corner_x = x >= right - hit - EDGE_SLACK_PX
        top_hit = corner_x and top - EDGE_OVER_PX <= y <= top + hit
        bottom_hit = corner_x and bottom - hit <= y <= bottom + EDGE_OVER_PX
        armed_top, armed_bottom = self.armed_top, self.armed_bottom

        # 离开命中区外沿 + 滞回半径即重新武装（边沿触发，防止抖动连发）
        # 相对"名义角落"(right-hit)计算滞回，不受 x 容错余量影响，
        # 否则容错余量会把滞回区推远，短距离拉回又无法重新武装
        rearm_x = x < right - hit - release
        if not armed_top and (rearm_x or y > top + hit + release):
            self.armed_top = armed_top = True
        if not armed_bottom and (rearm_x or y < bottom - hit - release):
            self.armed_bottom = armed_bottom = True

        # 仅诊断、绝不改写边界：鼠标贴在角落带、很靠右却够不到命中区
        if right - EDGE_HINT_PX <= x < right - hit - EDGE_SLACK_PX and (
                top - EDGE_OVER_PX <= y <= top + hit or
                bottom - hit <= y <= bottom + EDGE_OVER_PX):
            now_hint = time.monotonic()
            if now_hint - self.edge_hint_at > 30.0:
                self.edge_hint_at = now_hint
                log("边缘不可达提示: x=%d, 命中区 x>=%d, right=%d (dpi=%s, coords=%s)"
                    % (x, right - hit - EDGE_SLACK_PX, right, DPI_MODE,
                       "physical" if self.use_physical else "logical"))

        top_action = cfg["top_right"]
        bottom_action = cfg["bottom_right"]
        need_top = armed_top and top_hit and top_action != "none"
        need_bottom = armed_bottom and bottom_hit and bottom_action != "none"
        if not (need_top or need_bottom):
            self.enter_top = 0.0
            self.enter_bottom = 0.0
            return

        # 拖拽检测与时钟读取只在真正命中角落时进行
        if user32.GetAsyncKeyState(VK_LBUTTON) & 0x8000:
            return
        now = time.monotonic()

        if need_top:
            if self.enter_top == 0.0:
                self.enter_top = now
            elif (now - self.enter_top) * 1000 >= dwell and now >= self.cooldown_top:
                self.armed_top = False
                self.enter_top = 0.0
                self.cooldown_top = now + ACTION_COOLDOWN_S
                self._fire(top_action, "top")
        else:
            self.enter_top = 0.0

        if need_bottom:
            if self.enter_bottom == 0.0:
                self.enter_bottom = now
            elif (now - self.enter_bottom) * 1000 >= dwell and now >= self.cooldown_bottom:
                self.armed_bottom = False
                self.enter_bottom = 0.0
                self.cooldown_bottom = now + (3.0 if bottom_action == "blackscreen" else ACTION_COOLDOWN_S)
                self._fire(bottom_action, "bottom")
        else:
            self.enter_bottom = 0.0

    def _fire(self, action, zone):
        self.stats["triggers"] += 1
        log("触发 %s -> %s | dpi=%s | coords=%s | 前台=%s"
            % (zone, action, DPI_MODE, "physical" if self.use_physical else "logical",
               foreground_info()))
        try:
            if action == "taskview":
                # Win+Tab 是 toggle：已打开时重复发送会关掉任务视图，
                # 表现为"第一次有效、之后再甩角就没反应"。这里做幂等处理；
                # 另加短宽限期覆盖按键发出后 UI 尚未切换的竞态。
                now = time.monotonic()
                if taskview_visible() or now - self.taskview_requested_at < TASKVIEW_OPEN_GRACE_S:
                    self.stats["skips"] += 1
                    return
                self.taskview_requested_at = now
                send_win_key(VK_TAB)
                time.sleep(0.25)
                opened = taskview_visible()
                fg_il = integrity_rid(foreground_pid())
                log("动作结果: 任务视图%s | 自身=%s, 前台=%s%s"
                    % ("已打开" if opened else "切换中", integrity_label(self.il),
                       integrity_label(fg_il),
                       " | UIPI: 前台权限更高，注入按键被系统丢弃，需以管理员运行"
                       if (not opened and fg_il > self.il) else ""))
            elif action == "showdesktop":
                send_win_key(VK_D)
            elif action == "blackscreen":
                blackout()
        except Exception:
            log("动作执行异常:\n" + traceback.format_exc())

    # ---- 托盘菜单
    def _show_menu(self):
        cfg = self.cfg
        menu = user32.CreatePopupMenu()
        flags = MF_STRING | (MF_CHECKED if cfg["enabled"] else 0)
        user32.AppendMenuW(menu, flags, ID_ENABLE, "启用触发角")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, "")
        user32.AppendMenuW(menu, MF_STRING, ID_TOP, "右上角：" + TOP_LABELS.get(cfg["top_right"], "?"))
        user32.AppendMenuW(menu, MF_STRING, ID_BOTTOM, "右下角：" + BOTTOM_LABELS.get(cfg["bottom_right"], "?"))
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, "")
        user32.AppendMenuW(menu, MF_STRING | (MF_CHECKED if autostart_enabled() else 0),
                           ID_AUTOSTART, "开机自动启动")
        user32.AppendMenuW(menu, MF_STRING, ID_LOG, "查看日志")
        user32.AppendMenuW(menu, MF_STRING, ID_ABOUT, "关于")
        if self.il < RID_HIGH:
            user32.AppendMenuW(menu, MF_STRING, ID_ELEVATE, "以管理员重启（修复高权限窗口）")
        user32.AppendMenuW(menu, MF_SEPARATOR, 0, "")
        user32.AppendMenuW(menu, MF_STRING, ID_EXIT, "退出")

        p = wintypes.POINT()
        self.get_cursor(ctypes.byref(p))
        user32.SetForegroundWindow(self.hwnd)
        cmd = user32.TrackPopupMenu(menu, TPM_RETURNCMD | TPM_RIGHTBUTTON,
                                    p.x, p.y, 0, self.hwnd, None)
        user32.PostMessageW(self.hwnd, WM_NULL, 0, 0)
        user32.DestroyMenu(menu)
        if cmd == ID_ENABLE:
            cfg["enabled"] = not cfg["enabled"]
            self._update_tip()
        elif cmd == ID_TOP:
            order = ["taskview", "showdesktop", "none"]
            cfg["top_right"] = order[(order.index(cfg["top_right"]) + 1) % len(order)]
        elif cmd == ID_BOTTOM:
            cfg["bottom_right"] = "none" if cfg["bottom_right"] == "blackscreen" else "blackscreen"
        elif cmd == ID_AUTOSTART:
            try:
                set_autostart(not autostart_enabled())
            except Exception:
                log("设置自启失败:\n" + traceback.format_exc())
        elif cmd == ID_LOG:
            try:
                os.startfile(LOG_PATH)
            except Exception:
                pass
        elif cmd == ID_ELEVATE:
            exe = sys.executable if IS_FROZEN else os.path.abspath(__file__)
            r = shell32.ShellExecuteW(None, "runas", exe, None, None, 1)
            log("以管理员重启: ShellExecuteW=%s" % r)
            user32.DestroyWindow(self.hwnd)
            return
        elif cmd == ID_ABOUT:
            user32.MessageBoxW(
                self.hwnd,
                "%s  v%s\n\n右上角：%s\n右下角：%s\n\n轮询：%d/%dms（空闲/接近边缘）\n重新武装：命中区外扩 %dpx\nDPI：%s（%s 坐标）\n完整性：%s\n运行：唤醒 %d 次，高频 %d 次，触发 %d 次，幂等跳过 %d 次，调速 %d 次\n进程 CPU：%.2fs\n\n配置文件：%s"
                % (APP_NAME, APP_VERSION, TOP_LABELS.get(cfg["top_right"], "?"),
                   BOTTOM_LABELS.get(cfg["bottom_right"], "?"), IDLE_MS, ACTIVE_MS,
                   min(int(cfg["release_px"]), int(cfg["hit_px"]) + RELEASE_CAP_PX),
                   DPI_MODE, "physical" if self.use_physical else "logical",
                   integrity_label(self.il),
                   self.stats["ticks"], self.stats["fast"], self.stats["triggers"],
                   self.stats["skips"], self.stats["switches"], time.process_time(), CONFIG_PATH),
                "关于 " + APP_NAME, 0x40)
        elif cmd == ID_EXIT:
            user32.DestroyWindow(self.hwnd)
            return
        save_config(cfg)
        log("配置更新: %s" % json.dumps(cfg, ensure_ascii=False))

    def _update_tip(self):
        if self.nid:
            tip = "触发角 · " + ("已启用" if self.cfg["enabled"] else "已暂停")
            self.nid.szTip = tip[:127]
            shell32.Shell_NotifyIconW(1, ctypes.byref(self.nid))  # NIM_MODIFY

    # ---- 窗口过程
    def _wndproc(self, hwnd, msg, wparam, lparam):
        try:
            if msg == WM_TIMER:
                self.tick()
                return 0
            if msg == WM_TRAY and lparam in (WM_RBUTTONUP, WM_LBUTTONUP):
                self._show_menu()
                return 0
            if msg in (WM_DISPLAYCHANGE, WM_SETTINGCHANGE):
                # 分辨率/缩放变化：立即刷新缓存并重置触发状态，避免旧坐标系残留
                self.bounds = self._bounds()
                self.armed_top = self.armed_bottom = True
                self.enter_top = self.enter_bottom = 0.0
                self.cooldown_top = self.cooldown_bottom = 0.0
                self.edge_hint_at = 0.0
                self.taskview_requested_at = 0.0
                return 0
            if msg == WM_DESTROY:
                if self.nid:
                    shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(self.nid))
                user32.PostQuitMessage(0)
                return 0
        except Exception:
            log("WndProc 异常:\n" + traceback.format_exc())
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def run(self):
        hinstance = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSEXW()
        wc.cbSize = ctypes.sizeof(WNDCLASSEXW)
        wc.lpfnWndProc = self.wndproc
        wc.hInstance = hinstance
        wc.lpszClassName = "WorkBuddyHotCorners"
        if not user32.RegisterClassExW(ctypes.byref(wc)):
            raise RuntimeError("RegisterClassExW 失败: %s" % ctypes.get_last_error())
        self.hwnd = user32.CreateWindowExW(0, wc.lpszClassName, "HotCorners", 0,
                                           0, 0, 0, 0, HWND_MESSAGE, None,
                                           hinstance, None)
        if not self.hwnd:
            raise RuntimeError("CreateWindowExW 失败: %s" % ctypes.get_last_error())

        nid = NOTIFYICONDATAW()
        nid.cbSize = ctypes.sizeof(NOTIFYICONDATAW)
        nid.hWnd = self.hwnd
        nid.uID = 1
        nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
        nid.uCallbackMessage = WM_TRAY
        nid.hIcon = app_icon()
        nid.szTip = ("触发角 · " + ("已启用" if self.cfg["enabled"] else "已暂停"))[:127]
        self.nid = nid
        if not shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)):
            log("Shell_NotifyIconW(NIM_ADD) 失败: %s" % ctypes.get_last_error())

        self._set_interval(IDLE_MS)
        log("启动 v%s (pid=%s, frozen=%s, poll=%d/%dms, dpi=%s, coords=%s, il=%s, screen=%s)"
            % (APP_VERSION, os.getpid(), IS_FROZEN, IDLE_MS, ACTIVE_MS, DPI_MODE,
               "physical" if self.use_physical else "logical",
               integrity_label(self.il), self.bounds))
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))
        log("退出")


def main():
    enable_dpi_awareness()  # 必须早于任何窗口创建
    if "--stop" in sys.argv:
        stop_existing()
        return

    # 单实例
    kernel32.CreateMutexW(None, False, "WorkBuddyHotCorners_Singleton")
    if ctypes.get_last_error() == 183:  # ERROR_ALREADY_EXISTS
        out("触发角已经在运行了（托盘里可找到图标）")
        return

    cfg = load_config()
    save_config(cfg)
    with open(PID_PATH, "w") as f:
        f.write(str(os.getpid()))
    try:
        HotCorners(cfg).run()
    except Exception:
        log("启动失败:\n" + traceback.format_exc())
        raise
    finally:
        try:
            os.remove(PID_PATH)
        except Exception:
            pass


if __name__ == "__main__":
    main()
