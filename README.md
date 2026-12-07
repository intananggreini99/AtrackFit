# AtrackFit Kediri: sistem lengkap (React + Apache Airflow + Docker Compose)

AtrackFit memantau kualitas udara (ISPU) di setiap ruas jalan Kota dan Kabupaten Kediri, lalu memandu lari, bersepeda,
dan jalan kaki lewat rute berpaparan rendah. Versi 2.0 ini memecah prototipe satu berkas menjadi sistem utuh:

- **Aplikasi web React** (`web/`): React 19 + Vite + TailwindCSS 4 + MapLibre GL JS, responsif untuk ponsel Android,
  tablet, iPad, laptop, dan desktop; bisa dipasang sebagai aplikasi (PWA).
- **Pipeline data Apache Airflow 3.4** (`airflow/`): pengumpulan, pra-pemrosesan, dan analisis inti.
- **Docker Compose** (`docker-compose.yml`): database, broker MQTT, simulator dan ingest sensor, Airflow, API, dan web.

```
 sensor IoT / simulator ──MQTT──> mosquitto ──> ingest ──┐
 API IQAir (11 kota) ─────────────────────────┐          v
 ISPU KLHK SPKU Ngronggo ─────────────────────┼──> Airflow ──> PostgreSQL + PostGIS + TimescaleDB
 laporan kejadian polusi ─────────────────────┘      │                    │
                                                     v                    v
                                     berkas data/*.json            API FastAPI (/api)
                                                     └──────> nginx ──────┘──> aplikasi React (browser)
```

## Menjalankan

Kebutuhan: Docker Engine dengan Compose v2.14 atau lebih baru, RAM minimal 6 GB untuk Docker (8 GB bila menjalankan DAG
peta OSM dalam mode simulasi), ruang disk sekitar 10 GB.

```bash
cp .env.example .env              # lalu ganti semua sandi di .env
echo "AIRFLOW_UID=$(id -u)" >> .env   # Linux: agar Airflow bisa menulis ke dataset/ dan masukan/
docker compose up -d --build
```

Urutan saat pertama kali: database membuat skema, `airflow-init` menyiapkan metadata Airflow dan akun admin, lalu DAG
`atrackfit_muat_awal` berjalan sendiri sekali (sekitar 1 menit) untuk memuat 63.359 ruas jalan, mengisi 7 hari data
simulasi, mengkalibrasi sensor, dan mengekspor berkas aplikasi. Setelah itu DAG per jam berjalan tiap menit ke-5.

| Alamat | Isi |
| --- | --- |
| http://localhost:8088 | Aplikasi AtrackFit (React) |
| http://localhost:8088/api/docs | Dokumentasi API (Swagger) |
| http://localhost:8080 | Apache Airflow (akun `AIRFLOW_ADMIN_USER` / `AIRFLOW_ADMIN_PASSWORD` di `.env`) |
| localhost:1883 | Broker MQTT untuk perangkat sensor |
| localhost:5433 | PostgreSQL (hanya dari komputer sendiri) |

Perintah berguna: `docker compose logs -f airflow-scheduler`, `docker compose ps`, `docker compose down` (data tetap di
volume), `docker compose down -v` (hapus semua data).

## Layanan

| Layanan | Image | Fungsi |
| --- | --- | --- |
| `db` | `timescale/timescaledb-ha:pg17` | PostgreSQL 17 + PostGIS + TimescaleDB; database `atrackfit` (data) dan `airflow` (metadata) |
| `mqtt` | `eclipse-mosquitto:2` | Broker pesan sensor, topik `atrackfit/kediri/<device_id>/telemetry` |
| `simulator` | `layanan/` | Memutar ulang bacaan 43 sensor dataset ke MQTT secara waktu nyata (profil Compose `simulasi`) |
| `ingest` | `layanan/` | Berlangganan MQTT, menulis bacaan ke tabel `telemetri` (hypertable) dengan COPY |
| `airflow-init`, `airflow-apiserver`, `airflow-scheduler`, `airflow-dag-processor` | `airflow/` | Apache Airflow 3.4 dengan LocalExecutor |
| `api` | `api/` | FastAPI: status pipeline, sensor terkini, ISPU, estimasi per ruas, evaluasi, kalibrasi, sesi olahraga |
| `web` | `web/` | nginx: hasil build React, berkas `data/` dari Airflow (volume `keluaran`), proksi `/api` |

