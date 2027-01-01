"""The tools. One is active at a time: the rail beside the view chooses it, and the right panel shows only its page.

Move, Rotate and Scale show handles in the view; the other tools show none, so nothing in the view gets in the
way of a click. Esc always goes back to Select."""
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QToolButton,
                               QVBoxLayout, QWidget)

from meshmaster import theme


@dataclass(frozen=True)
class Tool:
    name: str
    label: str
    key: str | None  # the letter that chooses it, if it has one
    hint: str  # what the tool wants next, for the status line
    handles: str | None = None  # "move", "rotate" or "scale": the handles it shows in the view


TOOLS = (
    Tool("select", "Select", "V", "Click a model or plane to select it. Ctrl-click adds; Shift-click picks a face."),
    Tool("move", "Move", "G", "Drag a handle; hold Ctrl to move in steps. For an exact distance, use the fields on the right.", "move"),
    Tool("rotate", "Rotate", "R", "Drag a ring; hold Ctrl to turn in steps. For an exact angle, use the fields on the right.", "rotate"),
    Tool("scale", "Scale", "S", "Drag a handle; hold Ctrl to scale in steps. For an exact size, use the fields on the right.", "scale"),
    Tool("add_shape", "Add shape", None, "Choose a shape and its size."),
    Tool("add_plane", "Plane", None, "A plane across X, Y or Z, or parallel to a selected face or plane. It can show "
         "a photo to work from."),
    Tool("add_text", "Add text", None, "Type the text, choose a font and a size. The letters are a solid model: "
         "join it to raise the text, cut it to sink the text in."),
    Tool("boolean", "Boolean", None, "Select two or more models to combine."),
    Tool("mirror", "Mirror", None, "Select one plane and the models to mirror across it."),
    Tool("array", "Array", None, "Select the models to copy."),
    Tool("split_face", "Split a face", "K", "Click two points on the outline of a face, each a corner or a place "
         "along an edge. The face divides along the line between them."),
    Tool("push_pull", "Push or pull", "P", "Click a face, then drag its arrow out or in; hold Ctrl for steps. "
         "For an exact distance, use the field on the right.", "push"),
    Tool("reshape", "Reshape", None, "Bend, taper or twist: drag an end of the box around the selection, or type "
         "an amount.", "reshape"),
    Tool("chamfer", "Chamfer or fillet", "E", "Click an edge; Ctrl-click adds more; double-click takes a whole loop. Then choose round or flat and "
         "the size on the right."),
    Tool("split", "Split", None, "Select one plane and the models to cut with it."),
    Tool("reduce", "Reduce", None, "Select the models. Keep a percentage of their triangles, or a number, with the "
         "shape kept."),
    Tool("decrease", "Decrease", None, "Select the models. Fill the creases where shapes meet, from just touching to "
         "melted together."),
    Tool("measure", "Measure", "M", "Click two faces or planes. Click a third to start again."),
    Tool("script", "Script", None, "Write a script and run it: every run is one undo step. The calls are listed "
         "below the code."),
)
# How the rail groups its buttons, top to bottom, with a line between groups. "assistant" is not a tool with a page of
# its own: its button opens the Assistant panel.
RAIL_GROUPS = (("select", "move", "rotate", "scale"),
               ("add_shape", "add_plane", "add_text", "assistant"),
               ("boolean", "mirror", "array"),
               ("split_face", "push_pull", "chamfer", "reshape"),
               ("split", "reduce", "decrease", "measure", "script"))
BY_NAME = {tool.name: tool for tool in TOOLS}


def tool_icon(name, color=None, size=24):
    """A line drawing for a tool, drawn here so there is nothing to license or ship."""
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.scale(size / 24, size / 24)
    pen = QPen(QColor(color or theme.current.icon), 1.6)
    pen.setCapStyle(Qt.RoundCap)
    pen.setJoinStyle(Qt.RoundJoin)
    painter.setPen(pen)
    _DRAW[name](painter)
    painter.end()
    return QIcon(pixmap)


