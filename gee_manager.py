# -*- coding: utf-8 -*-
import os
import json
import subprocess  # nosec B404
import sys
import requests
import geopandas as gpd
from shapely.geometry import Point
import numpy as np
import rasterio


def check_ee_available():
    try:
        import ee  # noqa: F401
        return True, None
    except ImportError as exc:
        return False, str(exc)


def install_earthengine_api(log_cb=None):
    if log_cb:
        log_cb("Menginstal earthengine-api ke Python QGIS...")
    py_exe = os.path.join(sys.prefix, "python.exe")
    if not os.path.isfile(py_exe):
        py_exe = os.path.join(os.path.dirname(sys.executable), "python3.exe")
    if not os.path.isfile(py_exe):
        py_exe = "python"
    proc = subprocess.run(  # nosec B603
        [py_exe, "-m", "pip", "install", "earthengine-api"],
        capture_output=True,
        text=True,
        check=False,
    )
    if proc.returncode != 0:
        raise RuntimeError(f"Gagal install earthengine-api:\n{proc.stderr}")
    return True


def login_gee(
        username,
        password_or_key,
        project_id="",
        auth_mode="oauth",
        log_cb=None):
    ok, _ = check_ee_available()
    if not ok:
        install_earthengine_api(log_cb=log_cb)

    import ee

    if not username or not username.strip():
        raise ValueError("Username / Email GEE harus diisi.")

    if auth_mode == "service_account":
        if not password_or_key or not os.path.isfile(password_or_key):
            raise ValueError("Pilih file JSON Service Account Key yang valid.")
        creds = ee.ServiceAccountCredentials(username.strip(), password_or_key)
        if project_id.strip():
            ee.Initialize(credentials=creds, project=project_id.strip())
        else:
            ee.Initialize(credentials=creds)
        return f"Login GEE Service Account berhasil ({username.strip()})."

    # OAuth2 / Token mode
    try:
        if project_id.strip():
            ee.Initialize(project=project_id.strip())
        else:
            ee.Initialize()
        user = username.strip()
        return f"Login GEE berhasil menggunakan kredensial tersimpan ({user})."
    except Exception:
        if log_cb:
            log_cb(
                "Membuka autentikasi OAuth2 Google Earth Engine "
                "di browser..."
            )
        ee.Authenticate()
        if project_id.strip():
            ee.Initialize(project=project_id.strip())
        else:
            ee.Initialize()
        return f"Login GEE OAuth2 berhasil ({username.strip()})."


def _mask_s2_clouds(image):
    qa = image.select("QA60")
    cloud_bit = 1 << 10
    cirrus_bit = 1 << 11
    mask = qa.bitwiseAnd(cloud_bit).eq(0).And(qa.bitwiseAnd(cirrus_bit).eq(0))
    return image.updateMask(mask).divide(10000)


def _download_ee_image_tiled(ee_img, bbox_wgs84, scale, out_tif, log_cb=None):
    import ee
    from rasterio.merge import merge as rio_merge

    region = ee.Geometry.Rectangle(bbox_wgs84)

    def _download_single(geom_rect, path):
        url = ee_img.getDownloadURL({
            "scale": scale,
            "region": geom_rect,
            "format": "GEO_TIFF",
        })
        last_err = None
        for attempt in range(1, 4):
            try:
                resp = requests.get(url, timeout=600)
                resp.raise_for_status()
                with open(path, "wb") as f:
                    f.write(resp.content)
                return
            except (
                requests.exceptions.Timeout,
                requests.exceptions.ConnectionError,
            ) as net_err:
                last_err = net_err
                if log_cb:
                    log_cb(
                        f"Timeout/koneksi terputus (percobaan {attempt}/3), "
                        "mencoba ulang..."
                    )
        raise last_err

    try:
        _download_single(region, out_tif)
    except Exception as exc:
        if "Total request size" not in str(exc):
            raise
        if log_cb:
            name = os.path.basename(out_tif)
            log_cb(
                f"Ukuran {name} > 50 MB, "
                "membagi AOI menjadi beberapa tile..."
            )
        minx, miny, maxx, maxy = bbox_wgs84
        n_grid = 2
        while True:
            tile_paths = []
            dx = (maxx - minx) / n_grid
            dy = (maxy - miny) / n_grid
            too_big = False
            for ix in range(n_grid):
                for iy in range(n_grid):
                    t_bbox = [minx + ix * dx, miny + iy * dy,
                              minx + (ix + 1) * dx, miny + (iy + 1) * dy]
                    t_geom = ee.Geometry.Rectangle(t_bbox)
                    t_name = os.path.basename(out_tif)
                    t_path = os.path.join(
                        os.path.dirname(out_tif),
                        f"_tmp_{ix}_{iy}_{t_name}",
                    )
                    try:
                        _download_single(t_geom, t_path)
                        tile_paths.append(t_path)
                    except Exception as t_exc:
                        if "Total request size" in str(t_exc):
                            too_big = True
                            break
                        raise
                if too_big:
                    break
            if not too_big:
                srcs = [rasterio.open(p) for p in tile_paths]
                mosaic, out_trans = rio_merge(srcs)
                out_meta = srcs[0].meta.copy()
                out_meta.update({
                    "height": mosaic.shape[1],
                    "width": mosaic.shape[2],
                    "transform": out_trans,
                })
                for s in srcs:
                    s.close()
                with rasterio.open(out_tif, "w", **out_meta) as dst:
                    dst.write(mosaic)
                for p in tile_paths:
                    if os.path.exists(p):
                        os.remove(p)
                break
            for p in tile_paths:
                if os.path.exists(p):
                    os.remove(p)
            n_grid += 1
            if n_grid > 8:
                raise RuntimeError("AOI terlalu besar untuk diunduh langsung.")


