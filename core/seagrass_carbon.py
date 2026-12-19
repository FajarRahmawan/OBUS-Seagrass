# -*- coding: utf-8 -*-
import os
import csv
import numpy as np
import rasterio


SEAGRASS_DENSITY_CLASSES = [
    (1, "#FF0000", "Sangat Rendah (<20%)"),
    (2, "#FF7F00", "Rendah (20-39%)"),
    (3, "#FFFF00", "Sedang (40-59%)"),
    (4, "#7CFC00", "Rapat (60-79%)"),
    (5, "#006400", "Sangat Rapat (>=80%)"),
]

BIOMASS_GRADIENT_STOPS = [
    (0.0, "#FEE5D9", "Sangat Rendah"),
    (0.25, "#FCAE91", "Rendah"),
    (0.5, "#FB6A4A", "Sedang"),
    (0.75, "#DE2D26", "Tinggi"),
    (1.0, "#A50F15", "Sangat Tinggi"),
]

CARBON_GRADIENT_STOPS = [
    (0.0, "#FFFFCC", "Karbon Rendah"),
    (0.5, "#41B6C4", "Karbon Sedang"),
    (1.0, "#08316A", "Karbon Tinggi"),
]

SPECIES_CARBON_FACTORS = {
    "Enhalus acoroides": 0.35,
    "Thalassia hemprichii": 0.33,
    "Cymodocea serrulata": 0.32,
    "Cymodocea rotundata": 0.38,
    "Halodule uninervis": 0.32,
    "Halodule pinifolia": 0.40,
    "Halophila ovalis": 0.27,
    "Syringodium isoetifolium": 0.31,
    "Halophila minor": 0.24,
    "Thalassodendron ciliatum": 0.39,
}


def _pixel_area_m2(src):
    res_x, res_y = src.res
    if src.crs and src.crs.is_geographic:
        # Perkiraan luas piksel di ekuator/Indonesia (~111320 m/deg)
        lat_mid = (src.bounds.bottom + src.bounds.top) / 2.0
        m_per_deg_x = 111320.0 * np.cos(np.radians(lat_mid))
        m_per_deg_y = 110574.0
        return abs(res_x * m_per_deg_x * res_y * m_per_deg_y)
    return abs(res_x * res_y)


def _compute_index(img, index_name):
    # Urutan band Sentinel-2: 0=B2(Blue), 1=B3(Green), 2=B4(Red), 3=B8(NIR)
    # Referensi: Konzewitsch et al. (2025), Remote Sens. 17(24), 3932
    b_blue = img[0].astype(np.float32)
    b_green = img[1].astype(np.float32)
    b_red = img[2].astype(np.float32)
    b_nir = img[3].astype(np.float32) if img.shape[0] >= 4 else b_red

    eps = 1e-6
    if index_name == "NDAVI":
        return (b_nir - b_blue) / (b_nir + b_blue + eps)
    if index_name == "WAVI":
        L = 0.5
        return (1.0 + L) * ((b_nir - b_blue) / (b_nir + b_blue + L + eps))
    if index_name == "kNDAVI":
        sigma = 0.24
        return np.tanh(((b_nir - b_blue) / (2.0 * sigma)) ** 2)
    if index_name == "SSI-2":
        return (b_green - b_red) / (b_red + eps)
    if index_name == "DII_BG":
        log_b = np.log(np.maximum(b_blue, eps) + 1.0)
        log_g = np.log(np.maximum(b_green, eps) + 1.0)
        valid = ~np.isnan(log_b) & ~np.isnan(log_g)
        k_ratio = 1.0
        if np.sum(valid) > 10:
            k_ratio = abs(float(np.polyfit(log_g[valid], log_b[valid], 1)[0]))
        return log_b - k_ratio * log_g
    raise ValueError(f"Metode indeks tidak dikenal: {index_name}")


