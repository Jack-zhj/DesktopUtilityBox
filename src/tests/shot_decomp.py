import os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from PySide6.QtWidgets import QApplication
from PySide6.QtCore import QTimer

import app as tbx

SRC = r"C:/Temp/j25/modern25.jar"

qapp = QApplication(sys.argv)
win = tbx.Toolbox()
win.move(-4000, -4000)
win.show()

tool = next(t for t in win.tools if t["id"] == "decomp")
dlg = tbx.DecompileDialog(tool, win)
dlg.move(-4000, -4000)
dlg.show()
dlg._use_src(SRC)
dlg._reveal = lambda outdir: print("would reveal ->", outdir)
dlg.grab().save(os.path.join(ROOT, "shot_decomp_idle.png"))
QTimer.singleShot(300, dlg._start)


def check():
    if dlg.worker is not None and dlg.worker.isRunning():
        QTimer.singleShot(300, check)
        return
    dlg.grab().save(os.path.join(ROOT, "shot_decomp_done.png"))
    print("status:", dlg.status.text())
    print("outdir:", dlg.outdir)
    qapp.quit()


QTimer.singleShot(2000, check)
qapp.exec()