def download_sentinel2_composite(
    bbox_wgs84,
    start_date,
    end_date,
    bands,
    output_folder,
    cloud_pct=15,
    scale=10,
    make_rgb=False,
    make_rgbn=False,
    log_cb=None,
):
    import ee

    os.makedirs(output_folder, exist_ok=True)
    region = ee.Geometry.Rectangle(bbox_wgs84)

    if log_cb:
        log_cb(
            f"Mengambil koleksi Sentinel-2 ({start_date} s/d {end_date})...")

    col = (
        ee.ImageCollection("COPERNICUS/S2_SR_HARMONIZED")
        .filterBounds(region)
        .filterDate(start_date, end_date)
        .filter(ee.Filter.lt("CLOUDY_PIXEL_PERCENTAGE", cloud_pct))
        .map(_mask_s2_clouds)
    )

    count = col.size().getInfo()
    if count == 0:
        raise RuntimeError(
            "Tidak ada citra Sentinel-2 bebas awan "
            "pada periode dan AOI tersebut."
        )

    if log_cb:
        log_cb(f"Ditemukan {count} scene. Membuat median composite...")

    median_img = col.median().clip(region).toFloat()
    saved_files = []

    needed_bands = list(bands)
    if make_rgb:
        for b in ["B4", "B3", "B2"]:
            if b not in needed_bands:
                needed_bands.append(b)
    if make_rgbn:
        for b in ["B4", "B3", "B2", "B8"]:
            if b not in needed_bands:
                needed_bands.append(b)

    if not needed_bands:
        raise ValueError("Pilih minimal satu band atau komposit RGB/RGBN.")

    tmp_all = os.path.join(
        output_folder,
        f"_tmp_S2_{start_date}_{end_date}_all.tif")
    if log_cb:
        band_list = ", ".join(needed_bands)
        log_cb(f"Mengunduh 1 paket citra Sentinel-2 ({band_list})...")
    _download_ee_image_tiled(
        median_img.select(needed_bands),
        bbox_wgs84,
        scale,
        tmp_all,
        log_cb=log_cb)

    if log_cb:
        log_cb("Memecah citra menjadi single-band & komposit...")
    with rasterio.open(tmp_all) as src:
        band_data = {b: src.read(i + 1) for i, b in enumerate(needed_bands)}
        base_meta = src.meta.copy()

    for b in bands:
        out_b = os.path.join(
            output_folder,
            f"S2_{start_date}_{end_date}_{b.lower()}.tif",
        )
        m = base_meta.copy()
        m.update({"count": 1})
        with rasterio.open(out_b, "w", **m) as dst:
            dst.write(band_data[b], 1)
        saved_files.append(out_b)

    if make_rgb:
        out_rgb = os.path.join(
            output_folder,
            f"S2_RGB_{start_date}_{end_date}.tif")
        m = base_meta.copy()
        m.update({"count": 3})
        with rasterio.open(out_rgb, "w", **m) as dst:
            for idx, b in enumerate(["B4", "B3", "B2"], start=1):
                dst.write(band_data[b], idx)
        saved_files.append(out_rgb)

    if make_rgbn:
        out_rgbn = os.path.join(output_folder,
                                f"S2_RGBN_{start_date}_{end_date}.tif")
        m = base_meta.copy()
        m.update({"count": 4})
        with rasterio.open(out_rgbn, "w", **m) as dst:
            for idx, b in enumerate(["B4", "B3", "B2", "B8"], start=1):
                dst.write(band_data[b], idx)
        saved_files.append(out_rgbn)

    if os.path.exists(tmp_all):
        os.remove(tmp_all)

    return saved_files


