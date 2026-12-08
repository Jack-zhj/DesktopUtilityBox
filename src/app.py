"""桌面工具箱 —— 统一入口、一次提权、清单驱动的 Windows 小工具集合。

设计要点：
  1. 每个工具仍是独立进程，本程序只做入口与调度，不改动任何第三方二进制。
  2. 需要管理员的工具直接在启动时请求提权；工具箱本身可选整体提权。
  3. 工具箱已提权时，免提权工具走 explorer 降权启动，避免权限外溢。
  4. 工具定义全部在 tools.json 里，加工具不用改代码。
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile

from PySide6.QtCore import (QFileInfo, QPoint, QPointF, QRectF, QSize, Qt, QThread,
                            QTimer, Signal)
from PySide6.QtGui import (QAction, QBrush, QColor, QCursor, QFont, QGuiApplication,
                           QIcon, QKeySequence, QLinearGradient, QPainter,
                           QPainterPath, QPen, QPixmap, QRadialGradient, QShortcut)
from PySide6.QtNetwork import QLocalServer, QLocalSocket
from PySide6.QtWidgets import (QApplication, QDialog, QFileDialog, QFileIconProvider,
                               QFrame, QGridLayout, QHBoxLayout, QLabel, QLineEdit,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox,
                               QPushButton, QScrollArea, QSizeGrip, QVBoxLayout, QWidget)

import core

ACCENT = "#5B8CFF"
AMBER = "#F59E0B"
GREEN = "#10B981"
RED = "#EF4444"
CYAN = "#06B6D4"
MUTED = "#8A93A8"

# 背景：乳白（略带暖调，不刺眼）
BACKDROP = [(0.00, "#FDFCF9"), (0.45, "#FAF8F3"),
            (0.75, "#F8F6F0"), (1.00, "#F5F2EB")]

# 极淡的顶部冷光，避免大面积纯色显得死板（透明度很低）
BLOBS = [(0.18, -0.10, 0.70, "#CFE2FF", 44),
         (0.92, 0.06, 0.55, "#E6E0FF", 28)]

QSS = """
* { font-family: "Microsoft YaHei UI", "Segoe UI", sans-serif; }
QWidget { color: #2A3142; font-size: 13px; }
#Surface { background: transparent; border: none; }
#TitleText { font-size: 14px; font-weight: bold; color: #1B2130; }
#TitleSub { font-size: 12px; color: #8791A6; }
#WinBtn { background: #E4EDFF; border: 1px solid #D2E1FB; border-radius: 6px;
          color: #2F5BD0; font-size: 13px; }
#WinBtn:hover { background: #D2E2FF; border-color: #BFD5FA; color: #1D4ED8; }
#WinBtnClose:hover { background: #EF4444; border-color: #EF4444; color: #FFFFFF; }
#ChipPriv { background: #E4EDFF; border: 1px solid #C9DBFB;
            border-radius: 10px; color: #2F5BD0; font-size: 12px; padding: 3px 10px; }
#ChipPriv[elevated="true"] { background: #DDF6EA;
            border: 1px solid #B9EBD4; color: #047857; }
#ChipPriv:hover { background: #D2E2FF; border-color: #B4CDF9; }
#Sidebar { background: rgba(255,255,255,0.66); border: none;
           border-right: 1px solid #EDEAE2;
           border-top-left-radius: 13px; border-bottom-left-radius: 13px; }
#SideLabel { color: #96A0B4; font-size: 11px; }
#Groups { background: transparent; border: none; outline: none; }
#Groups::item { height: 34px; border-radius: 8px; padding-left: 10px; color: #5F6B80; }
#Groups::item:hover { background: #F5F3EE; color: #1B2130; }
#Groups::item:selected { background: #E4EDFF; color: #1D4ED8; }
#PrivCard { background: #FFFFFF; border: 1px solid #EDEAE2; border-radius: 10px; }
#PrivTitle { color: #8791A6; font-size: 11px; }
#PrivValue { color: #1B2130; font-size: 13px; font-weight: bold; }
#PrivBtn { background: #E4EDFF; border: 1px solid #C9DBFB; border-radius: 7px;
           color: #2F5BD0; font-size: 12px; padding: 5px 6px; }
#PrivBtn:hover { background: #D2E2FF; border-color: #B4CDF9; color: #1D4ED8; }
#PrivBtn:disabled { color: #9AA5BA; border: 1px solid #E7E4DC; background: #F7F6F2; }
#Search { background: #FFFFFF; border: 1px solid #E6E3DB; border-radius: 10px;
          padding: 0 12px; color: #2A3142; }
#Search:focus { border: 1px solid #8FB2F8; background: #FFFFFF; }
#Count { color: #8791A6; font-size: 12px; }
#Card { background: #FFFFFF; border: 1px solid #E9E5DC; border-radius: 12px; }
#Card:hover { background: #FFFFFF; border: 1px solid #AEC5F3; }
#Card:focus { border: 1px solid #5B8CFF; background: #FFFFFF; }
#ToolName { font-size: 14px; font-weight: bold; color: #1B2130; }
#ToolDesc { font-size: 12px; color: #737E93; }
#ChipAdmin { color: #B45309; background: rgba(245,158,11,0.15); border-radius: 4px;
             padding: 1px 6px; font-size: 11px; }
#ChipConsole { color: #0E7490; background: rgba(6,182,212,0.14); border-radius: 4px;
               padding: 1px 6px; font-size: 11px; }
#ChipMissing { color: #DC2626; background: rgba(239,68,68,0.13); border-radius: 4px;
               padding: 1px 6px; font-size: 11px; }
#ChipRun { color: #15803D; background: rgba(16,185,129,0.14); border-radius: 4px;
           padding: 1px 6px; font-size: 11px; }
