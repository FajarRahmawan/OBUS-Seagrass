# -*- coding: utf-8 -*-
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QLineEdit
from qgis.core import (
    Qgis,
    QgsColorRampShader,
    QgsMapLayerProxyModel,
)


def _scoped(owner, scope, name):
    holder = getattr(owner, scope, None)
    if holder is not None and hasattr(holder, name):
        return getattr(holder, name)
    return getattr(owner, name)


ALIGN_CENTER = _scoped(Qt, "AlignmentFlag", "AlignCenter")
ALIGN_TOP = _scoped(Qt, "AlignmentFlag", "AlignTop")
ALIGN_LEFT = _scoped(Qt, "AlignmentFlag", "AlignLeft")
ALIGN_RIGHT = _scoped(Qt, "AlignmentFlag", "AlignRight")
ELIDE_NONE = _scoped(Qt, "TextElideMode", "ElideNone")
KEEP_ASPECT = _scoped(Qt, "AspectRatioMode", "KeepAspectRatio")
SMOOTH_TRANSFORM = _scoped(Qt, "TransformationMode", "SmoothTransformation")
ECHO_PASSWORD = _scoped(QLineEdit, "EchoMode", "Password")

_LAYER_FILTER = getattr(Qgis, "LayerFilter", None) or getattr(
    QgsMapLayerProxyModel, "Filter", QgsMapLayerProxyModel
)
FILTER_VECTOR = getattr(_LAYER_FILTER, "VectorLayer")
FILTER_RASTER = getattr(_LAYER_FILTER, "RasterLayer")

RAMP_INTERPOLATED = _scoped(QgsColorRampShader, "Type", "Interpolated")

MSG_INFO = _scoped(Qgis, "MessageLevel", "Info")
MSG_WARNING = _scoped(Qgis, "MessageLevel", "Warning")
MSG_CRITICAL = _scoped(Qgis, "MessageLevel", "Critical")
