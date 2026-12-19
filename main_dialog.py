# -*- coding: utf-8 -*-
import os
from qgis.PyQt.QtCore import QDate
from qgis.PyQt.QtGui import QIcon, QPixmap
from qgis.PyQt.QtWidgets import (
    QDialog,
    QVBoxLayout,
    QHBoxLayout,
    QGridLayout,
    QTabWidget,
    QWidget,
    QFrame,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPushButton,
    QCheckBox,
    QComboBox,
    QDateEdit,
    QSpinBox,
    QDoubleSpinBox,
    QFileDialog,
    QTextEdit,
    QScrollArea,
)
from qgis.core import (
    QgsProject,
    QgsSettings,
    QgsVectorLayer,
    QgsRasterLayer,
)
from qgis.gui import QgsMapLayerComboBox

from ..core.qt_compat import (
    ALIGN_CENTER,
    ALIGN_LEFT,
    ALIGN_RIGHT,
    ALIGN_TOP,
    ECHO_PASSWORD,
    ELIDE_NONE,
    FILTER_RASTER,
    FILTER_VECTOR,
    KEEP_ASPECT,
    SMOOTH_TRANSFORM,
)

from ..core.qgis_utils import (
    WorkerThread,
    notify_user,
    get_layer_bbox_wgs84,
    load_raster_to_qgis,
    load_vector_to_qgis,
)
from ..core import gee_manager, benthic_processor, seagrass_carbon


