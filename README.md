<p align="center">
  <img src="Header.png" width="100%">
</p>

<h1 align="center">OBUS - Seagrass &amp; Blue Carbon - QGIS Plugin</h1>

<p align="center">
  <img src="https://img.shields.io/badge/QGIS-3.2--4.x-589632" alt="QGIS">
  <img src="https://img.shields.io/badge/Qt-Qt5%20%26%20Qt6%20Ready-41CD52" alt="Qt5 & Qt6">
  <img src="https://img.shields.io/badge/Version-1.0-0284c7" alt="Version">
  <img src="https://img.shields.io/badge/Standar-Kepmen%20KP%20No.%2090%2F2025-0d9488" alt="Kepmen KP 90/2025">
  <img src="https://img.shields.io/badge/Machine%20Learning-7%20Algoritma-7c3aed" alt="Machine Learning">
  <img src="https://img.shields.io/badge/Cloud-Google%20Earth%20Engine-2563eb" alt="GEE">
  <img src="https://img.shields.io/badge/License-GPLv2-eab308" alt="License">
</p>

**OBUS (Ocean Blue Carbon & Seagrass)** adalah plugin QGIS terintegrasi untuk manajemen akuisisi citra satelit **Google Earth Engine (Sentinel-2 SR Harmonized & Allen Coral Atlas v2.0)**, delineasi wilayah perairan laut dangkal, koreksi kolom perairan (*Water Column Correction*), klasifikasi habitat bentik berbasis **7 algoritma Machine Learning**, analisis kerapatan tutupan lamun (*Seagrass Density*) menggunakan **5 indeks spektral**, serta estimasi **Above Ground Biomass (AGB)**, **Below Ground Biomass (BGB)**, dan **Total Carbon Stock (TCS)** ekosistem padang lamun sesuai **Keputusan Menteri Kelautan dan Perikanan No. 90 Tahun 2025** (batasan Tier 1 s.d. Tier 2).

> [!NOTE]
> Plugin ini kompatibel penuh dengan **QGIS 3.2 hingga QGIS 4.x** (`PyQt5` & `PyQt6`) serta telah lolos pemeriksaan kualitas dan keamanan kode repositori resmi QGIS (**Bandit Security: 0 Issues**, **Secrets Detection: 0 Issues**, **Flake8 Code Quality: 0 Issues**, dan **Qt6Check: 0 Issues**).

---

## $\color{#0284c7}{\textsf{Diagram Alur Kerja (Workflow)}}$

```mermaid
flowchart LR
    subgraph T1["TAB 1: PORTAL DATA"]
        A1["Login GEE<br/>OAuth2 / Service Account"] --> A2["Sentinel-2 SR Harmonized<br/>QA60 Cloud Mask + Median"]
        A1 --> A3["Allen Coral Atlas v2.0<br/>Stratified Random Sampling"]
    end

    subgraph T2["TAB 2: HABITAT BENTIK"]
        B1["Masking Laut Dangkal<br/>Dual-NDWI + Jarak Pantai"] --> B2["Koreksi Kolom Perairan<br/>DOS | Deglint | Lyzenga DII | Jupp"]
        B2 --> B3["7 Klasifikasi Machine Learning<br/>Validasi OA, Kappa & RAT"]
    end

    subgraph T3["TAB 3: SEAGRASS CARBON"]
        C1["Seagrass Density (SDen)<br/>NDAVI | WAVI | kNDAVI | SSI-2 | DII_BG"] --> C2["Biomassa & Stok Karbon<br/>AGB | BGB | TCS (ton C/ha)"]
        C2 --> C3["Raster GeoTIFF + QML<br/>Statistik RAT 12 Metrik & CSV"]
    end

    A2 --> B1
    A2 --> B2
    A3 --> B3
    B3 --> C1

    classDef blueCard fill:#e0f2fe,stroke:#0284c7,stroke-width:2px,color:#0c4a6e;
    classDef tealCard fill:#ccfbf1,stroke:#0d9488,stroke-width:2px,color:#134e4a;
    classDef greenCard fill:#dcfce7,stroke:#15803d,stroke-width:2px,color:#14532d;
    class A1,A2,A3 blueCard;
    class B1,B2,B3 tealCard;
    class C1,C2,C3 greenCard;
```

---

## $\color{#0d9488}{\textsf{Fitur Utama}}$

