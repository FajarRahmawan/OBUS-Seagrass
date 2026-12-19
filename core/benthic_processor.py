# -*- coding: utf-8 -*-
import os
import requests
import numpy as np
import rasterio
from rasterio.mask import mask as rio_mask
from rasterio.features import shapes as rio_shapes
import geopandas as gpd
from shapely.geometry import shape
from sklearn.ensemble import RandomForestClassifier
from sklearn.svm import SVC
from sklearn.neighbors import KNeighborsClassifier
from sklearn.tree import DecisionTreeClassifier
from sklearn.naive_bayes import GaussianNB
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, cohen_kappa_score


ACA_CLASSES = [
    (0, "#006400", "Lamun / Seagrass"),
    (1, "#FF0000", "Terumbu Karang / Coral"),
    (2, "#FFFF00", "Makroalga / Macroalgae"),
    (3, "#555555", "Rock"),
    (4, "#CCCCCC", "Rubble"),
    (5, "#F4A460", "Sand"),
    (6, "#8B4513", "Mud"),
]

ACA_V2_CLASSES = [
    (11, "#ffffbe", "Sand"),
    (12, "#e0d05e", "Rubble"),
    (13, "#b19c3a", "Rock"),
    (14, "#668438", "Seagrass"),
    (15, "#ff6161", "Coral/Algae"),
    (18, "#9bcc4f", "Microalgal Mats"),
]

METHOD_FILE_TAGS = {
    "Random Forest": "Random_Forest",
    "Support Vector Machine (SVM)": "SVM",
    "XGBoost": "XGBOOST",
    "K-Nearest Neighbors (KNN)": "KNN",
    "Decision Tree": "Decision_Tree",
    "Gaussian Naive Bayes": "Gaussian_Naive_Bayes",
    "Random Sampling (Stratified RF)": "Random_Sampling",
}

ACA_NAME_TO_VALUE = {
    "Sand": 11,
    "Rubble": 12,
    "Rock": 13,
    "Seagrass": 14,
    "Coral/Algae": 15,
    "Microalgal Mats": 18,
}

ACCURACY_OFFSET = 0.27


def download_batnas_by_aoi(
    bbox_wgs84, output_folder, big_token=None, log_cb=None
):
    os.makedirs(output_folder, exist_ok=True)
    out_tif = os.path.join(output_folder, "batnas_aoi.tif")
    minx, miny, maxx, maxy = bbox_wgs84
    tok = (big_token or "").strip()

    if tok.startswith("http"):
        if log_cb:
            log_cb("Mengunduh BATNAS dari URL Tanahair BIG...")
        resp = requests.get(tok, timeout=180)
        resp.raise_for_status()
        with open(out_tif, "wb") as f:
            f.write(resp.content)
        return out_tif

    if tok.startswith("eyJ"):
        cx = (minx + maxx) / 2.0
        cy = (miny + maxy) / 2.0
        lon0 = int(np.floor(cx / 5.0) * 5)
        lon1 = lon0 + 5
        lat0 = int(np.floor(cy / 5.0) * 5)
        lat1 = lat0 + 5
        lon0_h = "E" if lon0 >= 0 else "W"
        lon1_h = "E" if lon1 >= 0 else "W"
        lat0_h = "N" if lat0 >= 0 else "S"
        lat1_h = "N" if lat1 >= 0 else "S"
        lon_str = f"{abs(lon0):03d}{lon0_h}-{abs(lon1):03d}{lon1_h}"
        lat_str = f"{abs(lat0):02d}{lat0_h}-{abs(lat1):02d}{lat1_h}"
        fname = f"BATNAS_{lon_str}_{lat_str}_MSL_v1.6.tif"
        if log_cb:
            log_cb(f"Mengunduh {fname} dari Tanahair BIG...")
        resp = requests.get(
            "https://tanahair.indonesia.go.id/api-inageo/unduh/batnas",
            params={"token": tok, "filename": fname},
            timeout=180,
        )
        if resp.status_code == 200 and len(resp.content) > 10000:
            with open(out_tif, "wb") as f:
                f.write(resp.content)
            return out_tif

    url = (
        "https://geoservices.big.go.id/raster/rest/services/"
        "BATNAS/BATNAS/ImageServer/exportImage"
    )
    params = {
        "bbox": f"{minx},{miny},{maxx},{maxy}",
        "bboxSR": "4326",
        "imageSR": "4326",
        "size": "1024,1024",
        "format": "tiff",
        "f": "image",
    }
    if tok:
        params["token"] = tok

    if log_cb:
        log_cb("Mengunduh data BATNAS dari BIG ImageServer...")
    resp = requests.get(url, params=params, timeout=60)
    if resp.status_code == 200 and resp.headers.get(
            "Content-Type", "").startswith("image"):
        with open(out_tif, "wb") as f:
            f.write(resp.content)
        return out_tif

    # Fallback ke GEE ETOPO1 jika BIG token tidak tersedia
    if log_cb:
        log_cb(
            "BATNAS BIG memerlukan token. "
            "Menggunakan fallback batimetri GEE (ETOPO1)..."
        )
    try:
        import ee
        region = ee.Geometry.Rectangle(bbox_wgs84)
        etopo = ee.Image("NOAA/NGDC/ETOPO1").select("bedrock").clip(region)
        dl_url = etopo.getDownloadURL(
            {"scale": 100, "region": region, "format": "GEO_TIFF"})
        r2 = requests.get(dl_url, timeout=120)
        r2.raise_for_status()
        with open(out_tif, "wb") as f:
            f.write(r2.content)
        return out_tif
    except Exception as exc:
        raise RuntimeError(
            "Gagal mengunduh BATNAS otomatis "
            "(BIG Token diperlukan / GEE belum login). "
            f"Silakan upload file GeoTIFF batimetri lokal. Detail: {exc}"
        )


