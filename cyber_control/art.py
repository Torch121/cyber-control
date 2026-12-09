"""Flat mouse illustration drawn with Qt. No gradients, no glow."""

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QPainter, QPainterPath, QPen
from PyQt6.QtWidgets import QWidget

from . import theme


def draw_mouse(p: QPainter, rect: QRectF, accent: QColor, body: QColor, line: QColor):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    w, h = rect.width(), rect.height()
    cx = rect.center().x()
    mw, mh = min(w * 0.6, h * 0.62), min(h * 0.94, w * 1.5)
    x0, y0 = cx - mw / 2, rect.top() + (h - mh) / 2
    shape = QPainterPath()
    shape.moveTo(x0 + mw * 0.5, y0)
    shape.cubicTo(x0 + mw * 1.05, y0, x0 + mw * 1.08, y0 + mh * 0.35, x0 + mw, y0 + mh * 0.68)
    shape.cubicTo(x0 + mw * 0.95, y0 + mh * 0.95, x0 + mw * 0.75, y0 + mh, x0 + mw * 0.5, y0 + mh)
    shape.cubicTo(x0 + mw * 0.25, y0 + mh, x0 + mw * 0.05, y0 + mh * 0.95, x0, y0 + mh * 0.68)
    shape.cubicTo(x0 - mw * 0.08, y0 + mh * 0.35, x0 - mw * 0.05, y0, x0 + mw * 0.5, y0)
    p.setBrush(body)
    p.setPen(QPen(line, 2))
    p.drawPath(shape)
    p.setPen(QPen(line, 1.6))
    p.drawLine(QPointF(cx, y0 + mh * 0.02), QPointF(cx, y0 + mh * 0.1))
    p.drawLine(QPointF(cx, y0 + mh * 0.28), QPointF(cx, y0 + mh * 0.37))
    p.drawLine(QPointF(x0 + mw * 0.03, y0 + mh * 0.37), QPointF(x0 + mw * 0.97, y0 + mh * 0.37))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(accent)
    p.drawRoundedRect(QRectF(cx - mw * 0.05, y0 + mh * 0.1, mw * 0.1, mh * 0.18), 4, 4)


class MouseArt(QWidget):
    def __init__(self):
        super().__init__()
        self.active = False
        self.setFixedSize(132, 176)

    def set_active(self, on):
        self.active = on
        self.update()

    def paintEvent(self, _):
        t = theme.c()
        p = QPainter(self)
        draw_mouse(p, QRectF(self.rect()), QColor(t["accent"] if self.active else t["text3"]),
                   QColor(t["control"]), QColor(t["border_strong"]))
