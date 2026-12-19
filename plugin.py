# -*- coding: utf-8 -*-
import os
import sys
import subprocess  # nosec B404
import importlib.util
from qgis.PyQt import QtGui, QtWidgets
from qgis.PyQt.QtGui import QIcon
from qgis.PyQt.QtWidgets import QMessageBox
from .gui.main_dialog import BlueCarbonMainDialog

QAction = getattr(QtGui, "QAction", None) or getattr(QtWidgets, "QAction")


REQUIRED_PACKAGES = {
    "ee": "earthengine-api",
    "rasterio": "rasterio",
    "geopandas": "geopandas",
    "sklearn": "scikit-learn",
    "xgboost": "xgboost",
    "scipy": "scipy",
    "requests": "requests",
}


def _ensure_dependencies():
    missing = [
        pkg
        for mod, pkg in REQUIRED_PACKAGES.items()
        if importlib.util.find_spec(mod) is None
    ]
    if not missing:
        return
    py_exe = os.path.join(sys.prefix, "python.exe")
    if not os.path.isfile(py_exe):
        py_exe = os.path.join(os.path.dirname(sys.executable), "python3.exe")
    if not os.path.isfile(py_exe):
        py_exe = "python"
    proc = subprocess.run(  # nosec B603
        [py_exe, "-m", "pip", "install", *missing],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        QMessageBox.warning(
            None,
            "OBUS - Dependensi",
            (
                f"Gagal menginstal otomatis: {', '.join(missing)}\n"
                f"{proc.stderr[:300]}"
            ),
        )


class BlueCarbonSeagrassPlugin:
    def __init__(self, iface):
        self.iface = iface
        self.plugin_dir = os.path.dirname(__file__)
        self.action = None
        self.dialog = None

    def initGui(self):
        icon_path = os.path.join(self.plugin_dir, "icon.png")
        if not os.path.isfile(icon_path):
            icon_path = os.path.join(self.plugin_dir, "logo.jpeg")
        self.action = QAction(
            QIcon(icon_path),
            "OBUS",
            self.iface.mainWindow(),
        )
        self.action.triggered.connect(self.run)
        self.iface.addToolBarIcon(self.action)
        self.iface.addPluginToMenu("&OBUS", self.action)

    def unload(self):
        if self.action is not None:
            self.iface.removePluginMenu("&OBUS", self.action)
            self.iface.removeToolBarIcon(self.action)

    def run(self):
        _ensure_dependencies()
        if self.dialog is None:
            self.dialog = BlueCarbonMainDialog(
                self.iface, self.iface.mainWindow()
            )
        self.dialog.show()
        self.dialog.raise_()
        self.dialog.activateWindow()