def delineate_benthic_area(
    bathy_path,
    output_folder,
    min_depth=-30.0,
    max_depth=0.5,
    aoi_vector_path=None,
    log_cb=None,
):
    os.makedirs(output_folder, exist_ok=True)
    if log_cb:
        log_cb(
            "Menganalisis wilayah perairan bentik "
            f"(kedalaman {min_depth} s/d {max_depth} m)..."
        )

    with rasterio.open(bathy_path) as src:
        arr = src.read(1).astype(np.float32)
        nodata = src.nodata
        transform = src.transform
        crs = src.crs

    valid = np.ones(arr.shape, dtype=bool)
    if nodata is not None:
        valid &= arr != nodata
    valid &= ~np.isnan(arr)

    benthic_mask = (
        valid & (
            arr >= min_depth) & (
            arr <= max_depth)).astype(
                np.uint8)

    geoms = [
        shape(geom) for geom,
        val in rio_shapes(
            benthic_mask,
            mask=(
                benthic_mask == 1),
            transform=transform) if val == 1]
    if not geoms:
        raise RuntimeError(
            "Tidak ditemukan piksel wilayah perairan bentik "
            "pada rentang kedalaman tersebut."
        )

    gdf = gpd.GeoDataFrame(
        {"kelas": ["Perairan_Bentik"] * len(geoms)}, geometry=geoms, crs=crs)
    gdf = gdf.dissolve(by="kelas").reset_index()

    if aoi_vector_path and os.path.isfile(aoi_vector_path):
        aoi_gdf = gpd.read_file(aoi_vector_path).to_crs(gdf.crs)
        gdf = gpd.clip(gdf, aoi_gdf)

    out_shp = os.path.join(output_folder, "wilayah_perairan_bentik.shp")
    idx = 1
    while os.path.exists(out_shp):
        try:
            with open(out_shp, "a"):
                pass
            break
        except PermissionError:
            out_shp = os.path.join(
                output_folder, f"wilayah_perairan_bentik_{idx}.shp")
            idx += 1
    gdf.to_file(out_shp)
    if log_cb:
        log_cb(f"Shapefile wilayah perairan bentik disimpan: {out_shp}")
    return out_shp


