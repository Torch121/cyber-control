"""Reusable flat components: icons, groups, setting rows, switch, segmented control, nav button, banner."""

from PyQt6.QtCore import QPointF, QRectF, QSize, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter, QPainterPath, QPen, QPixmap
from PyQt6.QtWidgets import (
    QAbstractButton, QButtonGroup, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea,
    QSizePolicy, QVBoxLayout, QWidget,
)

from . import theme


# ---- icons (24x24 grid, 1.7 px strokes, drawn with QPainter) ---------------------------
def _path(*cmds):
    p = QPainterPath()
    for op, *a in cmds:
        getattr(p, op)(*a)
    return p


def draw_icon(p: QPainter, name: str, r: QRectF, color: QColor, width=1.7):
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.translate(r.topLeft())
    s = r.width() / 24
    p.scale(s, s)
    pen = QPen(color, width)
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    pen.setJoinStyle(Qt.PenJoinStyle.RoundJoin)
    p.setPen(pen)
    p.setBrush(Qt.BrushStyle.NoBrush)
    L = lambda *a: p.drawLine(QPointF(a[0], a[1]), QPointF(a[2], a[3]))  # noqa: E731
    if name == "dashboard":
        for x, y in ((4, 4), (13.5, 4), (4, 13.5), (13.5, 13.5)):
            p.drawRoundedRect(QRectF(x, y, 6.5, 6.5), 1.5, 1.5)
    elif name == "dpi":  # crosshair
        p.drawEllipse(QPointF(12, 12), 6.5, 6.5)
        L(12, 2.5, 12, 7); L(12, 17, 12, 21.5); L(2.5, 12, 7, 12); L(17, 12, 21.5, 12)
    elif name == "performance":  # gauge
        p.drawArc(QRectF(3, 4, 18, 18), 0, 180 * 16)
        L(12, 13, 16.5, 8.5)
        p.drawEllipse(QPointF(12, 13), 1.2, 1.2)
    elif name == "lighting":  # sun
        p.drawEllipse(QPointF(12, 12), 4, 4)
        for dx, dy in ((0, -1), (0, 1), (1, 0), (-1, 0), (.7, .7), (-.7, .7), (.7, -.7), (-.7, -.7)):
            L(12 + dx * 7.2, 12 + dy * 7.2, 12 + dx * 9.5, 12 + dy * 9.5)
    elif name == "power":  # battery
        p.drawRoundedRect(QRectF(3, 7, 16, 10), 2, 2)
        L(21.5, 10.5, 21.5, 13.5)
        L(7, 10.5, 7, 13.5); L(10.5, 10.5, 10.5, 13.5)
    elif name == "settings":  # sliders
        L(4, 7, 20, 7); L(4, 17, 20, 17)
        p.drawEllipse(QPointF(9, 7), 2.4, 2.4); p.drawEllipse(QPointF(15, 17), 2.4, 2.4)
    elif name == "check":
        p.drawPolyline([QPointF(5, 12.5), QPointF(10, 17.5), QPointF(19, 7)])
    elif name == "x":
        L(6, 6, 18, 18); L(18, 6, 6, 18)
    elif name == "info":
        p.drawEllipse(QPointF(12, 12), 9, 9); L(12, 11, 12, 16.5); L(12, 7.6, 12, 7.7)
    elif name == "warn":
        p.drawPolygon([QPointF(12, 3.5), QPointF(21.5, 20), QPointF(2.5, 20)])
        L(12, 10, 12, 14.5); L(12, 17.1, 12, 17.2)
    elif name == "error":
        p.drawEllipse(QPointF(12, 12), 9, 9); L(9, 9, 15, 15); L(15, 9, 9, 15)
    elif name == "trash":
        L(4.5, 7, 19.5, 7); p.drawRoundedRect(QRectF(6.5, 7, 11, 13), 1.5, 1.5); L(9.5, 4, 14.5, 4)
        L(10, 10.5, 10, 16.5); L(14, 10.5, 14, 16.5)
    elif name == "plus":
        L(12, 5, 12, 19); L(5, 12, 19, 12)
    elif name == "refresh":
        p.drawArc(QRectF(4.5, 4.5, 15, 15), 40 * 16, 270 * 16)
        p.drawPolyline([QPointF(17.5, 3.5), QPointF(18, 8.5), QPointF(13, 8.7)])
    p.restore()


