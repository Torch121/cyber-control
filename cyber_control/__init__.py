"""Cyber Control: an unofficial English settings app for the INPHIC Cyber mouse."""

import sys

__version__ = "1.1.0"

# Prefer PyQt6. Fall back to PyQt5 (Ubuntu 22.04 has no python3-pyqt6 package).
try:
    import PyQt6  # noqa: F401
except ImportError:
    import importlib

    import PyQt5  # noqa: F401

    sys.modules["PyQt6"] = PyQt5
    for _name in ("QtCore", "QtGui", "QtWidgets", "QtSvg"):
        try:
            sys.modules[f"PyQt6.{_name}"] = importlib.import_module(f"PyQt5.{_name}")
        except ImportError:
            pass
