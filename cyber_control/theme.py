"""Design tokens and the global stylesheet. Flat surfaces only: no gradients, no glow."""

SPACE = dict(xs=4, sm=8, md=12, lg=16, xl=24, xxl=32)
RADIUS = dict(control=6, group=8)
FONT = dict(title=20, section=13, body=13, small=12, big=28)

DARK = dict(
    bg="#14171c", nav="#181c22", surface="#1b2027", control="#232a33", control_hover="#2a323d",
    border="#2a313b", border_strong="#3a4452", text="#e6e9ee", text2="#a3acb9", text3="#7f8998",
    accent="#2bb8aa", accent_hover="#3cc9bb", accent_fg="#06201d", accent_soft="#1f3a3a",
    success="#4cb782", warn="#d9a441", error="#e5646e", track="#323b47", knob="#e6e9ee",
)
LIGHT = dict(
    bg="#f4f5f7", nav="#eceef1", surface="#ffffff", control="#eef0f3", control_hover="#e3e6ea",
    border="#d9dde3", border_strong="#b9c0ca", text="#1b2129", text2="#4d5766", text3="#667183",
    accent="#0b7f75", accent_hover="#0a6e66", accent_fg="#ffffff", accent_soft="#dcefed",
    success="#1c7d4d", warn="#99650f", error="#c0303d", track="#cdd3db", knob="#ffffff",
)

_current = "dark"


def set_theme(name: str) -> None:
    global _current
    _current = name if name in ("dark", "light") else "dark"


def c() -> dict:
    return DARK if _current == "dark" else LIGHT


