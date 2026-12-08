"""开发用截图脚本：用真实 Windows 平台渲染主窗口，校验字体与图标。"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QFileInfo, QSize, QTimer
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import QApplication, QFileIconProvider

import app as tbx
import core


def diagnose(win):
    fams = [f for f in QFontDatabase.families() if "YaHei" in f or "雅黑" in f or "Segoe UI" == f]
    print("字体候选:", fams[:5])
    print("字体总数:", len(QFontDatabase.families()))
    for card in win.cards:
        path = core.resolve(card.tool)
        exists = os.path.isfile(path)
        icon = QFileIconProvider().icon(QFileInfo(path)) if exists else None
        pm = icon.pixmap(QSize(44, 44)) if icon else None
        print(f"{card.tool['id']:<12} exists={exists} iconNull={icon.isNull() if icon else 'n/a'} "
              f"pmSize={f'{pm.width()}x{pm.height()}' if pm else 'n/a'}")


def main() -> int:
    qapp = QApplication(sys.argv)
    win = tbx.Toolbox()
    win.resize(1080, 720)
    win.move(-4000, -4000)
    win.show()

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "shot.png")

    def grab():
        diagnose(win)
        win.grab().save(out)
        qapp.quit()

    QTimer.singleShot(1500, grab)
    qapp.exec()
    print("saved", out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