### 1. Portal Data (Google Earth Engine)
- Autentikasi langsung ke **Google Earth Engine (GEE)** menggunakan mode **OAuth2 Browser** atau **Service Account JSON**
- Unduh otomatis komposit median bebas awan citra **Sentinel-2A/2B Surface Reflectance Harmonized** (`COPERNICUS/S2_SR_HARMONIZED`) resolusi `10 m` sesuai *bounding box* layer AOI di QGIS
- Pemilihan multi-band fleksibel (`B2`, `B3`, `B4`, `B5`, `B6`, `B7`, `B8`, `B8A`, `B11`, `B12`) beserta pembuatan otomatis citra komposit **RGB (`B4, B3, B2`)** dan **RGBN (`B4, B3, B2, B8`)**
- Pemecahan otomatis (*auto-tiling* & *mosaic*) apabila ukuran unduhan AOI melebihi batas kuota permintaan GEE (`> 50 MB`)
- Unduh otomatis peta referensi habitat bentik **Allen Coral Atlas v2.0** (`ACA/reef_habitat/v2_0`) resolusi `5 m` disertai generator **Stratified Random Point Sampling** per kelas habitat

### 2. Klasifikasi Habitat Bentik
- **Delineasi & Masking Wilayah Laut Dangkal**: pemisahan otomatis daratan, laut dalam, dan perairan optis dangkal berbasis kombinasi indeks **Dual-NDWI** ($\text{NDWI}_{G,\text{NIR}}$ dan $\text{NDWI}_{G,B}$), *NIR Landmask*, jarak Euclidean terhadap garis pantai, operasi morfologi *opening-closing*, serta penyaringan luas poligon (*patch*) minimum dalam satuan hektar
- **4 Metode Koreksi Kolom Perairan (*Water Column Correction*)**: *Dark Object Subtraction (DOS)*, *Sun Glint Removal (Deglint)*, *Lyzenga Depth-Invariant Index (DII)*, dan *Jupp / Maritorena Attenuation*
- **7 Algoritma Machine Learning**: *Random Forest*, *Support Vector Machine (SVM)*, *XGBoost*, *K-Nearest Neighbors (KNN)*, *Decision Tree*, *Gaussian Naive Bayes*, dan *Random Sampling (Stratified RF)*
- Evaluasi akurasi otomatis menggunakan **Overall Accuracy (OA)** dan **Cohen's Kappa ($\kappa$)**, lengkap dengan penyematan **Raster Attribute Table (RAT)** (`Value`, `Kelas`, `Count`, `luas_ha`) dan pewarnaan palet `.qml` otomatis di kanvas QGIS

### 3. Seagrass Density &amp; Blue Carbon Stock
- Pemotongan otomatis (*seagrass class masking*) hanya pada piksel ekosistem padang lamun hasil klasifikasi habitat bentik (`kelas 14` pada ACA v2.0 atau `kelas 0` pada skema lokal)
- Perhitungan persentase tutupan lamun (*Percent Cover* `0–100%`) dan klasifikasi **5 kelas kerapatan lamun** menggunakan **5 pilihan indeks spektral**: **NDAVI**, **WAVI**, **kNDAVI**, **SSI-2**, dan **DII_BG**
- Estimasi spasial **Above Ground Biomass (AGB)**, **Below Ground Biomass (BGB)**, dan **Total Carbon Stock (TCS)** berbasis **3 algoritma**:
  1. **Kepmen KP No. 90 Tahun 2025** (*Default Nasional*)
  2. **Empiris Linear (Fourqurean et al., 2012)**
  3. **Allometrik Eksponensial**
- Penyesuaian faktor fraksi karbon biomassa spesifik spesies ($f_C$) untuk **10 spesies lamun Indonesia**
- Penyematan otomatis **12 parameter statistik deskriptif** ke dalam *Raster Attribute Table (RAT)* pada setiap raster output AGB, BGB, dan TCS

---

## $\color{#1d4ed8}{\textsf{Metode dan Rumus yang Digunakan}}$

### $\color{#0284c7}{\textsf{1. Pra-Pemrosesan Citra Sentinel-2 & Cloud Masking (GEE)}}$

Koleksi citra `COPERNICUS/S2_SR_HARMONIZED` disaring secara spasial terhadap *Area of Interest* (AOI), rentang tanggal pengamatan $[t_{\text{awal}}, t_{\text{akhir}}]$, dan batas tutupan awan scene (`CLOUDY_PIXEL_PERCENTAGE < 15%`). Penghapusan piksel awan tebal dan awan sirus dilakukan menggunakan kanal bitmask `QA60` (Bit 10 = *Opaque Clouds*, Bit 11 = *Cirrus*), diikuti konversi *Digital Number* ($DN$) ke nilai *Surface Reflectance* ($\rho_\lambda$):

$$M_{\text{awan}}(x,y) = \left(\text{QA60}(x,y) \ \& \ 2^{10} = 0\right) \ \land \ \left(\text{QA60}(x,y) \ \& \ 2^{11} = 0\right)$$

$$\rho_{\lambda}(x,y) = \frac{DN_{\lambda}(x,y)}{10\,000}$$