def stylesheet(name=None) -> str:
    if name:
        set_theme(name)
    t, r = c(), RADIUS
    return f"""
* {{ font-family: "Inter","Noto Sans","Segoe UI","Cantarell","DejaVu Sans",sans-serif; font-size: {FONT['body']}px; color: {t['text']}; }}
QMainWindow, QWidget#root, QWidget#page, QWidget#content {{ background: {t['bg']}; }}
QScrollArea {{ background: transparent; border: none; }}
QScrollArea > QWidget > QWidget {{ background: transparent; }}
QToolTip {{ background: {t['surface']}; color: {t['text']}; border: 1px solid {t['border_strong']}; padding: 4px 8px; }}

QLabel {{ background: transparent; }}
QLabel#title {{ font-size: {FONT['title']}px; font-weight: 600; }}
QLabel#desc {{ color: {t['text2']}; }}
QLabel#section {{ font-size: {FONT['section']}px; font-weight: 600; }}
QLabel#rowtitle {{ font-weight: 500; }}
QLabel#rowdesc {{ color: {t['text2']}; font-size: {FONT['small']}px; }}
QLabel#caption {{ color: {t['text2']}; font-size: {FONT['small']}px; }}
QLabel#value {{ font-weight: 600; }}
QLabel#big {{ font-size: {FONT['big']}px; font-weight: 600; }}
QLabel#ok {{ color: {t['success']}; }}
QLabel#err {{ color: {t['error']}; }}
QLabel#warnText {{ color: {t['warn']}; }}
QLabel#tag {{ color: {t['accent']}; font-size: {FONT['small']}px; font-weight: 600; }}

QFrame#group {{ background: {t['surface']}; border: 1px solid {t['border']}; border-radius: {r['group']}px; }}
QFrame#divider {{ background: {t['border']}; border: none; max-height: 1px; min-height: 1px; }}
QFrame#navframe {{ background: {t['nav']}; border: none; border-right: 1px solid {t['border']}; }}
QFrame#actionbar {{ background: {t['bg']}; border: none; border-top: 1px solid {t['border']}; }}
QFrame#banner {{ background: {t['surface']}; border: 1px solid {t['border']}; border-radius: {r['group']}px; }}
QFrame#banner[level="warn"] {{ border-color: {t['warn']}; }}
QFrame#banner[level="bad"] {{ border-color: {t['error']}; }}
QFrame#banner[level="info"], QFrame#banner[level="busy"] {{ border-color: {t['accent']}; }}
QWidget#steprow {{ background: transparent; border-radius: {r['control']}px; }}
QWidget#steprow[active="true"] {{ background: {t['accent_soft']}; }}

QPushButton {{ background: {t['control']}; border: 1px solid {t['border']}; border-radius: {r['control']}px; padding: 0 14px; min-height: 30px; }}
QPushButton:hover {{ background: {t['control_hover']}; }}
QPushButton:focus {{ border: 2px solid {t['accent']}; padding: 0 13px; }}
QPushButton:disabled {{ color: {t['text3']}; background: {t['surface']}; border-color: {t['border']}; }}
QPushButton#primary {{ background: {t['accent']}; color: {t['accent_fg']}; border: 1px solid {t['accent']}; font-weight: 600; }}
QPushButton#primary:hover {{ background: {t['accent_hover']}; }}
QPushButton#primary:disabled {{ background: {t['control']}; color: {t['text3']}; border-color: {t['border']}; }}
QPushButton#quiet {{ background: transparent; border: 1px solid transparent; color: {t['accent']}; }}
QPushButton#quiet:hover {{ background: {t['control']}; }}
QPushButton#quiet:disabled {{ color: {t['text3']}; background: transparent; }}
QPushButton#icon {{ padding: 0; min-width: 32px; max-width: 32px; background: transparent; border: 1px solid transparent; }}
QPushButton#icon:hover {{ background: {t['control']}; }}
QPushButton#seg {{ border-radius: 0; margin: 0; min-width: 44px; padding: 0 6px; background: {t['control']}; border: 1px solid {t['border']}; }}
QPushButton#seg[pos="first"] {{ border-top-left-radius: {r['control']}px; border-bottom-left-radius: {r['control']}px; }}
QPushButton#seg[pos="last"] {{ border-top-right-radius: {r['control']}px; border-bottom-right-radius: {r['control']}px; }}
QPushButton#seg:checked {{ background: {t['accent']}; color: {t['accent_fg']}; border-color: {t['accent']}; font-weight: 600; }}
QPushButton#seg:disabled {{ color: {t['text3']}; }}
QPushButton#seg:checked:disabled {{ background: {t['border_strong']}; color: {t['text']}; }}
QPushButton#effect {{ text-align: left; padding: 0 12px; min-height: 36px; background: {t['control']}; }}
QPushButton#effect:checked {{ background: {t['accent_soft']}; border: 1px solid {t['accent']}; font-weight: 600; }}
QPushButton#effect:disabled {{ color: {t['text3']}; }}

QComboBox {{ background: {t['control']}; border: 1px solid {t['border']}; border-radius: {r['control']}px; padding: 0 10px; min-height: 30px; min-width: 130px; }}
QComboBox:hover {{ background: {t['control_hover']}; }}
QComboBox:focus {{ border: 2px solid {t['accent']}; padding: 0 9px; }}
QComboBox:disabled {{ color: {t['text3']}; background: {t['surface']}; }}
QComboBox::drop-down {{ border: none; width: 24px; }}
QComboBox QAbstractItemView {{ background: {t['surface']}; border: 1px solid {t['border_strong']}; selection-background-color: {t['accent']}; selection-color: {t['accent_fg']}; outline: 0; }}
QSpinBox {{ background: {t['control']}; border: 1px solid {t['border']}; border-radius: {r['control']}px; padding: 0 8px; min-height: 30px; min-width: 84px; font-weight: 600; }}
QSpinBox:focus {{ border: 2px solid {t['accent']}; padding: 0 7px; }}
QSpinBox:disabled {{ color: {t['text3']}; background: {t['surface']}; }}
QSpinBox::up-button, QSpinBox::down-button {{ width: 0; border: none; }}

QSlider {{ min-height: 22px; background: transparent; }}
QSlider::groove:horizontal {{ height: 4px; background: {t['track']}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {t['accent']}; border-radius: 2px; }}
QSlider::handle:horizontal {{ width: 14px; height: 14px; margin: -6px 0; border-radius: 8px; background: {t['knob']}; border: 2px solid {t['accent']}; }}
QSlider::handle:horizontal:hover {{ background: {t['accent']}; }}
QSlider::handle:horizontal:focus {{ border: 3px solid {t['accent']}; background: {t['surface']}; }}
QSlider::sub-page:horizontal:disabled {{ background: {t['border_strong']}; }}
QSlider::handle:horizontal:disabled {{ background: {t['surface']}; border-color: {t['border_strong']}; }}

QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {t['border_strong']}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""