ACA_BENTHIC_NAMES = {
    11: "Sand",
    12: "Rubble",
    13: "Rock",
    14: "Seagrass",
    15: "Coral/Algae",
    18: "Microalgal Mats",
}


def download_benthic_asset_gee(
        asset_id,
        bbox_wgs84,
        output_folder,
        log_cb=None):
    import ee

    os.makedirs(output_folder, exist_ok=True)
    region = ee.Geometry.Rectangle(bbox_wgs84)

    is_aca_dataset = "ACA/reef_habitat" in asset_id
    target = "ACA/reef_habitat/v2_0" if is_aca_dataset else asset_id

    if log_cb:
        log_cb(f"Mengunduh data habitat bentik: {target}...")

    if is_aca_dataset:
        aca_image = ee.Image(target).select(
            "benthic").selfMask().clip(region).toUint8()
        tif_path = os.path.join(output_folder, "ACA_benthic_v2_0.tif")
        _download_ee_image_tiled(
            aca_image,
            bbox_wgs84,
            5,
            tif_path,
            log_cb=log_cb)
        return tif_path

    fc = ee.FeatureCollection(target).filterBounds(region)
    geojson_dict = fc.getInfo()
    out_path = os.path.join(output_folder, "benthic_habitat_asset.geojson")
    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(geojson_dict, f)
    return out_path


def generate_random_points_per_class(
    source_path,
    class_field,
    points_per_class,
    output_folder,
    aoi_bbox_wgs84=None,
    seed=42,
    log_cb=None,
):
    os.makedirs(output_folder, exist_ok=True)
    np_rng = np.random.default_rng(seed)

    ext = os.path.splitext(source_path)[1].lower()
    records = []

    if ext in (".tif", ".tiff"):
        if log_cb:
            log_cb(
                "Membaca raster habitat bentik "
                "untuk random point sampling..."
            )
        with rasterio.open(source_path) as src:
            arr = src.read(1)
            nodata = src.nodata
            transform = src.transform
            crs = src.crs
            unique_vals = [v for v in np.unique(
                arr) if v != nodata and not np.isnan(v) and int(v) != 0]
            for cls_val in unique_vals:
                rows, cols = np.where(arr == cls_val)
                if len(rows) == 0:
                    continue
                n_pick = min(points_per_class, len(rows))
                idx = np_rng.choice(len(rows), size=n_pick, replace=False)
                cls_int = int(cls_val) if float(
                    cls_val).is_integer() else float(cls_val)
                cls_name = ACA_BENTHIC_NAMES.get(int(cls_val), str(cls_int))
                for i in idx:
                    x, y = rasterio.transform.xy(transform, rows[i], cols[i])
                    records.append({
                        class_field: cls_int,
                        "CLASS_NAME": cls_name,
                        "geometry": Point(x, y),
                    })
        gdf = gpd.GeoDataFrame(records, crs=crs)
    else:
        if log_cb:
            log_cb(
                "Membaca vektor habitat bentik "
                "untuk random point sampling..."
            )
        gdf_poly = gpd.read_file(source_path)
        if class_field not in gdf_poly.columns:
            raise ValueError(
                f"Kolom kelas '{class_field}' tidak ditemukan pada layer."
            )
        for cls_val, group in gdf_poly.groupby(class_field):
            geom_union = group.geometry.unary_union
            minx, miny, maxx, maxy = geom_union.bounds
            picked = 0
            attempts = 0
            max_attempts = points_per_class * 50
            while picked < points_per_class and attempts < max_attempts:
                attempts += 1
                px = float(np_rng.uniform(minx, maxx))
                py = float(np_rng.uniform(miny, maxy))
                pt = Point(px, py)
                if geom_union.contains(pt):
                    records.append({class_field: cls_val, "geometry": pt})
                    picked += 1
        gdf = gpd.GeoDataFrame(records, crs=gdf_poly.crs)

    if gdf.empty:
        raise RuntimeError("Tidak ada titik sampling yang berhasil dibuat.")

    if aoi_bbox_wgs84 is not None:
        from shapely.geometry import box as shapely_box
        aoi_box = gpd.GeoDataFrame(
            geometry=[
                shapely_box(
                    *aoi_bbox_wgs84)],
            crs="EPSG:4326").to_crs(
                gdf.crs)
        gdf = gpd.clip(gdf, aoi_box)
        if gdf.empty:
            raise RuntimeError(
                "Tidak ada titik sampling di dalam wilayah AOI.")

    out_geojson = os.path.join(output_folder, "random_sampling_points.geojson")
    gdf.to_file(out_geojson, driver="GeoJSON")
    if log_cb:
        log_cb(f"Berhasil membuat {len(gdf)} titik sampling -> {out_geojson}")
    return out_geojson