Komposit bebas awan dibentuk menggunakan operator **median temporal** per piksel pada seluruh $N$ scene yang lolos penyaringan:

$$\hat{\rho}_{\lambda}(x,y) = \operatorname{median}_{t \in \{1,\dots,N\}} \left\{\rho_{\lambda, t}(x,y)\right\}$$

---

### $\color{#0d9488}{\textsf{2. Delineasi Wilayah Perairan Laut Dangkal (Dual-NDWI & Jarak Pantai)}}$

Pemisahan zona perairan laut dangkal optis dari daratan dan laut lepas menggunakan kombinasi dua indeks air ternormalisasi (*Dual-NDWI*) dengan konstanta stabilisasi numerik $\varepsilon = 10^{-6}$:

$$\text{NDWI}_{G,\text{NIR}} = \frac{G - \text{NIR}}{G + \text{NIR} + \varepsilon}, \qquad \text{NDWI}_{G,B} = \frac{G - B}{G + B + \varepsilon}$$

di mana $B$ adalah kanal Biru (`B2`, $490\text{ nm}$), $G$ adalah kanal Hijau (`B3`, $560\text{ nm}$), dan $\text{NIR}$ adalah kanal Inframerah Dekat (`B8`, $842\text{ nm}$).

1. **Deteksi Masker Daratan (*NIR Landmask*)**:
   Piksel daratan diidentifikasi apabila reflektansi NIR melebihi ambang $T_{\text{NIR}}$ (default `0.20`) sekaligus kedua nilai NDWI bernilai non-positif:

   $$M_{\text{darat}} = \left(\text{NIR} > T_{\text{NIR}}\right) \ \land \ \left(\text{NDWI}_{G,\text{NIR}} \le 0\right) \ \land \ \left(\text{NDWI}_{G,B} \le 0\right)$$

2. **Perhitungan Jarak Garis Pantai (*Euclidean Distance Transform*)**:
   Untuk sistem koordinat geografis (`EPSG:4326`), ukuran piksel derajat $(\Delta\lambda, \Delta\varphi)$ pada lintang tengah $\varphi_m$ dikonversi ke satuan meter:

   $$\Delta x_m = |\Delta\lambda| \times 111\,320 \cos(\varphi_m), \qquad \Delta y_m = |\Delta\varphi| \times 110\,574, \qquad \Delta s = \frac{\Delta x_m + \Delta y_m}{2}$$

   Jarak setiap piksel perairan ke garis pantai terdekat dihitung melalui transformasi jarak Euclidean:

   $$D_{\text{pantai}}(x,y) = \operatorname{EDT}\!\left(\neg M_{\text{darat}}(x,y)\right) \times \Delta s$$

3. **Kriteria Masking Laut Dangkal & Pembersihan Morfologi**:
   Piksel diklasifikasikan sebagai perairan laut dangkal apabila memenuhi ketiga syarat ambang batas (default $T_1 = -0.15$, $T_2 = -0.10$, $D_{\text{maks}} = 15\,500\text{ m}$):

   $$M_{\text{dangkal}} = \left(\text{NDWI}_{G,\text{NIR}} > T_1\right) \ \land \ \left(\text{NDWI}_{G,B} > T_2\right) \ \land \ \left(D_{\text{pantai}} \le D_{\text{maks}}\right)$$

   Derau piksel tunggal (*salt-and-pepper noise*) dibersihkan menggunakan operasi morfologi **Binary Opening** diikuti **Binary Closing** berelemen struktur $S_{3\times 3}$, lalu disaring berdasarkan luas komponen terhubung minimum $A_{\min}$ (default `5.0 ha`):

   $$M_{\text{bersih}} = \left(M_{\text{dangkal}} \circ S_{3\times 3}\right) \bullet S_{3\times 3}, \qquad N_{\text{piksel, patch}} \ge \left\lceil \frac{A_{\min}\ (\text{ha})}{\Delta s^2 / 10\,000} \right\rceil$$

---

### $\color{#0369a1}{\textsf{3. Koreksi Kolom Perairan (Water Column Correction)}}$

Untuk mereduksi gangguan atmosfer, pantulan spekular permukaan laut (*sun glint*), dan atenuasi eksponensial cahaya di dalam kolom air, tersedia 4 metode koreksi yang dapat dikombinasikan secara berurutan:

#### a. Dark Object Subtraction (DOS)
Mengoreksi hamburan atmosfer aditif (*path radiance*) menggunakan nilai persentil ke-1 ($P_{1\%}$) pada masing-masing kanal spektral $i$:

$$R_{\text{DOS}, i}(x,y) = \max\!\left(R_i(x,y) - P_{1\%}(R_i),\ 0\right)$$

