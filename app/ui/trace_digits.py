"""A number drawn in a font, as an array (Qt): trace_auto.drawn_labels compares such numbers with a graph's dB labels
when the text reader read too few of them. trace_auto has no Qt, so trace_core gives it number()."""
import numpy as np
from PySide6.QtGui import QColor, QFont, QGuiApplication, QImage, QPainter


def number(text, font, px):
    """text in the font at px pixels, cut to its ink: a 2-D array, 0 (paper) to 1 (ink). None with no Qt application
    (fonts need one) or when nothing was drawn."""
    if QGuiApplication.instance() is None:
        return None
    f = QFont(font)
    f.setPixelSize(int(px))
    img = QImage(int(px) * len(text) + 8, int(px) * 2, QImage.Format_Grayscale8)
    img.fill(QColor("white"))
    p = QPainter(img)
    p.setRenderHint(QPainter.TextAntialiasing)
    p.setFont(f)
    p.drawText(4, int(px * 1.5), text)
    p.end()
    a = np.frombuffer(img.constBits(), np.uint8).reshape(img.height(), img.bytesPerLine())[:, :img.width()]
    a = 1 - a.astype(np.float32) / 255
    ys, xs = np.nonzero(a > 0.2)
    return a[ys.min():ys.max() + 1, xs.min():xs.max() + 1].copy() if len(ys) else None