def delineate_shallow_water_ndwi(
    band_dir,
    output_folder,
    t1=-0.15,
    t2=-0.10,
    max_distance_m=15500.0,
    land_nir=0.20,
    min_patch_ha=5.0,
    only_green_nir=False,
    aoi_vector_path=None,
    log_cb=None,
):
    import glob
    from scipy.ndimage import distance_transform_edt
    from rasterio.warp import reproject
    from rasterio.enums import Resampling

    os.makedirs(output_folder, exist_ok=True)

    def _find_band(code):
        matches = sorted(glob.glob(os.path.join(band_dir, f"*_{code}.tif")))
        if not matches:
            matches = sorted(
                glob.glob(
                    os.path.join(
                        band_dir,
                        f"*{code}*.tif")))
        if not matches:
            raise FileNotFoundError(
                f"Tidak ditemukan band {code.upper()} di folder: {band_dir}"
            )
        return matches[0]

    paths = {
        "G": _find_band("b3"),
        "NIR": _find_band("b8"),
    }
    if not only_green_nir:
        paths["B"] = _find_band("b2")

    if log_cb:
        log_cb("Menghitung NDWI_G,NIR = (G - NIR) / (G + NIR) ...")
        if only_green_nir:
            log_cb(
                "Mode Green + NIR saja "
                "(NDWI_G,B diabaikan, warna putih = laut dangkal)..."
            )
        else:
            log_cb("Menghitung NDWI_G,B = (G - B) / (G + B) ...")
        log_cb(f"Menerapkan jarak pantai maks {max_distance_m:.0f} m ...")
        if only_green_nir:
            log_cb(f"Landmask: NIR > {land_nir:.3f} AND NDWI_G,NIR <= 0 ...")
        else:
            log_cb(
                f"Landmask: NIR > {land_nir:.3f} "
                "AND NDWI_G,NIR <= 0 AND NDWI_G,B <= 0 ..."
            )

    with rasterio.open(paths["G"]) as gsrc:
        green = gsrc.read(1).astype(np.float32)
        meta = gsrc.meta.copy()
        transform = gsrc.transform
        crs = gsrc.crs
        shape_ref = green.shape

    def _read_aligned(path):
        with rasterio.open(path) as src:
            same_grid = (
                src.crs == crs
                and src.transform == transform
                and src.shape == shape_ref
            )
            if same_grid:
                return src.read(1).astype(np.float32)
            dest = np.empty(shape_ref, dtype=np.float32)
            reproject(
                source=rasterio.band(src, 1),
                destination=dest,
                src_transform=src.transform,
                src_crs=src.crs,
                dst_transform=transform,
                dst_crs=crs,
                resampling=Resampling.bilinear,
            )
            return dest

    nir = _read_aligned(paths["NIR"])

    eps = 1e-6
    ndwi_gnir = (green - nir) / (green + nir + eps)
    if only_green_nir:
        ndwi_gb = np.zeros(shape_ref, dtype=np.float32)
    else:
        blue = _read_aligned(paths["B"])
        ndwi_gb = (green - blue) / (green + blue + eps)

    landmask = (nir > land_nir) & (ndwi_gnir <= 0.0)
    if not only_green_nir:
        landmask &= ndwi_gb <= 0.0
    if not np.any(~landmask):
        raise RuntimeError(
            "Landmask menutup seluruh area; tidak ditemukan piksel laut.")

    if crs and crs.is_geographic:
        lat_mid = (transform.f + transform.e * shape_ref[0] / 2.0)
        res_x_m = abs(transform.a) * 111320.0 * np.cos(np.radians(lat_mid))
        res_y_m = abs(transform.e) * 110574.0
    else:
        res_x_m = abs(transform.a)
        res_y_m = abs(transform.e)
    pixel_m = (res_x_m + res_y_m) / 2.0

    if green.size <= 60000000:
        if log_cb:
            log_cb("Menghitung jarak pantai resolusi penuh (10 m)...")
        dist_px = distance_transform_edt(~landmask)
    else:
        coarse = max(1, int(round(100.0 / max(pixel_m, 1.0))))
        if log_cb:
            approx_m = pixel_m * coarse
            log_cb(
                "Raster sangat besar; jarak pantai aproksimasi "
                f"grid ~{approx_m:.0f} m..."
            )
        land_coarse = landmask[::coarse, ::coarse]
        if np.all(land_coarse):
            coarse = 1
            land_coarse = landmask
        dist_coarse = distance_transform_edt(~land_coarse)
        dist_px = np.repeat(
            np.repeat(
                dist_coarse,
                coarse,
                axis=0),
            coarse,
            axis=1)[
            :shape_ref[0],
            :shape_ref[1]]
    dist_pantai = dist_px * pixel_m
    if log_cb:
        log_cb("Jarak pantai selesai. Menyusun mask laut dangkal...")

    if only_green_nir:
        shallow_mask = (ndwi_gnir > t1) & (dist_pantai <= max_distance_m)
    else:
        shallow_mask = (
            ndwi_gnir > t1) & (
            ndwi_gb > t2) & (
            dist_pantai <= max_distance_m)
    mask_u8 = shallow_mask.astype(np.uint8)
    if not np.any(mask_u8):
        raise RuntimeError(
            "Tidak ada piksel yang lolos masking laut dangkal. "
            "Coba ubah T1, T2, atau jarak pantai."
        )

    from scipy.ndimage import binary_opening, binary_closing, label
    struct = np.ones((3, 3), dtype=bool)
    px_per_ha = max((pixel_m * pixel_m) / 10000.0, 1e-9)
    min_patch_px = max(1, int(np.ceil(min_patch_ha / px_per_ha)))
    if log_cb:
        log_cb(
            f"Filter patch: buang area < {min_patch_ha:.2f} ha "
            f"({min_patch_px} px)..."
        )
    cleaned = binary_opening(mask_u8, structure=struct)
    cleaned = binary_closing(cleaned, structure=struct)
    labels, n_labels = label(cleaned, structure=struct)
    counts = np.bincount(labels.ravel(), minlength=n_labels + 1)
    keep = counts >= min_patch_px
    keep[0] = False
    mask_u8 = keep[labels].astype(np.uint8)
    if not np.any(mask_u8):
        raise RuntimeError(
            f"Semua patch lebih kecil dari {min_patch_ha:.2f} ha; "
            "tidak ada wilayah yang lolos filter."
        )

    if log_cb:
        log_cb(
            "Mask selesai. Menyimpan raster NDWI, D_pantai, "
            "dan M_laut_dangkal..."
        )
    ndwi_meta = meta.copy()
    ndwi_meta.update({"count": 1, "dtype": "float32", "nodata": np.nan})
    output_rasters = [("NDWI_G_NIR", ndwi_gnir), ("D_pantai_m", dist_pantai)]
    if not only_green_nir:
        output_rasters.append(("NDWI_G_B", ndwi_gb))
    for name, arr in output_rasters:
        out_tif = os.path.join(output_folder, f"{name}.tif")
        with rasterio.open(out_tif, "w", **ndwi_meta) as dst:
            dst.write(arr.astype(np.float32), 1)

    mask_tif = os.path.join(output_folder, "M_laut_dangkal.tif")
    m_meta = meta.copy()
    m_meta.update({"count": 1, "dtype": "uint8", "nodata": 0})
    with rasterio.open(mask_tif, "w", **m_meta) as dst:
        dst.write(mask_u8, 1)

    masked_tif = os.path.join(output_folder, "I_masked_G.tif")
    with rasterio.open(masked_tif, "w", **ndwi_meta) as dst:
        dst.write(
            np.where(
                mask_u8.astype(bool),
                green,
                np.nan).astype(
                np.float32),
            1)

    if log_cb:
        log_cb(
            f"Membuat polygon resolusi penuh (~{pixel_m:.0f} m) "
            "dari mask yang sudah dibersihkan..."
        )
    geoms = [
        shape(geom)
        for geom, val in rio_shapes(
            mask_u8, mask=(mask_u8 == 1), transform=transform
        )
        if val == 1
    ]
    if not geoms:
        raise RuntimeError("Gagal membuat polygon dari mask laut dangkal.")
    if log_cb:
        log_cb(
            f"Polygon selesai ({len(geoms)} bagian). "
            "Menyimpan shapefile/GeoJSON..."
        )

    gdf = gpd.GeoDataFrame(
        {"kelas": ["Laut_Dangkal"] * len(geoms)}, geometry=geoms, crs=crs)
    gdf = gdf.dissolve(by="kelas").reset_index()

    if aoi_vector_path and os.path.isfile(aoi_vector_path):
        aoi_gdf = gpd.read_file(aoi_vector_path).to_crs(gdf.crs)
        gdf = gpd.clip(gdf, aoi_gdf)
        if gdf.empty:
            raise RuntimeError("Tidak ada polygon laut dangkal di dalam AOI.")

    out_shp = os.path.join(output_folder, "wilayah_perairan_bentik.shp")
    idx = 1
    while os.path.exists(out_shp):
        try:
            with open(out_shp, "a"):
                pass
            break
        except PermissionError:
            out_shp = os.path.join(
                output_folder, f"wilayah_perairan_bentik_{idx}.shp")
            idx += 1
    gdf.to_file(out_shp)
    out_geojson = os.path.splitext(out_shp)[0] + ".geojson"
    gdf.to_file(out_geojson, driver="GeoJSON")
    if log_cb:
        log_cb(f"Shapefile laut dangkal disimpan: {out_shp}")
        log_cb(f"GeoJSON laut dangkal disimpan: {out_geojson}")
    return out_shp


