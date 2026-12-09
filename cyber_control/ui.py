"""Main window content: sidebar, state banner and pages. Flat design, tokens come from theme.py."""

from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import (
    QComboBox, QFrame, QHBoxLayout, QLabel, QPushButton, QSlider, QSpinBox, QStackedWidget,
    QVBoxLayout, QWidget,
)

from . import __version__, permissions, theme
from .art import MouseArt
from .device import (
    ADVANCE_FLAGS, EMPTY_DPI, LED_EFFECTS, RATES, WIRELESS_DEEP_SLEEP_MINUTES,
    WIRELESS_SLEEP_SECONDS, X9_EFFECTS, firmware_version,
)
from .i18n import LANGUAGES, language, tr
from .widgets import (
    ActionBar, Banner, Group, IconButton, IconLabel, NavButton, Radio, Segmented, SettingRow,
    StatusDot, Switch, label, page_shell, repolish,
)

NAV = ["dashboard", "dpi", "performance", "lighting", "power", "settings"]
LIFTS = (1, 2, 3, 4)
COMPACT_BELOW = 900


def effects_for(state):
    model = state.model if state else None
    return tuple(sorted(LED_EFFECTS)) if model and model != "X9" else X9_EFFECTS


class DpiSpin(QSpinBox):
    """Numeric DPI field. Arrow keys and the mouse wheel move between supported values."""

    def __init__(self):
        super().__init__()
        self.values = [0]
        self.setKeyboardTracking(False)
        self.setSuffix(" DPI")
        self.setButtonSymbols(QSpinBox.ButtonSymbols.NoButtons)
        self.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.setMinimumWidth(104)

    def set_values(self, values):
        self.values = list(values) or [0]
        self.setRange(self.values[0], self.values[-1])

    def nearest(self, v):
        return min(self.values, key=lambda x: abs(x - v))

    def stepBy(self, steps):
        i = self.values.index(self.nearest(self.value())) + steps
        self.setValue(self.values[max(0, min(len(self.values) - 1, i))])


class NoteRow(QWidget):
    def __init__(self, text, key="text2", icon="info"):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(16, 10, 16, 10)
        h.setSpacing(10)
        self.icon = IconLabel(icon, key, 16)
        self.text = label(text, "caption", True)
        h.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        h.addWidget(self.text, 1)


class SliderControl(QWidget):
    def __init__(self, maximum=3, minw=200):
        super().__init__()
        h = QHBoxLayout(self)
        h.setContentsMargins(0, 0, 0, 0)
        h.setSpacing(12)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.slider.setRange(0, maximum)
        self.slider.setMinimumWidth(minw)
        self.value = label("", "value")
        self.value.setMinimumWidth(36)
        self.value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.value.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        h.addWidget(self.slider, 1)
        h.addWidget(self.value)
        self.slider.valueChanged.connect(lambda x: self.value.setText(f"{x + 1} / {maximum + 1}"))
        self.slider.valueChanged.emit(0)


class Form:
    """Tracks pending edits of one page: baseline, snapshot, status bar."""

    def __init__(self, name, bar, snap, load, build_op):
        self.name, self.bar, self.snap, self.load, self.build_op = name, bar, snap, load, build_op
        self.base = None
        self.result = None  # (level, text, snapshot at failure or None)
        self.reload_on_state = False
        self.warn = None
        self.blocking = False

    def dirty(self):
        return self.base is not None and self.snap() != self.base


class NavProxy:
    def __init__(self, owner):
        self.owner = owner

    def setCurrentRow(self, i):
        self.owner.set_page(i)