## Pipeline Airflow

| DAG | Jadwal | Tugas |
| --- | --- | --- |
| `atrackfit_muat_awal` | sekali (`@once`) | `buat_skema` → `muat_statis` → `ekspor_statis` → `isi_awal` → `ekspor_udara`, `ekspor_riwayat` |
| `atrackfit_per_jam` | `5 * * * *` | `kumpul_iqair`, `kumpul_ispu`, `kumpul_kejadian` → `praproses_sensor` → `estimasi_ruas` → `ekspor_udara` |
| `atrackfit_harian` | `20 0 * * *` | `kalibrasi_a1` → `ekspor_udara_hari_baru`; `ekspor_riwayat` |
| `atrackfit_peta_osm` | manual | `salin_pbf` → `siapkan_osm_pbf` → `bangun_graf` → `wilayah_resmi` → `siapkan_tempat` → `ekspor_statis` → `muat_statis` → `isi_ulang` |

Logika pipeline ada di paket Python `airflow/pipa/atrackfit_pipa` (bisa dipanggil tanpa Airflow untuk uji):

1. **Pengumpulan** (`kumpul.py`). IQAir `/v2/city` untuk 11 kota (jeda 13 detik, batas paket gratis), ISPU KLHK SPKU
   Ngronggo dari CSV yang ditaruh di `masukan/ispu/` (ISPU per parameter dihitung ulang sesuai Permen LHK P.14/2020),
   laporan kejadian polusi, dan telemetri sensor lewat MQTT (layanan `ingest`).
2. **Pra-pemrosesan** (`praproses.py`, `kalibrasi.py`). QC per bacaan: di luar rentang fisik, macet (nilai sama 10 menit),
   lonjakan (median bergerak + MAD). Kalibrasi A1 harian: PM2.5 = a·mentah + b·RH + c dan NO2 dengan cara sama, dilatih
   pada node kolokasi ATF-KDR-00 terhadap SPKU (14 hari, 70% latih / 30% uji urut waktu). Median 10 menit bacaan lolos
   QC ke `sensor_10menit`, rekap QC per perangkat per jam ke `qc_sensor_jam`. Mode asli: lonjakan yang bertahan dicatat
   sebagai kejadian.
3. **Analisis inti** (`estimasi.py`). Estimasi A2 tiap jam untuk 63.359 ruas: regresi guna lahan aditif
   PM2.5 = latar IQAir (IDW) × (b0 + b1·faktor urban + b2·elevasi) + b3·indeks lalu lintas, ridge ke koefisien jam sebelumnya,
   lalu koreksi residual sensor (kernel Gauss 600 m). Koreksi jaringan: penguatan unit sensor berbeda-beda, jadi model
   dilatih pada sensor selain node kolokasi, diprediksi di lokasi kolokasi, dan rasio (median 72 jam) dikalikan ke
   bacaan jaringan. NO2 dengan struktur yang sama (latar = NO2 SPKU × 0,75). ISPU indikatif = maks(ISPU PM2.5, ISPU NO2).
   Mode simulasi: tiap jam dibandingkan dengan medan benar dataset bersama dua pembanding.
4. **Ekspor** (`ekspor.py`). `graf.json` (graf jalan, wilayah), `udara.json` (24 jam hari ini; jam yang belum lewat diisi
   perkiraan dari pola harian 7 hari, ditandai di aplikasi), `riwayat.json`, `tempat.json`, `peta/*.json`, ditulis atomik
   ke volume yang disajikan nginx.

Hasil uji pada 41 jam data simulasi (7 Desember 2026 pukul 16:30 sebagai "sekarang"):