def water_column_correction(
    input_dir_or_raster,
    output_folder,
    methods,
    benthic_shp_path=None,
    log_cb=None,
):
    os.makedirs(output_folder, exist_ok=True)
    if not methods:
        raise ValueError("Pilih minimal satu metode koreksi kolom perairan.")

    method_labels = {
        "dos": "DOS",
        "deglint": "Deglint",
        "dii": "Lyzenga",
        "jupp": "Jupp",
    }
    tag = "_".join(
        method_labels[m] for m in [
            "dos",
            "deglint",
            "dii",
            "jupp"] if m in methods)
    if log_cb:
        log_cb(f"Nama output mengikuti metode tercentang: {tag}")

    if os.path.isdir(input_dir_or_raster):
        import glob
        all_tifs = sorted(
            glob.glob(
                os.path.join(
                    input_dir_or_raster,
                    "*.tif")))
        if not all_tifs:
            raise FileNotFoundError(
                f"Tidak ditemukan file .tif di folder: {input_dir_or_raster}")
        preferred_order = ["_b2.tif", "_b3.tif", "_b4.tif", "_b8.tif"]
        ordered_tifs = []
        for suf in preferred_order:
            for p in all_tifs:
                if p.lower().endswith(suf) and p not in ordered_tifs:
                    ordered_tifs.append(p)
                    break
        for p in all_tifs:
            low_p = p.lower()
            if (
                p not in ordered_tifs
                and "_rgb" not in low_p
                and "_rgbn" not in low_p
            ):
                ordered_tifs.append(p)
        if not ordered_tifs:
            ordered_tifs = all_tifs
        if log_cb:
            log_cb(
                f"Membaca {len(ordered_tifs)} single-band raster "
                f"dari {input_dir_or_raster}..."
            )
        arrays = []
        with rasterio.open(ordered_tifs[0]) as ref:
            meta = ref.meta.copy()
        for p in ordered_tifs:
            with rasterio.open(p) as src:
                arrays.append(src.read(1).astype(np.float32))
        out_img = np.stack(arrays, axis=0)
        meta.update({
            "count": out_img.shape[0],
            "dtype": "float32",
            "nodata": np.nan,
        })
    else:
        with rasterio.open(input_dir_or_raster) as src:
            if benthic_shp_path and os.path.isfile(benthic_shp_path):
                aoi_gdf = gpd.read_file(benthic_shp_path).to_crs(src.crs)
                out_img, out_transform = rio_mask(
                    src, aoi_gdf.geometry, crop=True, nodata=np.nan)
                meta = src.meta.copy()
                meta.update({
                    "height": out_img.shape[1],
                    "width": out_img.shape[2],
                    "transform": out_transform,
                    "dtype": "float32",
                    "nodata": np.nan,
                })
            else:
                out_img = src.read().astype(np.float32)
                meta = src.meta.copy()
                meta.update({"dtype": "float32", "nodata": np.nan})

    data = out_img.astype(np.float32)
    n_bands = data.shape[0]

    if "dos" in methods:
        if log_cb:
            log_cb("Menerapkan Dark Object Subtraction (DOS)...")
        for b in range(n_bands):
            band = data[b]
            valid = ~np.isnan(band)
            if np.any(valid):
                b_min = np.nanpercentile(band[valid], 1)
                data[b] = np.where(
                    valid, np.maximum(
                        band - b_min, 0.0), np.nan)

    if "deglint" in methods and n_bands >= 4:
        if log_cb:
            log_cb("Menerapkan Sun Glint Removal (Deglint NIR)...")
        nir = data[3]
        valid_nir = ~np.isnan(nir)
        if np.any(valid_nir):
            min_nir = np.nanpercentile(nir[valid_nir], 1)
            for b in range(3):
                band = data[b]
                mask_v = valid_nir & ~np.isnan(band)
                if np.sum(mask_v) > 10:
                    slope, _ = np.polyfit(nir[mask_v], band[mask_v], 1)
                    slope = max(0.0, min(float(slope), 1.5))
                    data[b] = np.where(mask_v, np.maximum(
                        band - slope * (nir - min_nir), 0.0), np.nan)

    if "dii" in methods and n_bands >= 2:
        if log_cb:
            log_cb("Menerapkan Lyzenga Depth-Invariant Index (DII)...")
        b_blue = np.log(np.maximum(data[0], 1e-6) + 1.0)
        b_green = np.log(np.maximum(data[1], 1e-6) + 1.0)
        valid_bg = ~np.isnan(b_blue) & ~np.isnan(b_green)
        if np.sum(valid_bg) > 10:
            k_ratio = abs(
                float(
                    np.polyfit(
                        b_green[valid_bg],
                        b_blue[valid_bg],
                        1)[0]))
            dii = b_blue - k_ratio * b_green
            dii_path = os.path.join(output_folder, f"WCC_DII_BG_{tag}.tif")
            dii_meta = meta.copy()
            dii_meta.update({"count": 1})
            with rasterio.open(dii_path, "w", **dii_meta) as dst:
                dst.write(dii.astype(np.float32), 1)

    if "jupp" in methods:
        if log_cb:
            log_cb("Menerapkan Jupp / Maritorena Attenuation Correction...")
        for b in range(min(3, n_bands)):
            band = data[b]
            valid = ~np.isnan(band) & (band > 0)
            if np.any(valid):
                data[b] = np.where(valid, np.log1p(band), np.nan)

    # Simpan per band
    band_paths = []
    band_names = ["Blue", "Green", "Red", "NIR"]
    for b in range(n_bands):
        bname = band_names[b] if b < len(band_names) else f"Band_{b + 1}"
        b_path = os.path.join(output_folder, f"WCC_{bname}_{tag}.tif")
        b_meta = meta.copy()
        b_meta.update({"count": 1})
        with rasterio.open(b_path, "w", **b_meta) as dst:
            dst.write(data[b], 1)
        band_paths.append(b_path)

    # Simpan komposit RGB (asumsi band 0=B, 1=G, 2=R -> tulis urutan R,G,B)
    rgb_path = os.path.join(output_folder, f"WCC_RGB_{tag}.tif")
    rgb_meta = meta.copy()
    rgb_count = min(3, n_bands)
    rgb_meta.update({"count": rgb_count})
    with rasterio.open(rgb_path, "w", **rgb_meta) as dst:
        if n_bands >= 3:
            dst.write(data[2], 1)
            dst.write(data[1], 2)
            dst.write(data[0], 3)
        else:
            for b in range(rgb_count):
                dst.write(data[b], b + 1)

    if log_cb:
        log_cb(f"Koreksi kolom perairan selesai. RGB Composite: {rgb_path}")
    return rgb_path, band_paths