class MainContent(QWidget):
    """The whole window content. Rebuilt when the language or theme changes."""

    def __init__(self, controller, settings, on_language, on_theme):
        super().__init__()
        self.setObjectName("root")
        self.c = controller
        self.settings = settings
        self.on_language, self.on_theme = on_language, on_theme
        self.state, self.kind, self.detail = controller.state, controller.kind, controller.detail
        self.dpi_values, self.dpi_active = {}, 1
        self.forms, self.pending = {}, None
        self._profile_msg = None
        self.perm_msg = None
        self.compact = False
        self.nav = NavProxy(self)
        self._build()
        self.apply_state(self.state, self.kind, self.detail)

    # ---- layout -------------------------------------------------------
    def _build(self):
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._sidebar())
        right = QVBoxLayout()
        right.setContentsMargins(0, 0, 0, 0)
        right.setSpacing(0)
        root.addLayout(right, 1)

        self.banner = Banner()
        self.fix_btn = QPushButton(tr("btn.fix"))
        self.fix_btn.setObjectName("primary")
        self.fix_btn.clicked.connect(lambda: self._fix(False))
        self.fix_open_btn = QPushButton(tr("btn.fix_open"))
        self.fix_open_btn.clicked.connect(lambda: self._fix(True))
        self.refresh_btn = QPushButton(tr("btn.refresh"))
        self.refresh_btn.clicked.connect(lambda: self.c.refresh())
        for b in (self.fix_btn, self.fix_open_btn, self.refresh_btn):
            self.banner.actions.addWidget(b)
        wrap = QHBoxLayout()
        wrap.setContentsMargins(32, 20, 32, 0)
        holder = QWidget()
        holder.setMaximumWidth(780)
        hl = QVBoxLayout(holder)
        hl.setContentsMargins(0, 0, 0, 0)
        hl.addWidget(self.banner)
        wrap.addWidget(holder, 1)
        wrap.addStretch(0)
        right.addLayout(wrap)

        self.stack = QStackedWidget()
        right.addWidget(self.stack, 1)
        for build in (self._dashboard, self._dpi, self._performance, self._lighting, self._power,
                      self._settings_page):
            self.stack.addWidget(build())
        self.set_page(0)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()

    def _sidebar(self):
        f = QFrame()
        f.setObjectName("navframe")
        self.nav_frame = f
        v = QVBoxLayout(f)
        v.setContentsMargins(10, 16, 10, 14)
        v.setSpacing(4)
        self.wordmark = label(tr("app"), "section")
        self.wordmark.setContentsMargins(10, 0, 0, 10)
        v.addWidget(self.wordmark)
        self.nav_buttons = []
        for i, key in enumerate(NAV):
            b = NavButton(key, tr("nav." + key))
            b.clicked.connect(lambda _, i=i: self.set_page(i))
            self.nav_buttons.append(b)
            v.addWidget(b)
        v.addStretch(1)
        self.side_status = QWidget()
        sl = QHBoxLayout(self.side_status)
        sl.setContentsMargins(10, 8, 6, 4)
        sl.setSpacing(8)
        self.dot = StatusDot()
        sl.addWidget(self.dot, 0, Qt.AlignmentFlag.AlignTop)
        col = QVBoxLayout()
        col.setSpacing(0)
        self.side_text = label("", "rowtitle", True)
        self.side_sub = label("", "caption", True)
        col.addWidget(self.side_text)
        col.addWidget(self.side_sub)
        sl.addLayout(col, 1)
        v.addWidget(self.side_status)
        f.setFixedWidth(208)
        return f

    def set_page(self, i):
        self.stack.setCurrentIndex(i)
        for k, b in enumerate(self.nav_buttons):
            b.setChecked(k == i)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        compact = self.width() < COMPACT_BELOW
        if compact != self.compact or not hasattr(self, "_sized"):
            self.compact = compact
            self._sized = True
            self.nav_frame.setFixedWidth(60 if compact else 208)
            for b in self.nav_buttons:
                b.set_compact(compact)
            self.wordmark.setVisible(not compact)
            self.side_text.setVisible(not compact)
            self.side_sub.setVisible(not compact)
            self.side_status.layout().setAlignment(self.dot, Qt.AlignmentFlag.AlignTop)
            self.side_status.setToolTip(self.side_text.text() if compact else "")

    # ---- pages ----------------------------------------------------------
    def _make_bar(self, name):
        bar = ActionBar(tr("btn.reset"), tr("btn.apply"))
        bar.undo.clicked.connect(lambda: self._form_undo(name))
        bar.apply.clicked.connect(lambda: self._form_apply(name))
        return bar

    def _add_form(self, name, page, bar, snap, load, build_op):
        f = Form(name, bar, snap, load, build_op)
        self.forms[name] = f
        page.layout().addWidget(bar)
        return f

    def _dashboard(self):
        page, lay = page_shell(tr("dash.title"), tr("dash.desc"))
        g = Group()
        body = QWidget()
        row = QHBoxLayout(body)
        row.setContentsMargins(20, 20, 20, 20)
        row.setSpacing(24)
        self.art = MouseArt()
        row.addWidget(self.art, 0, Qt.AlignmentFlag.AlignVCenter)
        info = QVBoxLayout()
        info.setSpacing(6)
        self.name_lbl = label("", "title")
        info.addStretch(1)
        info.addWidget(self.name_lbl)
        st = QHBoxLayout()
        st.setSpacing(8)
        self.dash_dot = StatusDot()
        self.dash_status = label("", "rowtitle")
        st.addWidget(self.dash_dot)
        st.addWidget(self.dash_status)
        st.addStretch(1)
        info.addLayout(st)
        self.dash_sub = label("", "desc", True)
        info.addWidget(self.dash_sub)
        info.addStretch(1)
        row.addLayout(info, 1)
        g.add(body)
        lay.addWidget(g)

        self.dpi_card = Group()
        dp = QWidget()
        dh = QHBoxLayout(dp)
        dh.setContentsMargins(20, 16, 20, 16)
        dcol = QVBoxLayout()
        dcol.setSpacing(2)
        dcol.addWidget(label(tr("dash.active_dpi"), "caption"))
        self.dash_dpi = label("—", "big")
        self.dash_dpi.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
        self.dash_dpi.setAlignment(Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter)
        dcol.addWidget(self.dash_dpi)
        self.dash_step = label("", "caption")
        dcol.addWidget(self.dash_step)
        dh.addLayout(dcol, 1)
        self.edit_dpi_btn = QPushButton(tr("dash.edit_dpi"))
        self.edit_dpi_btn.clicked.connect(lambda: self.set_page(1))
        dh.addWidget(self.edit_dpi_btn, 0, Qt.AlignmentFlag.AlignVCenter)
        self.dpi_card.add(dp)
        lay.addWidget(self.dpi_card)

        self.details = Group(tr("dash.details"))
        self.dash = {}
        for k in ("connection", "battery", "profile", "rate", "lift", "firmware"):
            val = label("—", "value")
            val.setAlignment(Qt.AlignmentFlag.AlignTrailing | Qt.AlignmentFlag.AlignVCenter)
            r = SettingRow(tr("dash." + k), None, val)
            self.dash[k] = (r, val)
            self.details.add(r)
        lay.addWidget(self.details)
        lay.addStretch(1)
        return page

    def _dpi(self):
        page, lay = page_shell(tr("dpi.title"), tr("dpi.desc"))
        g = Group()
        self.dpi_summary = label("—", "value")
        g.add(SettingRow(tr("dpi.summary"), None, self.dpi_summary))
        lay.addWidget(g)

        steps = Group()
        self.dpi_rows = {}
        for slot in range(1, 9):
            row = QWidget()
            row.setObjectName("steprow")
            outer = QVBoxLayout(row)
            outer.setContentsMargins(16, 8, 16, 8)
            outer.setSpacing(0)
            h = QHBoxLayout()
            h.setSpacing(12)
            radio = Radio()
            radio.setToolTip(tr("dpi.make_active"))
            radio.setAccessibleName(tr("dpi.make_active") + f" ({slot})")
            name = label(tr("dpi.step", n=slot))
            name.setMinimumWidth(64)
            sl = QSlider(Qt.Orientation.Horizontal)
            sl.setLayoutDirection(Qt.LayoutDirection.LeftToRight)
            sl.setMinimumWidth(160)
            sl.setAccessibleName(tr("dpi.value") + f" ({slot})")
            spin = DpiSpin()
            spin.setAccessibleName(tr("dpi.value") + f" ({slot})")
            tag = label(tr("dpi.active_tag"), "tag")
            tag.setMinimumWidth(48)
            rm = IconButton("trash", tr("btn.remove"))
            h.addWidget(radio)
            h.addWidget(name)
            h.addWidget(sl, 1)
            h.addWidget(spin)
            h.addWidget(tag)
            h.addWidget(rm)
            outer.addLayout(h)
            hint = label("", "caption", True)
            hint.setContentsMargins(34, 0, 0, 0)
            hint.setVisible(False)
            outer.addWidget(hint)
            radio.clicked.connect(lambda _, s=slot: self._dpi_active(s))
            sl.valueChanged.connect(lambda i, s=slot: self._dpi_moved(s, i))
            spin.valueChanged.connect(lambda v, s=slot: self._dpi_typed(s, v))
            rm.clicked.connect(lambda _, s=slot: self._dpi_remove(s))
            self.dpi_rows[slot] = dict(widget=row, radio=radio, slider=sl, spin=spin, tag=tag, remove=rm,
                                       hint=hint, name=name)
            steps.add(row)
        foot = QWidget()
        fh = QHBoxLayout(foot)
        fh.setContentsMargins(12, 8, 16, 8)
        fh.setSpacing(12)
        self.dpi_add = QPushButton(tr("btn.add_step"))
        self.dpi_add.setObjectName("quiet")
        self.dpi_add.clicked.connect(self._dpi_add)
        self.dpi_note = label("", "caption", True)
        fh.addWidget(self.dpi_add)
        fh.addWidget(self.dpi_note, 1)
        steps.add(foot)
        lay.addWidget(steps)
        lay.addStretch(1)
        bar = self._make_bar("dpi")
        self._add_form("dpi", page, bar,
                       lambda: (tuple(sorted(self.dpi_values.items())), self.dpi_active),
                       self._load_dpi, self._dpi_op)
        self.forms["dpi"].warn = self._dpi_warn
        self.forms["dpi"].blocking = True
        return page

    def _performance(self):
        page, lay = page_shell(tr("perf.title"), tr("perf.desc"))
        g = Group()
        self.profile = Segmented([str(i + 1) for i in range(4)])
        self.profile_btn = QPushButton(tr("perf.switch"))
        self.profile_btn.setObjectName("primary")
        self.profile_btn.clicked.connect(self._profile_apply)
        self.profile.changed.connect(lambda _: (setattr(self, "_profile_msg", None), self._profile_sync()))
        ctl = QWidget()
        cl = QHBoxLayout(ctl)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.setSpacing(12)
        cl.addWidget(self.profile)
        cl.addWidget(self.profile_btn)
        g.add(SettingRow(tr("perf.profile"), tr("perf.profile_desc"), ctl))
        self.profile_status = NoteRow(tr("perf.switch_hint"))
        g.add(self.profile_status)
        lay.addWidget(g)

        g = Group(tr("perf.resp"))
        self.usb_rate, self.wl_rate = QComboBox(), QComboBox()
        for cb in (self.usb_rate, self.wl_rate):
            for r in RATES:
                cb.addItem(f"\u200e{r} Hz", r)
        self.usb_row = SettingRow(tr("perf.rate_usb"), tr("perf.rate_usb_desc"), self.usb_rate)
        self.wl_row = SettingRow(tr("perf.rate_24"), tr("perf.rate_24_desc"), self.wl_rate)
        g.add(self.usb_row)
        g.add(self.wl_row)
        g.add(NoteRow(tr("perf.rate_note")))
        self.lift = QComboBox()
        for m in LIFTS:
            self.lift.addItem(tr("unit.mm", v=m))
        g.add(SettingRow(tr("perf.lift"), tr("perf.lift_desc"), self.lift))
        lay.addWidget(g)

        g = Group(tr("perf.behaviour"))
        self.flags = {}
        for n in [n for n, _, _ in ADVANCE_FLAGS] + ["line_correct"]:
            sw = Switch()
            sw.setAccessibleName(tr("flag." + n))
            self.flags[n] = sw
            g.add(SettingRow(tr("flag." + n), tr("flagd." + n), sw))
        lay.addWidget(g)
        lay.addStretch(1)
        self._perf_controls = (self.usb_rate, self.wl_rate, self.lift, *self.flags.values())
        bar = self._make_bar("perf")
        self._add_form("perf", page, bar, self._perf_snap, self._load_perf, self._perf_op)
        for cb in (self.usb_rate, self.wl_rate, self.lift):
            cb.currentIndexChanged.connect(lambda *_: self._form_changed("perf"))
        for sw in self.flags.values():
            sw.toggled.connect(lambda *_: self._form_changed("perf"))
        return page

    def _lighting(self):
        page, lay = page_shell(tr("light.title"), tr("light.desc"))
        g = Group()
        self.fx = QComboBox()
        self.bright_c, self.speed_c = SliderControl(), SliderControl()
        self.bright, self.speed = self.bright_c.slider, self.speed_c.slider
        self.bright.setAccessibleName(tr("light.brightness"))
        self.speed.setAccessibleName(tr("light.speed"))
        g.add(SettingRow(tr("light.effect"), tr("light.effect_desc"), self.fx))
        g.add(SettingRow(tr("light.brightness"), tr("light.brightness_desc"), self.bright_c))
        g.add(SettingRow(tr("light.speed"), tr("light.speed_desc"), self.speed_c))
        g.add(NoteRow(tr("light.note")))
        lay.addWidget(g)
        lay.addStretch(1)
        bar = self._make_bar("light")
        self._add_form("light", page, bar, lambda: (self.fx.currentData(), self.bright.value(), self.speed.value()),
                       self._load_light, self._light_op)
        self.fx.currentIndexChanged.connect(lambda *_: self._form_changed("light"))
        self.bright.valueChanged.connect(lambda *_: self._form_changed("light"))
        self.speed.valueChanged.connect(lambda *_: self._form_changed("light"))
        return page

    def _power(self):
        page, lay = page_shell(tr("power.title"), tr("power.desc"))
        g = Group()
        self.sleep, self.deep = QComboBox(), QComboBox()
        for s in WIRELESS_SLEEP_SECONDS:
            self.sleep.addItem(tr("unit.s", v=s))
        for m in WIRELESS_DEEP_SLEEP_MINUTES:
            self.deep.addItem(tr("unit.min", v=m))
        g.add(SettingRow(tr("power.sleep"), tr("power.sleep_desc"), self.sleep))
        g.add(SettingRow(tr("power.deep"), tr("power.deep_desc"), self.deep))
        self.usb_note = NoteRow(tr("power.usb_note"))
        g.add(self.usb_note)
        lay.addWidget(g)
        lay.addStretch(1)
        bar = self._make_bar("power")
        self._add_form("power", page, bar, lambda: (self.sleep.currentIndex(), self.deep.currentIndex()),
                       self._load_power, self._power_op)
        self.sleep.currentIndexChanged.connect(lambda *_: self._form_changed("power"))
        self.deep.currentIndexChanged.connect(lambda *_: self._form_changed("power"))
        return page

    def _settings_page(self):
        page, lay = page_shell(tr("set.title"), tr("set.desc"))
        g = Group(tr("set.appearance"))
        self.lang_box = QComboBox()
        for code, name in LANGUAGES.items():
            self.lang_box.addItem(name, code)
        self.lang_box.setCurrentIndex(self.lang_box.findData(language()))
        self.lang_box.currentIndexChanged.connect(lambda: self.on_language(self.lang_box.currentData()))
        self.theme_box = QComboBox()
        for code, key in (("dark", "set.dark"), ("light", "set.light")):
            self.theme_box.addItem(tr(key), code)
        self.theme_box.setCurrentIndex(self.theme_box.findData(self.settings.value("theme", "dark")))
        self.theme_box.currentIndexChanged.connect(lambda: self.on_theme(self.theme_box.currentData()))
        g.add(SettingRow(tr("set.language"), tr("set.language_desc"), self.lang_box))
        g.add(SettingRow(tr("set.theme"), tr("set.theme_desc"), self.theme_box))
        lay.addWidget(g)

        g = Group(tr("set.access"))
        b = QPushButton(tr("btn.fix"))
        b.clicked.connect(lambda: self._fix(False))
        self.access_btn = b
        g.add(SettingRow(tr("btn.fix"), tr("set.access_desc2"), b))
        self.access_note = NoteRow("")
        self.access_note.setVisible(False)
        g.add(self.access_note, divide=False)
        lay.addWidget(g)

        g = Group(tr("set.about"))
        ver = label(__version__, "value")
        g.add(SettingRow(tr("set.version"), None, ver))
        about = NoteRow(tr("about.text", version=__version__).split("\n\n")[0] + "\n\n"
                        + tr("about.text", version=__version__).split("\n\n")[1])
        g.add(about)
        lay.addWidget(g)
        lay.addStretch(1)
        return page

    # ---- state ---------------------------------------------------------
    @property
    def ok(self):
        return self.kind == "ok" and self.state is not None and self.state.settings is not None

    def apply_state(self, state, kind, detail):
        self.state, self.kind, self.detail = state, kind, detail
        if kind == "ok":
            self.perm_msg = None
        self._render_banner()
        self._render_sidebar()
        self._fill_dashboard()
        self.profile.setEnabled(self.ok)
        for w in (self.profile_btn, self.dpi_add, *self._perf_controls, self.fx, self.bright, self.speed,
                  self.sleep, self.deep, *[x for r in self.dpi_rows.values() for x in (r["slider"], r["spin"], r["radio"], r["remove"])]):
            w.setEnabled(self.ok)
        if self.ok:
            for f in self.forms.values():
                if f.reload_on_state or not f.dirty():
                    f.load()
                    f.base = f.snap()
                    f.reload_on_state = False
            self._profile_msg = None if self.pending is None and self._profile_msg is None else self._profile_msg
            self._profile_sync(reset=True)
            self._render_dpi()
        else:
            for r in self.dpi_rows.values():
                r["widget"].setVisible(False)
        self.usb_note.setVisible(bool(self.state) and self.state.connection == "usb")
        self.usb_row.desc.setText(tr("perf.rate_usb_desc") + self._in_use("usb"))
        self.wl_row.desc.setText(tr("perf.rate_24_desc") + self._in_use("2.4g"))
        self._refresh_bars()

    def _in_use(self, conn):
        s = self.state
        return " " + tr("perf.in_use") + "." if s is not None and self.ok and s.connection == conn else ""

    def _render_banner(self):
        kind = self.kind
        text, level = "", "warn"
        show_fix = show_open = False
        if kind == "detecting":
            text, level = tr("banner.detecting"), "busy"
        elif kind == "notfound":
            text = tr("banner.notfound")
        elif kind == "denied":
            text = tr("banner.denied_more" if self.c.fix_tried else "banner.denied")
            level, show_fix, show_open = "bad", True, self.c.fix_tried
        elif kind == "bluetooth":
            text, level = tr("banner.bluetooth"), "info"
        elif kind == "offline":
            text = tr("banner.offline")
        elif kind == "error":
            text, level = tr("banner.error", detail=self.detail), "bad"
        if self.perm_msg and kind in ("denied", "notfound", "error"):
            text, level = self.perm_msg
            show_fix = kind == "denied"
        self.banner.setVisible(bool(text))
        if text:
            self.banner.show_message(text, level)
        self.fix_btn.setVisible(show_fix)
        self.fix_open_btn.setVisible(show_open)
        self.refresh_btn.setVisible(kind in ("notfound", "error", "offline"))
        note = self.perm_msg
        self.access_note.setVisible(bool(note))
        if note:
            self.access_note.text.setText(note[0])

    def _render_sidebar(self):
        s, kind = self.state, self.kind
        key = {"ok": "success", "detecting": "accent", "bluetooth": "warn", "denied": "error", "error": "error"}.get(kind, "text3")
        text = {"ok": "state.connected", "detecting": "state.detecting", "offline": "state.offline",
                "bluetooth": "state.bluetooth", "denied": "state.denied", "error": "state.error"}.get(kind, "state.disconnected")
        if self.pending:
            key, text = "accent", "bar.busy"
        self.dot.set(key)
        self.side_text.setText(tr(text))
        self.side_sub.setText(self._device_name() if s is not None else "")
        self.side_status.setToolTip(self.side_text.text() if self.compact else "")

    def _device_name(self):
        s = self.state
        if s is None:
            return "INPHIC"
        name = s.model
        if self.kind == "bluetooth":
            name = s.device_name or name
        if not name:
            return tr("dash.generic_name")
        return name if name.upper().startswith("INPHIC") else f"INPHIC {name}"

    def _fill_dashboard(self):
        s, kind = self.state, self.kind
        t = theme.c()
        self.art.set_active(self.ok)
        statuses = {"ok": ("state.connected", "success"), "detecting": ("state.detecting", "accent"),
                    "offline": ("state.offline", "text3"), "bluetooth": ("state.bluetooth", "warn"),
                    "denied": ("state.denied", "error"), "error": ("state.error", "error")}
        text, key = statuses.get(kind, ("state.disconnected", "text3"))
        self.dash_status.setText(tr(text))
        self.dash_dot.set(key)
        self.name_lbl.setText(self._device_name() if s is not None else
                              tr("dash.no_access") if kind == "denied" else tr("dash.no_device"))
        if s is None:
            self.dash_sub.setText(tr("dash.detecting") if kind == "detecting" else
                                  tr("dash.no_access_desc") if kind == "denied" else tr("dash.no_device_desc"))
        else:
            self.dash_sub.setText(tr("conn." + s.connection))
        have = s is not None and s.settings is not None
        self.dpi_card.setVisible(have)
        self.details.setVisible(s is not None)
        if s is None:
            return
        self.dash["connection"][1].setText(tr("conn." + s.connection))
        meaningful = s.battery is not None and 0 <= s.battery <= 100 and s.online and s.connection != "usb"
        self.dash["battery"][0].setVisible(meaningful)
        if meaningful:
            extra = "" if s.charging is None else " · " + tr("dash.charging" if s.charging else "dash.not_charging")
            self.dash["battery"][1].setText(f"{s.battery}%{extra}")
        self.dash["firmware"][1].setText(firmware_version(s.mouse_fwid, s.firmware) if s.firmware is not None else "—")
        st = s.settings
        for k in ("profile", "rate", "lift"):
            self.dash[k][0].setVisible(have)
        if have:
            adv = st.advance
            slot = st.levels[st.mode] + 1
            self.dash["profile"][1].setText(str(st.mode + 1))
            self.dash_dpi.setText(f"{s.slots.get(slot, '—')} DPI")
            order = sorted(s.slots)
            self.dash_step.setText(tr("dash.step_of", n=order.index(slot) + 1 if slot in order else "—", total=len(order)))
            rate = RATES[st.usb_rates[st.mode]] if s.connection == "usb" else RATES[st.wireless_rates[st.mode]]
            self.dash["rate"][1].setText(f"{rate} Hz")
            self.dash["lift"][1].setText(tr("unit.mm", v=LIFTS[adv.lift]))

    # ---- form plumbing -----------------------------------------------------
    def _form_changed(self, name):
        f = self.forms.get(name)
        if f is None:
            return
        self._refresh_bar(name)

    def _refresh_bars(self):
        for n in self.forms:
            self._refresh_bar(n)
        if hasattr(self, "profile_status"):
            self._profile_sync()

    def _refresh_bar(self, name):
        f = self.forms[name]
        bar = f.bar
        dirty = f.dirty()
        if self.pending == name:
            bar.set_status(tr("bar.busy"), "busy")
            bar.apply.setEnabled(False)
            bar.undo.setEnabled(False)
            return
        if not self.ok:
            bar.set_status(tr("bar.unavailable"), "muted")
            bar.apply.setEnabled(False)
            bar.undo.setEnabled(False)
            return
        warn = f.warn() if callable(f.warn) else None
        blocked = bool(warn) and f.blocking
        bar.undo.setEnabled(dirty and self.pending is None)
        bar.apply.setEnabled(dirty and self.pending is None and not blocked)
        r = f.result
        if blocked and dirty:
            bar.set_status(warn, "bad")
            return
        if r and r[0] == "bad" and dirty and r[2] == f.snap():
            bar.set_status(r[1], "bad")
        elif dirty:
            f.result = None if r and r[0] == "bad" else r
            bar.set_status(warn or tr("dpi.unsaved"), "warn" if warn else "muted")
        elif r and r[0] == "ok":
            bar.set_status(r[1], "ok")
        else:
            bar.set_status(tr("dpi.nochanges"), "muted")

    def _form_undo(self, name):
        f = self.forms[name]
        f.result = None
        f.load()
        f.base = f.snap()
        self._refresh_bar(name)

    def _form_apply(self, name):
        f = self.forms[name]
        if not self.ok or not f.dirty() or self.pending:
            return
        op = f.build_op()
        if op is None:
            return
        self._run(op, name)

    def _run(self, op, name):
        self.pending = name
        self._render_sidebar()
        self._refresh_bars()
        if name == "profile":
            self.profile_status.text.setText(tr("bar.busy"))
        self.c.run(op)

    # ---- loaders ----------------------------------------------------------
    def _block(self, widgets, fn):
        for w in widgets:
            w.blockSignals(True)
        fn()
        for w in widgets:
            w.blockSignals(False)

    def _load_perf(self):
        st = self.state.settings

        def fill():
            self.usb_rate.setCurrentIndex(st.usb_rates[st.mode])
            self.wl_rate.setCurrentIndex(st.wireless_rates[st.mode])
            self.lift.setCurrentIndex(min(st.advance.lift, 3))
            for n, sw in self.flags.items():
                sw.setChecked(bool(getattr(st.advance, n)))
        self._block(self._perf_controls, fill)

    def _perf_snap(self):
        return (self.usb_rate.currentIndex(), self.wl_rate.currentIndex(), self.lift.currentIndex(),
                tuple(sw.isChecked() for sw in self.flags.values()))

    def _load_light(self):
        st = self.state.settings

        def fill():
            effects = effects_for(self.state)
            self.fx.clear()
            for e in effects:
                self.fx.addItem(tr(f"fx.{e}") if e in LED_EFFECTS else str(e), e)
            if st.led.mode in effects:
                self.fx.setCurrentIndex(effects.index(st.led.mode))
            self.bright.setValue(min(st.led.brightness, 3))
            self.speed.setValue(3 - min(st.led.speed, 3))
        self._block((self.fx, self.bright, self.speed), fill)
        self.bright.valueChanged.emit(self.bright.value())
        self.speed.valueChanged.emit(self.speed.value())

    def _load_power(self):
        st = self.state.settings

        def fill():
            self.sleep.setCurrentIndex(min(st.advance.wireless_sleep, len(WIRELESS_SLEEP_SECONDS) - 1))
            self.deep.setCurrentIndex(min(st.advance.wireless_deep, len(WIRELESS_DEEP_SLEEP_MINUTES) - 1))
        self._block((self.sleep, self.deep), fill)

    # ---- DPI editor ----------------------------------------------------
    def _table_values(self):
        table = (self.state.dpi_table or {}) if self.state else {}
        return sorted({v for c, v in table.items() if c != EMPTY_DPI})

    def _load_dpi(self):
        if not self.state or not self.state.settings:
            return
        self.dpi_values = dict(self.state.slots)
        st = self.state.settings
        self.dpi_active = st.levels[st.mode] + 1
        for r in self.dpi_rows.values():
            r["hint"].setVisible(False)
        self._render_dpi()

    def _render_dpi(self):
        values = self._table_values()
        total = len(self.state.dpi_codes) if self.state else 8
        for slot, r in self.dpi_rows.items():
            on = slot in self.dpi_values and slot <= total
            r["widget"].setVisible(on)
            if not on:
                continue
            active = slot == self.dpi_active
            r["widget"].setProperty("active", active)
            repolish(r["widget"])
            self._block((r["slider"], r["spin"]), lambda r=r, slot=slot: self._set_row(r, values, self.dpi_values[slot]))
            r["radio"].setChecked(active)
            r["tag"].setVisible(True)
            r["tag"].setText(tr("dpi.active_tag") if active else "")
            only = len(self.dpi_values) <= 1
            r["remove"].setEnabled(self.ok and not active and not only)
            r["remove"].setToolTip(tr("dpi.cant_remove_active") if active else tr("dpi.cant_remove_last") if only
                                   else tr("btn.remove"))
        n = len(self.dpi_values)
        full = n >= total
        self.dpi_add.setEnabled(self.ok and not full and bool(values))
        if full:
            self.dpi_note.setText(tr("dpi.full", n=total))
        elif values:
            self.dpi_note.setText(tr("dpi.range", lo=values[0], hi=values[-1]))
        else:
            self.dpi_note.setText("")
        if self.dpi_active in self.dpi_values:
            order = sorted(self.dpi_values)
            self.dpi_summary.setText(tr("dpi.summary_value", n=self.dpi_active, v=self.dpi_values[self.dpi_active]))
        self._form_changed("dpi")

    def _set_row(self, r, values, v):
        r["slider"].setRange(0, max(len(values) - 1, 0))
        r["slider"].setValue(values.index(v) if v in values else 0)
        r["spin"].set_values(values)
        r["spin"].setValue(v)

    def _dpi_moved(self, slot, index):
        values = self._table_values()
        if 0 <= index < len(values):
            self.dpi_values[slot] = values[index]
            self.dpi_rows[slot]["hint"].setVisible(False)
            self._render_dpi()

    def _dpi_typed(self, slot, v):
        sp = self.dpi_rows[slot]["spin"]
        near = sp.nearest(v)
        hint = self.dpi_rows[slot]["hint"]
        if near != v:
            hint.setText(tr("dpi.snapped"))
            hint.setVisible(True)
        else:
            hint.setVisible(False)
        self.dpi_values[slot] = near
        self._render_dpi()

    def _dpi_active(self, slot):
        if slot in self.dpi_values:
            self.dpi_active = slot
            self._render_dpi()

    def _dpi_remove(self, slot):
        if slot != self.dpi_active and len(self.dpi_values) > 1:
            self.dpi_values.pop(slot, None)
            self._render_dpi()

    def _dpi_add(self):
        total = len(self.state.dpi_codes)
        free = [s for s in range(1, total + 1) if s not in self.dpi_values]
        values = self._table_values()
        if free and values:
            last = self.dpi_values[max(self.dpi_values)]
            self.dpi_values[free[0]] = min((v for v in values if v > last), default=values[-1])
            self._render_dpi()

    def _dpi_warn(self):
        vals = list(self.dpi_values.values())
        return tr("dpi.dup") if len(vals) != len(set(vals)) else None

    def _dpi_op(self):
        current, want, active = dict(self.state.slots), dict(self.dpi_values), self.dpi_active
        old_active = self.state.settings.levels[self.state.settings.mode] + 1

        def op(mouse):
            for slot, v in sorted(want.items()):
                if current.get(slot) != v:
                    mouse.set_dpi(v, slot)
            for slot in sorted(current):
                if slot not in want:
                    mouse.disable_slot(slot)
            if active != old_active or active not in current:
                mouse.set_slot(active)
        return op

    def _dpi_apply(self):
        self._form_apply("dpi")

    # ---- other apply handlers ---------------------------------------------
    def _profile_sync(self, reset=False):
        if not self.ok:
            self.profile_btn.setEnabled(False)
            return
        cur = self.state.settings.mode
        if reset and self.pending != "profile":
            self.profile.set_value(cur)
        edits = any(self.forms[n].dirty() for n in ("dpi", "perf") if n in self.forms)
        self.profile_btn.setEnabled(self.pending is None and not edits and self.profile.value() not in (-1, cur))
        if self.pending != "profile":
            if edits:
                self.profile_status.text.setText(tr("perf.switch_blocked"))
            elif not self._profile_msg:
                self.profile_status.text.setText(tr("perf.current", n=cur + 1) + ". " + tr("perf.switch_hint"))

    def _profile_apply(self):
        mode = self.profile.value()
        if mode >= 0 and self.ok and mode != self.state.settings.mode and not self.pending:
            self._profile_msg = None
            self._run(lambda m: m.set_mode(mode), "profile")

    def _perf_op(self):
        usb, wl = self.usb_rate.currentData(), self.wl_rate.currentData()
        lift = self.lift.currentIndex()
        flags = {n: sw.isChecked() for n, sw in self.flags.items()}

        def op(m):
            m.set_usb_rate(usb)
            m.set_rate(wl)
            m.set_advance(lift=lift, **flags)
        return op

    def _perf_apply(self):
        self._form_apply("perf")

    def _light_op(self):
        effect, b, sp = self.fx.currentData(), self.bright.value(), 3 - self.speed.value()
        return lambda m: m.set_led(mode=effect, brightness=b, speed=sp)

    def _light_apply(self):
        self._form_apply("light")

    def _power_op(self):
        a, d = self.sleep.currentIndex(), self.deep.currentIndex()
        return lambda m: m.set_advance(wireless_sleep=a, wireless_deep=d)

    def _power_apply(self):
        self._form_apply("power")

    def _fix(self, open_to_all):
        self.perm_msg = (tr("perm.running"), "busy")
        self._render_banner()
        self.c.fix_permissions(open_to_all)

    # ---- results (shown inline, no toasts) ---------------------------------------
    def operation_done(self, ok, detail):
        name, self.pending = self.pending, None
        self._render_sidebar()
        if name == "profile":
            self._profile_msg = True
            self.profile_status.text.setText(tr("bar.saved") if ok else tr("bar.failed", detail=detail))
            self._profile_sync(reset=ok)
            return
        f = self.forms.get(name)
        if f is not None:
            if ok:
                f.reload_on_state = True
                f.load()
                f.base = f.snap()
                f.result = ("ok", tr("bar.saved"), None)
            else:
                text = tr("banner.busy") if detail == "busy" else tr("bar.failed", detail=detail)
                f.result = ("bad", text, f.snap())
        self._refresh_bars()
        self._profile_sync()

    def permission_done(self, ok, detail):
        if ok:
            self.perm_msg = (tr("perm.ok"), "info")
        elif detail == "cancelled":
            self.perm_msg = (tr("perm.cancelled"), "warn")
        elif detail == "pkexec":
            self.perm_msg = (tr("perm.nopkexec", cmd=permissions.manual_command()), "bad")
        else:
            self.perm_msg = (tr("perm.failed", detail=detail), "bad")
        self._render_banner()
