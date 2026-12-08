import ctypes, ctypes.wintypes as wt, sys, time
from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QGuiApplication
from PySide6.QtCore import QRect

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

u = ctypes.windll.user32
hwnd = u.FindWindowW(None, "桌面工具箱")
if not hwnd:
    print("window_not_found"); sys.exit(1)
u.ShowWindow(hwnd, 9)
u.SetForegroundWindow(hwnd)
time.sleep(1.0)
rect = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(rect))
print("physical rect", rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)

qapp = QApplication(sys.argv)
screen = QGuiApplication.primaryScreen()

def shot(name, l, t, w, h):
    pm = screen.grabWindow(0)
    sub = pm.copy(QRect(l, t, w, h))
    sub.save(name)
    return sub

# 1) 主界面
shot(r"C:/Users/Administrator/WorkBuddy/2026-12-08-19-41-08/toolbox/shot_pkg_main.png",
     rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)

# 2) 点击"反编译器"卡片（逻辑坐标 355,448 -> 物理 *1.25）
sx, sy = rect.left + int(355 * 1.25), rect.top + int(448 * 1.25)
u.SetCursorPos(sx, sy)
time.sleep(0.3)
u.mouse_event(0x0002, 0, 0, 0, 0)
time.sleep(0.08)
u.mouse_event(0x0004, 0, 0, 0, 0)
time.sleep(2.2)

# 3) 抓对话框（在窗口范围内）
shot(r"C:/Users/Administrator/WorkBuddy/2026-12-08-19-41-08/toolbox/shot_pkg_dialog.png",
     rect.left, rect.top, rect.right - rect.left, rect.bottom - rect.top)

# 4) Esc 关闭对话框
u.keybd_event(0x1B, 0, 0, 0); time.sleep(0.05)
u.keybd_event(0x1B, 0, 0x0002, 0)
print("done")