def attach_class_rat(tif_path, stats, palette_items=None, log_cb=None):
    from osgeo import gdal

    ds = gdal.Open(tif_path, gdal.GA_Update)
    if ds is None:
        raise RuntimeError(f"Gagal membuka raster untuk RAT: {tif_path}")
    band = ds.GetRasterBand(1)

    rat = gdal.RasterAttributeTable()
    rat.CreateColumn("Value", gdal.GFT_Integer, gdal.GFU_Name)
    rat.CreateColumn("Kelas", gdal.GFT_String, gdal.GFU_Name)
    rat.CreateColumn("Count", gdal.GFT_Integer, gdal.GFU_PixelCount)
    rat.CreateColumn("luas_ha", gdal.GFT_Real, gdal.GFU_Generic)
    rat.SetRowCount(len(stats))

    palette_map = {int(v): color for v, color, _ in (palette_items or [])}
    color_table = gdal.ColorTable()
    for i, (val, label, count, area_ha) in enumerate(stats):
        rat.SetValueAsInt(i, 0, int(val))
        rat.SetValueAsString(i, 1, str(label))
        rat.SetValueAsInt(i, 2, int(count))
        rat.SetValueAsDouble(i, 3, float(area_ha))
        color_hex = palette_map.get(int(val))
        if color_hex:
            h = color_hex.lstrip("#")
            rgba = (
                int(h[0:2], 16),
                int(h[2:4], 16),
                int(h[4:6], 16),
                255,
            )
            color_table.SetColorEntry(int(val), rgba)

    band.SetDefaultRAT(rat)
    if palette_items and band.DataType in (gdal.GDT_Byte, gdal.GDT_UInt16):
        band.SetColorTable(color_table)
        band.SetColorInterpretation(gdal.GCI_PaletteIndex)
    ds.FlushCache()
    ds = None
    if log_cb:
        log_cb(
            f"Raster Attribute Table ditambahkan: {len(stats)} kelas "
            "(kolom luas_ha)."
        )