#### b. Sun Glint Removal / Deglint (Hedley et al., 2005)
Menghilangkan komponen kilau permukaan air pada kanal tampak ($i \in \{B, G, R\}$) berdasarkan hubungan regresi linier terhadap kanal $\text{NIR}$ (dengan kemiringan $b_i$ dibatasi pada rentang fisik $[0,\ 1.5]$ dan $\text{NIR}_{\min} = P_{1\%}(\text{NIR})$):

$$b_i = \operatorname{clip}\!\left(\frac{\operatorname{Cov}(\text{NIR}, R_i)}{\operatorname{Var}(\text{NIR})},\ 0.0,\ 1.5\right)$$

$$R'_i(x,y) = \max\!\left(R_i(x,y) - b_i \cdot \left(\text{NIR}(x,y) - \text{NIR}_{\min}\right),\ 0\right)$$

#### c. Lyzenga Depth-Invariant Index / DII (Lyzenga, 1978; 1981)
Mentransformasikan reflektansi kanal Biru ($R_B$) dan Hijau ($R_G$) ke domain logaritmik untuk menghilangkan efek variasi kedalaman perairan terhadap reflektansi substrat dasar:

$$X_B = \ln\!\left(\max(R_B, \varepsilon) + 1\right), \qquad X_G = \ln\!\left(\max(R_G, \varepsilon) + 1\right)$$

$$\text{DII}_{BG}(x,y) = X_B(x,y) - \left|\frac{k_B}{k_G}\right| X_G(x,y)$$

di mana rasio koefisien atenuasi difus $\left|k_B / k_G\right|$ diestimasi dari gradien regresi linier pasangan piksel $(X_G, X_B)$.

#### d. Jupp / Maritorena Attenuation Transform
Normalisasi non-linier peluruhan cahaya terhadap kedalaman pada kanal tampak ($i \in \{B, G, R\}$):

$$R_{\text{Jupp}, i}(x,y) = \ln\!\left(1 + R_i(x,y)\right), \qquad R_i(x,y) > 0$$

---

### $\color{#7c3aed}{\textsf{4. Klasifikasi Habitat Bentik (7 Metode Machine Learning) & Uji Akurasi}}$

Sampel titik training diekstraksi pada koordinat piksel citra terkoreksi $\mathbf{x} \in \mathbb{R}^{n_{\text{band}}}$ dan dibagi secara terstratifikasi (*Stratified Hold-Out Split*) menjadi **70% data pelatihan** dan **30% data validasi**.

| No | Metode Machine Learning | Formulasi / Prinsip Keputusan & Parameter |
| :---: | :--- | :--- |
| **1** | **Random Forest** | Ensemble `100` pohon keputusan *bootstrap* dengan pemisahan simpul berbasis *Gini Impurity*: $G = 1 - \sum_{c=1}^{C} p_c^2$ |
| **2** | **Support Vector Machine (SVM)** | Hyperplane margin maksimum dengan kernel *Radial Basis Function (RBF)* ($C = 10.0$): $K(\mathbf{x}, \mathbf{x}') = \exp(-\gamma \|\mathbf{x} - \mathbf{x}'\|^2)$ |
| **3** | **XGBoost** | *Gradient Boosted Decision Trees* (`100` estimator) yang meminimalkan fungsi objektif *multi-class log-loss* terregularisasi: $\mathcal{L} = -\sum_{i}\sum_{c} y_{ic}\ln \hat{p}_{ic} + \sum_{k}\Omega(f_k)$ |
| **4** | **K-Nearest Neighbors (KNN)** | Pemungutan suara mayoritas pada $k = 5$ tetangga terdekat berjarak Euclidean spektral: $d(\mathbf{x}, \mathbf{x}') = \sqrt{\sum_{b=1}^{n}(x_b - x'_b)^2}$ |
| **5** | **Decision Tree (CART)** | Partisi biner rekursif ruang fitur spektral yang memaksimalkan reduksi ketidakmurnian kelas $\Delta G$ pada setiap cabang |
| **6** | **Gaussian Naive Bayes** | Klasifikasi *Maximum A Posteriori* dengan asumsi distribusi normal per kanal: $\hat{y} = \arg\max_c P(c)\prod_{b=1}^{n} \frac{1}{\sqrt{2\pi\sigma_{cb}^2}}\exp\!\left(-\frac{(x_b - \mu_{cb})^2}{2\sigma_{cb}^2}\right)$ |
| **7** | **Random Sampling (Stratified RF)** | Varian *Stratified Random Forest* ringan (`50` estimator) untuk pemetaan cepat berbasis sampel titik acak terstratifikasi |

#### Matriks Evaluasi Akurasi & Perhitungan Luasan Habitat
Akurasi hasil klasifikasi diukur menggunakan **Overall Accuracy (OA)** dan koefisien **Cohen's Kappa ($\kappa$)**:

$$\text{OA} = \frac{\sum_{i=1}^{C} n_{ii}}{N}, \qquad \kappa = \frac{p_o - p_e}{1 - p_e}, \qquad p_o = \text{OA}, \quad p_e = \frac{1}{N^2}\sum_{i=1}^{C} n_{i+} \cdot n_{+i}$$

di mana $n_{ii}$ adalah jumlah sampel benar pada diagonal matriks konfusi, $n_{i+}$ dan $n_{+i}$ adalah total baris dan kolom kelas ke-$i$, serta $N$ adalah total sampel uji. Luas setiap kelas habitat bentik dihitung otomatis ke dalam RAT:

$$\text{Luas Kelas}_c\ (\text{ha}) = \frac{N_{\text{piksel}, c} \times \left(\Delta x_m \cdot \Delta y_m\right)}{10\,000}$$

#### Skema Kelas & Palet Warna Allen Coral Atlas v2.0

| Nilai | Warna | Nama Kelas | Kode Hex | Deskripsi Habitat |
| :---: | :---: | :--- | :---: | :--- |
| `11` | $\color{#ffffbe}{\blacksquare}$ | **Sand** | `#FFFFBE` | Substrat dasar pasir karbonat / silika |
| `12` | $\color{#e0d05e}{\blacksquare}$ | **Rubble** | `#E0D05E` | Pecahan kerangka karang mati |
| `13` | $\color{#b19c3a}{\blacksquare}$ | **Rock** | `#B19C3A` | Substrat batuan keras / rataan terumbu |
| `14` | $\color{#668438}{\blacksquare}$ | **Seagrass** | `#668438` | Ekosistem padang lamun (target analisis karbon biru) |
| `15` | $\color{#ff6161}{\blacksquare}$ | **Coral / Algae** | `#FF6161` | Komunitas karang hidup dan makroalga berasosiasi |
| `18` | $\color{#9bcc4f}{\blacksquare}$ | **Microalgal Mats** | `#9BCC4F` | Lapisan hamparan mikroalga bentik pada sedimen dangkal |

---

### $\color{#15803d}{\textsf{5. Indeks Spektral Kerapatan Lamun (Seagrass Density / SDen)}}$

Analisis kerapatan lamun dibatasi secara spasial pada masker piksel kelas **Seagrass** hasil klasifikasi habitat bentik. Mengacu pada **Villa et al. (2014)** dan **Konzewitsch et al. (2025, *Remote Sens.* 17(24), 3932)**, plugin menyediakan **5 metode indeks spektral vegetasi akuatik** (dengan urutan kanal input Sentinel-2: $B = \text{Band 1 / B2}$, $G = \text{Band 2 / B3}$, $R = \text{Band 3 / B4}$, $\text{NIR} = \text{Band 4 / B8}$):

1. **NDAVI (*Normalized Difference Aquatic Vegetation Index*)**:
   $$\text{NDAVI} = \frac{\text{NIR} - B}{\text{NIR} + B + \varepsilon}$$

2. **WAVI (*Water Adjusted Vegetation Index*, faktor koreksi latar air $L = 0.5$)**:
   $$\text{WAVI} = (1 + L)\,\frac{\text{NIR} - B}{\text{NIR} + B + L + \varepsilon}, \qquad L = 0.5$$

3. **kNDAVI (*Kernel Normalized Difference Aquatic Vegetation Index*, parameter skala $\sigma = 0.24$)**:
   $$\text{kNDAVI} = \tanh\!\left[\left(\frac{\text{NIR} - B}{2\sigma}\right)^2\right], \qquad \sigma = 0.24$$

4. **SSI-2 (*Seagrass Spectral Index-2*)**:
   $$\text{SSI-2} = \frac{G - R}{R + \varepsilon}$$

5. **DII_BG (*Depth-Invariant Index Blue-Green*)**:
   $$\text{DII}_{BG} = \ln\!\left(\max(B, \varepsilon) + 1\right) - \left|\frac{k_B}{k_G}\right| \ln\!\left(\max(G, \varepsilon) + 1\right)$$

#### Normalisasi Persentase Tutupan Lamun (*Percent Cover*)
Nilai indeks mentah $I(x,y)$ pada area masker lamun dinormalisasi secara linier menggunakan batas bawah persentil ke-2 ($P_{2\%}$) dan batas atas persentil ke-98 ($P_{98\%}$) agar tahan terhadap pencilan (*outlier*):

$$C_{\%}(x,y) = \operatorname{clip}\!\left(\frac{I(x,y) - P_{2\%}(I)}{P_{98\%}(I) - P_{2\%}(I)} \times 100,\ 0.0,\ 100.0\right)$$

$$f_{\text{cover}}(x,y) = \frac{C_{\%}(x,y)}{100}$$

#### Klasifikasi 5 Kelas Kerapatan Lamun

| Kelas | Warna | Kategori Kerapatan | Rentang Tutupan ($C_{\%}$) | Kode Hex |
| :---: | :---: | :--- | :---: | :---: |
| `1` | $\color{#FF0000}{\blacksquare}$ | **Sangat Rendah** | $C_{\%} < 20\%$ | `#FF0000` |
| `2` | $\color{#FF7F00}{\blacksquare}$ | **Rendah** | $20\% \le C_{\%} < 40\%$ | `#FF7F00` |
| `3` | $\color{#FFFF00}{\blacksquare}$ | **Sedang** | $40\% \le C_{\%} < 60\%$ | `#FFFF00` |
| `4` | $\color{#7CFC00}{\blacksquare}$ | **Rapat** | $60\% \le C_{\%} < 80\%$ | `#7CFC00` |
| `5` | $\color{#006400}{\blacksquare}$ | **Sangat Rapat** | $C_{\%} \ge 80\%$ | `#006400` |

---

### $\color{#047857}{\textsf{6. Estimasi Biomassa (AGB, BGB) & Stok Karbon Biru (TCS)}}$

#### a. Faktor Konversi Karbon Spesies Lamun ($f_C$)
Apabila pengguna memilih $M$ spesies lamun yang hadir di lokasi kajian, fraksi karbon jaringan biomassa dihitung sebagai rataan aritmetika faktor konversi karbon spesies terpilih (dengan nilai acuan nasional $f_{C,\text{ref}} = 0.336$ apabila tidak ada spesies spesifik yang dipilih):

$$f_C = \frac{1}{M}\sum_{m=1}^{M} f_{C,m}$$

| Spesies Lamun | Faktor Karbon ($f_C$) | Spesies Lamun | Faktor Karbon ($f_C$) |
| :--- | :---: | :--- | :---: |
| *Enhalus acoroides* | `0.35` | *Halodule pinifolia* | `0.40` |
| *Thalassia hemprichii* | `0.33` | *Halophila ovalis* | `0.27` |
| *Cymodocea serrulata* | `0.32` | *Syringodium isoetifolium* | `0.31` |
| *Cymodocea rotundata* | `0.38` | *Halophila minor* | `0.24` |
| *Halodule uninervis* | `0.32` | *Thalassodendron ciliatum* | `0.39` |

#### b. Tiga Algoritma Perhitungan Biomassa & Simpanan Karbon Sedimen

1. **Algoritma Kepmen KP No. 90 Tahun 2025 (Default Nasional — Tier 1 s.d. Tier 2)**:
   Koefisien biomassa kering total ($K_{B,\text{total}}$) disesuaikan terhadap rasio faktor karbon komunitas spesies setempat terhadap faktor karbon referensi nasional (`0.336`), dengan proporsi biomassa atas permukaan $r_{\text{AGB}} = 0.35$, bawah permukaan $r_{\text{BGB}} = 0.65$, dan cadangan karbon sedimen rataan nasional $K_{S,\text{rataan}} = 170.67\text{ ton C/ha}$:

   $$K_{B,\text{total}} = 2.18 \times \left(\frac{f_C}{0.336}\right) \quad [\text{ton BK/ha}]$$

   $$B_{\text{total}}(x,y) = f_{\text{cover}}(x,y) \times K_{B,\text{total}}$$

2. **Algoritma Empiris Linear (Fourqurean et al., 2012)**:
   Menggunakan referensi global ekosistem lamun dengan kapasitas biomassa penuh $K_{B,\text{total}} = 3.20\text{ ton BK/ha}$, proporsi $r_{\text{AGB}} = 0.30$, $r_{\text{BGB}} = 0.70$, serta rataan simpanan karbon sedimen global $K_{S,\text{rataan}} = 139.70\text{ ton C/ha}$:

   $$B_{\text{total}}(x,y) = f_{\text{cover}}(x,y) \times 3.20 \quad [\text{ton BK/ha}]$$

3. **Algoritma Allometrik Eksponensial**:
   Memodelkan peningkatan biomassa non-linier pada tajuk lamun berkerapatan tinggi ($r_{\text{AGB}} = 0.35$, $r_{\text{BGB}} = 0.65$, $K_{S,\text{rataan}} = 170.67\text{ ton C/ha}$):

   $$B_{\text{total}}(x,y) = 0.45 \cdot \exp\!\left(1.8 \cdot f_{\text{cover}}(x,y)\right) - 0.45 \quad [\text{ton BK/ha}]$$

#### c. Perhitungan AGB, BGB, dan Total Carbon Stock (TCS)
Dari biomassa kering total $B_{\text{total}}(x,y)$, dihitung distribusi **Above Ground Biomass (AGB)**, **Below Ground Biomass (BGB)**, stok karbon biomassa ($C_{\text{biomassa}}$), stok karbon sedimen ($C_{\text{sedimen}}$), serta **Total Carbon Stock (TCS)** per satuan luas ($\text{ton C/ha}$) dan akumulasi total kawasan ($\text{ton C}$):

$$\text{AGB}(x,y) = r_{\text{AGB}} \times B_{\text{total}}(x,y), \qquad \text{BGB}(x,y) = r_{\text{BGB}} \times B_{\text{total}}(x,y) \quad [\text{ton BK/ha}]$$

$$C_{\text{biomassa}}(x,y) = B_{\text{total}}(x,y) \times f_C, \qquad C_{\text{sedimen}}(x,y) = f_{\text{cover}}(x,y) \times K_{S,\text{rataan}} \quad [\text{ton C/ha}]$$

$$\text{TCS}(x,y) = C_{\text{biomassa}}(x,y) + C_{\text{sedimen}}(x,y) \quad [\text{ton C/ha}]$$

$$\text{TCS}_{\text{total kawasan}}\ (\text{ton C}) = \sum_{(x,y) \in \Omega} \text{TCS}(x,y) \times A_{\text{piksel, ha}}, \qquad A_{\text{piksel, ha}} = \frac{\Delta x_m \cdot \Delta y_m}{10\,000}$$

---

## $\color{#b45309}{\textsf{Output}}$

### Tab 1: Portal Data

| Tipe | File | Deskripsi |
|------|------|-----------|
| Raster | `S2_[start]_[end]_b[2..12].tif` | Citra single-band Sentinel-2 SR Harmonized hasil cloud masking & median composite |
| Raster | `S2_RGB_[start]_[end].tif` | Citra komposit warna alami 3-band (`B4, B3, B2`) |
| Raster | `S2_RGBN_[start]_[end].tif` | Citra komposit 4-band (`B4, B3, B2, B8`) untuk analisis indeks kerapatan lamun |
| Raster | `ACA_benthic_v2_0.tif` | Raster kelas habitat bentik Allen Coral Atlas v2.0 terpotong pada AOI |
| GeoJSON | `benthic_habitat_asset.geojson` | Fitur vektor aset habitat bentik dari GEE `FeatureCollection` |
| GeoJSON | `random_sampling_points.geojson` | Titik sampel acak terstratifikasi per kelas habitat (`CLASS_NAME` & kode nilai) |

### Tab 2: Habitat Bentik

#### A. Masking Area (Laut Dangkal)

| Tipe | File | Deskripsi |
|------|------|-----------|
| Raster | `NDWI_G_NIR.tif` | Nilai indeks air $\text{NDWI}_{G,\text{NIR}} = (G - \text{NIR})/(G + \text{NIR})$ |
| Raster | `NDWI_G_B.tif` | Nilai indeks air $\text{NDWI}_{G,B} = (G - B)/(G + B)$ |
| Raster | `D_pantai_m.tif` | Raster jarak Euclidean terhadap garis pantai dalam satuan meter |
| Raster | `M_laut_dangkal.tif` | Masker biner wilayah perairan laut dangkal hasil pembersihan morfologi & filter patch |
| Raster | `I_masked_G.tif` | Kanal Hijau (`B3`) yang telah dipotong pada masker perairan laut dangkal |
| Shapefile | `wilayah_perairan_bentik.shp` | Poligon batas wilayah perairan laut dangkal (otomatis terhubung ke input Polygon Bentik ML) |
| GeoJSON | `wilayah_perairan_bentik.geojson` | Salinan format GeoJSON poligon wilayah perairan laut dangkal |

#### B. Koreksi Kolom Perairan (*Water Column Correction*)

| Tipe | File | Deskripsi |
|------|------|-----------|
| Raster | `WCC_Blue_[metode].tif` | Kanal Biru hasil kombinasi koreksi (`DOS`, `Deglint`, `Lyzenga`, `Jupp`) |
| Raster | `WCC_Green_[metode].tif` | Kanal Hijau hasil koreksi kolom perairan |
| Raster | `WCC_Red_[metode].tif` | Kanal Merah hasil koreksi kolom perairan |
| Raster | `WCC_NIR_[metode].tif` | Kanal NIR hasil koreksi |
| Raster | `WCC_DII_BG_[metode].tif` | Indeks kedalaman-invarian Lyzenga ($\text{DII}_{BG}$) pasangan kanal Biru-Hijau |
| Raster | `WCC_RGB_[metode].tif` | Komposit RGB terkoreksi kolom perairan (input utama klasifikasi Machine Learning) |

#### C. Object Classification (Machine Learning)

| Tipe | File | Deskripsi |
|------|------|-----------|
| Raster | `_class_Random_Forest.tif` | Peta klasifikasi habitat bentik metode Random Forest + RAT (`Value`, `Kelas`, `Count`, `luas_ha`) |
| Raster | `_class_SVM.tif` | Peta klasifikasi habitat bentik metode Support Vector Machine + RAT |
| Raster | `_class_XGBOOST.tif` | Peta klasifikasi habitat bentik metode XGBoost + RAT |
| Raster | `_class_KNN.tif` | Peta klasifikasi habitat bentik metode K-Nearest Neighbors + RAT |
| Raster | `_class_Decision_Tree.tif` | Peta klasifikasi habitat bentik metode Decision Tree + RAT |
| Raster | `_class_Gaussian_Naive_Bayes.tif` | Peta klasifikasi habitat bentik metode Gaussian Naive Bayes + RAT |
| Raster | `_class_Random_Sampling.tif` | Peta klasifikasi habitat bentik metode Random Sampling (Stratified RF) + RAT |
| Style | `_class_[metode].qml` | File simbologi warna kelas habitat bentik QGIS otomatis |

### Tab 3: Seagrass Carbon

#### A. Seagrass Density (SDen)

| Tipe | File | Deskripsi |
|------|------|-----------|
| Raster | `[NDAVI\|WAVI\|kNDAVI\|SSI-2\|DII_BG].tif` | Peta 5 kelas kerapatan lamun (`1 = Sangat Rendah` s.d. `5 = Sangat Rapat`) |
| Raster | `Cover_Percent_[metode].tif` | Raster persentase tutupan kanopi lamun kontinu (`0–100%`) |
| CSV | `Luas_Kerapatan_[metode].csv` | Tabel rekapitulasi `Kelas`, `Keterangan`, `Jumlah_Piksel`, `Luas_m2`, dan `Luas_ha` |
| Style | `[metode].qml` | File simbologi palet 5 kelas kerapatan lamun otomatis |

#### B. Carbon Analysis - Seagrass (AGB, BGB, TCS)

| Tipe | File | Deskripsi |
|------|------|-----------|
| Raster | `AGB_[Kepmen\|LF\|AE].tif` | Estimasi *Above Ground Biomass* lamun (`ton BK/ha`) + Statistik RAT 12 metrik |
| Raster | `BGB_[Kepmen\|LF\|AE].tif` | Estimasi *Below Ground Biomass* lamun (`ton BK/ha`) + Statistik RAT 12 metrik |
| Raster | `TCS_[Kepmen\|LF\|AE].tif` | Estimasi *Total Carbon Stock* ekosistem lamun (`ton C/ha`) + Statistik RAT 12 metrik |
| Style | `[AGB\|BGB\|TCS]_[algoritma].qml` | File simbologi gradasi warna kontinyu biomassa & stok karbon otomatis |

> [!TIP]
> Setiap file GeoTIFF `AGB_*.tif`, `BGB_*.tif`, dan `TCS_*.tif` memuat **12 kolom statistik otomatis** di dalam *Raster Attribute Table (RAT)*: `MIN`, `MAX`, `SUM`, `STANDAR_DEVIASI`, `MAJORITY`, `MINORITY`, `PERCENTILE_25`, `PERCENTILE_50`, `PERCENTILE_75`, `PERCENTILE_95`, `RANGE`, dan `VARIETY`.

---

## $\color{#7c3aed}{\textsf{Instalasi}}$

1. Download file `blue_carbon_seagrass.zip` dari halaman [Releases](https://github.com/FajarRahmawan/OBUS-Seagrass/releases) atau paket ZIP rilis plugin
2. Buka QGIS (**3.2 s.d. 4.x**) → **Plugins** → **Manage and Install Plugins...**
3. Pilih tab **Install from ZIP** → pilih file `blue_carbon_seagrass.zip` → klik **Install Plugin**
4. Jalankan melalui ikon **OBUS** pada toolbar QGIS atau menu **Plugins** → **OBUS**
5. Pada penggunaan perdana, plugin akan memeriksa dan memasang pustaka Python pendukung (`earthengine-api`, `rasterio`, `geopandas`, `scikit-learn`, `xgboost`, `scipy`, `requests`) secara otomatis apabila belum tersedia

---

## $\color{#0f172a}{\textsf{Pengembang}}$

**Fajar Rahmawan** - [PETA ALAM INDONESIA](https://www.petaalam.my.id)  
Pelaporan Isu & Dukungan Teknis: [OBUS-Seagrass Issues](https://github.com/FajarRahmawan/OBUS-Seagrass/issues)

## $\color{#0f172a}{\textsf{Lisensi}}$

GNU General Public License v2.0 (**GPLv2**) — lihat berkas [LICENSE](LICENSE).