def _poly(painter, *points, closed=False):
    polygon = QPolygonF([QPointF(x, y) for x, y in points])
    if closed:
        painter.drawPolygon(polygon)
    else:
        painter.drawPolyline(polygon)


def _select(p):
    _poly(p, (7, 4), (7, 19), (11, 15), (14, 21), (16, 20), (13, 14), (18, 14), closed=True)


def _move(p):
    p.drawLine(QPointF(12, 3), QPointF(12, 21))
    p.drawLine(QPointF(3, 12), QPointF(21, 12))
    for a, b, c in (((9, 6), (12, 3), (15, 6)), ((9, 18), (12, 21), (15, 18)),
                    ((6, 9), (3, 12), (6, 15)), ((18, 9), (21, 12), (18, 15))):
        _poly(p, a, b, c)


def _rotate(p):
    p.drawArc(QRectF(4, 4, 16, 16), 90 * 16, 270 * 16)
    _poly(p, (9, 1.5), (12, 4), (9, 6.5))


def _scale(p):
    p.drawRect(QRectF(4, 10, 10, 10))
    p.drawLine(QPointF(10, 14), QPointF(20, 4))
    _poly(p, (14, 4), (20, 4), (20, 10))


def _add_shape(p):
    _poly(p, (4, 8), (12, 4), (20, 8), (20, 17), (12, 21), (4, 17), closed=True)
    _poly(p, (4, 8), (12, 12), (20, 8))
    p.drawLine(QPointF(12, 12), QPointF(12, 21))


def _add_text(p):
    """A filled capital T with serifs and some depth: a thin outline of the same letter shifted up and right behind it."""
    letter = [(3, 7), (17, 7), (17, 11.5), (15.5, 11.5), (15.5, 9), (11.5, 9), (11.5, 18.5), (14, 18.5), (14, 21),
              (6, 21), (6, 18.5), (8.5, 18.5), (8.5, 9), (4.5, 9), (4.5, 11.5), (3, 11.5)]
    pen = p.pen()
    thin = QPen(pen)
    thin.setWidthF(1.0)
    p.setPen(thin)
    p.drawPolygon(QPolygonF([QPointF(x + 3, y - 3) for x, y in letter]))  # the back of the letter, outline only
    p.drawLine(QPointF(17, 7), QPointF(20, 4))  # the edge that joins front and back
    p.setPen(Qt.NoPen)  # the front: solid, no outline, so the serifs stay crisp
    p.setBrush(pen.color())
    p.drawPolygon(QPolygonF([QPointF(x, y) for x, y in letter]))


def _add_plane(p):
    _poly(p, (3, 16), (9, 7), (21, 7), (15, 16), closed=True)


def _boolean(p):
    p.drawEllipse(QRectF(3, 6, 12, 12))
    p.drawEllipse(QRectF(9, 6, 12, 12))


def _split(p):
    p.drawRect(QRectF(4, 6, 16, 12))
    pen = p.pen()
    pen.setStyle(Qt.DashLine)
    p.setPen(pen)
    p.drawLine(QPointF(12, 2), QPointF(12, 22))


def _mirror(p):
    _poly(p, (10, 6), (3, 18), (10, 18), closed=True)
    _poly(p, (14, 6), (21, 18), (14, 18), closed=True)
    pen = p.pen()
    pen.setStyle(Qt.DashLine)
    p.setPen(pen)
    p.drawLine(QPointF(12, 2), QPointF(12, 22))


def _array(p):
    for x in (4, 13):
        for y in (4, 13):
            p.drawRect(QRectF(x, y, 7, 7))


def _measure(p):
    path = QPainterPath()
    path.moveTo(3, 16)
    path.lineTo(16, 3)
    path.lineTo(21, 8)
    path.lineTo(8, 21)
    path.closeSubpath()
    p.drawPath(path)
    for t in (0.25, 0.45, 0.65):
        x, y = 3 + 13 * t, 16 - 13 * t
        p.drawLine(QPointF(x, y), QPointF(x + 2.5, y + 2.5))