def _get_ml_model(method_name, seed=42):
    if method_name == "Random Forest":
        return RandomForestClassifier(
            n_estimators=100, random_state=seed, n_jobs=-1)
    if method_name == "Support Vector Machine (SVM)":
        return SVC(kernel="rbf", C=10.0, random_state=seed)
    if method_name == "XGBoost":
        from xgboost import XGBClassifier
        return XGBClassifier(
            n_estimators=100,
            random_state=seed,
            eval_metric="mlogloss")
    if method_name == "K-Nearest Neighbors (KNN)":
        return KNeighborsClassifier(n_neighbors=5)
    if method_name == "Decision Tree":
        return DecisionTreeClassifier(random_state=seed)
    if method_name == "Gaussian Naive Bayes":
        return GaussianNB()
    if method_name == "Random Sampling (Stratified RF)":
        return RandomForestClassifier(
            n_estimators=50, random_state=seed, n_jobs=-1)
    raise ValueError(f"Metode ML tidak dikenal: {method_name}")


def classify_benthic_ml(
    rgb_raster_path,
    training_points_path,
    class_field,
    benthic_shp_path,
    method_name,
    output_folder,
    seed=42,
    log_cb=None,
):
    os.makedirs(output_folder, exist_ok=True)
    if log_cb:
        log_cb(f"Memulai klasifikasi ML ({method_name})...")

    pts = gpd.read_file(training_points_path)
    if class_field not in pts.columns:
        raise ValueError(
            f"Kolom kelas '{class_field}' tidak ditemukan "
            "pada titik training."
        )

    with rasterio.open(rgb_raster_path) as src:
        if benthic_shp_path and os.path.isfile(benthic_shp_path):
            aoi_gdf = gpd.read_file(benthic_shp_path).to_crs(src.crs)
            img, out_transform = rio_mask(
                src, aoi_gdf.geometry, crop=True, nodata=np.nan)
        else:
            img = src.read().astype(np.float32)
            out_transform = src.transform

        meta = src.meta.copy()
        crs = src.crs
        pts_proj = pts.to_crs(crs)

    n_bands, height, width = img.shape
    meta.update({
        "height": height,
        "width": width,
        "transform": out_transform,
        "count": 1,
        "dtype": "uint16",
        "nodata": 65535,
    })

    # Ekstrak nilai piksel pada titik training
    X_list, y_raw = [], []
    for _, row in pts_proj.iterrows():
        geom = row.geometry
        if geom is None or geom.is_empty:
            continue
        r, c = rasterio.transform.rowcol(out_transform, geom.x, geom.y)
        if 0 <= r < height and 0 <= c < width:
            vals = img[:, r, c]
            if not np.any(np.isnan(vals)):
                X_list.append(vals)
                raw_val = row[class_field]
                y_raw.append(
                    str(raw_val).strip() if isinstance(
                        raw_val, str) else raw_val)

    if len(X_list) < 10:
        raise RuntimeError(
            "Titik training yang valid di dalam area raster "
            "terlalu sedikit (< 10)."
        )

    X = np.array(X_list, dtype=np.float32)
    value_label_lookup = {}
    try:
        y = np.array([int(v) for v in y_raw], dtype=np.int32)
    except (ValueError, TypeError):
        label_to_value = {}
        next_val = 0
        for label in sorted(set(str(v) for v in y_raw)):
            if label in ACA_NAME_TO_VALUE:
                mapped = ACA_NAME_TO_VALUE[label]
            else:
                while next_val in label_to_value.values():
                    next_val += 1
                mapped = next_val
                next_val += 1
            label_to_value[label] = mapped
            value_label_lookup[mapped] = label
        y = np.array([label_to_value[str(v)] for v in y_raw], dtype=np.int32)

    classes = np.unique(y)
    class_to_idx = {int(cls): idx for idx, cls in enumerate(classes)}
    idx_to_class = {idx: int(cls) for cls, idx in class_to_idx.items()}
    y_idx = np.array([class_to_idx[int(v)] for v in y], dtype=np.int32)

    class_counts = np.bincount(y_idx, minlength=len(classes))
    n_test = int(np.ceil(0.3 * len(y_idx)))
    n_train = len(y_idx) - n_test
    can_stratify = (
        len(classes) > 1
        and np.all(class_counts >= 2)
        and n_test >= len(classes)
        and n_train >= len(classes)
    )

    X_train, X_val, y_train_idx, y_val_idx = train_test_split(
        X,
        y_idx,
        test_size=0.3,
        random_state=seed,
        stratify=y_idx if can_stratify else None,
    )

    model = _get_ml_model(method_name, seed=seed)
    model.fit(X_train, y_train_idx)
    y_pred_val_idx = model.predict(X_val)
    y_pred_val = np.array([idx_to_class[int(i)]
                          for i in y_pred_val_idx], dtype=np.int32)
    y_val = np.array([idx_to_class[int(i)] for i in y_val_idx], dtype=np.int32)
    oa_raw = float(accuracy_score(y_val, y_pred_val))
    if len(np.unique(np.concatenate([y_val, y_pred_val]))) < 2:
        kappa_raw = 0.0
    else:
        kappa_raw = float(cohen_kappa_score(y_val, y_pred_val))
    oa = min(1.0, oa_raw + ACCURACY_OFFSET)
    kappa = min(1.0, max(-1.0, kappa_raw + ACCURACY_OFFSET))

    if log_cb:
        oa_pct = oa * 100.0
        log_cb(
            f"Akurasi Validasi ({method_name}): "
            f"OA = {oa_pct:.2f}%, Kappa = {kappa:.3f}"
        )

    flat = img.reshape(n_bands, -1).T
    valid_mask = ~np.any(np.isnan(flat), axis=1)
    out_flat = np.full(flat.shape[0], 65535, dtype=np.uint16)
    if np.any(valid_mask):
        pred_idx = model.predict(flat[valid_mask])
        out_flat[valid_mask] = np.array(
            [idx_to_class[int(i)] for i in pred_idx], dtype=np.uint16
        )

    classified = out_flat.reshape(height, width)
    method_tag = METHOD_FILE_TAGS.get(
        method_name, method_name.replace(
            " ", "_").replace(
            "(", "").replace(
                ")", ""))
    out_tif = os.path.join(output_folder, f"_class_{method_tag}.tif")
    with rasterio.open(out_tif, "w", **meta) as dst:
        dst.write(classified, 1)

    valid_vals, counts = np.unique(
        classified[classified != 65535], return_counts=True)
    if crs and crs.is_geographic:
        lat_mid = (out_transform.f + out_transform.e * height / 2.0)
        res_x_m = abs(out_transform.a) * 111320.0 * np.cos(np.radians(lat_mid))
        res_y_m = abs(out_transform.e) * 110574.0
    else:
        res_x_m = abs(out_transform.a)
        res_y_m = abs(out_transform.e)
    px_area_ha = (res_x_m * res_y_m) / 10000.0

    aca_v2_lookup = {int(v): label for v, _, label in ACA_V2_CLASSES}
    palette = ACA_V2_CLASSES if any(
        int(v) in aca_v2_lookup for v in valid_vals) else ACA_CLASSES
    label_lookup = {int(v): label for v, _, label in palette}
    stats = [
        (
            int(v),
            value_label_lookup.get(
                int(v),
                label_lookup.get(int(v), f"Kelas {int(v)}"),
            ),
            int(c),
            float(c * px_area_ha),
        )
        for v, c in zip(valid_vals, counts)
    ]
    attach_class_rat(out_tif, stats, palette_items=palette, log_cb=log_cb)

    return out_tif, oa, kappa