| Metode | RMSE PM2.5 (µg/m³) | MAE | Bias |
| --- | --- | --- | --- |
| LUR + koreksi jaringan + residual (dipakai) | 2,71 | 2,21 | −1,28 |
| Latar IQAir saja | 4,16 | 3,28 | −3,24 |
| IDW sensor saja | 10,26 | 9,76 | +9,63 |

RMSE NO2 model yang dipakai 3,70 µg/m³. Kalibrasi A1 node kolokasi: RMSE uji 0,58 µg/m³ (mentah 14,4), R² 0,995.
Galat terbesar ada di jam sibuk pagi (06.00–08.00), saat gradien lalu lintas paling tajam.

### Mode simulasi dan waktu

Mode simulasi memutar ulang dataset 8 minggu (1 Sep–26 Okt 2026). Waktu nyata dipetakan ke waktu dataset dengan
pergeseran kelipatan 56 hari, sehingga jam dan hari dalam minggu sama dengan sekarang; setelah 56 hari pemutaran
kembali ke awal. Riwayat pengguna contoh ikut digeser. Untuk demo di jam tertentu, isi `ATRACKFIT_SEKARANG`
(mis. `2026-12-07T16:30`) di lingkungan layanan Airflow dan simulator.

### Beralih ke data asli

1. Di `.env`: `ATRACKFIT_MODE=asli`, `COMPOSE_PROFILES=` (simulator mati), isi `IQAIR_KEY`.
2. ISPU KLHK: taruh CSV per jam stasiun SPKU Ngronggo di `masukan/ispu/` (kolom `waktu, pm10, pm25, so2, co, o3, no2, hc`
   dalam µg/m³; nama kolom lain dipetakan lewat `ISPU_KOLOM`), atau isi `ISPU_URL`. Berkas yang sudah dimuat dipindah ke
   `masukan/ispu/selesai/`.
3. Sensor: firmware mengirim JSON ke `atrackfit/kediri/<device_id>/telemetry` di port 1883 dengan isi
   `{"ts":"2026-12-07T16:30:04+07:00","seq":1,"pm1_0":..,"pm2_5":..,"pm10":..,"co_ppm":..,"no2_ppb":..,"temp_c":..,"rh_pct":..,"press_hpa":..,"batt_v":..,"rssi_dbm":..}`.
   Untuk perangkat dari luar jaringan, aktifkan sandi (dan TLS) di `mosquitto/mosquitto.conf`, lalu isi `MQTT_USER`/`MQTT_PASSWORD`.
   Registri perangkat ada di `dataset/data/06_registri_perangkat.csv` (dimuat ke tabel `perangkat`).
4. `docker compose up -d`, lalu jalankan ulang DAG `atrackfit_muat_awal` dari UI Airflow.

Variable Airflow (`atrackfit_mode`, `iqair_key`, `ispu_url`, `ispu_kolom`) juga bisa diubah di UI: Admin → Variables.

### Memperbarui peta OSM

Taruh ekstrak `.osm.pbf` baru di `masukan/osm/` lalu jalankan DAG `atrackfit_peta_osm`. Mode simulasi membangun ulang
seluruh dataset simulasi di atas graf baru (beberapa menit, beberapa GB RAM); mode asli hanya graf jalan. Estimasi lama
dihapus karena indeks ruas berubah.

## Aplikasi React (`web/`)

```
web/src/
  App.jsx, main.jsx, store.js (zustand: keadaan dan aksi)
  lib/     data (dekode graf, medan polusi), rute (Dijkstra, rekomendasi A4), lacak (pelacakan, pengalihan A5),
           fisiologi (dosis A6, APD A8, ambang A9), jalan, tempat, riwayat, wilayah, google, api, i18n, format
  peta/    peta.js (MapLibre: lapisan, label, detail OSM, peta dasar), basis.js, kendali.js
  komponen/ PetaKotak, Tentang, Ui (komponen dasar bergaya Tailwind), Ikon
  tab/     Udara, Rute, Aktivitas, Riwayat, Profil
  gaya.css TailwindCSS 4: token warna, varian tata letak, gaya elemen buatan MapLibre
```