def _push_pull(p):
    _poly(p, (3, 18), (9, 14), (21, 14), (15, 18), closed=True)  # the face, seen at a slant
    p.drawLine(QPointF(12, 15), QPointF(12, 3))
    _poly(p, (9, 6), (12, 3), (15, 6))


def _reshape(p):
    outline = QPainterPath(QPointF(4, 21))  # a bar bent over to the right
    outline.cubicTo(4, 10, 10, 4, 21, 4)
    outline.lineTo(21, 10)
    outline.cubicTo(14, 10, 10, 14, 10, 21)
    outline.closeSubpath()
    p.drawPath(outline)


def _chamfer(p):
    _poly(p, (4, 20), (4, 10), (10, 4), (20, 4))  # a corner of a block, its edge cut off
    _poly(p, (4, 10), (10, 10), (10, 4))
    p.drawLine(QPointF(10, 10), QPointF(20, 10))
    p.drawLine(QPointF(10, 10), QPointF(10, 20))


def _split_face(p):
    p.drawRect(QRectF(4, 6, 16, 12))
    p.drawLine(QPointF(8, 6), QPointF(16, 18))  # the line the face divides along
    p.drawEllipse(QRectF(6.5, 4.5, 3, 3))
    p.drawEllipse(QRectF(14.5, 16.5, 3, 3))


def _reduce(p):
    """A dense mesh on the left, an arrow, and a few big triangles on the right: many triangles become few."""
    for x in (2.5, 5.5, 8.5):
        p.drawLine(QPointF(x, 5), QPointF(x, 19))
    for y in (5, 9, 13, 17):
        p.drawLine(QPointF(2.5, y), QPointF(8.5, y))
    p.drawLine(QPointF(10.5, 12), QPointF(13.5, 12))  # the arrow
    p.drawPolyline(QPolygonF([QPointF(12, 10), QPointF(13.5, 12), QPointF(12, 14)]))
    p.drawPolygon(QPolygonF([QPointF(15, 18.5), QPointF(22, 18.5), QPointF(18.5, 5.5)]))
    p.drawLine(QPointF(18.5, 5.5), QPointF(16.5, 12.5))


def _decrease(p):
    """Two balls that flow into each other, with the crease between them filled."""
    path = QPainterPath(QPointF(9.5, 7.2))
    path.arcTo(QRectF(2.5, 6.5, 11, 11), 60, 240)
    path.quadTo(QPointF(13, 14.6), QPointF(15.4, 15.6))
    path.arcTo(QRectF(13.5, 8, 8, 8), 240, 240)
    path.quadTo(QPointF(13, 9.4), QPointF(10.75, 7.25))
    p.drawPath(path)


def _assistant(p):
    p.drawRoundedRect(QRectF(3, 4, 18, 12), 3, 3)  # a speech bubble with a sparkle in it
    _poly(p, (8, 16), (7, 21), (12, 16))
    _poly(p, (12, 6.5), (13.2, 9.3), (16, 10.5), (13.2, 11.7), (12, 14.5), (10.8, 11.7), (8, 10.5), (10.8, 9.3),
          closed=True)


def _script(p):
    p.drawPolyline(QPolygonF([QPointF(9, 7), QPointF(4, 12), QPointF(9, 17)]))  # < / >
    p.drawPolyline(QPolygonF([QPointF(15, 7), QPointF(20, 12), QPointF(15, 17)]))
    p.drawLine(QPointF(13.5, 5), QPointF(10.5, 19))


_DRAW = {"select": _select, "move": _move, "rotate": _rotate, "scale": _scale, "push_pull": _push_pull,
         "chamfer": _chamfer, "reshape": _reshape, "split_face": _split_face,
         "add_shape": _add_shape, "add_text": _add_text,
         "add_plane": _add_plane, "boolean": _boolean, "split": _split, "mirror": _mirror, "array": _array,
         "reduce": _reduce, "decrease": _decrease,
         "measure": _measure, "script": _script, "assistant": _assistant}