#Hint { color: #7E8A9E; font-size: 11px; }
#Empty { color: #84909F; font-size: 13px; }
#ScrollArea { background: transparent; border: none; }
#ScrollHolder { background: transparent; }
QScrollBar:vertical { width: 8px; background: transparent; margin: 2px; }
QScrollBar::handle:vertical { background: #D8D3C8; border-radius: 4px; min-height: 32px; }
QScrollBar::handle:vertical:hover { background: #C0BBAD; }
QScrollBar::add-line:vertical, QScrollBar::sub-line:vertical { height: 0; }
QScrollBar::add-page:vertical, QScrollBar::sub-page:vertical { background: transparent; }
QMenu { background: #FFFFFF; border: 1px solid #E3DFD6; border-radius: 8px; padding: 6px; }
QMenu::item { padding: 6px 24px 6px 14px; border-radius: 6px; color: #38414F; }
QMenu::item:selected { background: #E4EDFF; color: #1D4ED8; }
QMenu::separator { height: 1px; background: #EEEAE1; margin: 5px 8px; }
#Toast { background: #FFFFFF; border: 1px solid #DED9CF; border-radius: 8px;
         color: #2A3142; font-size: 12px; padding: 7px 14px; }
#DlgSurface { background: #FFFFFF; border: 1px solid #E3DFD6; border-radius: 12px; }
#DlgClose { background: #E4EDFF; border: 1px solid #D2E1FB; border-radius: 6px; color: #2F5BD0; }
#DlgClose:hover { background: #EF4444; border-color: #EF4444; color: #FFFFFF; }
#DlgTitle { font-size: 14px; font-weight: bold; color: #1B2130; }
#DlgLabel { color: #737E93; font-size: 12px; }
#DlgEdit { background: #FBFAF7; border: 1px solid #E6E3DB; border-radius: 8px;
           padding: 6px 10px; font-size: 13px; color: #2A3142; }
#DlgEdit:focus { border-color: #8FB2F8; background: #FFFFFF; }
#DlgOK { background: #C9DCFF; border: 1px solid #A9C4F8; border-radius: 8px;
         color: #16307A; font-size: 13px; padding: 7px 18px; }
#DlgOK:hover { background: #B6D0FF; border-color: #93B4F2; }
#DlgCancel { background: #EDF3FF; border: 1px solid #D2E1FB; border-radius: 8px;
             color: #2F5BD0; padding: 7px 18px; }
#DlgCancel:hover { background: #DFEAFF; border-color: #BBD3FA; }

/* —— QMessageBox 也套上同一套浅色风格，避免露出系统灰底 —— */
QMessageBox { background: #FFFFFF; }
QMessageBox QLabel { color: #2A3142; font-size: 13px; }
QMessageBox QPushButton { min-width: 92px; padding: 7px 16px; border-radius: 8px;
                          background: #EDF3FF; border: 1px solid #D2E1FB; color: #2F5BD0;
                          font-size: 13px; }
QMessageBox QPushButton:hover { background: #DFEAFF; border-color: #BBD3FA; }
QMessageBox QPushButton:default { background: #C9DCFF; border-color: #A9C4F8; color: #16307A; }
QMessageBox QPushButton:default:hover { background: #B6D0FF; border-color: #93B4F2; }
#DlgCancel:hover { background: #DFEAFF; border-color: #BBD3FA; }
#DlgPath { background: #FBFAF7; border: 1px solid #E6E3DB; border-radius: 8px;
           padding: 6px 10px; color: #4A5266; font-size: 12px; }
#DlgPath:focus { border-color: #8FB2F8; }
#DlgPick { background: #EDF3FF; border: 1px solid #D2E1FB; border-radius: 8px;
           color: #2F5BD0; font-size: 12px; padding: 6px 12px; }
#DlgPick:hover { background: #DFEAFF; border-color: #BBD3FA; }
#Seg { background: #F2F6FF; border: 1px solid #D9E4FB; border-radius: 8px;
       color: #5E6E8C; font-size: 12px; padding: 6px 14px; }
#Seg:hover { background: #E7F0FF; border-color: #C4D8F8; color: #2F5BD0; }
#Seg:checked { background: #C9DCFF; border: 1px solid #9FBEF6; color: #16307A;
               font-weight: bold; }
#DlgStatus { color: #737E93; font-size: 12px; }
#DlgStatus[state="busy"] { color: #B45309; }
#DlgStatus[state="ok"] { color: #047857; }
#DlgStatus[state="err"] { color: #DC2626; }
#DlgDrop { color: #9AA5BA; font-size: 11px; }
"""


class BackdropFrame(QFrame):
    """圆角底板，自绘浅色彩色渐变 + 柔光斑，替代纯色背景。"""

    def __init__(self, parent=None, radius: float = 14.0):
        super().__init__(parent)
        self._radius = radius
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, False)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        path = QPainterPath()
        path.addRoundedRect(rect, self._radius, self._radius)

        p.save()
        p.setClipPath(path)

        base = QLinearGradient(rect.topLeft(), rect.bottomRight())
        for pos, color in BACKDROP:
            base.setColorAt(pos, QColor(color))
        p.fillPath(path, QBrush(base))

        w, h = rect.width(), rect.height()
        short = min(w, h)
        for fx, fy, fr, hexcolor, alpha in BLOBS:
            center = QPointF(rect.left() + fx * w, rect.top() + fy * h)
            grad = QRadialGradient(center, fr * short)
            tone = QColor(hexcolor)
            inner = QColor(tone)
            inner.setAlpha(alpha)
            mid = QColor(tone)
            mid.setAlpha(int(alpha * 0.45))
            outer = QColor(tone)
            outer.setAlpha(0)
            grad.setColorAt(0.0, inner)
            grad.setColorAt(0.55, mid)
            grad.setColorAt(1.0, outer)
            p.fillPath(path, QBrush(grad))
        p.restore()

        pen = QPen(QColor("#E2DED5"))
        pen.setWidth(1)
        p.setPen(pen)
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawPath(path)
        p.end()


# ---------------------------------------------------------------- 图形素材

def make_logo(size: int = 26) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    r = size * 0.26
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#6AA3FF"))
    grad.setColorAt(0.55, QColor("#7C8CFF"))
    grad.setColorAt(1.0, QColor("#A78BFA"))
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(0, 0, size, size, r, r)
    p.setBrush(QColor("#FFFFFF"))
    d = size * 0.17
    gap = size * 0.10
    start = (size - 2 * d - gap) / 2
    for i in (0, 1):
        for j in (0, 1):
            p.drawRoundedRect(int(start + j * (d + gap)), int(start + i * (d + gap)), int(d), int(d), 2, 2)
    p.end()
    return pm


def make_search_icon(size: int = 14, color: str = MUTED) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    pen = QPen(QColor(color))
    pen.setWidthF(1.6)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawEllipse(1.0, 1.0, size - 5.0, size - 5.0)
    p.drawLine(int(size - 4), int(size - 4), size - 1, size - 1)
    p.end()
    return pm


def letter_pixmap(text: str, size: int = 44) -> QPixmap:
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#E4EDFF"))
    grad.setColorAt(1.0, QColor("#EFE7FF"))
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(0, 0, size, size, 10, 10)
    p.setPen(QColor("#5B7BC0"))
    f = QFont("Microsoft YaHei UI", int(size * 0.38))
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, (text[:1] or "?").upper())
    p.end()
    return pm


def glyph_pixmap(text: str, size: int = 44) -> QPixmap:
    """用字形（如 {} ）代替程序图标，给没有 exe 图标的工具用。"""
    pm = QPixmap(size, size)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)
    grad = QLinearGradient(0, 0, size, size)
    grad.setColorAt(0.0, QColor("#E4EDFF"))
    grad.setColorAt(1.0, QColor("#EFE7FF"))
    p.setBrush(QBrush(grad))
    p.drawRoundedRect(0, 0, size, size, 10, 10)
    p.setPen(QColor("#5B7BC0"))
    f = QFont("Consolas", int(size * (0.40 if len(text) <= 1 else 0.42)))
    f.setBold(True)
    p.setFont(f)
    p.drawText(pm.rect(), Qt.AlignmentFlag.AlignCenter, text)
    p.end()
    return pm


def icon_for(tool: dict, size: int = 44) -> QPixmap:
    if tool.get("icon_glyph"):
        return glyph_pixmap(str(tool["icon_glyph"]), size)
    path = core.resolve(tool)
    if os.path.isfile(path):
        icon = QFileIconProvider().icon(QFileInfo(path))
        if not icon.isNull():
            pm = icon.pixmap(QSize(size, size))
            if not pm.isNull() and pm.width() > 1:
                return pm.scaled(size, size, Qt.AspectRatioMode.KeepAspectRatio,
                                 Qt.TransformationMode.SmoothTransformation)
    return letter_pixmap(tool.get("name", "?"), size)


def short_path(path: str, keep: int = 46) -> str:
    """长路径折叠成 “C:\\…\\上两级\\末级”，避免在对话框里从中间折断。"""
    if len(path) <= keep:
        return path
    drive, rest = os.path.splitdrive(path)
    parts = [p for p in rest.replace("/", os.sep).split(os.sep) if p]
    if len(parts) < 3:
        return path
    return f"{drive}{os.sep}…{os.sep}{os.sep.join(parts[-2:])}"


# ---------------------------------------------------------------- 尺寸手柄

class Grip(QSizeGrip):
    """系统默认的 QSizeGrip 会画一块灰底，在浅色渐变上很扎眼，这里自绘斜点。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#AEB9CC"))
        w, h = self.width(), self.height()
        gap = 3.6
        for i in range(3):
            for j in range(3 - i):
                p.drawEllipse(QPointF(w - 3.0 - i * gap, h - 3.0 - j * gap), 1.15, 1.15)
        p.end()


# ---------------------------------------------------------------- 标题栏

class TitleBar(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setFixedHeight(52)
        self._drag: QPoint | None = None

        lay = QHBoxLayout(self)
        lay.setContentsMargins(18, 0, 12, 0)
        lay.setSpacing(10)

        logo = QLabel(self)
        logo.setPixmap(make_logo(26))
        logo.setFixedSize(26, 26)
        lay.addWidget(logo)

        self.title = QLabel("桌面工具箱", self)
        self.title.setObjectName("TitleText")
        lay.addWidget(self.title)

        self.subtitle = QLabel("", self)
        self.subtitle.setObjectName("TitleSub")
        lay.addWidget(self.subtitle)
        lay.addStretch(1)

        self.priv_chip = QPushButton("", self)
        self.priv_chip.setObjectName("ChipPriv")
        self.priv_chip.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.priv_chip)

        self.btn_min = QPushButton("—", self)
        self.btn_min.setObjectName("WinBtn")
        self.btn_min.setFixedSize(30, 26)
        self.btn_min.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.btn_min)

        self.btn_close = QPushButton("✕", self)
        self.btn_close.setObjectName("WinBtn")
        self.btn_close.setProperty("cls", "close")
        self.btn_close.setFixedSize(30, 26)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        lay.addWidget(self.btn_close)

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag)
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)


# ---------------------------------------------------------------- 工具卡片

class ToolCard(QFrame):
    activated = Signal(str)
    context_requested = Signal(str, QPoint)

    def __init__(self, tool: dict, parent=None):
        super().__init__(parent)
        self.tool = tool
        self.setObjectName("Card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover, True)
        self.setFixedHeight(88)
        self.setMinimumWidth(230)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)

        self.icon_label = QLabel(self)
        self.icon_label.setFixedSize(44, 44)
        self.icon_label.setPixmap(icon_for(tool))
        lay.addWidget(self.icon_label, 0, Qt.AlignmentFlag.AlignVCenter)

        col = QVBoxLayout()
        col.setContentsMargins(0, 0, 0, 0)
        col.setSpacing(3)

        head = QHBoxLayout()
        head.setSpacing(6)
        self.name = QLabel(tool.get("name", ""), self)
        self.name.setObjectName("ToolName")
        head.addWidget(self.name)

        self.chip_admin = QLabel("需管理员", self)
        self.chip_admin.setObjectName("ChipAdmin")
        self.chip_admin.setVisible(bool(tool.get("admin")))
        head.addWidget(self.chip_admin)

        self.chip_console = QLabel("终端", self)
        self.chip_console.setObjectName("ChipConsole")
        self.chip_console.setVisible(bool(tool.get("console")))
        head.addWidget(self.chip_console)

        self.chip_missing = QLabel("路径失效", self)
        self.chip_missing.setObjectName("ChipMissing")
        self.chip_missing.setVisible(not core.available(tool))
        head.addWidget(self.chip_missing)

        head.addStretch(1)

        self.chip_run = QLabel("运行中", self)
        self.chip_run.setObjectName("ChipRun")
        self.chip_run.setVisible(False)
        head.addWidget(self.chip_run)

        col.addLayout(head)

        self.desc = QLabel(tool.get("desc", ""), self)
        self.desc.setObjectName("ToolDesc")
        col.addWidget(self.desc)
        col.addStretch(1)
        lay.addLayout(col, 1)

        if tool.get("tip"):
            self.setToolTip(tool["tip"])

    def set_icon(self, pm: QPixmap) -> None:
        self.icon_label.setPixmap(pm)

    def refresh_state(self) -> None:
        self.chip_missing.setVisible(not core.available(self.tool))

    def mouseReleaseEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(event.position().toPoint()):
            self.activated.emit(self.tool["id"])
        super().mouseReleaseEvent(event)

    def keyPressEvent(self, event):
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space):
            self.activated.emit(self.tool["id"])
            event.accept()
        else:
            super().keyPressEvent(event)

    def contextMenuEvent(self, event):
        self.context_requested.emit(self.tool["id"], event.globalPos())
        event.accept()


# ---------------------------------------------------------------- 搜索框

class SearchBox(QLineEdit):
    enter_pressed = Signal()
    ctrl_enter_pressed = Signal()
    down_pressed = Signal()

    def keyPressEvent(self, event):
        key = event.key()
        mods = event.modifiers()
        if key in (Qt.Key.Key_Return, Qt.Key.Key_Enter):
            if mods & Qt.KeyboardModifier.ControlModifier:
                self.ctrl_enter_pressed.emit()
            else:
                self.enter_pressed.emit()
            event.accept()
            return
        if key == Qt.Key.Key_Down:
            self.down_pressed.emit()
            event.accept()
            return
        super().keyPressEvent(event)


# ---------------------------------------------------------------- 探测对话框

class DragFrame(QFrame):
    """对话框的圆角底板，同时负责拖动窗口。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self._drag: QPoint | None = None

    def mousePressEvent(self, event):
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag = event.globalPosition().toPoint() - self.window().frameGeometry().topLeft()
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event):
        if self._drag is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.window().move(event.globalPosition().toPoint() - self._drag)
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event):
        self._drag = None
        super().mouseReleaseEvent(event)


class TcpPingDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("TCP 探测")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)
        self.setMinimumWidth(420)
        self.args: str | None = None

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)

        surface = DragFrame(self)
        surface.setObjectName("DlgSurface")
        outer.addWidget(surface)

        box = QVBoxLayout(surface)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("TCP 端口探测", surface)
        title.setObjectName("DlgTitle")
        head.addWidget(title)
        head.addStretch(1)
        close = QPushButton("✕", surface)
        close.setObjectName("DlgClose")
        close.setFixedSize(26, 22)
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self.reject)
        head.addWidget(close)
        box.addLayout(head)

        hint = QLabel("沿用 tcping：向目标端口发起 TCP 握手并统计耗时", surface)
        hint.setObjectName("DlgLabel")
        box.addWidget(hint)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)
        rows = [("目标主机", "127.0.0.1"), ("端口", "80"), ("探测次数", "4")]
        self.edits = []
        for i, (label, default) in enumerate(rows):
            lb = QLabel(label, surface)
            lb.setObjectName("DlgLabel")
            eb = QLineEdit(default, surface)
            eb.setObjectName("DlgEdit")
            eb.setFixedHeight(34)
            grid.addWidget(lb, i, 0)
            grid.addWidget(eb, i, 1)
            self.edits.append(eb)
        grid.setColumnStretch(1, 1)
        box.addLayout(grid)

        btns = QHBoxLayout()
        btns.addStretch(1)
        cancel = QPushButton("取消", surface)
        cancel.setObjectName("DlgCancel")
        cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        cancel.clicked.connect(self.reject)
        ok = QPushButton("开始探测", surface)
        ok.setObjectName("DlgOK")
        ok.setCursor(Qt.CursorShape.PointingHandCursor)
        ok.clicked.connect(self._accept)
        btns.addWidget(cancel)
        btns.addWidget(ok)
        box.addLayout(btns)

        self.edits[0].setFocus()
        self.edits[0].selectAll()

    def _accept(self):
        host = self.edits[0].text().strip()
        port = self.edits[1].text().strip()
        count = self.edits[2].text().strip() or "4"
        if not host or not port.isdigit() or not (1 <= int(port) <= 65535):
            self.edits[1].setFocus()
            return
        if not count.isdigit() or not (1 <= int(count) <= 200):
            self.edits[2].setFocus()
            return
        self.args = f"-n {int(count)} {host} {int(port)}"
        self.accept()


# ---------------------------------------------------------------- 反编译对话框

CREATE_NO_WINDOW = 0x08000000


def java_exe(tool: dict) -> str:
    """内置运行时里的 java.exe；由清单的 env.JAVA_HOME 决定。"""
    env = core.tool_env(tool) or os.environ
    home = env.get("JAVA_HOME", "")
    return os.path.join(home, "bin", "java.exe") if home else ""


def engine_jars(tool: dict) -> dict:
    """在反编译器目录里按前缀找引擎 jar，升级版本不用改代码。"""
    folder = os.path.dirname(core.resolve(tool))
    found = {"vineflower": "", "cfr": ""}
    try:
        names = sorted(os.listdir(folder))
    except OSError:
        return found
    for key, prefix in (("vineflower", "vineflower"), ("cfr", "cfr")):
        for name in names:
            if name.lower().startswith(prefix) and name.lower().endswith(".jar"):
                found[key] = os.path.join(folder, name)
                break
    return found


class DecompileWorker(QThread):
    """在后台跑 java -jar，避免大 jar 卡住界面。"""

    done = Signal(bool, str, str)          # 成功?, 说明, 输出目录

    def __init__(self, java: str, jar: str, engine: str, src: str, outdir: str, env, parent=None):
        super().__init__(parent)
        self.java, self.jar, self.engine = java, jar, engine
        self.src, self.outdir, self.env = src, outdir, env

    def run(self):
        if self.engine == "cfr":
            cmd = [self.java, "-jar", self.jar, self.src, "--outputdir", self.outdir]
        else:
            cmd = [self.java, "-jar", self.jar, self.src, self.outdir]
        try:
            os.makedirs(self.outdir, exist_ok=True)
            proc = subprocess.run(cmd, capture_output=True, timeout=900,
                                  env=self.env, creationflags=CREATE_NO_WINDOW)
        except subprocess.TimeoutExpired:
            self.done.emit(False, "反编译超时（15 分钟），换个引擎或缩小范围再试", self.outdir)
            return
        except Exception as exc:
            self.done.emit(False, f"运行失败：{exc}", self.outdir)
            return

        count = 0
        for root, _dirs, files in os.walk(self.outdir):
            count += sum(1 for f in files if f.lower().endswith(".java"))
        if count:
            self.done.emit(True, f"完成，生成 {count} 个 .java 文件", self.outdir)
            return

        raw = (proc.stderr or proc.stdout or b"").decode("utf-8", "replace").strip()
        tail = raw.splitlines()[-1] if raw else f"退出码 {proc.returncode}"
        self.done.emit(False, f"没有产出源码：{tail[:120]}", self.outdir)


class DecompileDialog(QDialog):
    """把 .class / .jar 丢进去，选引擎，出源码。"""

    def __init__(self, tool: dict, parent=None):
        super().__init__(parent)
        self.tool = tool
        self.engines = engine_jars(tool)
        self.worker: DecompileWorker | None = None
        self.outdir = ""

        self.setWindowTitle("反编译器")
        self.setModal(True)
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)
        self.setMinimumWidth(560)
        self.setAcceptDrops(True)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        surface = DragFrame(self)
        surface.setObjectName("DlgSurface")
        outer.addWidget(surface)

        box = QVBoxLayout(surface)
        box.setContentsMargins(20, 16, 20, 16)
        box.setSpacing(12)

        head = QHBoxLayout()
        head.setSpacing(8)
        title = QLabel("反编译器", surface)
        title.setObjectName("DlgTitle")
        head.addWidget(title)
        head.addStretch(1)
        self.btn_close = QPushButton("✕", surface)
        self.btn_close.setObjectName("DlgClose")
        self.btn_close.setFixedSize(26, 22)
        self.btn_close.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_close.clicked.connect(self.reject)
        head.addWidget(self.btn_close)
        box.addLayout(head)

        hint = QLabel("Vineflower 读 Java 25 字节码；CFR 作对照，长于旧版本兼容", surface)
        hint.setObjectName("DlgLabel")
        box.addWidget(hint)

        grid = QGridLayout()
        grid.setHorizontalSpacing(10)
        grid.setVerticalSpacing(10)

        grid.addWidget(self._label("源文件", surface), 0, 0)
        self.src_edit = QLineEdit(surface)
        self.src_edit.setObjectName("DlgPath")
        self.src_edit.setFixedHeight(34)
        self.src_edit.setPlaceholderText("把 .class / .jar 拖到这里，或点浏览…")
        grid.addWidget(self.src_edit, 0, 1)
        b_src = QPushButton("浏览…", surface)
        b_src.setObjectName("DlgPick")
        b_src.setCursor(Qt.CursorShape.PointingHandCursor)
        b_src.clicked.connect(self._pick_src)
        grid.addWidget(b_src, 0, 2)

        grid.addWidget(self._label("引擎", surface), 1, 0)
        seg = QWidget(surface)
        seg_lay = QHBoxLayout(seg)
        seg_lay.setContentsMargins(0, 0, 0, 0)
        seg_lay.setSpacing(8)
        self.btn_vf = QPushButton("Vineflower", seg)
        self.btn_cfr = QPushButton("CFR", seg)
        for btn, on in ((self.btn_vf, True), (self.btn_cfr, False)):
            btn.setObjectName("Seg")
            btn.setCheckable(True)
            btn.setAutoExclusive(True)
            btn.setChecked(on)
            btn.setCursor(Qt.CursorShape.PointingHandCursor)
            seg_lay.addWidget(btn)
        seg_lay.addStretch(1)
        grid.addWidget(seg, 1, 1, 1, 2)

        grid.addWidget(self._label("输出到", surface), 2, 0)
        self.out_edit = QLineEdit(surface)
        self.out_edit.setObjectName("DlgPath")
        self.out_edit.setFixedHeight(34)
        self.out_edit.setPlaceholderText("留空则输出到临时目录")
        grid.addWidget(self.out_edit, 2, 1)
        b_out = QPushButton("浏览…", surface)
        b_out.setObjectName("DlgPick")
        b_out.setCursor(Qt.CursorShape.PointingHandCursor)
        b_out.clicked.connect(self._pick_out)
        grid.addWidget(b_out, 2, 2)

        grid.setColumnStretch(1, 1)
        box.addLayout(grid)

        self.status = QLabel("等待选择文件", surface)
        self.status.setObjectName("DlgStatus")
        self.status.setWordWrap(True)
        box.addWidget(self.status)

        drop_hint = QLabel("也可以直接把文件拖到窗口任意位置", surface)
        drop_hint.setObjectName("DlgDrop")
        box.addWidget(drop_hint)

        btns = QHBoxLayout()
        self.btn_open = QPushButton("打开输出目录", surface)
        self.btn_open.setObjectName("DlgPick")
        self.btn_open.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_open.setEnabled(False)
        self.btn_open.clicked.connect(self._open_out)
        btns.addWidget(self.btn_open)
        btns.addStretch(1)
        self.btn_cancel = QPushButton("关闭", surface)
        self.btn_cancel.setObjectName("DlgCancel")
        self.btn_cancel.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_cancel.clicked.connect(self.reject)
        btns.addWidget(self.btn_cancel)
        self.btn_start = QPushButton("开始反编译", surface)
        self.btn_start.setObjectName("DlgOK")
        self.btn_start.setCursor(Qt.CursorShape.PointingHandCursor)
        self.btn_start.clicked.connect(self._start)
        btns.addWidget(self.btn_start)
        box.addLayout(btns)

        self.src_edit.setFocus()

    # ------------------------------------------------------ 小工具
    @staticmethod
    def _label(text: str, parent) -> QLabel:
        lb = QLabel(text, parent)
        lb.setObjectName("DlgLabel")
        return lb

    @staticmethod
    def _stem(path: str) -> str:
        base = os.path.basename(path)
        return os.path.splitext(base)[0] or "decompiled"

    def _default_out(self, src: str) -> str:
        return os.path.join(tempfile.gettempdir(), "桌面工具箱-反编译", self._stem(src))

    def _set_status(self, text: str, state: str = "") -> None:
        self.status.setText(text)
        self.status.setProperty("state", state)
        self.status.style().unpolish(self.status)
        self.status.style().polish(self.status)

    # ------------------------------------------------------ 选文件
    def _pick_src(self):
        start = os.path.dirname(self.src_edit.text()) or os.path.expanduser("~")
        path, _ = QFileDialog.getOpenFileName(
            self, "选择 class 或 jar", start, "Java 产物 (*.class *.jar);;所有文件 (*.*)")
        if path:
            self._use_src(path)

    def _use_src(self, path: str) -> None:
        self.src_edit.setText(os.path.normpath(path))
        self.src_edit.setCursorPosition(0)
        if not self.out_edit.text().strip():
            self.out_edit.setText(self._default_out(path))
            self.out_edit.setCursorPosition(0)
        self._set_status("就绪，点“开始反编译”")

    def _pick_out(self):
        start = self.out_edit.text().strip() or os.path.expanduser("~")
        path = QFileDialog.getExistingDirectory(self, "选择输出目录", start)
        if path:
            self.out_edit.setText(os.path.normpath(path))
            self.out_edit.setCursorPosition(0)

    # ------------------------------------------------------ 拖放
    def dragEnterEvent(self, event):
        if os.path.isfile(self._drop_path(event.mimeData())):
            event.acceptProposedAction()
            return
        event.ignore()

    def dropEvent(self, event):
        path = self._drop_path(event.mimeData())
        if path:
            self._use_src(path)
            event.acceptProposedAction()
            return
        event.ignore()

    @staticmethod
    def _drop_path(mime) -> str:
        if mime is None or not mime.hasUrls():
            return ""
        for url in mime.urls():
            path = url.toLocalFile()
            if path.lower().endswith((".class", ".jar")) and os.path.isfile(path):
                return path
        return ""

    # ------------------------------------------------------ 执行
    def _start(self):
        if self.worker is not None and self.worker.isRunning():
            return
        src = self.src_edit.text().strip()
        if not src or not os.path.isfile(src):
            self._set_status("源文件不存在，先选择或拖入 .class / .jar", "err")
            return

        engine = "vineflower" if self.btn_vf.isChecked() else "cfr"
        jar = self.engines.get(engine, "")
        if not jar or not os.path.isfile(jar):
            self._set_status(f"{engine} 引擎缺失，请重新解压工具箱", "err")
            return
        java = java_exe(self.tool)
        if not java or not os.path.isfile(java):
            self._set_status("内置 Java 运行时缺失（tools\\jre\\bin\\java.exe）", "err")
            return

        self.outdir = self.out_edit.text().strip() or self._default_out(src)
        self.btn_start.setEnabled(False)
        self.btn_open.setEnabled(False)
        self._set_status(f"正在用 {engine} 反编译…（大 jar 可能需要几十秒）", "busy")

        self.worker = DecompileWorker(java, jar, engine, src, self.outdir,
                                      core.tool_env(self.tool), self)
        self.worker.done.connect(self._on_done)
        self.worker.start()

    def _on_done(self, ok: bool, msg: str, outdir: str):
        self.btn_start.setEnabled(True)
        self.btn_open.setEnabled(ok)
        self._set_status(msg, "ok" if ok else "err")
        if ok:
            self._reveal(outdir)

    def _open_out(self):
        if self.outdir and os.path.isdir(self.outdir):
            subprocess.Popen(f'explorer.exe "{os.path.normpath(self.outdir)}"')

    def _reveal(self, outdir: str):
        """成功后直接把第一个 .java 选中，省一步找文件。"""
        target = ""
        for root, _dirs, files in os.walk(outdir):
            for name in sorted(files):
                if name.lower().endswith(".java"):
                    target = os.path.join(root, name)
                    break
            if target:
                break
        if target:
            subprocess.Popen(f'explorer.exe /select,"{os.path.normpath(target)}"')
        elif os.path.isdir(outdir):
            subprocess.Popen(f'explorer.exe "{os.path.normpath(outdir)}"')

    def closeEvent(self, event):
        if self.worker is not None and self.worker.isRunning():
            self._set_status("反编译进行中，等它跑完再关", "busy")
            event.ignore()
            return
        super().closeEvent(event)


# ---------------------------------------------------------------- 主窗口

class Toolbox(QWidget):
    def __init__(self):
        super().__init__()
        self.cfg = core.load_config()
        self.state = core.load_state()
        self.tools: list[dict] = self.cfg.get("tools", [])
        self.group = "全部"
        self.query = ""
        self.procs: dict[str, subprocess.Popen] = {}

        self.setWindowTitle("桌面工具箱")
        self.setWindowIcon(QIcon(make_logo(64)))
        self.setWindowFlag(Qt.WindowType.FramelessWindowHint, True)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground, True)
        self.setStyleSheet(QSS)
        self.setMinimumSize(920, 620)
        self.resize(1080, 720)

        self._build()
        self._restore_state()
        self._sync_priv()
        self._refresh_filter()
        if not self.tools:
            QTimer.singleShot(600, lambda: self.toast("未找到 tools.json，请与 exe 放在同一目录"))
        elif core.available_count(self.tools) == 0:
            QTimer.singleShot(900, self._hint_root)

        self._toast_timer = QTimer(self)
        self._toast_timer.setSingleShot(True)
        self._toast_timer.timeout.connect(lambda: self._toast.hide() if getattr(self, "_toast", None) else None)

        self._poll = QTimer(self)
        self._poll.timeout.connect(self._poll_procs)
        self._poll.start(1500)

    # ------------------------------------------------------------ 构建界面
    def _build(self):
        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.surface = BackdropFrame(self, radius=14.0)
        self.surface.setObjectName("Surface")
        root.addWidget(self.surface)

        surf = QVBoxLayout(self.surface)
        surf.setContentsMargins(0, 0, 0, 0)
        surf.setSpacing(0)

        self.titlebar = TitleBar(self.surface)
        self.titlebar.subtitle.setText(f"{len(self.tools)} 个工具")
        self.titlebar.btn_min.clicked.connect(self.showMinimized)
        self.titlebar.btn_close.clicked.connect(self.close)
        self.titlebar.priv_chip.clicked.connect(self._on_elevate)
        surf.addWidget(self.titlebar)

        body = QWidget(self.surface)
        bl = QHBoxLayout(body)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        surf.addWidget(body, 1)

        bl.addWidget(self._build_sidebar())
        bl.addWidget(self._build_content(), 1)

    def _build_sidebar(self) -> QWidget:
        side = QFrame(self.surface)
        side.setObjectName("Sidebar")
        side.setFixedWidth(196)
        sv = QVBoxLayout(side)
        sv.setContentsMargins(12, 8, 12, 12)
        sv.setSpacing(8)

        label = QLabel("分组", side)
        label.setObjectName("SideLabel")
        sv.addWidget(label)

        self.group_list = QListWidget(side)
        self.group_list.setObjectName("Groups")
        self.group_list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.group_list.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.group_list.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        for name in self.cfg.get("groups", ["全部"]):
            count = len(self.tools) if name == "全部" else sum(1 for t in self.tools if t.get("group") == name)
            item = QListWidgetItem(f"{name}    {count}")
            item.setData(Qt.ItemDataRole.UserRole, name)
            self.group_list.addItem(item)
        self.group_list.setCurrentRow(0)
        self.group_list.currentRowChanged.connect(self._on_group)
        sv.addWidget(self.group_list, 1)

        card = QFrame(side)
        card.setObjectName("PrivCard")
        cl = QVBoxLayout(card)
        cl.setContentsMargins(12, 10, 12, 10)
        cl.setSpacing(6)
        t = QLabel("当前权限", card)
        t.setObjectName("PrivTitle")
        cl.addWidget(t)
        self.priv_value = QLabel("标准用户", card)
        self.priv_value.setObjectName("PrivValue")
        cl.addWidget(self.priv_value)
        self.priv_btn = QPushButton("以管理员重启", card)
        self.priv_btn.setObjectName("PrivBtn")
        self.priv_btn.setCursor(Qt.CursorShape.PointingHandCursor)
        self.priv_btn.clicked.connect(self._on_elevate)
        cl.addWidget(self.priv_btn)
        sv.addWidget(card)
        return side

    def _build_content(self) -> QWidget:
        content = QWidget(self.surface)
        cv = QVBoxLayout(content)
        cv.setContentsMargins(20, 6, 20, 10)
        cv.setSpacing(12)

        top = QHBoxLayout()
        top.setSpacing(12)
        self.search = SearchBox(content)
        self.search.setObjectName("Search")
        self.search.setPlaceholderText("搜索工具、功能或标签…（Ctrl+F）")
        self.search.setFixedHeight(38)
        self.search.addAction(QIcon(make_search_icon()), QLineEdit.ActionPosition.LeadingPosition)
        self.search.textChanged.connect(self._on_search)
        self.search.enter_pressed.connect(self._launch_first_visible)
        self.search.ctrl_enter_pressed.connect(self._search_with_everything)
        self.search.down_pressed.connect(self._focus_first_card)
        top.addWidget(self.search, 1)

        self.count_label = QLabel("", content)
        self.count_label.setObjectName("Count")
        top.addWidget(self.count_label)
        cv.addLayout(top)

        self.scroll = QScrollArea(content)
        self.scroll.setObjectName("ScrollArea")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

        holder = QWidget()
        holder.setObjectName("ScrollHolder")
        self.grid = QGridLayout(holder)
        self.grid.setContentsMargins(0, 0, 6, 6)
        self.grid.setHorizontalSpacing(12)
        self.grid.setVerticalSpacing(12)
        for c in range(3):
            self.grid.setColumnStretch(c, 1)
        self.scroll.setWidget(holder)
        cv.addWidget(self.scroll, 1)

        self.empty_label = QLabel("没有匹配的工具\n试试更短的关键词，或从左侧切换分组", holder)
        self.empty_label.setObjectName("Empty")
        self.empty_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.empty_label.setVisible(False)

        self.cards: list[ToolCard] = []
        for tool in self.tools:
            card = ToolCard(tool, holder)
            card.activated.connect(self._on_activate)
            card.context_requested.connect(self._on_context)
            self.cards.append(card)

        foot = QHBoxLayout()
        hint = QLabel("右键卡片查看更多操作 · Ctrl+Enter 交给 Everything · ↓ 选择", content)
        hint.setObjectName("Hint")
        foot.addWidget(hint)
        foot.addStretch(1)
        self.grip = Grip(self.surface)
        self.grip.setFixedSize(14, 14)
        foot.addWidget(self.grip, 0, Qt.AlignmentFlag.AlignBottom)
        cv.addLayout(foot)

        self._toast = QLabel("", self.surface)
        self._toast.setObjectName("Toast")
        self._toast.setVisible(False)
        return content

    # ------------------------------------------------------------ 状态
    def _restore_state(self):
        geom = self.state.get("geom")
        if isinstance(geom, list) and len(geom) == 4:
            x, y, w, h = (int(v) for v in geom)
            for screen in QGuiApplication.screens():
                if screen.availableGeometry().contains(QPoint(x + 40, y + 20)):
                    self.setGeometry(x, y, max(w, 920), max(h, 620))
                    break
        else:
            self._center()

    def _center(self):
        screen = QGuiApplication.primaryScreen().availableGeometry()
        self.move(screen.center().x() - self.width() // 2,
                  screen.center().y() - self.height() // 2)

    def _sync_priv(self):
        elevated = core.is_admin()
        self.priv_value.setText("管理员" if elevated else "标准用户")
        self.priv_btn.setText("已提权 · 子进程继承" if elevated else "以管理员重启")
        self.priv_btn.setEnabled(not elevated)
        chip = self.titlebar.priv_chip
        chip.setText("管理员" if elevated else "标准权限")
        chip.setProperty("elevated", "true" if elevated else "false")
        chip.style().unpolish(chip)
        chip.style().polish(chip)
        chip.setToolTip("已以管理员身份运行，需要权限的工具将不再弹 UAC" if elevated
                        else "点击以管理员身份重启，避免逐个工具弹 UAC")

    def _on_elevate(self):
        if core.is_admin():
            self.toast("当前已是管理员权限")
            return
        if core.relaunch_as_admin():
            QTimer.singleShot(200, self.close)
        else:
            self.toast("提权被取消")

    def _hint_root(self):
        self.toast("工具目录没找到：点任意卡片，或右键 →「指定工具目录…」", 8000)

    def toast(self, text: str, ms: int = 2600):
        lbl = self._toast
        lbl.setText(text)
        lbl.adjustSize()
        lbl.move((self.surface.width() - lbl.width()) // 2, self.surface.height() - 58)
        lbl.show()
        lbl.raise_()
        self._toast_timer.start(ms)

    # ------------------------------------------------------------ 过滤与布局
    def _matches(self, tool: dict) -> bool:
        if self.group != "全部" and tool.get("group") != self.group:
            return False
        q = self.query.strip().lower()
        if not q:
            return True
        haystack = " ".join([tool.get("name", ""), tool.get("desc", ""),
                             tool.get("group", ""), " ".join(tool.get("tags", []))]).lower()
        return q in haystack

    def _refresh_filter(self):
        visible = []
        for card in self.cards:
            ok = self._matches(card.tool)
            card.setProperty("matched", ok)
            card.refresh_state()
            card.chip_run.setVisible(card.tool["id"] in self.procs)
            if ok:
                visible.append(card)
        self._layout_cards(visible)
        self.count_label.setText(f"{len(visible)} / {len(self.tools)}")
        if self.group == "全部":
            suffix = ""
        else:
            suffix = f" · {self.group}"
        self.titlebar.subtitle.setText(f"{len(self.tools)} 个工具{suffix}")

    def _layout_cards(self, visible: list):
        for card in self.cards:
            self.grid.removeWidget(card)
            card.setVisible(False)
        self.grid.removeWidget(self.empty_label)
        for row in range(24):
            self.grid.setRowStretch(row, 0)

        width = self.scroll.viewport().width() if hasattr(self, "scroll") else 800
        cols = 3 if width >= 720 else (2 if width >= 470 else 1)

        if not visible:
            self.empty_label.setVisible(True)
            self.grid.addWidget(self.empty_label, 1, 0, 1, cols)
            self.grid.setRowStretch(0, 1)
            self.grid.setRowStretch(2, 1)
            return

        self.empty_label.setVisible(False)
        for i, card in enumerate(visible):
            card.setVisible(True)
            self.grid.addWidget(card, i // cols, i % cols)
        rows = (len(visible) + cols - 1) // cols
        self.grid.setRowStretch(rows, 1)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        if self._toast.isVisible():
            self._toast.move((self.surface.width() - self._toast.width()) // 2,
                             self.surface.height() - 58)
        QTimer.singleShot(0, self._reflow)

    def _reflow(self):
        visible = [c for c in self.cards if c.property("matched")]
        self._layout_cards(visible)

    def _on_group(self, row: int):
        item = self.group_list.item(row)
        if item:
            self.group = item.data(Qt.ItemDataRole.UserRole)
            self._refresh_filter()

    def _on_search(self, text: str):
        self.query = text
        self._refresh_filter()

    # ------------------------------------------------------------ 交互
    def _focus_first_card(self):
        for card in self.cards:
            if card.property("matched"):
                card.setFocus()
                return

    def _launch_first_visible(self):
        for card in self.cards:
            if card.property("matched"):
                self._on_activate(card.tool["id"])
                return

    def _search_with_everything(self):
        text = self.search.text().strip()
        if not text:
            return
        tool = next((t for t in self.tools if t["id"] == "everything"), None)
        if not tool or not core.available(tool):
            self.toast("Everything 不可用")
            return
        ok, msg, _ = core.launch(tool, extra_args=f'-search "{text}"')
        self.toast(f"已交给 Everything 检索：{text}" if ok else msg)

    def _on_activate(self, tool_id: str):
        tool = next((t for t in self.tools if t["id"] == tool_id), None)
        if tool is None:
            return
        if not core.available(tool):
            self._ask_missing(tool)
            return

        extra = ""
        if tool.get("dialog") == "decompile":
            DecompileDialog(tool, self).exec()
            return
        if tool_id == "tcping":
            dlg = TcpPingDialog(self)
            if dlg.exec() != QDialog.DialogCode.Accepted or not dlg.args:
                return
            extra = dlg.args

        ok, msg, proc = core.launch(tool, extra_args=extra)
        if proc is not None:
            self.procs[tool_id] = proc
        self._refresh_filter()
        self.toast(f"{tool.get('name')}：{msg}" if ok else msg)
        if ok and tool_id in ("dism", "geek"):
            QTimer.singleShot(1200, self.showMinimized)

    def _on_context(self, tool_id: str, pos: QPoint):
        tool = next((t for t in self.tools if t["id"] == tool_id), None)
        if not tool:
            return
        path = core.resolve(tool)
        dialog_tool = bool(tool.get("dialog"))
        menu = QMenu(self)
        a_open = menu.addAction("打开对话框" if dialog_tool else "启动")
        a_admin = menu.addAction("以管理员身份启动")
        a_term = menu.addAction("在终端中运行")
        menu.addSeparator()
        a_dir = menu.addAction("打开所在目录")
        a_copy = menu.addAction("复制完整路径")
        menu.addSeparator()
        a_relink = menu.addAction("指定程序位置…")
        a_root = menu.addAction("指定工具目录…")

        a_dir.setEnabled(os.path.isfile(path))
        a_open.setEnabled(os.path.isfile(path))
        a_admin.setEnabled(not dialog_tool)
        a_term.setEnabled(not dialog_tool)

        act = menu.exec(pos)
        if act == a_open:
            self._on_activate(tool_id)
        elif act == a_admin:
            ok, msg, proc = core.launch(tool, force_admin=True)
            if proc is not None:
                self.procs[tool_id] = proc
            self.toast(msg)
        elif act == a_term:
            ok, msg, _ = core.launch(tool, terminal=True)
            self.toast(msg)
        elif act == a_dir:
            subprocess.Popen(f'explorer.exe /select,"{path}"')
        elif act == a_copy:
            QGuiApplication.clipboard().setText(path)
            self.toast("路径已复制")
        elif act == a_relink:
            self._relink(tool)
        elif act == a_root:
            self._choose_root()

    def _ask_missing(self, tool: dict):
        """路径失效时的三条出路：指到工具目录 / 单独定位 / 取消。"""
        have = core.available_count(self.tools)
        box = QMessageBox(self)
        box.setObjectName("DlgRoot")
        box.setWindowTitle("找不到程序文件")
        box.setIcon(QMessageBox.Icon.Information)
        box.setText(f"「{tool.get('name')}」的程序文件不在预期位置。")
        box.setInformativeText(
            f"当前工具目录：{short_path(core.current_root())}\n"
            f"可用工具：{have} / {len(self.tools)}\n\n"
            "如果这是从仓库或别处拷来的 exe，旁边通常没有 tools 目录——"
            "点「指定工具目录」指向放着 tools 的那一层文件夹即可，全部工具会一起恢复；"
            "只想修好这一个工具，就选「单独定位」。"
        )
        b_root = box.addButton("指定工具目录…", QMessageBox.ButtonRole.AcceptRole)
        b_one = box.addButton("单独定位…", QMessageBox.ButtonRole.ActionRole)
        box.addButton("取消", QMessageBox.ButtonRole.RejectRole)
        box.exec()
        clicked = box.clickedButton()
        if clicked is b_root:
            self._choose_root()
        elif clicked is b_one:
            self._relink(tool)

    def _choose_root(self):
        start = core.current_root()
        if not os.path.isdir(start):
            start = core.APP_DIR
        path = QFileDialog.getExistingDirectory(
            self, "选择工具目录（放着 tools 文件夹的那一层）", start)
        if not path:
            return
        old = core.current_root()
        core.set_root(os.path.normpath(path))
        have = core.available_count(self.tools)
        if have < len(self.tools):
            # 选错层了：例如指到 tools 里面，只认回一部分，退回上一级再试一次
            parent = os.path.dirname(os.path.normpath(path))
            core.set_root(os.path.normpath(parent))
            if core.available_count(self.tools) > have:
                have = core.available_count(self.tools)
            else:
                core.set_root(old)
                self.toast(f"这个目录里没找到工具（可用 {have}/{len(self.tools)}）")
                return
        self.state["tools_root"] = core.current_root()
        core.save_state(self.state)
        self._refresh_tool_state()
        self.toast(f"工具目录已切换到 {os.path.basename(core.current_root()) or core.current_root()}"
                   f"（{have}/{len(self.tools)} 可用）")

    def _refresh_tool_state(self):
        """根目录或单个路径变化后，刷新图标与失效标记。"""
        for card in self.cards:
            card.chip_missing.setVisible(not core.available(card.tool))
            card.set_icon(icon_for(card.tool))
        self._refresh_filter()

    def _relink(self, tool: dict):
        start = os.path.dirname(core.resolve(tool)) if core.resolve(tool) else core.APP_DIR
        path, _ = QFileDialog.getOpenFileName(self, "指定程序位置", start, "程序 (*.exe)")
        if not path:
            return
        tool["path"] = os.path.normpath(path)
        core.save_config(self.cfg)
        self._refresh_tool_state()
        self.toast(f"{tool.get('name')} 已重新定位")

    def _poll_procs(self):
        changed = False
        for tid, proc in list(self.procs.items()):
            if proc.poll() is not None:
                del self.procs[tid]
                changed = True
        if changed:
            for card in self.cards:
                card.chip_run.setVisible(card.tool["id"] in self.procs)

    # ------------------------------------------------------------ 生命周期
    def keyPressEvent(self, event):
        if event.key() == Qt.Key.Key_Escape:
            if self.search.text():
                self.search.clear()
            else:
                self.close()
            event.accept()
            return
        super().keyPressEvent(event)

    def closeEvent(self, event):
        self.state["geom"] = [self.x(), self.y(), self.width(), self.height()]
        core.save_state(self.state)
        super().closeEvent(event)


def main() -> int:
    QGuiApplication.setHighDpiScaleFactorRoundingPolicy(
        Qt.HighDpiScaleFactorRoundingPolicy.PassThrough)

    def excepthook(exc_type, exc_value, exc_tb):
        import datetime
        import traceback
        try:
            with open(os.path.join(core.APP_DIR, "error.log"), "a", encoding="utf-8") as fh:
                fh.write(f"--- {datetime.datetime.now():%Y-%m-%d %H:%M:%S} ---\n")
                traceback.print_exception(exc_type, exc_value, exc_tb, file=fh)
        except Exception:
            pass
        sys.__excepthook__(exc_type, exc_value, exc_tb)

    sys.excepthook = excepthook

    app = QApplication(sys.argv)
    app.setApplicationName("桌面工具箱")
    app.setQuitOnLastWindowClosed(True)

    if "--selftest" in sys.argv:
        win = Toolbox()
        lines = [f"APP_DIR={core.APP_DIR}",
                 f"tools={len(win.tools)}",
                 f"admin={core.is_admin()}",
                 f"columns={win.grid.columnCount()}"]
        for card in win.cards:
            lines.append(f"{card.tool['id']:<12} exists={core.available(card.tool)} "
                         f"path={core.resolve(card.tool)}")
        with open(os.path.join(core.APP_DIR, "selftest.log"), "w", encoding="utf-8") as fh:
            fh.write("\n".join(lines))
        return 0

    takeover = "--takeover" in sys.argv
    if not takeover:
        probe = QLocalSocket()
        probe.connectToServer(core.SERVER_KEY)
        if probe.waitForConnected(250):
            probe.write(b"show")
            probe.waitForBytesWritten(300)
            probe.disconnectFromServer()
            return 0

    QLocalServer.removeServer(core.SERVER_KEY)
    server = QLocalServer()
    if not server.listen(core.SERVER_KEY):
        QLocalServer.removeServer(core.SERVER_KEY)
        server.listen(core.SERVER_KEY)

    win = Toolbox()

    def on_new_connection():
        conn = server.nextPendingConnection()
        if conn is None:
            return

        def on_ready():
            conn.readAll()
            win.showNormal()
            win.raise_()
            win.activateWindow()

        conn.readyRead.connect(on_ready)

    server.newConnection.connect(on_new_connection)

    shortcut = QShortcut(QKeySequence("Ctrl+F"), win)
    shortcut.activated.connect(lambda: (win.search.setFocus(), win.search.selectAll()))

    win.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
