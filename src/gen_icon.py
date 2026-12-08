"""生成工具箱图标 assets/icon.ico（多尺寸 PNG 压缩的 ICO）。"""
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QSize, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage, QPainter


def draw(size: int) -> QImage:
    img = QImage(QSize(size, size), QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setPen(Qt.PenStyle.NoPen)

    pad = max(1, size // 16)
    rect = size - 2 * pad
    radius = rect * 0.26
    p.setBrush(QColor("#5B8CFF"))
    p.drawRoundedRect(pad, pad, rect, rect, radius, radius)

    dot = rect * 0.17
    gap = rect * 0.10
    start = pad + (rect - 2 * dot - gap) / 2
    p.setBrush(QColor("#0E1420"))
    for i in (0, 1):
        for j in (0, 1):
            x = start + j * (dot + gap)
            y = start + i * (dot + gap)
            p.drawRoundedRect(int(x), int(y), int(dot), int(dot), max(1, dot * 0.22), max(1, dot * 0.22))
    p.end()
    return img


def png_bytes(img: QImage) -> bytes:
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    data = bytes(buf.data())
    buf.close()
    return data


def main() -> int:
    QGuiApplication(sys.argv)
    sizes = [16, 24, 32, 48, 64, 128, 256]
    images = [png_bytes(draw(s)) for s in sizes]

    header = struct.pack("<HHH", 0, 1, len(sizes))
    offset = 6 + 16 * len(sizes)
    entries = b""
    for size, data in zip(sizes, images):
        w = 0 if size >= 256 else size
        h = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(data), offset)
        offset += len(data)

    out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets", "icon.ico")
    os.makedirs(os.path.dirname(out), exist_ok=True)
    with open(out, "wb") as fh:
        fh.write(header + entries + b"".join(images))
    print("written", out, os.path.getsize(out), "bytes")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