class ToolRail(QWidget):
    """A column of buttons, one per tool, in groups with a line between them. Exactly one tool is checked: the
    active tool. The assistant button is not a tool: it asks for the Assistant panel."""

    chosen = Signal(str)
    assistant_requested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self._buttons = {}
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(4, 4, 4, 4)
        layout.setSpacing(2)
        for number, names in enumerate(RAIL_GROUPS):
            if number:
                line = QFrame()
                line.setFixedHeight(1)
                line.setStyleSheet("background: palette(text);")
                layout.addSpacing(4)
                layout.addWidget(line)
                layout.addSpacing(4)
            for name in names:
                if name == "assistant":
                    self.assistant_button = self._button("assistant", "Ask an assistant: type what you want changed")
                    self.assistant_button.clicked.connect(lambda checked=False: self.assistant_requested.emit())
                    layout.addWidget(self.assistant_button)
                    continue
                tool = BY_NAME[name]
                button = self._button(name, f"{tool.label} ({tool.key})" if tool.key else tool.label, tool.label)
                button.setCheckable(True)
                button.clicked.connect(lambda checked=False, n=name: self.chosen.emit(n))
                self._group.addButton(button)
                layout.addWidget(button)
                self._buttons[name] = button
        layout.addStretch(1)

    @staticmethod
    def _button(icon, tip, accessible=None):
        button = QToolButton()
        button.setIcon(tool_icon(icon))
        button.setIconSize(QSize(24, 24))
        button.setAutoRaise(True)
        button.setFocusPolicy(Qt.NoFocus)  # keys stay with the view
        button.setToolTip(tip)
        button.setAccessibleName(accessible or tip)
        return button

    def button(self, name):
        return self._buttons[name]

    def checked(self):
        return next(name for name, button in self._buttons.items() if button.isChecked())

    def set_checked(self, name):
        self._buttons[name].setChecked(True)


class ToolRailScroll(QScrollArea):
    """Holds the rail, which is taller than a small window: then it scrolls, by the wheel or the bar beside it.
    Without this the rail's full height would be the least height of the whole window."""

    LEAST_HEIGHT = 160  # about four buttons

    def __init__(self, rail, parent=None):
        super().__init__(parent)
        self._rail = rail
        self.setFrameShape(QFrame.NoFrame)
        self.setFocusPolicy(Qt.NoFocus)  # keys stay with the view
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setWidgetResizable(True)
        self.setWidget(rail)
        self.setMinimumHeight(self.LEAST_HEIGHT)
        self._fit_width()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self._fit_width()

    def _fit_width(self):
        """As wide as the buttons, and the scroll bar when there is one."""
        needed = self._rail.minimumSizeHint()
        bar = self.verticalScrollBar().sizeHint().width() if needed.height() > self.height() else 0
        self.setFixedWidth(needed.width() + bar)

    def show_tool(self, name):
        """Scroll so that this tool's button is in view."""
        self.ensureWidgetVisible(self._rail.button(name), 0, 8)


class ToolPage(QWidget):
    """The right panel for one tool: its title, then Cancel and the button that does the tool's job, then its
    settings. The buttons sit in the same place for every tool, and never scroll out of view."""

    def __init__(self, body, parent=None):
        super().__init__(parent)
        self.body = body
        self.title = QLabel("")
        self.title.setStyleSheet(theme.title_style())
        if isinstance(getattr(body, "title", None), QLabel):
            body.title.setVisible(False)  # the page's title names the tool
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setToolTip("Back to the Select tool (Esc)")
        self.primary = getattr(body, "primary", None)
        footer = QHBoxLayout()
        footer.addStretch(1)
        footer.addWidget(self.cancel_button)
        if self.primary is not None:
            self.primary.setToolTip("Enter")
            footer.addWidget(self.primary)
        layout = QVBoxLayout(self)
        layout.addWidget(self.title)
        layout.addLayout(footer)  # at the top, under the title, so it is in view without scrolling
        layout.addWidget(body)
        layout.addStretch(1)
