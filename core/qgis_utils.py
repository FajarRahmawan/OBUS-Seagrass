# -*- coding: utf-8 -*-
import os
import traceback
from qgis.PyQt.QtCore import QThread, pyqtSignal
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import QMessageBox
from qgis.core import (
    QgsProject,
    QgsRasterLayer,
    QgsVectorLayer,
    QgsPalettedRasterRenderer,
    QgsSingleBandPseudoColorRenderer,
    QgsColorRampShader,
    QgsRasterShader,
    QgsCoordinateReferenceSystem,
    QgsCoordinateTransform,
)
from .qt_compat import (
    MSG_CRITICAL,
    MSG_INFO,
    MSG_WARNING,
    RAMP_INTERPOLATED,
)


class WorkerThread(QThread):
    finished_ok = pyqtSignal(object)
    failed = pyqtSignal(str)
    progress = pyqtSignal(str)

    def __init__(self, fn, *args, **kwargs):
        super().__init__()
        self.fn = fn
        self.args = args
        self.kwargs = kwargs

    def run(self):
        try:
            self.kwargs["log_cb"] = self.progress.emit
            result = self.fn(*self.args, **self.kwargs)
            self.finished_ok.emit(result)
        except Exception as exc:
            self.failed.emit(f"{exc}\n{traceback.format_exc()}")


def notify_user(iface, title, message, level="info", popup=True):
    if iface is not None:
        if level == "info":
            qlevel = MSG_INFO
        elif level == "warning":
            qlevel = MSG_WARNING
        else:
            qlevel = MSG_CRITICAL
        iface.messageBar().pushMessage(
            title, message, level=qlevel, duration=6
        )
    if popup:
        if level == "error":
            QMessageBox.critical(None, title, message)
        elif level == "warning":
            QMessageBox.warning(None, title, message)
        else:
            QMessageBox.information(None, title, message)


def get_layer_bbox_wgs84(layer):
    extent = layer.extent()
    src_crs = layer.crs()
    dst_crs = QgsCoordinateReferenceSystem("EPSG:4326")
    if src_crs != dst_crs:
        xform = QgsCoordinateTransform(
            src_crs, dst_crs, QgsProject.instance()
        )
        extent = xform.transformBoundingBox(extent)
    return [
        extent.xMinimum(),
        extent.yMinimum(),
        extent.xMaximum(),
        extent.yMaximum(),
    ]


def apply_paletted_style(raster_layer, class_items):
    """
    class_items: list of tuples (value: int, hex_color: str, label: str)
    """
    classes = [
        QgsPalettedRasterRenderer.Class(val, QColor(color), label)
        for val, color, label in class_items
    ]
    renderer = QgsPalettedRasterRenderer(
        raster_layer.dataProvider(), 1, classes
    )
    raster_layer.setRenderer(renderer)
    raster_layer.triggerRepaint()


def apply_gradient_style(
    raster_layer, color_stops, min_val=None, max_val=None
):
    """
    color_stops: list of tuples (fraction_0_to_1, hex_color, label)
    """
    provider = raster_layer.dataProvider()
    if min_val is None or max_val is None:
        stats = provider.bandStatistics(1)
        min_val = stats.minimumValue if min_val is None else min_val
        max_val = stats.maximumValue if max_val is None else max_val
    if max_val <= min_val:
        max_val = min_val + 1.0

    shader = QgsRasterShader()
    ramp = QgsColorRampShader(min_val, max_val)
    ramp.setColorRampType(RAMP_INTERPOLATED)
    items = []
    for frac, hex_col, label in color_stops:
        val = min_val + frac * (max_val - min_val)
        items.append(
            QgsColorRampShader.ColorRampItem(
                val, QColor(hex_col), f"{label} ({val:.2f})"
            )
        )
    ramp.setColorRampItemList(items)
    shader.setRasterShaderFunction(ramp)

    renderer = QgsSingleBandPseudoColorRenderer(provider, 1, shader)
    raster_layer.setRenderer(renderer)
    raster_layer.triggerRepaint()


def load_raster_to_qgis(
    path,
    name,
    paletted_items=None,
    gradient_stops=None,
    min_val=None,
    max_val=None,
):
    layer = QgsRasterLayer(path, name)
    if not layer.isValid():
        return None
    if paletted_items:
        apply_paletted_style(layer, paletted_items)
    elif gradient_stops:
        apply_gradient_style(
            layer, gradient_stops, min_val=min_val, max_val=max_val
        )
    qml_path = os.path.splitext(path)[0] + ".qml"
    layer.saveNamedStyle(qml_path)
    QgsProject.instance().addMapLayer(layer)
    return layer


def load_vector_to_qgis(path, name):
    layer = QgsVectorLayer(path, name, "ogr")
    if not layer.isValid():
        return None
    QgsProject.instance().addMapLayer(layer)
    return layer