class BlueCarbonMainDialog(QDialog):
    def __init__(self, iface, parent=None):
        super().__init__(parent)
        self.iface = iface
        self.workers = []
        self.setWindowTitle("OBUS - SEAGRASS | Blue Carbon")
        plugin_root = os.path.dirname(os.path.dirname(__file__))
        logo_path = os.path.join(plugin_root, "logo_clean.png")
        if not os.path.isfile(logo_path):
            logo_path = os.path.join(plugin_root, "logo.jpeg")
        if os.path.isfile(logo_path):
            self.setWindowIcon(QIcon(logo_path))
        self.resize(880, 760)
        self._build_ui()

    def _build_ui(self):
        self.setStyleSheet("""
            QDialog {
                background-color: #f1f5f9;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 12px;
                color: #0f172a;
            }
            QFrame#HeaderBanner {
                background: qlineargradient(
                    x1:0, y1:0, x2:1, y2:0,
                    stop:0 #0c4a6e, stop:0.55 #0369a1,
                    stop:1 #0d9488);
                border-radius: 8px;
            }
            QGroupBox {
                background-color: #ffffff;
                font-weight: 600;
                font-size: 12px;
                color: #0f172a;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
                margin-top: 12px;
                padding: 14px 12px 12px 12px;
            }
            QGroupBox::title {
                subcontrol-origin: margin;
                subcontrol-position: top left;
                left: 12px;
                padding: 2px 8px;
                background-color: #e0f2fe;
                color: #0369a1;
                border-radius: 4px;
                font-weight: bold;
            }
            QPushButton {
                background-color: #0284c7;
                color: #ffffff;
                border: none;
                border-radius: 6px;
                padding: 7px 14px;
                font-weight: 600;
            }
            QPushButton:hover {
                background-color: #0369a1;
            }
            QPushButton:pressed {
                background-color: #075985;
            }
            QPushButton[secondary="true"] {
                background-color: #e2e8f0;
                color: #1e293b;
            }
            QPushButton[secondary="true"]:hover {
                background-color: #cbd5e1;
            }
            QLineEdit, QComboBox, QSpinBox, QDoubleSpinBox, QDateEdit {
                background-color: #f8fafc;
                border: 1px solid #cbd5e1;
                border-radius: 5px;
                padding: 5px 8px;
                color: #0f172a;
                min-height: 22px;
            }
            QLineEdit:focus, QComboBox:focus, QSpinBox:focus,
            QDoubleSpinBox:focus, QDateEdit:focus {
                border: 1.5px solid #0284c7;
                background-color: #ffffff;
            }
            QCheckBox {
                spacing: 6px;
                color: #1e293b;
                padding: 2px 0;
            }
            QTabWidget::pane {
                border: 1px solid #cbd5e1;
                border-radius: 8px;
                background: #f8fafc;
                top: -1px;
            }
            QTabBar { qproperty-drawBase: 0; }
            QTabBar::tab {
                background: #e2e8f0;
                color: #475569;
                padding: 9px 12px;
                margin: 0 1px;
                border: 1px solid #cbd5e1;
                border-bottom: none;
                border-top-left-radius: 6px;
                border-top-right-radius: 6px;
                font-weight: 600;
                min-width: auto;
            }
            QTabBar::tab:hover {
                background: #cbd5e1;
                color: #0f172a;
            }
            QTabBar::tab:selected {
                background: #ffffff;
                color: #0369a1;
                border: 1px solid #cbd5e1;
                border-bottom: 2px solid #0284c7;
            }
            QScrollArea {
                border: none;
                background: transparent;
            }
            QTextEdit {
                background-color: #ffffff;
                color: #0f172a;
                border: 1px solid #cbd5e1;
                border-radius: 6px;
                font-family: "Segoe UI", Arial, sans-serif;
                font-size: 11px;
                padding: 6px;
            }
            QFrame#AboutCard {
                background-color: #ffffff;
                border: 1px solid #e2e8f0;
                border-radius: 8px;
            }
        """)
        root = QVBoxLayout(self)
        root.setContentsMargins(12, 12, 12, 12)
        root.setSpacing(10)

        banner = QFrame()
        banner.setObjectName("HeaderBanner")
        b_lay = QHBoxLayout(banner)
        b_lay.setContentsMargins(14, 10, 14, 10)
        b_lay.setSpacing(12)

        b_logo = QLabel()
        plugin_root = os.path.dirname(os.path.dirname(__file__))
        clean_logo = os.path.join(plugin_root, "logo_clean.png")
        if not os.path.isfile(clean_logo):
            clean_logo = os.path.join(plugin_root, "logo.jpeg")
        if os.path.isfile(clean_logo):
            b_logo.setPixmap(self._scaled_pixmap(clean_logo, 48))
        b_logo.setAlignment(ALIGN_CENTER)

        b_title = QLabel(
            "<div style='color:#ffffff; font-size:16px; "
            "font-weight:700;'>OBUS SEAGRASS</div>"
            "<div style='color:#bae6fd; font-size:11px;'>"
            "Benthic Habitat Mapping, Seagrass Density "
            "&amp; Seagrass Blue Carbon</div>"
        )
        b_lay.addWidget(b_logo)
        b_lay.addWidget(b_title, stretch=1)
        root.addWidget(banner)

        self.tabs = QTabWidget()
        tab_labels = [
            "PORTAL DATA",
            "HABITAT BENTIK",
            "SEAGRASS CARBON",
            "ABOUT",
        ]
        tab_pages = [
            self._wrap_scroll(self._build_tab1()),
            self._wrap_scroll(self._build_tab2()),
            self._wrap_scroll(self._build_tab3()),
            self._build_tab_about(),
        ]
        for page, label in zip(tab_pages, tab_labels):
            self.tabs.addTab(page, label)
        self.tabs.setDocumentMode(True)
        self.tabs.setElideMode(ELIDE_NONE)
        self.tabs.tabBar().setExpanding(True)

        root.addWidget(self.tabs, stretch=4)

        log_box = QGroupBox("Log Proses")
        log_lay = QVBoxLayout(log_box)
        self.log_text = QTextEdit()
        self.log_text.setReadOnly(True)
        self.log_text.setMaximumHeight(120)
        log_lay.addWidget(self.log_text)
        root.addWidget(log_box, stretch=1)
        self.log_box = log_box
        self.tabs.currentChanged.connect(
            lambda idx: self.log_box.setVisible(idx != 3))

        for btn in self.findChildren(QPushButton):
            if btn.text() not in ("LOGIN GEE", "DOWNLOAD", "RUN"):
                btn.setProperty("secondary", True)
                btn.style().unpolish(btn)
                btn.style().polish(btn)

    def _build_tab_about(self):
        w = QWidget()
        lay = QVBoxLayout(w)
        lay.setContentsMargins(18, 16, 18, 14)
        lay.setSpacing(12)

        plugin_root = os.path.dirname(os.path.dirname(__file__))

        header_card = QFrame()
        header_card.setObjectName("AboutCard")
        header = QHBoxLayout(header_card)
        header.setContentsMargins(18, 14, 18, 14)
        header.setSpacing(16)

        logo_obus = QLabel()
        obus_path = os.path.join(plugin_root, "logo_clean.png")
        if not os.path.isfile(obus_path):
            obus_path = os.path.join(plugin_root, "logo.jpeg")
        if os.path.isfile(obus_path):
            logo_obus.setPixmap(self._scaled_pixmap(obus_path, 116))
        logo_obus.setAlignment(ALIGN_CENTER)

        title_lbl = QLabel(
            "<div style='text-align:center;'>"
            "<div style='font-size:26px; font-weight:800; "
            "color:#0c4a6e; letter-spacing:1px;'>OBUS</div>"
            "<div style='font-size:15px; font-weight:700; "
            "color:#0369a1; margin-top:2px;'>"
            "SEAGRASS &bull; Blue Carbon</div>"
            "<div style='font-size:12px; font-weight:700; "
            "color:#0f172a; margin-top:6px; letter-spacing:1px;'>"
            "PETA ALAM INDONESIA</div>"
            "<div style='font-size:11px; color:#334155; "
            "margin-top:3px;'>v1.0 - 2027 &nbsp;&bull;&nbsp; "
            "&copy; Fajar Rahmawan</div>"
            "</div>")
        title_lbl.setAlignment(ALIGN_CENTER)

        logo_nrm = QLabel()
        nrm_path = os.path.join(plugin_root, "logo_nrm.png")
        if os.path.isfile(nrm_path):
            logo_nrm.setPixmap(self._scaled_pixmap(nrm_path, 108))
        logo_nrm.setAlignment(ALIGN_CENTER)

        header.addWidget(logo_obus)
        header.addWidget(title_lbl, stretch=1)
        header.addWidget(logo_nrm)
        lay.addWidget(header_card)

        body_card = QFrame()
        body_card.setObjectName("AboutCard")
        body_lay = QVBoxLayout(body_card)
        body_lay.setContentsMargins(18, 14, 18, 14)

        desc = QLabel(
            "<div style='font-size:12.5px; color:#1e293b; line-height:1.5;'>"
            "<p style='margin:0 0 8px 0;'>"
            "<b>OBUS</b> adalah plugin QGIS untuk pemetaan "
            "habitat bentik, kerapatan, dan estimasi "
            "stok karbon biru (<i>Blue Carbon</i>) kategori "
            "Lamun sesuai <b>Keputusan Menteri Kelautan dan "
            "Perikanan No. 90 Tahun 2025</b>, dengan fitur utama "
            "klasifikasi habitat bentik berbasis "
            "<i>Machine Learning</i>."
            "</p>"
            "<p style='margin:0 0 8px 0;'>"
            "Pada alur kerjanya, data training <i>point "
            "sampling</i> dari data <i>cloud</i> atau "
            "identifikasi lapangan dipadukan dengan citra "
            "Sentinel-2 bebas awan hasil koreksi kolom "
            "perairan "
            "(<i>DOS, Deglint, Lyzenga DII, Jupp/Maritorena"
            "</i>)."
            "</p>"
            "<p style='margin:0 0 4px 0;'>"
            "<b>Tujuh Metode Machine Learning:</b></p>"
            "<table style='font-size:12px; color:#1e293b; "
            "margin-left:6px;' cellpadding='2'>"
            "<tr><td width='230'>1. Random Forest</td>"
            "<td>5. Decision Tree</td></tr>"
            "<tr><td>2. Support Vector Machine (SVM)</td>"
            "<td>6. Gaussian Naive Bayes</td></tr>"
            "<tr><td>3. XGBoost</td>"
            "<td>7. Random Sampling (Stratified RF)</td></tr>"
            "<tr><td>4. K-Nearest Neighbors (KNN)</td>"
            "<td></td></tr>"
            "</table>"
            "<p style='margin:8px 0 0 0;'>"
            "Dilengkapi evaluasi akurasi "
            "(<i>Overall Accuracy &amp; Kappa</i>), "
            "perhitungan kerapatan lamun "
            "(<i>NDAVI, WAVI, kNDAVI, SSI-2, DII_BG</i>), "
            "serta estimasi <i>Above Ground Biomass</i> (AGB), "
            "<i>Below Ground Biomass</i> (BGB), dan "
            "<i>Total Carbon Stock</i> (TCS) ekosistem Lamun "
            "dengan batasan <b>Tier 1 s/d Tier 2</b>."
            "</p>"
            "</div>")
        desc.setWordWrap(True)
        desc.setAlignment(ALIGN_TOP | ALIGN_LEFT)
        body_lay.addWidget(desc)
        lay.addWidget(body_card, stretch=1)

        footer = QLabel(
            "<span style='color:#64748b; font-size:11px; font-weight:600;'>"
            "All Rights Reserved</span>"
        )
        footer.setAlignment(ALIGN_RIGHT)
        lay.addWidget(footer)
        return w

    def _scaled_pixmap(self, path, size):
        dpr = (
            self.devicePixelRatioF()
            if hasattr(self, "devicePixelRatioF")
            else 2.0
        )
        dpr = max(float(dpr), 2.0)
        target = int(round(size * dpr))
        pix = QPixmap(path).scaled(
            target, target, KEEP_ASPECT, SMOOTH_TRANSFORM
        )
        pix.setDevicePixelRatio(dpr)
        return pix

    def _wrap_scroll(self, widget):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setWidget(widget)
        return scroll

    def _log(self, msg):
        self.log_text.append(msg)

    def _pick_folder(self, line_edit):
        folder = QFileDialog.getExistingDirectory(self, "Pilih Folder Output")
        if folder:
            line_edit.setText(folder)

    def _pick_file(self, line_edit, filt="All Files (*.*)"):
        path, _ = QFileDialog.getOpenFileName(self, "Pilih File", "", filt)
        if path:
            line_edit.setText(path)

    def _load_vector_layer(
            self,
            combo,
            filt="Vector (*.geojson *.shp *.gpkg)"):
        path, _ = QFileDialog.getOpenFileName(self, "Load Data", "", filt)
        if not path:
            return
        layer = QgsVectorLayer(path, os.path.basename(path), "ogr")
        if not layer.isValid():
            notify_user(
                self.iface,
                "Peringatan",
                f"Data tidak valid: {path}",
                level="warning")
            return
        QgsProject.instance().addMapLayer(layer)
        combo.setLayer(layer)

    def _vector_source(self, combo):
        layer = combo.currentLayer()
        if layer is None:
            return ""
        return layer.source().split("|")[0]

    def _set_vector_layer(self, combo, path, name):
        if not path or not os.path.exists(path):
            return
        project = QgsProject.instance()
        for layer in project.mapLayers().values():
            if isinstance(layer, QgsVectorLayer) and layer.source().split(
                    "|")[0] == path:
                combo.setLayer(layer)
                return
        layer = QgsVectorLayer(path, name, "ogr")
        if layer.isValid():
            project.addMapLayer(layer)
            combo.setLayer(layer)

    def _load_raster_layer(self, combo, filt="GeoTIFF (*.tif *.tiff)"):
        path, _ = QFileDialog.getOpenFileName(self, "Load Data", "", filt)
        if not path:
            return
        layer = QgsRasterLayer(path, os.path.basename(path), "gdal")
        if not layer.isValid():
            notify_user(
                self.iface,
                "Peringatan",
                f"Raster tidak valid: {path}",
                level="warning")
            return
        QgsProject.instance().addMapLayer(layer)
        combo.setLayer(layer)

    def _raster_source(self, combo):
        layer = combo.currentLayer()
        if layer is None:
            return ""
        return layer.source().split("|")[0]

    def _set_raster_layer(self, combo, path, name):
        if not path or not os.path.exists(path):
            return
        project = QgsProject.instance()
        for layer in project.mapLayers().values():
            if isinstance(layer, QgsRasterLayer) and layer.source().split(
                    "|")[0] == path:
                combo.setLayer(layer)
                return
        layer = QgsRasterLayer(path, name, "gdal")
        if layer.isValid():
            project.addMapLayer(layer)
            combo.setLayer(layer)

    def _run_async(self, fn, on_ok, *args, **kwargs):
        worker = WorkerThread(fn, *args, **kwargs)
        worker.progress.connect(self._log)
        worker.finished_ok.connect(on_ok)
        worker.failed.connect(self._on_error)
        self.workers.append(worker)
        worker.start()

    def _on_error(self, err_msg):
        self._log(f"[ERROR] {err_msg}")
        notify_user(
            self.iface,
            "Error",
            err_msg.splitlines()[0],
            level="error")

    # =========================================================================
    # TAB 1: MANAJEMEN DATA
    # =========================================================================
    def _build_tab1(self):
        w = QWidget()
        lay = QVBoxLayout(w)

        # 1A. Login GEE
        g_login = QGroupBox("Login Google Earth Engine (GEE)")
        gl = QGridLayout(g_login)
        self.gee_user = QLineEdit()
        self.gee_user.setPlaceholderText("E-mail")
        self.gee_pass = QLineEdit()
        self.gee_pass.setEchoMode(ECHO_PASSWORD)
        self.gee_pass.setPlaceholderText("Password")
        self.gee_project = QLineEdit()
        self.gee_project.setPlaceholderText(
            "Cloud Project ID (opsional, misal: ee-fajarrahmawan)")
        self.gee_auth_mode = QComboBox()
        self.gee_auth_mode.addItems(["OAuth2 Browser", "Service Account JSON"])

        s = QgsSettings()
        self.gee_user.setText(s.value("obus/gee_user", "", type=str))
        self.gee_pass.setText(s.value("obus/gee_pass", "", type=str))
        self.gee_project.setText(s.value("obus/gee_project", "", type=str))
        self.gee_auth_mode.setCurrentIndex(
            s.value("obus/gee_auth_mode", 0, type=int))
        btn_login = QPushButton("LOGIN GEE")
        btn_login.clicked.connect(self._on_gee_login)

        gl.addWidget(QLabel("Username / Email:"), 0, 0)
        gl.addWidget(self.gee_user, 0, 1, 1, 2)
        gl.addWidget(QLabel("Password:"), 1, 0)
        gl.addWidget(self.gee_pass, 1, 1, 1, 2)
        gl.addWidget(QLabel("Project ID:"), 2, 0)
        gl.addWidget(self.gee_project, 2, 1)
        gl.addWidget(self.gee_auth_mode, 2, 2)
        gl.addWidget(btn_login, 3, 0, 1, 3)
        lay.addWidget(g_login)

        # 1B. Download Sentinel-2
        g_s2 = QGroupBox("Download Citra Sentinel-2a")
        gs = QGridLayout(g_s2)
        self.s2_aoi_combo = QgsMapLayerComboBox()
        self.s2_aoi_combo.setFilters(FILTER_VECTOR)
        self.s2_start = QDateEdit(QDate(2025, 1, 1))
        self.s2_start.setCalendarPopup(True)
        self.s2_start.setDisplayFormat("yyyy-MM-dd")
        self.s2_end = QDateEdit(QDate(2025, 12, 31))
        self.s2_end.setCalendarPopup(True)
        self.s2_end.setDisplayFormat("yyyy-MM-dd")

        self.s2_band_checks = {}
        band_grid = QGridLayout()
        band_specs = [
            ("B2", "B2 (Blue - DII, NDAVI, WAVI, kNDAVI)"),
            ("B3", "B3 (Green - DII, SSI-2, NDWI)"),
            ("B4", "B4 (Red - RGB, SSI-2)"),
            ("B5", "B5 (Red Edge 1 - Opsional)"),
            ("B6", "B6 (Red Edge 2 - Opsional)"),
            ("B7", "B7 (Red Edge 3 - Opsional)"),
            ("B8", "B8 (NIR - Deglint, NDAVI, WAVI, kNDAVI)"),
            ("B8A", "B8A (NIR Narrow - Opsional)"),
            ("B11", "B11 (SWIR 1 - Masking Darat/Awan)"),
            ("B12", "B12 (SWIR 2 - Opsional)"),
        ]
        for idx, (b, label) in enumerate(band_specs):
            cb = QCheckBox(label)
            if b in ("B2", "B3", "B4", "B8"):
                cb.setChecked(True)
            self.s2_band_checks[b] = cb
            band_grid.addWidget(cb, idx // 2, idx % 2)

        self.cb_rgb = QCheckBox("Komposit RGB (B4,B3,B2)")
        self.cb_rgbn = QCheckBox("Komposit RGBN (B4,B3,B2,B8)")
        self.cb_rgbn.setChecked(True)

        self.s2_out_dir = QLineEdit()
        btn_s2_dir = QPushButton("Folder...")
        btn_s2_dir.clicked.connect(lambda: self._pick_folder(self.s2_out_dir))
        btn_s2_dl = QPushButton("DOWNLOAD")
        btn_s2_dl.clicked.connect(self._on_download_s2)

        gs.addWidget(QLabel("Layer AOI QGIS:"), 0, 0)
        gs.addWidget(self.s2_aoi_combo, 0, 1, 1, 3)
        gs.addWidget(QLabel("Start Date:"), 1, 0)
        gs.addWidget(self.s2_start, 1, 1)
        gs.addWidget(QLabel("End Date:"), 1, 2)
        gs.addWidget(self.s2_end, 1, 3)
        gs.addWidget(QLabel("Pilih Band (Blue Carbon):"), 2, 0)
        gs.addLayout(band_grid, 2, 1, 1, 3)
        gs.addWidget(self.cb_rgb, 3, 1)
        gs.addWidget(self.cb_rgbn, 3, 2)
        gs.addWidget(QLabel("Folder Output:"), 4, 0)
        gs.addWidget(self.s2_out_dir, 4, 1, 1, 2)
        gs.addWidget(btn_s2_dir, 4, 3)
        gs.addWidget(btn_s2_dl, 5, 0, 1, 4)
        lay.addWidget(g_s2)

        # 1C. Download Habitat Bentik & Random Point Sampling
        g_pt = QGroupBox("Download Habitat Bentik")
        gp = QGridLayout(g_pt)
        self.pt_aoi_combo = QgsMapLayerComboBox()
        self.pt_aoi_combo.setFilters(FILTER_VECTOR)
        self.gee_asset_id = QLineEdit("ACA/reef_habitat/v2_0")
        self.benthic_src_path = QLineEdit()
        btn_bsrc = QPushButton("File Bentik...")
        btn_bsrc.clicked.connect(
            lambda: self._pick_file(
                self.benthic_src_path,
                "Spatial (*.geojson *.shp *.gpkg *.tif)"))
        self.pt_class_field = QLineEdit("benthic")
        self.pt_count = QSpinBox()
        self.pt_count.setRange(1, 10000)
        self.pt_count.setValue(30)
        self.pt_out_dir = QLineEdit()
        btn_pt_dir = QPushButton("Folder...")
        btn_pt_dir.clicked.connect(lambda: self._pick_folder(self.pt_out_dir))
        btn_pt_run = QPushButton("RUN")
        btn_pt_run.clicked.connect(self._on_run_sampling)

        gp.addWidget(QLabel("Layer AOI QGIS:"), 0, 0)
        gp.addWidget(self.pt_aoi_combo, 0, 1, 1, 2)
        gp.addWidget(QLabel("GEE Asset ID (opsional):"), 1, 0)
        gp.addWidget(self.gee_asset_id, 1, 1, 1, 2)
        gp.addWidget(QLabel("Atau File Bentik Lokal:"), 2, 0)
        gp.addWidget(self.benthic_src_path, 2, 1)
        gp.addWidget(btn_bsrc, 2, 2)
        gp.addWidget(QLabel("Kolom Kelas:"), 3, 0)
        gp.addWidget(self.pt_class_field, 3, 1)
        gp.addWidget(QLabel("Jumlah Point / Kelas:"), 4, 0)
        gp.addWidget(self.pt_count, 4, 1)
        gp.addWidget(QLabel("Folder Output:"), 5, 0)
        gp.addWidget(self.pt_out_dir, 5, 1)
        gp.addWidget(btn_pt_dir, 5, 2)
        gp.addWidget(btn_pt_run, 6, 0, 1, 3)
        lay.addWidget(g_pt)
        lay.addStretch()
        return w

    def _on_gee_login(self):
        s = QgsSettings()
        s.setValue("obus/gee_user", self.gee_user.text())
        s.setValue("obus/gee_pass", self.gee_pass.text())
        s.setValue("obus/gee_project", self.gee_project.text())
        s.setValue("obus/gee_auth_mode", self.gee_auth_mode.currentIndex())
        if self.gee_auth_mode.currentIndex() == 1:
            mode = "service_account"
        else:
            mode = "oauth"
        self._run_async(
            gee_manager.login_gee,
            lambda msg: (
                self._log(msg),
                notify_user(
                    self.iface,
                    "Login GEE",
                    msg)),
            self.gee_user.text(),
            self.gee_pass.text(),
            self.gee_project.text(),
            mode,
        )

    def _on_download_s2(self):
        layer = self.s2_aoi_combo.currentLayer()
        if layer is None:
            notify_user(
                self.iface,
                "Peringatan",
                "Pilih layer AOI di QGIS terlebih dahulu.",
                level="warning")
            return
        out_dir = self.s2_out_dir.text().strip()
        if not out_dir:
            notify_user(
                self.iface,
                "Peringatan",
                "Pilih folder output.",
                level="warning")
            return
        bbox = get_layer_bbox_wgs84(layer)
        bands = [b for b, cb in self.s2_band_checks.items() if cb.isChecked()]
        start = self.s2_start.date().toString("yyyy-MM-dd")
        end = self.s2_end.date().toString("yyyy-MM-dd")

        def _done(files):
            for f in files:
                load_raster_to_qgis(f, os.path.basename(f))
            msg = (
                f"{len(files)} file Sentinel-2 "
                "berhasil diunduh."
            )
            notify_user(self.iface, "Download Selesai", msg)

        self._run_async(
            gee_manager.download_sentinel2_composite,
            _done,
            bbox,
            start,
            end,
            bands,
            out_dir,
            make_rgb=self.cb_rgb.isChecked(),
            make_rgbn=self.cb_rgbn.isChecked(),
        )

    def _on_run_sampling(self):
        out_dir = self.pt_out_dir.text().strip()
        if not out_dir:
            notify_user(
                self.iface,
                "Peringatan",
                "Pilih folder output.",
                level="warning")
            return
        src_path = self.benthic_src_path.text().strip()
        asset_id = self.gee_asset_id.text().strip()
        cls_field = self.pt_class_field.text().strip() or "VALUE"
        n_pts = self.pt_count.value()

        def _task(log_cb=None):
            nonlocal src_path
            downloaded_aca_tif = None
            layer = self.pt_aoi_combo.currentLayer()
            bbox = get_layer_bbox_wgs84(layer) if layer is not None else None
            if not src_path:
                if bbox is None:
                    raise ValueError(
                        "Pilih Layer AOI QGIS di bagian C "
                        "untuk unduh GEE Asset."
                    )
                src_path = gee_manager.download_benthic_asset_gee(
                    asset_id, bbox, out_dir, log_cb=log_cb)
                if src_path.lower().endswith(".tif"):
                    downloaded_aca_tif = src_path
            out_geojson = gee_manager.generate_random_points_per_class(
                src_path,
                cls_field,
                n_pts,
                out_dir,
                aoi_bbox_wgs84=bbox,
                log_cb=log_cb,
            )
            return out_geojson, downloaded_aca_tif

        def _done(res):
            out_geojson, downloaded_aca_tif = res
            if downloaded_aca_tif:
                load_raster_to_qgis(
                    downloaded_aca_tif,
                    "ACA_Benthic_v2_0",
                    paletted_items=benthic_processor.ACA_V2_CLASSES,
                )
            layer = load_vector_to_qgis(out_geojson, "Random_Sampling_Points")
            if layer is None:
                self._set_vector_layer(
                    self.ml_points_layer,
                    out_geojson,
                    "Random_Sampling_Points")
            else:
                self.ml_points_layer.setLayer(layer)
            notify_user(
                self.iface,
                "Sampling Selesai",
                f"GeoJSON disimpan: {out_geojson}")

        self._run_async(_task, _done)

    # =========================================================================
    # TAB 2: KLASIFIKASI HABITAT BENTIK
    # =========================================================================
    def _build_tab2(self):
        w = QWidget()
        lay = QVBoxLayout(w)

        # 2A. Masking Laut Dangkal
        g_ndwi = QGroupBox("Masking Area (Laut Dangkal)")
        gn = QGridLayout(g_ndwi)
        self.ndwi_band_dir = QLineEdit()
        btn_nb = QPushButton("Folder Band...")
        btn_nb.clicked.connect(lambda: self._pick_folder(self.ndwi_band_dir))
        self.ndwi_t1 = QDoubleSpinBox()
        self.ndwi_t1.setRange(-1.0, 1.0)
        self.ndwi_t1.setSingleStep(0.01)
        self.ndwi_t1.setValue(-0.15)
        self.ndwi_t2 = QDoubleSpinBox()
        self.ndwi_t2.setRange(-1.0, 1.0)
        self.ndwi_t2.setSingleStep(0.01)
        self.ndwi_t2.setValue(-0.10)
        self.ndwi_land_nir = QDoubleSpinBox()
        self.ndwi_land_nir.setRange(0.0, 1.0)
        self.ndwi_land_nir.setSingleStep(0.01)
        self.ndwi_land_nir.setValue(0.20)
        self.ndwi_maxdist = QSpinBox()
        self.ndwi_maxdist.setRange(1, 100000)
        self.ndwi_maxdist.setValue(15500)
        self.ndwi_min_patch_ha = QDoubleSpinBox()
        self.ndwi_min_patch_ha.setRange(0.0, 100000.0)
        self.ndwi_min_patch_ha.setSingleStep(0.5)
        self.ndwi_min_patch_ha.setValue(5.0)
        self.ndwi_out_dir = QLineEdit()
        btn_no = QPushButton("Folder...")
        btn_no.clicked.connect(lambda: self._pick_folder(self.ndwi_out_dir))
        btn_ndwi_run = QPushButton("RUN")
        btn_ndwi_run.clicked.connect(self._on_run_ndwi_mask)

        gn.addWidget(QLabel("Folder Single Band (b2, b3, b8):"), 0, 0)
        gn.addWidget(self.ndwi_band_dir, 0, 1)
        gn.addWidget(btn_nb, 0, 2)
        gn.addWidget(QLabel("T1 (NDWI_G,NIR > T1):"), 1, 0)
        gn.addWidget(self.ndwi_t1, 1, 1)
        gn.addWidget(QLabel("T2 (NDWI_G,B > T2):"), 2, 0)
        gn.addWidget(self.ndwi_t2, 2, 1)
        gn.addWidget(QLabel("Threshold NIR Landmask:"), 3, 0)
        gn.addWidget(self.ndwi_land_nir, 3, 1)
        gn.addWidget(QLabel("Jarak Pantai Maks (m):"), 4, 0)
        gn.addWidget(self.ndwi_maxdist, 4, 1)
        gn.addWidget(QLabel("Min. Luas Patch (ha):"), 5, 0)
        gn.addWidget(self.ndwi_min_patch_ha, 5, 1)
        gn.addWidget(QLabel("Folder Output:"), 6, 0)
        gn.addWidget(self.ndwi_out_dir, 6, 1)
        gn.addWidget(btn_no, 6, 2)
        gn.addWidget(btn_ndwi_run, 7, 0, 1, 3)
        lay.addWidget(g_ndwi)

        # 2B. Koreksi Kolom Perairan
        g_wcc = QGroupBox("B. Koreksi Kolom Perairan")
        gw = QGridLayout(g_wcc)
        self.wcc_band_dir = QLineEdit()
        btn_wr = QPushButton("Folder Band...")
        btn_wr.clicked.connect(lambda: self._pick_folder(self.wcc_band_dir))

        self.wcc_checks = {
            "dos": QCheckBox("DOS (Dark Object Subtraction)"),
            "deglint": QCheckBox("Deglint (Sun Glint Removal)"),
            "dii": QCheckBox("Lyzenga DII (Depth-Invariant Index)"),
            "jupp": QCheckBox("Jupp / Maritorena Attenuation"),
        }
        self.wcc_checks["dos"].setChecked(True)
        self.wcc_checks["deglint"].setChecked(True)
        self.wcc_checks["dii"].setChecked(True)

        self.wcc_out_dir = QLineEdit()
        btn_wo = QPushButton("Folder...")
        btn_wo.clicked.connect(lambda: self._pick_folder(self.wcc_out_dir))
        btn_wcc_run = QPushButton("RUN")
        btn_wcc_run.clicked.connect(self._on_run_wcc)

        gw.addWidget(QLabel("Folder Single Band:"), 0, 0)
        gw.addWidget(self.wcc_band_dir, 0, 1)
        gw.addWidget(btn_wr, 0, 2)
        gw.addWidget(self.wcc_checks["dos"], 1, 0)
        gw.addWidget(self.wcc_checks["deglint"], 1, 1)
        gw.addWidget(self.wcc_checks["dii"], 2, 0)
        gw.addWidget(self.wcc_checks["jupp"], 2, 1)
        gw.addWidget(QLabel("Folder Output:"), 3, 0)
        gw.addWidget(self.wcc_out_dir, 3, 1)
        gw.addWidget(btn_wo, 3, 2)
        gw.addWidget(btn_wcc_run, 4, 0, 1, 3)
        lay.addWidget(g_wcc)

        # 2C. Klasifikasi ML
        g_ml = QGroupBox("Object Classification (Machine Learning)")
        gm = QGridLayout(g_ml)
        self.ml_raster = QLineEdit()
        btn_mr = QPushButton("Citra RGB WCC...")
        btn_mr.clicked.connect(
            lambda: self._pick_file(
                self.ml_raster,
                "GeoTIFF (*.tif *.tiff)"))

        self.ml_points_layer = QgsMapLayerComboBox()
        self.ml_points_layer.setFilters(FILTER_VECTOR)
        btn_mp = QPushButton("Load Data...")
        btn_mp.clicked.connect(
            lambda: self._load_vector_layer(
                self.ml_points_layer))
        self.ml_field = QLineEdit("CLASS_NAME")

        self.ml_aoi_layer = QgsMapLayerComboBox()
        self.ml_aoi_layer.setFilters(FILTER_VECTOR)
        btn_ma = QPushButton("Load Data...")
        btn_ma.clicked.connect(
            lambda: self._load_vector_layer(
                self.ml_aoi_layer))

        method_names = [
            "Random Forest",
            "Support Vector Machine (SVM)",
            "XGBoost",
            "K-Nearest Neighbors (KNN)",
            "Decision Tree",
            "Gaussian Naive Bayes",
            "Random Sampling (Stratified RF)",
        ]
        self.ml_method_checks = {}
        method_grid = QGridLayout()
        for idx, name in enumerate(method_names):
            cb = QCheckBox(name)
            if name == "Random Forest":
                cb.setChecked(True)
            self.ml_method_checks[name] = cb
            method_grid.addWidget(cb, idx // 2, idx % 2)

        self.ml_out_dir = QLineEdit()
        btn_mo = QPushButton("Folder...")
        btn_mo.clicked.connect(lambda: self._pick_folder(self.ml_out_dir))
        btn_ml_run = QPushButton("RUN")
        btn_ml_run.clicked.connect(self._on_run_ml)

        gm.addWidget(QLabel("Citra RGB Terkoreksi:"), 0, 0)
        gm.addWidget(self.ml_raster, 0, 1)
        gm.addWidget(btn_mr, 0, 2)
        gm.addWidget(QLabel("Point Training:"), 1, 0)
        gm.addWidget(self.ml_points_layer, 1, 1)
        gm.addWidget(btn_mp, 1, 2)
        gm.addWidget(QLabel("Kolom Kelas:"), 2, 0)
        gm.addWidget(self.ml_field, 2, 1)
        gm.addWidget(QLabel("Polygon Bentik:"), 3, 0)
        gm.addWidget(self.ml_aoi_layer, 3, 1)
        gm.addWidget(btn_ma, 3, 2)
        gm.addWidget(QLabel("Metode ML (ceklist):"), 4, 0)
        gm.addLayout(method_grid, 4, 1, 1, 2)
        gm.addWidget(QLabel("Folder Output:"), 5, 0)
        gm.addWidget(self.ml_out_dir, 5, 1)
        gm.addWidget(btn_mo, 5, 2)
        gm.addWidget(btn_ml_run, 6, 0, 1, 3)
        lay.addWidget(g_ml)
        lay.addStretch()
        return w

    def _on_run_ndwi_mask(self):
        band_dir = self.ndwi_band_dir.text().strip()
        out_dir = self.ndwi_out_dir.text().strip()
        if not band_dir or not out_dir:
            notify_user(
                self.iface,
                "Peringatan",
                "Lengkapi folder single band dan folder output.",
                level="warning")
            return

        def _done(shp_path):
            layer = load_vector_to_qgis(shp_path, "Wilayah_Perairan_Bentik")
            if layer is None:
                geojson_path = os.path.splitext(shp_path)[0] + ".geojson"
                layer = load_vector_to_qgis(
                    geojson_path, "Wilayah_Perairan_Bentik")
                if layer is not None:
                    shp_path = geojson_path
            load_raster_to_qgis(
                os.path.join(
                    out_dir,
                    "M_laut_dangkal.tif"),
                "M_laut_dangkal")
            if layer is None:
                notify_user(
                    self.iface,
                    "Peringatan",
                    f"File dibuat tapi gagal dimuat di QGIS. "
                    f"Muat manual dari:\n{shp_path}",
                    level="warning",
                )
                return
            self.ml_aoi_layer.setLayer(layer)
            notify_user(
                self.iface,
                "Selesai",
                f"Wilayah laut dangkal dibuat:\n{shp_path}")

        self._run_async(
            benthic_processor.delineate_shallow_water_ndwi,
            _done,
            band_dir,
            out_dir,
            self.ndwi_t1.value(),
            self.ndwi_t2.value(),
            self.ndwi_maxdist.value(),
            self.ndwi_land_nir.value(),
            self.ndwi_min_patch_ha.value(),
        )

    def _on_run_wcc(self):
        out_dir = self.wcc_out_dir.text().strip()
        methods = [k for k, cb in self.wcc_checks.items() if cb.isChecked()]
        if not out_dir or not self.wcc_band_dir.text().strip():
            notify_user(
                self.iface,
                "Peringatan",
                "Lengkapi folder single band dan folder output.",
                level="warning")
            return

        def _done(res):
            rgb_path, _ = res
            load_raster_to_qgis(rgb_path, "WCC_Composite_RGB")
            self.ml_raster.setText(rgb_path)
            notify_user(
                self.iface,
                "Selesai",
                f"Koreksi kolom perairan selesai:\n{rgb_path}")

        self._run_async(
            benthic_processor.water_column_correction,
            _done,
            self.wcc_band_dir.text().strip(),
            out_dir,
            methods,
        )

    def _on_run_ml(self):
        out_dir = self.ml_out_dir.text().strip()
        points_path = self._vector_source(self.ml_points_layer)
        aoi_path = self._vector_source(self.ml_aoi_layer)
        methods = [
            name for name,
            cb in self.ml_method_checks.items() if cb.isChecked()]
        if not out_dir or not self.ml_raster.text().strip() or not points_path:
            notify_user(
                self.iface,
                "Peringatan",
                "Lengkapi citra RGB, point training, dan folder output.",
                level="warning")
            return
        if not methods:
            notify_user(
                self.iface,
                "Peringatan",
                "Centang minimal satu metode ML.",
                level="warning")
            return

        def _task(log_cb=None):
            results = []
            for method in methods:
                if log_cb:
                    log_cb(f"Menjalankan klasifikasi: {method} ...")
                result = benthic_processor.classify_benthic_ml(
                    self.ml_raster.text().strip(),
                    points_path,
                    self.ml_field.text().strip() or "CLASS_NAME",
                    aoi_path,
                    method,
                    out_dir,
                    log_cb=log_cb,
                )
                results.append(result)
            return results

        def _done(results):
            import rasterio
            import numpy as np
            lines = []
            for out_tif, oa, kappa in results:
                with rasterio.open(out_tif) as src:
                    vals = np.unique(src.read(1))
                palette = (
                    benthic_processor.ACA_V2_CLASSES
                    if np.any(np.isin(vals, [11, 12, 13, 14, 15, 18]))
                    else benthic_processor.ACA_CLASSES
                )
                load_raster_to_qgis(
                    out_tif,
                    os.path.basename(out_tif),
                    paletted_items=palette)
                self._set_raster_layer(
                    self.sg_class_layer, out_tif, os.path.basename(out_tif))
                base = os.path.basename(out_tif)
                oa_pct = oa * 100.0
                lines.append(
                    f"{base} | OA: {oa_pct:.2f}% | "
                    f"Kappa: {kappa:.3f}"
                )
            notify_user(self.iface, "Klasifikasi Selesai", "\n".join(lines))

        self._run_async(_task, _done)

    # =========================================================================
    # TAB 3: KARBON SEAGRASS
    # =========================================================================
    def _build_tab3(self):
        w = QWidget()
        lay = QVBoxLayout(w)

        # 3A. Kerapatan Seagrass
        g_den = QGroupBox("Seagrass Density (SDen)")
        gd = QGridLayout(g_den)
        self.sg_raster_layer = QgsMapLayerComboBox()
        self.sg_raster_layer.setFilters(FILTER_RASTER)
        btn_sr = QPushButton("Load Data...")
        btn_sr.clicked.connect(
            lambda: self._load_raster_layer(
                self.sg_raster_layer))
        self.sg_class_layer = QgsMapLayerComboBox()
        self.sg_class_layer.setFilters(FILTER_RASTER)
        btn_sc = QPushButton("Load Data...")
        btn_sc.clicked.connect(
            lambda: self._load_raster_layer(
                self.sg_class_layer))

        self.sg_idx_checks = {
            "NDAVI": QCheckBox("NDAVI: (NIR-B)/(NIR+B)"),
            "WAVI": QCheckBox("WAVI: (1+0.5)*(NIR-B)/(NIR+B+0.5)"),
            "kNDAVI": QCheckBox("kNDAVI: tanh(((NIR-B)/(2*0.24))^2)"),
            "SSI-2": QCheckBox("SSI-2: (G-R)/R"),
            "DII_BG": QCheckBox("DII_BG: log(B) - k*log(G)"),
        }
        self.sg_idx_checks["NDAVI"].setChecked(True)

        self.sg_out_dir = QLineEdit()
        btn_so = QPushButton("Folder...")
        btn_so.clicked.connect(lambda: self._pick_folder(self.sg_out_dir))
        btn_sg_run = QPushButton("RUN")
        btn_sg_run.clicked.connect(self._on_run_density)

        gd.addWidget(QLabel("Citra Input (RGBN):"), 0, 0)
        gd.addWidget(self.sg_raster_layer, 0, 1)
        gd.addWidget(btn_sr, 0, 2)
        gd.addWidget(QLabel("Seagrass Images:"), 1, 0)
        gd.addWidget(self.sg_class_layer, 1, 1)
        gd.addWidget(btn_sc, 1, 2)
        gd.addWidget(self.sg_idx_checks["NDAVI"], 2, 0)
        gd.addWidget(self.sg_idx_checks["WAVI"], 2, 1)
        gd.addWidget(self.sg_idx_checks["kNDAVI"], 3, 0)
        gd.addWidget(self.sg_idx_checks["SSI-2"], 3, 1)
        gd.addWidget(self.sg_idx_checks["DII_BG"], 4, 0)
        gd.addWidget(QLabel("Folder Output:"), 5, 0)
        gd.addWidget(self.sg_out_dir, 5, 1)
        gd.addWidget(btn_so, 5, 2)
        gd.addWidget(btn_sg_run, 6, 0, 1, 3)
        lay.addWidget(g_den)

        # 3B. AGB, BGB, TCS
        g_carb = QGroupBox("Carbon Anaysis - Seagrass")
        gc = QGridLayout(g_carb)
        self.carb_cover_layer = QgsMapLayerComboBox()
        self.carb_cover_layer.setFilters(FILTER_RASTER)
        btn_cc = QPushButton("Load Data...")
        btn_cc.clicked.connect(
            lambda: self._load_raster_layer(
                self.carb_cover_layer))

        self.carb_alg_checks = {
            "Kepmen KP No. 90/2025": QCheckBox(
                "Kepmen KP No. 90/2025 (Default)"
            ),
            "Empiris Linear (Fourqurean 2012)": QCheckBox(
                "Empiris Linear (Fourqurean 2012)"
            ),
            "Allometrik Eksponensial": QCheckBox("Allometrik Eksponensial"),
        }
        self.carb_alg_checks["Kepmen KP No. 90/2025"].setChecked(True)

        self.species_checks = {}
        sp_grid = QGridLayout()
        for i, sp in enumerate(seagrass_carbon.SPECIES_CARBON_FACTORS.keys()):
            cb = QCheckBox(sp)
            if sp in ("Enhalus acoroides", "Thalassia hemprichii"):
                cb.setChecked(True)
            self.species_checks[sp] = cb
            sp_grid.addWidget(cb, i // 2, i % 2)

        self.carb_out_dir = QLineEdit()
        btn_co = QPushButton("Folder...")
        btn_co.clicked.connect(lambda: self._pick_folder(self.carb_out_dir))
        btn_carb_run = QPushButton("RUN")
        btn_carb_run.clicked.connect(self._on_run_carbon)

        gc.addWidget(QLabel("Raster Cover (%):"), 0, 0)
        gc.addWidget(self.carb_cover_layer, 0, 1)
        gc.addWidget(btn_cc, 0, 2)
        gc.addWidget(QLabel("Algoritma:"), 1, 0)
        gc.addWidget(self.carb_alg_checks["Kepmen KP No. 90/2025"], 1, 1)
        gc.addWidget(
            self.carb_alg_checks["Empiris Linear (Fourqurean 2012)"], 2, 1)
        gc.addWidget(self.carb_alg_checks["Allometrik Eksponensial"], 3, 1)
        gc.addWidget(QLabel("Spesies Lamun:"), 4, 0)
        gc.addLayout(sp_grid, 4, 1, 1, 2)
        gc.addWidget(QLabel("Folder Output:"), 5, 0)
        gc.addWidget(self.carb_out_dir, 5, 1)
        gc.addWidget(btn_co, 5, 2)
        gc.addWidget(btn_carb_run, 6, 0, 1, 3)
        lay.addWidget(g_carb)
        lay.addStretch()
        return w

    def _on_run_density(self):
        out_dir = self.sg_out_dir.text().strip()
        raster_path = self._raster_source(self.sg_raster_layer)
        seagrass_path = self._raster_source(self.sg_class_layer)
        methods = [k for k, cb in self.sg_idx_checks.items() if cb.isChecked()]
        if not out_dir or not raster_path:
            notify_user(
                self.iface,
                "Peringatan",
                "Lengkapi citra input dan folder output.",
                level="warning")
            return

        def _done(results):
            summary = []
            for r in results:
                load_raster_to_qgis(
                    r["class_tif"],
                    f"Kerapatan_{r['method']}",
                    paletted_items=seagrass_carbon.SEAGRASS_DENSITY_CLASSES,
                )
                self._set_raster_layer(
                    self.carb_cover_layer,
                    r["cover_tif"],
                    os.path.basename(
                        r["cover_tif"]))
                tot_ha = sum(row[4] for row in r["areas"])
                csv_name = os.path.basename(r["csv_path"])
                summary.append(
                    f"{r['method']}: Total {tot_ha:.2f} ha "
                    f"(CSV: {csv_name})"
                )
            notify_user(
                self.iface,
                "Kerapatan Lamun Selesai",
                "\n".join(summary))

        self._run_async(
            seagrass_carbon.compute_seagrass_density,
            _done,
            raster_path,
            methods,
            out_dir,
            seagrass_image_path=seagrass_path or None,
        )

    def _on_run_carbon(self):
        out_dir = self.carb_out_dir.text().strip()
        cover_path = self._raster_source(self.carb_cover_layer)
        algs = [k for k, cb in self.carb_alg_checks.items() if cb.isChecked()]
        species = [k for k, cb in self.species_checks.items()
                   if cb.isChecked()]
        if not out_dir or not cover_path:
            notify_user(
                self.iface,
                "Peringatan",
                "Lengkapi raster cover (%) dan folder output.",
                level="warning")
            return

        def _done(outputs):
            lines = []
            for o in outputs:
                load_raster_to_qgis(
                    o["agb_tif"],
                    os.path.splitext(os.path.basename(o["agb_tif"]))[0],
                    gradient_stops=seagrass_carbon.BIOMASS_GRADIENT_STOPS,
                )
                load_raster_to_qgis(
                    o["bgb_tif"],
                    os.path.splitext(os.path.basename(o["bgb_tif"]))[0],
                    gradient_stops=seagrass_carbon.BIOMASS_GRADIENT_STOPS,
                )
                load_raster_to_qgis(
                    o["tcs_tif"],
                    os.path.splitext(os.path.basename(o["tcs_tif"]))[0],
                    gradient_stops=seagrass_carbon.CARBON_GRADIENT_STOPS,
                )
                lines.append(
                    f"{o['algorithm']}: Mean TCS = "
                    f"{o['mean_tcs_ha']:.2f} ton C/ha | "
                    f"Total = {o['total_tcs_ton']:.2f} ton C"
                )
            notify_user(
                self.iface,
                "Analisis Karbon Selesai",
                "\n".join(lines))

        self._run_async(
            seagrass_carbon.compute_biomass_and_carbon,
            _done,
            cover_path,
            algs,
            species,
            out_dir,
        )