def make_icon(name, color, size=18) -> QIcon:
    pm = QPixmap(size * 2, size * 2)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_icon(p, name, QRectF(0, 0, size * 2, size * 2), QColor(color), 1.7)
    p.end()
    pm.setDevicePixelRatio(1)
    return QIcon(pm)


class IconLabel(QWidget):
    def __init__(self, name, color_key="text2", size=18):
        super().__init__()
        self.name, self.key, self.size_ = name, color_key, size
        self.setFixedSize(size, size)

    def set(self, name, key):
        self.name, self.key = name, key
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        draw_icon(p, self.name, QRectF(self.rect()), QColor(theme.c()[self.key]))


class IconButton(QPushButton):
    """Quiet square button showing a line icon."""

    def __init__(self, name, tooltip, key="text2"):
        super().__init__()
        self.setObjectName("icon")
        self.name, self.key = name, key
        self.setToolTip(tooltip)
        self.setAccessibleName(tooltip)
        self.setFixedSize(32, 32)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, e):
        super().paintEvent(e)
        p = QPainter(self)
        col = QColor(theme.c()[self.key if self.isEnabled() else "text3"])
        if not self.isEnabled():
            col.setAlpha(110)
        draw_icon(p, self.name, QRectF(8, 8, 16, 16), col)
        if self.hasFocus():
            p.setPen(QPen(QColor(theme.c()["accent"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)


# ---- primitive helpers ----------------------------------------------------------------
def label(text="", name=None, wrap=False):
    l = QLabel(text)
    if name:
        l.setObjectName(name)
    l.setWordWrap(wrap)
    l.setAlignment(Qt.AlignmentFlag.AlignLeading | Qt.AlignmentFlag.AlignVCenter)
    return l


def divider():
    f = QFrame()
    f.setObjectName("divider")
    f.setFrameShape(QFrame.Shape.NoFrame)
    return f


def repolish(w):
    w.style().unpolish(w)
    w.style().polish(w)


class Switch(QAbstractButton):
    """Flat on/off switch."""

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(40, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)

    def sizeHint(self):
        return QSize(40, 22)

    def paintEvent(self, _):
        t = theme.c()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        on, en = self.isChecked(), self.isEnabled()
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        track = QColor(t["accent"] if on else t["track"])
        if not en:
            track = QColor(t["border_strong"] if on else t["control"])
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(track)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        d = r.height() - 6
        x = r.right() - 3 - d if on else r.left() + 3
        p.setBrush(QColor(t["accent_fg"] if on and en else t["text"] if en else t["text3"]))
        p.drawEllipse(QRectF(x, r.top() + 3, d, d))
        if self.hasFocus():
            p.setPen(QPen(QColor(t["accent"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(QRectF(self.rect()).adjusted(0, 0, 0, 0).adjusted(-1, -1, 1, 1), 12, 12)


class Radio(QAbstractButton):
    """Flat radio dot used for the active DPI step."""

    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setFixedSize(22, 22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)

    def paintEvent(self, _):
        t = theme.c()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        en = self.isEnabled()
        col = QColor(t["accent"] if self.isChecked() and en else t["border_strong"])
        p.setPen(QPen(col, 2 if self.hasFocus() else 1.6))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QRectF(self.rect()).adjusted(3, 3, -3, -3))
        if self.isChecked():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawEllipse(QRectF(self.rect()).adjusted(7, 7, -7, -7))
        if self.hasFocus():
            p.setPen(QPen(QColor(t["accent"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))


class Segmented(QWidget):
    """Segmented selector; always laid out left to right because it holds numbers."""

    changed = pyqtSignal(int)

    def __init__(self, labels):
        super().__init__()
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(0)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = []
        for i, text in enumerate(labels):
            b = QPushButton(text)
            b.setObjectName("seg")
            b.setCheckable(True)
            b.setProperty("pos", "first" if i == 0 else "last" if i == len(labels) - 1 else "mid")
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            self.group.addButton(b, i)
            lay.addWidget(b)
            self.buttons.append(b)
        self.group.idClicked.connect(self.changed)

    def value(self):
        return self.group.checkedId()

    def set_value(self, i):
        b = self.group.button(i)
        if b:
            self.group.blockSignals(True)
            b.setChecked(True)
            self.group.blockSignals(False)

    def setEnabled(self, on):
        super().setEnabled(on)
        for b in self.buttons:
            b.setEnabled(on)


class Group(QFrame):
    """A bordered surface holding a section title and rows separated by dividers."""

    def __init__(self, title=None, desc=None):
        super().__init__()
        self.setObjectName("group")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(0, 0, 0, 0)
        self.lay.setSpacing(0)
        self.count = 0
        if title:
            head = QWidget()
            hl = QVBoxLayout(head)
            hl.setContentsMargins(16, 14, 16, 12)
            hl.setSpacing(2)
            hl.addWidget(label(title, "section"))
            if desc:
                hl.addWidget(label(desc, "rowdesc", True))
            self.lay.addWidget(head)
            self.count = 1

    def add(self, w, divide=True):
        box = QWidget()
        bl = QVBoxLayout(box)
        bl.setContentsMargins(0, 0, 0, 0)
        bl.setSpacing(0)
        if self.count and divide:
            bl.addWidget(divider())
        bl.addWidget(w)
        self.lay.addWidget(box)
        self.count += 1
        def set_visible(on, w=w, box=box):  # a row hides together with its divider
            box.setVisible(on)
            QWidget.setVisible(w, on)
        w.setVisible = set_visible
        return w


class SettingRow(QWidget):
    """Title and one-line description on the leading side, control on the trailing side."""

    def __init__(self, title, desc=None, control=None, stacked=False):
        super().__init__()
        self.setObjectName("steprow")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(16, 12, 16, 12)
        outer.setSpacing(16)
        text = QVBoxLayout()
        text.setSpacing(2)
        self.title = label(title, "rowtitle", True)
        text.addWidget(self.title)
        self.desc = None
        if desc:
            self.desc = label(desc, "rowdesc", True)
            text.addWidget(self.desc)
        outer.addLayout(text, 1)
        self.control = control
        if control is not None:
            outer.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)


class NavButton(QPushButton):
    """Sidebar item: line icon + text, painted flat. Collapses to icon only."""

    def __init__(self, key, text):
        super().__init__()
        self.key, self.full_text, self.compact = key, text, False
        self.setCheckable(True)
        self.setAutoExclusive(True)
        self.setFixedHeight(38)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(text)
        self.setToolTip("")
        self.setObjectName("nav")
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)

    def focusInEvent(self, e):
        self._kb = e.reason() in (Qt.FocusReason.TabFocusReason, Qt.FocusReason.BacktabFocusReason,
                                  Qt.FocusReason.ShortcutFocusReason)
        super().focusInEvent(e)

    def set_compact(self, on):
        self.compact = on
        self.setToolTip(self.full_text if on else "")
        self.update()

    def paintEvent(self, _):
        t = theme.c()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        rtl = self.isRightToLeft()
        r = QRectF(self.rect()).adjusted(0, 0, 0, 0)
        if self.isChecked():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t["accent_soft"]))
            p.drawRoundedRect(r, 6, 6)
        elif self.underMouse():
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(t["control"]))
            p.drawRoundedRect(r, 6, 6)
        col = QColor(t["accent"] if self.isChecked() else t["text2"])
        if self.compact:
            ix = r.center().x() - 9
        else:
            ix = r.right() - 12 - 18 if rtl else r.left() + 12
        draw_icon(p, self.key, QRectF(ix, r.center().y() - 9, 18, 18), col)
        if not self.compact:
            p.setPen(QColor(t["text"] if self.isChecked() else t["text2"]))
            f = p.font()
            f.setWeight(f.Weight.DemiBold if self.isChecked() else f.Weight.Normal)
            p.setFont(f)
            tx = QRectF(r.left() + 40, r.top(), r.width() - 52, r.height()) if not rtl else \
                QRectF(r.left() + 12, r.top(), r.width() - 52, r.height())
            al = Qt.AlignmentFlag.AlignRight if rtl else Qt.AlignmentFlag.AlignLeft
            p.drawText(tx, int(Qt.AlignmentFlag.AlignVCenter | al), self.full_text)
        if self.hasFocus() and getattr(self, "_kb", False):
            p.setPen(QPen(QColor(t["accent"]), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 6, 6)


class StatusDot(QWidget):
    def __init__(self):
        super().__init__()
        self.key = "text3"
        self.setFixedSize(10, 10)

    def set(self, key):
        self.key = key
        self.update()

    def paintEvent(self, _):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(theme.c()[self.key]))
        p.drawEllipse(QRectF(self.rect()).adjusted(1, 1, -1, -1))


class Banner(QFrame):
    """Inline state banner with icon, message and optional actions."""

    ICONS = {"info": ("info", "accent"), "warn": ("warn", "warn"), "bad": ("error", "error"), "busy": ("refresh", "accent")}

    def __init__(self):
        super().__init__()
        self.setObjectName("banner")
        lay = QHBoxLayout(self)
        lay.setContentsMargins(14, 12, 14, 12)
        lay.setSpacing(12)
        self.icon = IconLabel("info", "accent", 20)
        lay.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        self.text = label("", None, True)
        lay.addWidget(self.text, 1)
        self.actions = QHBoxLayout()
        self.actions.setSpacing(8)
        lay.addLayout(self.actions)

    def show_message(self, text, level):
        self.text.setText(text)
        self.setProperty("level", level)
        repolish(self)
        n, k = self.ICONS[level]
        self.icon.set(n, k)


def page_shell(title, desc, max_width=780):
    """Returns (page, content_layout, bar_layout). The page scrolls; the bar stays at the bottom."""
    page = QWidget()
    page.setObjectName("page")
    outer = QVBoxLayout(page)
    outer.setContentsMargins(0, 0, 0, 0)
    outer.setSpacing(0)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    inner = QWidget()
    inner.setObjectName("page")
    row = QHBoxLayout(inner)
    row.setContentsMargins(32, 28, 32, 24)
    holder = QWidget()
    holder.setObjectName("page")
    holder.setMaximumWidth(max_width)
    holder.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Preferred)
    lay = QVBoxLayout(holder)
    lay.setContentsMargins(0, 0, 0, 0)
    lay.setSpacing(16)
    lay.addWidget(label(title, "title"))
    d = label(desc, "desc", True)
    lay.addWidget(d)
    lay.addSpacing(4)
    row.addWidget(holder, 1, Qt.AlignmentFlag.AlignTop)
    row.addStretch(0)
    scroll.setWidget(inner)
    outer.addWidget(scroll, 1)
    return page, lay


class ActionBar(QFrame):
    """Bottom bar for editable pages: status text, Undo (secondary), Apply (primary)."""

    def __init__(self, undo_text, apply_text, max_width=780):
        super().__init__()
        self.setObjectName("actionbar")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(32, 10, 32, 10)
        inner = QHBoxLayout()
        inner.setSpacing(10)
        self.icon = IconLabel("info", "text2", 16)
        self.text = label("", "caption", True)
        inner.addWidget(self.icon)
        inner.addWidget(self.text, 1)
        self.undo = QPushButton(undo_text)
        self.apply = QPushButton(apply_text)
        self.apply.setObjectName("primary")
        inner.addWidget(self.undo)
        inner.addWidget(self.apply)
        wrap = QWidget()
        wrap.setMaximumWidth(max_width)
        wrap.setLayout(inner)
        outer.addWidget(wrap, 1)
        outer.addStretch(0)

    def set_status(self, text, level="muted"):
        """level: muted, ok, bad, warn, busy"""
        key = {"muted": "text2", "ok": "success", "bad": "error", "warn": "warn", "busy": "accent"}[level]
        icon = {"muted": "info", "ok": "check", "bad": "error", "warn": "warn", "busy": "refresh"}[level]
        self.icon.set(icon, key)
        self.text.setText(text)
        self.text.setObjectName({"ok": "ok", "bad": "err", "warn": "warnText"}.get(level, "caption"))
        repolish(self.text)