### Gaya (TailwindCSS 4)

Semua tampilan memakai kelas utilitas Tailwind; tidak ada berkas CSS per komponen. `src/gaya.css` berisi:

- **Token** di `@theme`: warna merek (`teal`, `rute`), permukaan (`dasar`, `latar`, `panel`, `garis`), teks (`tinta`,
  `redup`), skala ISPU resmi (`baik`, `sedang`, `ts`, `sts`, `bhy`), serta huruf `font-sans` (Barlow) dan `font-angka`
  (Barlow Semi Condensed). Kelas seperti `bg-panel` atau `text-tinta` otomatis berganti di mode gelap karena token
  ditimpa di `prefers-color-scheme: dark`; peta MapLibre membaca token yang sama.
- **Varian tata letak**: `lebar:` (lebar ≥ 1024 px, atau ≥ 640 px dalam posisi mendatar), `sempit:` (kebalikannya),
  dan `pendek:` (tinggi ≤ 480 px, ponsel mendatar).
- Gaya untuk elemen yang dibuat langsung oleh MapLibre (label kecamatan, penanda S/F/checkpoint, label jarak) dan
  keterangan grafik `data-tip`.

Komponen dasar ada di `komponen/Ui.jsx` (`Judul`, `Kartu`, `Tombol`, `TombolHantu`, `Segmen`, `Sel`, `Sakelar`,
`Lipat`, `Badge`, `DuaKolom`, dll.). Kelas tambahan digabung dengan `cx()` yang memakai `tailwind-merge`, jadi
`<Kartu className="mt-0">` benar-benar menimpa `mt-2.5` bawaan.

### Tata letak responsif

| Layar | Contoh | Tata letak |
| --- | --- | --- |
| Ponsel tegak (< 640 px) | Android 360×800, 412×915 | kepala ringkas, peta 42% tinggi layar, panel bergulir, navigasi bawah; peta disembunyikan di tab Profil |
| Tablet tegak (640–1023 px) | iPad 768×1024, tablet Android 800×1280 | sama, peta 48% tinggi layar, isi panel dua kolom (mis. ISPU dan APD di kiri, grafik dan sensor di kanan) |
| Ponsel atau tablet mendatar, laptop, desktop | 800×360, iPad 1024×768, iPad Pro 1024×1366, 1366×768, 1920×1080 | rail navigasi kiri, panel samping (330–500 px), peta mengisi sisa layar |

Area aman layar berponi (`viewport-fit=cover`, `env(safe-area-inset-*)`), target sentuh minimal 44 px, fokus papan
ketik terlihat, gerakan dikurangi bila `prefers-reduced-motion`. `public/manifest.webmanifest` dan ikon 192/512 px
(termasuk ikon *maskable*) membuat aplikasi bisa ditambahkan ke layar utama Android dan iOS.

Data besar (graf 63 ribu ruas, medan per jam) disimpan di luar React (objek `G`) dan komponen dirender ulang lewat
penghitung versi di store. Aplikasi membaca `data/*.json` dan memeriksa `udara.json` baru tiap 5 menit. Bila API tersedia,
sesi olahraga yang diselesaikan disimpan ke `/api/sesi`; tanpa API (mis. berkas statis) sesi disimpan di peramban.

