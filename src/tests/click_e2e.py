"""在打包后的 exe 里完整跑一次反编译：点卡片 -> 输路径 -> 开始 -> 查产物。"""
import ctypes, ctypes.wintypes as wt, glob, os, sys, time

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    ctypes.windll.user32.SetProcessDPIAware()

u = ctypes.windll.user32
SCALE = 1.25
SRC = r"C:/Temp/j25/modern25.jar"
OUT = os.path.join(os.environ.get("TEMP", r"C:/Temp"), "桌面工具箱-反编译", "modern25")

hwnd = u.FindWindowW(None, "桌面工具箱")
if not hwnd:
    print("window_not_found"); sys.exit(1)
u.ShowWindow(hwnd, 9); u.SetForegroundWindow(hwnd); time.sleep(1.0)
rect = wt.RECT(); u.GetWindowRect(hwnd, ctypes.byref(rect))


def click(px, py):
    u.SetCursorPos(int(px), int(py)); time.sleep(0.25)
    u.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(0.06)
    u.mouse_event(0x0004, 0, 0, 0, 0)


def click_logical(x, y):
    """截图里看到的逻辑坐标（1080x720 视口）换算成屏幕物理坐标。"""
    click(rect.left + x * SCALE, rect.top + y * SCALE)


def type_text(text):
    for ch in text:
        vk = 0
        # KEYEVENTF_UNICODE：直接投递字符，绕过键盘布局
        u.keybd_event(0, ord(ch), 0x0004, 0)
        u.keybd_event(0, ord(ch), 0x0004 | 0x0002, 0)
        time.sleep(0.01)


# 1) 打开反编译器对话框
click_logical(355, 448); time.sleep(1.8)
# 2) 输入源文件路径
click_logical(560, 264); time.sleep(0.3)
type_text(SRC); time.sleep(0.5)
# 3) 开始反编译
click_logical(738, 446)

for _ in range(40):
    time.sleep(0.5)
    if glob.glob(os.path.join(OUT, "**", "*.java"), recursive=True):
        break

files = glob.glob(os.path.join(OUT, "**", "*.java"), recursive=True)
print("产出:", [os.path.basename(f) for f in files])
if files:
    body = open(files[0], encoding="utf-8", errors="replace").read()
    print("含 record Point:", "record Point" in body)
    print("含 sealed interface:", "sealed interface" in body)

# 关掉可能被自动打开的资源管理器窗口
for title in ("桌面工具箱-反编译",):
    h = u.FindWindowW(None, title)
    if h:
        u.PostMessageW(h, 0x0010, 0, 0)
u.keybd_event(0x1B, 0, 0, 0); u.keybd_event(0x1B, 0, 0x0002, 0)
print("done")