def compute_seagrass_density(
    raster_path,
    methods,
    output_folder,
    seagrass_image_path=None,
    seagrass_class_val=0,
    log_cb=None,
):
    os.makedirs(output_folder, exist_ok=True)
    if not methods:
        raise ValueError("Pilih minimal satu metode kerapatan (misal NDAVI).")

    with rasterio.open(raster_path) as src:
        img = src.read().astype(np.float32)
        meta = src.meta.copy()
        px_area_m2 = _pixel_area_m2(src)
        dst_transform = src.transform
        dst_crs = src.crs

    if img.shape[0] < 4:
        parent = os.path.dirname(raster_path)
        base = os.path.basename(raster_path)
        suffix = ""
        for prefix in ("WCC_Blue_", "WCC_Green_", "WCC_Red_", "WCC_NIR_"):
            if base.startswith(prefix):
                suffix = base[len(prefix):]
                break
        if suffix:
            needed = [
                os.path.join(
                    parent,
                    f"WCC_{b}_{suffix}") for b in (
                    "Blue",
                    "Green",
                    "Red",
                    "NIR")]
            if all(os.path.isfile(p) for p in needed):
                if log_cb:
                    log_cb(
                        "Menggabungkan WCC_Blue, Green, Red, NIR "
                        "untuk perhitungan indeks..."
                    )
                bands_arr = []
                for p in needed:
                    with rasterio.open(p) as bsrc:
                        bands_arr.append(bsrc.read(1).astype(np.float32))
                img = np.stack(bands_arr, axis=0)
        if img.shape[0] < 3:
            raise RuntimeError(
                f"Citra Input hanya memiliki {img.shape[0]} band. "
                "Pilih citra multiband RGBN (minimal 4 band: "
                "Blue, Green, Red, NIR) atau file WCC_Blue_*.tif "
                "yang memiliki pasangan Green/Red/NIR di folder "
                "yang sama."
            )

    seagrass_mask = np.ones((img.shape[1], img.shape[2]), dtype=bool)
    if seagrass_image_path and os.path.isfile(seagrass_image_path):
        from rasterio.warp import reproject
        from rasterio.enums import Resampling

        with rasterio.open(seagrass_image_path) as bsrc:
            b_raw = bsrc.read(1)
            same_grid = (
                b_raw.shape == seagrass_mask.shape
                and bsrc.transform == dst_transform
                and bsrc.crs == dst_crs
            )
            if same_grid:
                b_arr = b_raw
            else:
                b_arr = np.full(seagrass_mask.shape, 65535, dtype=np.int32)
                src_node = (
                    bsrc.nodata if bsrc.nodata is not None else 65535
                )
                reproject(
                    source=b_raw.astype(np.int32),
                    destination=b_arr,
                    src_transform=bsrc.transform,
                    src_crs=bsrc.crs,
                    src_nodata=src_node,
                    dst_transform=dst_transform,
                    dst_crs=dst_crs,
                    dst_nodata=65535,
                    resampling=Resampling.nearest,
                )
        vals = np.unique(b_arr[b_arr != 65535])
        if np.any(np.isin(vals, [11, 12, 13, 14, 15, 18])):
            target_val = 14
            if 14 not in vals:
                raise RuntimeError(
                    "Seagrass Images tidak mengandung kelas Seagrass (14).")
        elif seagrass_class_val in vals:
            target_val = seagrass_class_val
        elif 0 in vals:
            target_val = 0
        else:
            raise RuntimeError(
                "Kelas Seagrass tidak ditemukan pada Seagrass Images.")
        seagrass_mask = b_arr == target_val
        if log_cb:
            n_seagrass = int(np.sum(seagrass_mask))
            log_cb(
                f"Mask Seagrass Images (dipotong ke kelas "
                f"{target_val}): {n_seagrass} piksel."
            )

    results = []
    for method in methods:
        if log_cb:
            log_cb(f"Menghitung kerapatan lamun menggunakan {method}...")

        idx_arr = _compute_index(img, method)
        valid = seagrass_mask & ~np.isnan(idx_arr) & ~np.isinf(idx_arr)
        if not np.any(valid):
            raise RuntimeError(
                f"Tidak ada piksel valid untuk perhitungan {method}.")

        p2 = float(np.nanpercentile(idx_arr[valid], 2))
        p98 = float(np.nanpercentile(idx_arr[valid], 98))
        rng = max(p98 - p2, 1e-12)

        cover_pct = np.where(
            valid,
            np.clip(
                ((idx_arr - p2) / rng) * 100.0,
                0.0,
                100.0),
            np.nan)

        kelas = np.full(cover_pct.shape, 0, dtype=np.int16)
        kelas[valid & (cover_pct < 20.0)] = 1
        kelas[valid & (cover_pct >= 20.0) & (cover_pct < 40.0)] = 2
        kelas[valid & (cover_pct >= 40.0) & (cover_pct < 60.0)] = 3
        kelas[valid & (cover_pct >= 60.0) & (cover_pct < 80.0)] = 4
        kelas[valid & (cover_pct >= 80.0)] = 5

        out_class_tif = os.path.join(output_folder, f"{method}.tif")
        c_meta = meta.copy()
        c_meta.update({"count": 1, "dtype": "int16", "nodata": 0})
        with rasterio.open(out_class_tif, "w", **c_meta) as dst:
            dst.write(kelas, 1)

        out_cover_tif = os.path.join(
            output_folder, f"Cover_Percent_{method}.tif")
        f_meta = meta.copy()
        f_meta.update({"count": 1, "dtype": "float32", "nodata": np.nan})
        with rasterio.open(out_cover_tif, "w", **f_meta) as dst:
            dst.write(cover_pct.astype(np.float32), 1)

        # Hitung luas per kelas
        area_rows = []
        for cls_id, _, cls_label in SEAGRASS_DENSITY_CLASSES:
            n_px = int(np.sum(kelas == cls_id))
            area_m2 = n_px * px_area_m2
            area_ha = area_m2 / 10000.0
            area_rows.append((cls_id, cls_label, n_px, area_m2, area_ha))

        csv_path = os.path.join(output_folder, f"Luas_Kerapatan_{method}.csv")
        with open(csv_path, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(
                ["Kelas", "Keterangan", "Jumlah_Piksel", "Luas_m2", "Luas_ha"])
            writer.writerows(area_rows)

        results.append({
            "method": method,
            "class_tif": out_class_tif,
            "cover_tif": out_cover_tif,
            "csv_path": csv_path,
            "areas": area_rows,
        })

    return results


def attach_stats_rat(tif_path, arr, log_cb=None):
    from osgeo import gdal

    vals = arr[~np.isnan(arr) & (arr > 0)]
    if vals.size == 0:
        return

    v_min = float(np.min(vals))
    v_max = float(np.max(vals))
    v_sum = float(np.sum(vals))
    v_std = float(np.std(vals))
    v_mean = float(np.mean(vals))
    v_range = float(v_max - v_min)
    p25, p50, p75, p95 = [float(x)
                          for x in np.percentile(vals, [25, 50, 75, 95])]

    rounded = np.round(vals, 4)
    uniq, counts = np.unique(rounded, return_counts=True)
    v_majority = float(uniq[int(np.argmax(counts))])
    v_minority = float(uniq[int(np.argmin(counts))])
    v_variety = int(len(uniq))

    ds = gdal.Open(tif_path, gdal.GA_Update)
    if ds is None:
        return
    band = ds.GetRasterBand(1)
    band.SetStatistics(v_min, v_max, v_mean, v_std)

    rat = gdal.RasterAttributeTable()
    rat.CreateColumn("MIN", gdal.GFT_Real, gdal.GFU_Min)
    rat.CreateColumn("MAX", gdal.GFT_Real, gdal.GFU_Max)
    rat.CreateColumn("SUM", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("STANDAR_DEVIASI", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("MAJORITY", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("MINORITY", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("PERCENTILE_25", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("PERCENTILE_50", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("PERCENTILE_75", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("PERCENTILE_95", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("RANGE", gdal.GFT_Real, gdal.GFU_Generic)
    rat.CreateColumn("VARIETY", gdal.GFT_Integer, gdal.GFU_Generic)
    rat.SetRowCount(1)

    for col_idx, val in enumerate([
        v_min, v_max, v_sum, v_std, v_majority, v_minority,
        p25, p50, p75, p95, v_range,
    ]):
        rat.SetValueAsDouble(0, col_idx, val)
    rat.SetValueAsInt(0, 11, v_variety)

    band.SetDefaultRAT(rat)
    ds.FlushCache()
    ds = None
    if log_cb:
        log_cb(f"Statistik RAT ditambahkan ke {os.path.basename(tif_path)}.")


def compute_biomass_and_carbon(
    cover_tif_path,
    algorithms,
    selected_species,
    output_folder,
    log_cb=None,
):
    os.makedirs(output_folder, exist_ok=True)
    if not algorithms:
        raise ValueError(
            "Pilih minimal satu algoritma perhitungan biomassa/karbon.")

    with rasterio.open(cover_tif_path) as src:
        cover_pct = src.read(1).astype(np.float32)
        meta = src.meta.copy()
        meta.update({"count": 1, "dtype": "float32", "nodata": np.nan})
        px_area_ha = _pixel_area_m2(src) / 10000.0

    valid = ~np.isnan(cover_pct) & (cover_pct > 0)
    frac_cover = np.where(valid, np.clip(cover_pct / 100.0, 0.0, 1.0), np.nan)

    # Hitung faktor konversi C spesies (Kepmen KP No. 90/2025)
    factors = [SPECIES_CARBON_FACTORS[s]
               for s in selected_species if s in SPECIES_CARBON_FACTORS]
    c_frac = float(np.mean(factors)) if factors else 0.336

    outputs = []
    for alg in algorithms:
        if log_cb:
            log_cb(f"Menghitung AGB, BGB, dan TCS ({alg})...")

        if alg == "Kepmen KP No. 90/2025":
            kb_total = 2.18 * (c_frac / 0.336)
            rasio_agb = 0.35
            rasio_bgb = 0.65
            ks_rataan = 170.67
            biomassa_total = frac_cover * kb_total
        elif alg == "Empiris Linear (Fourqurean 2012)":
            kb_total = 3.20
            rasio_agb = 0.30
            rasio_bgb = 0.70
            ks_rataan = 139.70
            biomassa_total = frac_cover * kb_total
        elif alg == "Allometrik Eksponensial":
            rasio_agb = 0.35
            rasio_bgb = 0.65
            ks_rataan = 170.67
            biomassa_total = 0.45 * np.exp(1.8 * frac_cover) - 0.45
        else:
            raise ValueError(f"Algoritma tidak dikenal: {alg}")

        agb = biomassa_total * rasio_agb
        bgb = biomassa_total * rasio_bgb
        c_biomassa = biomassa_total * c_frac
        c_sedimen = frac_cover * ks_rataan
        tcs = c_biomassa + c_sedimen

        tag_map = {
            "Kepmen KP No. 90/2025": "Kepmen",
            "Empiris Linear (Fourqurean 2012)": "LF",
            "Allometrik Eksponensial": "AE",
        }
        tag = tag_map.get(alg, alg.replace(" ", "_"))
        agb_path = os.path.join(output_folder, f"AGB_{tag}.tif")
        bgb_path = os.path.join(output_folder, f"BGB_{tag}.tif")
        tcs_path = os.path.join(output_folder, f"TCS_{tag}.tif")

        for arr, path in [(agb, agb_path), (bgb, bgb_path), (tcs, tcs_path)]:
            arr_clean = np.where(
                valid & (
                    arr > 0),
                arr,
                np.nan).astype(
                np.float32)
            with rasterio.open(path, "w", **meta) as dst:
                dst.write(arr_clean, 1)
            attach_stats_rat(path, arr_clean, log_cb=log_cb)

        tcs_valid = tcs[valid & (tcs > 0)]
        total_tcs_ton = float(
            np.nansum(tcs_valid) *
            px_area_ha) if tcs_valid.size else 0.0
        mean_tcs_ha = float(np.nanmean(tcs_valid)) if tcs_valid.size else 0.0
        outputs.append({
            "algorithm": alg,
            "agb_tif": agb_path,
            "bgb_tif": bgb_path,
            "tcs_tif": tcs_path,
            "total_tcs_ton": total_tcs_ton,
            "mean_tcs_ha": mean_tcs_ha,
        })

    return outputs
