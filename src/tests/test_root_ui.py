"""验证：无 tools 目录时点卡片弹提示、切根目录后标记全清。"""
import os, sys, tempfile
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox
from PySide6.QtCore import QTimer

import core
import app as tbx

FULL = r"C:/Users/Administrator/WorkBuddy/2026-12-08-19-41-08/桌面工具箱"
empty = os.path.join(tempfile.gettempdir(), "toolbox-empty-root")
os.makedirs(empty, exist_ok=True)

qapp = QApplication(sys.argv)
core.set_root(empty)
win = tbx.Toolbox()
win.move(-5000, -5000)
win.show()
qapp.processEvents()

print("起始 root:", core.current_root())
print("可用:", core.available_count(win.tools), "/", len(win.tools))
print("失效标记数:", sum(1 for c in win.cards if c.chip_missing.isVisible()))
win.grab().save(os.path.join(ROOT, "shot_missing_src.png"))

# 提示是否出现（900ms 后才触发）
def check_toast():
    print("toast 可见:", win._toast.isVisible(), "|", win._toast.text())
    win.grab().save(os.path.join(ROOT, "shot_missing_toast.png"))
    # 打开模态框并截图后自动关掉
    QTimer.singleShot(1200, shot_and_close)
    win._on_activate("everything")

def shot_and_close():
    dlg = QApplication.activeModalWidget()
    print("模态框:", type(dlg).__name__ if dlg else None)
    if dlg is not None:
        dlg.grab().save(os.path.join(ROOT, "shot_missing_dlg.png"))
        print("对话框文本:", dlg.text()[:40])
        print("按钮:", [b.text() for b in dlg.buttons()])
        dlg.reject()
    QTimer.singleShot(300, switch_root)

def switch_root():
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: FULL)
    win._choose_root()
    qapp.processEvents()
    print("切换后 root:", core.current_root())
    print("切换后可用:", core.available_count(win.tools), "/", len(win.tools))
    print("残留失效标记:", sum(1 for c in win.cards if c.chip_missing.isVisible()))
    print("state.tools_root:", win.state.get("tools_root"))
    win.grab().save(os.path.join(ROOT, "shot_root_ok.png"))
    # 测试不能污染真实状态：删掉 tools_root 再落盘
    win.state.pop("tools_root", None)
    core.save_state(win.state)
    qapp.quit()

QTimer.singleShot(1400, check_toast)
qapp.exec()
