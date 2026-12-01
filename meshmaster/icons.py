"""Small line icons for the toolbar, drawn in code in the same style as the tool icons (see tools.tool_icon)."""
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPen, QPixmap

from meshmaster import theme
from meshmaster.tools import _poly


def action_icon(name, color=None, size=24):
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 24, size / 24)
    pen = QPen(QColor(color or theme.current.icon), 1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    DRAW[name](painter)
    painter.end()
    return QIcon(pixmap)


def _line(p, a, b):
    p.drawLine(QPointF(*a), QPointF(*b))


def _dashed(p):
    pen = p.pen()
    pen.setStyle(Qt.DashLine)
    p.setPen(pen)


def _new(p):
    _poly(p, (6, 3), (14, 3), (19, 8), (19, 21), (6, 21), closed=True)
    _poly(p, (14, 3), (14, 8), (19, 8))


def _open(p):
    _poly(p, (3, 8), (3, 19), (20, 19), (20, 8), (11, 8), (9, 5), (3, 5), closed=True)


def _save(p):
    _poly(p, (4, 4), (17, 4), (20, 7), (20, 20), (4, 20), closed=True)
    p.drawRect(QRectF(8, 4, 7, 5))
    p.drawRect(QRectF(7, 13, 10, 7))


def _undo(p):
    _poly(p, (8, 5), (4, 9), (8, 13))
    p.drawArc(QRectF(4, 6, 16, 12), 90 * 16, -180 * 16)
    _line(p, (4, 9), (12, 9))


def _redo(p):
    _poly(p, (16, 5), (20, 9), (16, 13))
    p.drawArc(QRectF(4, 6, 16, 12), 90 * 16, 180 * 16)
    _line(p, (20, 9), (12, 9))


def _import(p):
    _line(p, (12, 3), (12, 15))
    _poly(p, (7, 10), (12, 15), (17, 10))
    _poly(p, (4, 15), (4, 20), (20, 20), (20, 15))


def _export(p):
    _line(p, (12, 15), (12, 3))
    _poly(p, (7, 8), (12, 3), (17, 8))
    _poly(p, (4, 15), (4, 20), (20, 20), (20, 15))


def _center(p):
    p.drawEllipse(QRectF(7, 7, 10, 10))
    _line(p, (12, 2), (12, 7))
    _line(p, (12, 17), (12, 22))
    _line(p, (2, 12), (7, 12))
    _line(p, (17, 12), (22, 12))


def _lay_flat(p):
    _poly(p, (5, 6), (13, 3), (19, 9), (11, 12), closed=True)
    _line(p, (3, 20), (21, 20))
    _poly(p, (8, 15), (12, 20), (16, 15))


def _group(p):
    p.drawRect(QRectF(3, 8, 7, 8))
    p.drawRect(QRectF(14, 8, 7, 8))
    _dashed(p)
    p.drawRect(QRectF(1.5, 4, 21, 16))


def _ungroup(p):
    p.drawRect(QRectF(3, 8, 7, 8))
    p.drawRect(QRectF(14, 8, 7, 8))
    _dashed(p)
    _line(p, (12, 4), (12, 20))


def _shaded(p):
    _poly(p, (4, 8), (12, 4), (20, 8), (20, 17), (12, 21), (4, 17), closed=True)
    _poly(p, (4, 8), (12, 12), (20, 8))
    _line(p, (12, 12), (12, 21))
    _poly(p, (12, 12), (20, 8), (20, 17), (12, 21), closed=True)


def _wire(p):
    _poly(p, (4, 8), (12, 4), (20, 8), (20, 17), (12, 21), (4, 17), closed=True)
    _poly(p, (4, 8), (12, 12), (20, 8))
    _line(p, (12, 12), (12, 21))


def _front(p):
    p.drawRect(QRectF(4, 6, 16, 12))
    _line(p, (4, 12), (20, 12))


def _top(p):
    p.drawRect(QRectF(5, 5, 14, 14))
    _line(p, (5, 5), (19, 19))


def _right(p):
    p.drawRect(QRectF(6, 5, 12, 14))
    _line(p, (12, 5), (12, 19))


def _fit(p):
    for (x, y), (dx, dy) in (((4, 4), (1, 1)), ((20, 4), (-1, 1)), ((4, 20), (1, -1)), ((20, 20), (-1, -1))):
        _poly(p, (x + 5 * dx, y), (x, y), (x, y + 5 * dy))
    p.drawRect(QRectF(9, 9, 6, 6))


DRAW = {"new": _new, "open": _open, "save": _save, "undo": _undo, "redo": _redo, "import": _import, "export": _export,
        "center": _center, "lay_flat": _lay_flat, "group": _group, "ungroup": _ungroup, "shaded": _shaded,
        "wire": _wire, "front": _front, "top": _top, "right": _right, "fit": _fit}
