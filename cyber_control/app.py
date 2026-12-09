"""Cyber Control entry point."""

import argparse
import os
import sys
from pathlib import Path

from PyQt6.QtCore import QSettings, Qt
from PyQt6.QtGui import QIcon
from PyQt6.QtWidgets import QApplication, QMainWindow

from . import __version__
from .controller import Controller
from .i18n import is_rtl, set_language, tr
from .theme import stylesheet
from .ui import MainContent


def icon_path() -> str | None:
    here = Path(__file__).resolve().parent
    for p in (here / "data" / "cyber-control.png", Path("/usr/share/icons/hicolor/256x256/apps/cyber-control.png")):
        if p.exists():
            return str(p)
    return None


class Window(QMainWindow):
    def __init__(self, controller, settings, app):
        super().__init__()
        self.c, self.settings, self.app = controller, settings, app
        self.resize(1040, 720)
        self.setMinimumSize(760, 540)
        self.content = None
        controller.stateChanged.connect(self._state)
        controller.operationDone.connect(lambda ok, d: self.content.operation_done(ok, d))
        controller.permissionDone.connect(lambda ok, d: self.content.permission_done(ok, d))
        self.rebuild()

    def rebuild(self, page=0):
        set_language(self.settings.value("language", "en"))
        self.app.setLayoutDirection(Qt.LayoutDirection.RightToLeft if is_rtl() else Qt.LayoutDirection.LeftToRight)
        self.app.setStyleSheet(stylesheet(self.settings.value("theme", "dark")))
        self.setWindowTitle(tr("app"))
        self.content = MainContent(self.c, self.settings, self.set_language, self.set_theme)
        self.setCentralWidget(self.content)
        self.content.nav.setCurrentRow(page)

    def set_language(self, code):
        self.settings.setValue("language", code)
        self.rebuild(page=5)

    def set_theme(self, code):
        self.settings.setValue("theme", code)
        self.rebuild(page=5)

    def _state(self, state, kind, detail):
        self.content.apply_state(state, kind, detail)

    def closeEvent(self, event):
        self.c.stop()
        super().closeEvent(event)


def main(argv=None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if argv and argv[0] == "probe-lighting":
        from .probe import probe_main
        return probe_main("--flash" in argv[1:])
    parser = argparse.ArgumentParser(prog="cyber-control", description="Settings app for the INPHIC Cyber mouse")
    parser.add_argument("--version", action="version", version=f"Cyber Control {__version__}")
    parser.add_argument("--mock", metavar="SCENARIO", choices=["usb", "wireless", "offline", "bluetooth", "notfound", "denied"],
                        help="Use a fake mouse (for screenshots and testing). Never touches hardware.")
    parser.add_argument("--lang", choices=["en", "ar"])
    parser.add_argument("--theme", choices=["dark", "light"])
    parser.epilog = "Read-only lighting probe: cyber-control probe-lighting [--flash]"
    args = parser.parse_args(argv)

    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setApplicationName("cyber-control")
    app.setDesktopFileName("cyber-control")
    settings = QSettings("cyber-control", "cyber-control")
    if args.mock:
        settings = QSettings(os.path.join("/tmp", "cyber-control-mock.ini"), QSettings.Format.IniFormat)
    if args.lang:
        settings.setValue("language", args.lang)
    if args.theme:
        settings.setValue("theme", args.theme)
    if (p := icon_path()):
        app.setWindowIcon(QIcon(p))

    opener = mock_fix = None
    if args.mock:
        from .mock import make_opener
        holder = {"opener": make_opener(args.mock)}
        opener = lambda *a, **k: holder["opener"](*a, **k)  # noqa: E731
        mock_fix = lambda: holder.update(opener=make_opener("usb"))  # noqa: E731
    controller = Controller(opener, mock_fix)
    window = Window(controller, settings, app)
    window.show()
    controller.start()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