Pengembangan: `cd web && npm install && npm run dev` (Vite di port 5173; `/data` dan `/api` diteruskan ke
http://localhost:8088, ubah dengan `ATRACKFIT_DEV_PROXY`). Build: `npm run build` → `web/dist`.

## API (`api/main.py`)

| Endpoint | Isi |
| --- | --- |
| `GET /api/status` | mode, aliran telemetri 10 menit terakhir, jam estimasi terakhir, jejak tiap tahap pipeline |
| `GET /api/sensor/terkini` | PM2.5/NO2 terkalibrasi 10 menit terakhir dan bacaan mentah terakhir tiap perangkat |
| `GET /api/ispu/spku?jam=48` | ISPU SPKU per jam |
| `GET /api/ruas/{idx}?jam=48` | estimasi PM2.5, NO2, ISPU satu ruas per jam |
| `GET /api/ringkasan/kecamatan` | PM2.5 rata-rata dan ISPU tertinggi per kecamatan pada jam terakhir |
| `GET /api/evaluasi?hari=7` | akurasi estimasi (mode simulasi) |
| `GET /api/kalibrasi`, `GET /api/kualitas-sensor` | riwayat koefisien A1; kelengkapan dan QC 24 jam per perangkat |
| `GET/POST/DELETE /api/sesi` | sesi olahraga dari aplikasi |

## Basis data

Tabel (lihat `db/init/sql/skema.sql`): `ruas` (+ geometri PostGIS), `perangkat`, `iqair_lokasi`, `telemetri`
(hypertable, retensi 120 hari), `iqair_kota_jam`, `ispu_spku_jam`, `kejadian`, `sensor_10menit` (hypertable),
`qc_sensor_jam`, `kalibrasi`, `estimasi_ruas_jam` (hypertable, kompresi setelah 3 hari), `model_estimasi`,
`evaluasi_estimasi`, `sesi_aplikasi`, `status_pipa`.

## Struktur folder

```
docker-compose.yml, .env.example
db/init/            skrip awal database (pengguna, ekstensi) dan sql/skema.sql
airflow/            Dockerfile, requirements.txt, dags/ (4 DAG), pipa/atrackfit_pipa/ (logika pipeline)
layanan/            simulator.py dan ingest.py (MQTT)
api/                main.py (FastAPI)
web/                aplikasi React (Vite), Dockerfile, nginx.conf
mosquitto/          konfigurasi broker
dataset/            dataset simulasi, sumber geospasial, skrip penyiapan (README sendiri)
masukan/ispu/, masukan/osm/   tempat menaruh CSV ISPU KLHK dan ekstrak PBF baru
```

## Pengujian yang sudah dilakukan

- Paket pipeline dijalankan penuh terhadap PostgreSQL 16 (muat awal 7 hari, estimasi 41 jam, ekspor) dan keempat DAG
  dijalankan dengan `airflow dags test` di Apache Airflow 3.4.0: `atrackfit_per_jam` (12 detik), `atrackfit_harian`,
  `atrackfit_muat_awal` (sekitar 45 detik), dan `atrackfit_peta_osm` dalam mode asli (98 detik, graf 63.359 ruas dibangun
  ulang dari PBF dengan hasil sama).
- Simulator → broker MQTT → ingest → tabel `telemetri` (diuji dengan broker MQTT Python), semua endpoint API, dan
  aplikasi React di Chromium (muat 1,5 detik, rekomendasi 7 rute 1,4 detik, pengalihan rute, riwayat, bahasa Inggris,
  penyimpanan sesi ke API) tanpa galat JavaScript.
- Tampilan Tailwind diuji di delapan ukuran layar (360×800, 412×915, 800×360, 768×1024, 1024×768, 1024×1366,
  1366×768, 1920×1080) untuk kelima tab: tidak ada gulir mendatar, tidak ada elemen keluar panel, peta terisi penuh,
  tanpa galat JavaScript; mode gelap juga diperiksa.
- `docker compose config` valid. Image Docker belum dibangun dan dijalankan di lingkungan pengembangan ini karena akses
  ke Docker Hub tertutup di sana, jadi jalankan `docker compose up --build` pertama kali di komputer Anda dan periksa
  `docker compose ps`. PostGIS dan TimescaleDB juga hanya aktif di container (uji lokal tanpa keduanya; skema menangani
  keduanya secara bersyarat).

## Lisensi dan atribusi

Jalan, bangunan, tempat OSM: © kontributor OpenStreetMap (ODbL). Jalan Kota: RBI Kota Kediri. Batas wilayah:
idn-area-boundary dengan kode Kemendagri. Data polusi, sensor, dan pengguna: **simulasi** (lihat `dataset/README.md`).
Peta: MapLibre GL JS (BSD-3-Clause). Apache Airflow (Apache-2.0). TimescaleDB Community (Timescale License).
