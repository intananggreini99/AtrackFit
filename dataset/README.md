# Dataset Simulasi AtrackFit — Seluruh Kota Kediri dan Kabupaten Kediri

Dataset ini dipakai untuk mengembangkan dan menguji AtrackFit (kalibrasi sensor, estimasi spasial, ST-GNN,
peringkat rute LightGBM, agen RL pengalihan rute, dan prototipe aplikasi) **sebelum** sensor lapangan terpasang.
Semua file di `data/` ditulis **seolah-olah diambil dari sensor dan sistem**. Data acuannya berasal dari dua sumber dengan
skema aslinya:

- **ISPU KLHK**: stasiun SPKU Kota Kediri Ngronggo, 7 parameter per jam dan ISPU (Permen LHK 14/2020). Ini acuan darat
  untuk kalibrasi sensor (A1) dan kisaran gas latar (CO, NO2, O3, SO2).
- **API IQAir (AirVisual v2, `/v2/city`)**: 11 kota IQAir di dalam dan sekitar Kediri (Kediri, Pare, Ngasem, Gampengrejo,
  Wates, Kertosono, Nganjuk, Jombang, Ngantru, Tulungagung, Blitar), seolah-olah diambil tiap jam: US AQI, PM2.5, suhu,
  kelembapan, tekanan, angin, dan kode cuaca. Ini sumber PM2.5 latar regional dan cuaca.

Dari data acuan itu dibangun medan polusi per ruas, lalu bacaan 43 perangkat IoT ditulis seperti pesan MQTT sensor
(`device_id`, nomor urut, baterai, RSSI, bias kelembapan PMS5003, drift sensor gas, paket hilang, macet, dan lonjakan).
Nilai benar disimpan terpisah di `kebenaran_simulasi/`.

> **Label wajib di laporan:** ini *data simulasi berformat sensor*, bukan hasil pengukuran lapangan.

| Hal | Isi |
| --- | --- |
| Wilayah | Seluruh Kota Kediri (3 kecamatan, 46 kelurahan) dan Kabupaten Kediri (26 kecamatan, 344 desa/kelurahan); kode wilayah resmi Kepmendagri |
| Koridor uji lapangan | Desa Sidomulyo dan Bulu (Kec. Semen) – Kel. Mojoroto – Kel. Semampir dan Balowerti; kolom `koridor_uji` |
| Periode | 1 September – 26 Oktober 2026 (56 hari, 8 minggu), WIB |
| Seed | 2026 (`python generate_dataset.py --seed 2026` menghasilkan data yang sama persis; sudah diuji ulang) |
| Status data | **Geometri jalan, bangunan, tata guna lahan, batas wilayah, sungai, dan tempat: nyata** (OSM PBF 6 Desember 2026, RBI, Dapodik). Rekaman IQAir, ISPU, telemetri, pengguna, dan sesi: **simulasi** berskema sumber asli; kisaran nilainya dikalibrasi ke data IQAir Kediri |
| Jenis olahraga | Lari, bersepeda, jalan kaki; titik selesai boleh sama atau berbeda dari titik mulai |

![Peta wilayah](data/00_peta_wilayah.png)

## Struktur folder

```
data/                 keluaran "sensor dan sistem" (dipakai model dan aplikasi)
kebenaran_simulasi/   nilai benar simulasi (hanya untuk evaluasi, jangan dipakai sebagai fitur)
sumber/               geometri asli: jalan RBI Kota Kediri, jalan/tempat/dusun OSM (dari PBF), batas desa dan kecamatan, sungai
peta_aplikasi/        tempat.json dan peta/ (detail OSM per kecamatan) yang disalin pipeline Airflow ke folder data aplikasi
*.py                  penyiapan sumber, generator, simulator medan, skrip data asli, ekspor aplikasi
```

## Daftar file `data/`

| File | Baris | Isi | Dipakai untuk |
| --- | --- | --- | --- |
| `00_peta_wilayah.png` | – | Peta ruas berwarna PM2.5 pukul 07.00 dan lokasi perangkat | Laporan |
| `01_wilayah_studi.geojson` | 390 poligon | Batas desa/kelurahan, `kabupaten_kota`, `koridor_uji`, `jumlah_ruas` | Peta, filter wilayah |
| `01_batas_kecamatan.geojson` | 29 poligon | Batas kecamatan (dari gabungan desa) | Peta |
| `02_ruas_jalan.geojson` / `.csv` | 63.359 | Ruas jalan (5.241 RBI di Kota, 58.090 OSM di Kabupaten termasuk jalan desa, gang, dan jalan setapak; 28 penghubung otomatis); ruas > 300 m dipecah. Panjang 8.156 km di Kabupaten, 575 km di Kota | Graf rute, fitur LUR/GNN |
| `02_graf_node.csv` | 49.451 | Simpul graf | Graf rute |
| `03_iqair_lokasi.csv` | 11 | Kota IQAir yang dipakai: nama, koordinat (perkiraan), elevasi, wilayah, endpoint API | Pemetaan acuan ke ruas |
| `04_iqair_kota_jam.csv` | 14.579 | Rekaman API IQAir per kota per jam (`ts` UTC): `aqius`, `mainus`, `aqicn`, `maincn`, `p2_conc`, `tp`, `pr`, `hu`, `ws`, `wd`, `ic`, `heatIndex`; 1,4% jam hilang seperti gagal ambil | PM2.5 latar dan cuaca untuk A2, A3; dispersi |
| `04_iqair_contoh_respons.jsonl` | 33 | Respons JSON utuh `/v2/city` (3 per kota) | Uji ingest API |
| `05_spku_ngronggo_ispu_jam.csv` | 1.344 | ISPU KLHK stasiun `KDR_NGRONGGO` ("KOTA KEDIRI NGRONGGO"): 7 parameter + ISPU lengkap | Referensi kalibrasi A1, gas latar, validasi E1 |
| `06_registri_perangkat.csv` | 43 | Registri ATF-KDR-00 s.d. 42: lokasi, desa, kecamatan, ruas, tipe titik, sensor, firmware, komunikasi, interval | Pemetaan sensor ke ruas |
| `06_telemetri_perangkat.csv.gz` | 1.703.446 | Bacaan mentah: 16 perangkat tiap ±60 detik (WiFi/4G), 27 perangkat Kabupaten tiap ±300 detik (LoRaWAN) | A1, kontrol mutu, A2 |
| `06_contoh_payload_mqtt.jsonl` | 214 | Contoh pesan MQTT per topik perangkat (10 menit pertama) | Uji ingest/broker |
| `09_profil_pengguna.csv` | 60 | Profil pengguna (16 rentan; olahraga utama 23 lari, 17 bersepeda, 20 jalan kaki) | A6, A9 |
| `10_sesi_olahraga.csv` | 1.000 | Ringkasan sesi: 323 lari, 368 bersepeda, 309 jalan kaki; 440 selesai di titik mulai; 371 mulai di Kota, 629 di Kabupaten | E3, analisis dosis |
| `11_jejak_aktivitas_5detik.csv.gz` | 370.283 | Jejak GPS, kecepatan, pace, HR, ventilasi, PM2.5, dosis tiap 5 detik | A6, uji pengalihan |
| `12_kandidat_rute_peringkat.csv` | 4.012 | Kandidat rute per sesi + fitur + label relevansi | Latih/uji LightGBM LambdaRank (A4) |
| `13_tempat.csv` | 2.298 | Tempat nyata (1.178 sekolah, 293 pasar/toko, 152 masjid, 147 kuliner, kantor, kesehatan, taman, wisata, gereja, halte, makam, dll.); kolom `lokasi_cocok_alamat` menandai 2.219 titik yang dipetakan + desa, jalan terdekat, sumber | Ikon dan label di peta, nama titik rute, landmark di detail jalan |
| `metadata.json` | – | Parameter, periode, seed, jumlah baris, sebaran ISPU, sumber | Reproduksi |

## Daftar file `kebenaran_simulasi/`

| File | Ukuran | Isi |
| --- | --- | --- |
| `medan_polusi_ruas_jam.npz` | 63.359 ruas × 1.344 jam | PM2.5 dan NO2 benar per ruas per jam (`pm25_x10`, `no2_x10`: uint16, satuan 0,1 µg/m³; `waktu`, `segment_id`) |
| `kejadian_polusi.csv` | 210 | 60 pembakaran lahan (lahan Kabupaten di bawah ±700 m), 60 pembakaran sampah, 90 kemacetan |
| `sensor_kebenaran.csv.gz` | 1.725.696 | Nilai benar di lokasi tiap perangkat pada tiap waktu kirim + `label_qc` (ok, hilang, macet, lonjakan) |
| `cuaca_acuan_kota.csv` | 1.344 | Deret cuaca penggerak dunia simulasi (Kota Kediri) sebelum "diukur" IQAir; arah dan kecepatan angin menggeser asap kejadian |

Medan benar disimpan dalam `.npz` karena dalam CSV ukurannya lebih dari 10 juta baris. Untuk label CSV:

```python
from simulator_medan import MedanPolusi
mp = MedanPolusi('data', 'kebenaran_simulasi')
mp.ekspor_csv('medan_minggu1.csv.gz', '2026-09-01', '2026-09-08')      # waktu, segment_id, pm25, no2, ispu
mp.pm25(['s00012'], '2026-09-14T06:42:30')                                # nilai per menit dengan kejadian tepat waktu
```

## Kamus kolom penting

**02_ruas_jalan** — `segment_id` (ruas hasil pemecahan berakhiran `_1`, `_2`, ...); `u`, `v` (simpul ujung); `nama_jalan`
(nama asli RBI/OSM); `jalan_induk`, `nomor_jalan`, `gang` (hasil `nama_jalan.py`: "Jl. Semeru XII" → Jl. Semeru + XII,
"Jl. Bujel GG 2 Timur" → Jl. Bujel + Gg. 2 Timur; untuk nama yang hanya berisi gang, jalan induk diambil dari jalan bernama
yang tersambung); `kelas` (arteri,
kolektor_primer, kolektor_sekunder, lokal, lingkungan, setapak); `kelas_rbi` (kelas RBI, atau padanan untuk OSM: trunk/primary →
Jalan Arteri Primer, secondary → Jalan Kolektor Primer, tertiary → Jalan Lokal Primer, residential/service → Jalan Lingkungan
Primer); `panjang_m`; `mid_lat`, `mid_lon`; `desa_kelurahan`, `kecamatan`, `kabupaten_kota`, `koridor_uji`;
`jarak_ke_jalan_besar_m`; `kepadatan_jalan_km_per_km2` (radius 300 m); `indeks_lalin`; `faktor_urban` (1,00–1,28);
`jarak_ke_pusat_kota_m` (ke Jl. Dhoho); `sumber_geometri`.

**03_iqair_lokasi** — `location_id`, `city`, `state`, `country`, `latitude`, `longitude`, `elevation` (perkiraan kasar dari jarak
ke G. Kelud dan G. Wilis, bukan DEM), `wilayah`, `endpoint`, `sumber_data_iqair`, `koordinat`. Lokasi di Kabupaten Kediri memakai
titik representatif kecamatan bernama sama; data asli memakai `data.location.coordinates` dari respons API.

**04_iqair_kota_jam** — satu baris per kota per pengambilan, mengikuti respons `/v2/city`: `city`, `state`, `country`, `lat`,
`lon`, `ts` (UTC, ISO 8601), `aqius` (US AQI, titik potong 2024), `mainus`, `aqicn` (AQI China), `maincn`, `p2_conc` (PM2.5
µg/m³), `p2_aqius`, `p2_aqicn`, `tp` (°C), `pr` (hPa), `hu` (%), `ws` (m/s), `wd` (derajat), `ic` (kode ikon cuaca; 09/10/11 =
hujan), `heatIndex` (°C). PM2.5 Kediri rata-rata 36 µg/m³ pukul 00–06 (US AQI sekitar 102) dan 13 µg/m³ pukul 12–14 (US AQI
sekitar 58), sesuai pola prakiraan per jam IQAir untuk Kediri. Menurut halaman IQAir, data Kediri berasal dari model berbasis
satelit, bukan stasiun darat: perlakukan sebagai latar regional.

**05_spku_ngronggo_ispu_jam** — skema ISPU KLHK; konsentrasi per jam `pm10, pm25, so2, co, o3, no2, hc` (µg/m³); rata-rata sesuai Permen
(`*_rata24jam`, `co_rata8jam`, `o3_rata1jam`, `no2_rata1jam`, `hc_rata3jam`); `ispu_*`; `ispu`; `parameter_kritis`; `kategori`; `warna`.

**06_registri_perangkat** — `device_id`, `node_id`, `nama_lokasi`, `desa_kelurahan`, `kecamatan`, `kabupaten_kota`, `tipe`
(kolokasi_referensi, tepi_jalan_besar, tepi_jalan_penghubung, tepi_jalan_kecamatan, tepi_jalan_desa, permukiman), `lat`, `lon`,
`segment_id`, `sensor`, `firmware`, `komunikasi` (WiFi/4G atau LoRaWAN), `interval_kirim_s` (60 atau 300), `tinggi_pasang_m`,
`daya`, `tanggal_pasang`. ATF-KDR-00 berada satu lokasi dengan SPKU Ngronggo.

**06_telemetri_perangkat** — `device_id`, `ts` (ISO 8601, +07:00), `seq` (loncatan = paket hilang), `pm1_0`, `pm2_5`, `pm10`
(µg/m³, bilangan bulat seperti PMS5003, bias kelembapan), `co_ppm`, `no2_ppb`, `temp_c`, `rh_pct`, `press_hpa`, `batt_v`,
`rssi_dbm`. PM2.5 mentah rata-rata 2,0 kali nilai benar; kalibrasi linear (PM2.5 mentah + RH) ATF-KDR-00 terhadap SPKU per jam
menurunkan RMSE dari 34,3 menjadi 2,1 µg/m³ pada 30% data uji.

**10_sesi_olahraga** — `jenis_olahraga`; `node_mulai`, `node_selesai`; `selesai_sama_dengan_mulai` (True: pengguna mengisi
`target_jarak_m` dan rute kembali ke titik mulai); `kecamatan_mulai`; `dosis_total_ug`; `dosis_prediksi_rute_dipilih_ug` vs
`dosis_prediksi_rute_terpendek_ug`; `menit_di_atas_ambang`; `rating_kenyamanan`.

**12_kandidat_rute_peringkat** — satu baris per kandidat; kelompokkan per `session_id` untuk LambdaRank. `selesai_sama_dengan_mulai`,
`alpha_pembangkit`, `label_relevansi` (3 dipilih dan nyaman, 2 dipilih, 1 ditampilkan, 0 tidak ditampilkan), `urutan_ruas`.

**13_tempat** — titik nyata dari sumber terbuka (bukan sintetis). `kategori` (sekolah, kantor, taman, olahraga, rumah_sakit,
kesehatan, masjid, gereja, ibadah_lain, makam, museum, wisata, alam, penginapan, kuliner, belanja, halte, layanan, lainnya);
`jalan_terdekat` dan `jarak_ke_jalan_m` ke ruas di `02_ruas_jalan`; `lokasi_cocok_alamat` = False bila koordinat sumber
bertentangan dengan alamatnya (mis. > 500 m dari desa yang disebut bersama kecamatannya). 13 titik seperti itu tidak dipetakan.

## Cara pakai

```python
import pandas as pd
ruas = pd.read_csv('data/02_ruas_jalan.csv')
tel  = pd.read_csv('data/06_telemetri_perangkat.csv.gz')
kand = pd.read_csv('data/12_kandidat_rute_peringkat.csv')

import lightgbm as lgb                                  # A4: LightGBM LambdaRank
fitur = ['panjang_m', 'tambahan_jarak_pct', 'dosis_prediksi_ug', 'pm25_rerata', 'ispu_maks_indikatif',
         'porsi_jalan_besar', 'jumlah_persimpangan', 'kemiripan_favorit', 'jam_mulai', 'intensitas_rencana']
kand = kand.sort_values('session_id')
lgb.LGBMRanker(objective='lambdarank').fit(kand[fitur], kand['label_relevansi'],
                                           group=kand.groupby('session_id').size().values)
```

## Aplikasi (`../web`) dan pipeline (`../airflow`)

> Sejak versi 2.0 aplikasi web ditulis ulang dengan **React** (folder `../web`) dan datanya disiapkan oleh **Apache Airflow**
> (folder `../airflow`), semuanya dijalankan dengan Docker Compose dari folder induk (lihat `../README.md`). Berkas aplikasi
> (`graf.json`, `udara.json`, `riwayat.json`, `tempat.json`, `peta/`) kini ditulis DAG Airflow, bukan skrip di folder ini.
> Uraian fitur di bawah tetap berlaku untuk aplikasi React.

Prototipe web untuk pegiat olahraga dengan peta **MapLibre GL JS 5.24.1** (dimuat dari cdn.jsdelivr.net): monitoring ISPU per
ruas di seluruh Kediri, peringatan, saran APD (N95, goggles), rute alternatif dan bebas polusi, pelacakan lari/bersepeda/jalan
kaki, dan pengalihan rute otomatis.

**Peta dasar** (tombol lapisan di samping peta). Di atas semua pilihan digambar ISPU tiap ruas, sensor, asap kejadian, rute, dan
ikon tempat yang bisa diketuk; warna ISPU di jalan bisa dimatikan agar nama di peta dasar terbaca penuh.

| Pilihan | Isi | Syarat |
|---|---|---|
| Peta vektor AtrackFit (bawaan) | Dari ekstrak OSM PBF: semua jalan, gang, dan jalan setapak bernama, 308 ribu bangunan, tata guna lahan (sawah, kebun, hutan, permukiman, makam), sungai dan saluran, nama dusun, 2.219 tempat dan ikon masjid/sekolah tanpa nama; ruas RBI di Kota | Selalu tersedia, juga di pratinjau claude.ai |
| OpenStreetMap | Ubin `tile.openstreetmap.org`: semua jalan dan gang, bangunan, toko, sekolah, nomor rumah | Akses internet ke server ubin |
| Google Maps | Ubin 2D Google (Map Tiles API, `mapType` roadmap, bahasa id-ID/en-GB, region ID): nama jalan, gang, sekolah, toko, dan tempat | API key Google Maps Platform dengan Map Tiles API aktif |
| Google Satelit | Ubin satelit Google dengan lapisan jalan dan label (`layerRoadmap`) | API key yang sama |

API key dimasukkan di lembar peta dasar dan hanya disimpan di peramban itu (localStorage); token sesi Google dibuat dengan
`createSession` dan dipakai ulang sampai kedaluwarsa. Sesuai kebijakan Map Tiles API, peta menampilkan tulisan "Google Maps"
dan teks hak cipta dari endpoint `viewport` (berubah mengikuti area yang terlihat), isi Google hanya ditampilkan dan tidak disalin
ke dataset. Untuk produksi, pakai logo resmi dari paket aset atribusi Google, batasi API key ke domain aplikasi, dan ganti
`tile.openstreetmap.org` dengan server ubin sendiri atau penyedia berlisensi (kebijakan OSM hanya untuk pemakaian ringan dan
mewajibkan atribusi "© OpenStreetMap contributors", yang sudah tampil di pojok peta).

**Batas pratinjau claude.ai**: halaman artifact hanya boleh memuat berkasnya sendiri, jadi ubin OpenStreetMap dan Google tidak
bisa dimuat di sana. Aplikasi mencoba peta dasar pilihan, dan bila ubin gagal (3 galat atau 8 detik), kembali ke peta vektor
AtrackFit dan memberi tahu pengguna. OpenStreetMap dan Google Maps tampil saat aplikasi dibuka dari localhost atau hosting sendiri.

**Buka di Google Maps** (berfungsi juga di pratinjau): tautan Maps URLs di tab Udara (lokasi), Rute (titik start, rute
rekomendasi terpilih, rute buatan sendiri), kartu tempat, dan detail sesi di Riwayat. Tautan rute memakai `dir/?api=1` dengan
start, tiga titik di 25/50/75% rute (batas waypoint Google Maps di peramban ponsel), finish, dan `travelmode` walking atau
bicycling; Google Maps menyusun jalurnya sendiri lewat titik-titik itu dan tidak membawa data ISPU.

**Start dari lokasi pengguna**: saat dibuka, aplikasi meminta izin lokasi (Geolocation API) lalu memakai simpul jalan terdekat
dari posisi GPS sebagai titik start awal dan lokasi di tab Udara (titik biru dengan lingkaran akurasi). Tombol lokasi di samping
kolom start mendeteksi ulang. Bila izin ditolak, lokasi berada lebih dari 3 km dari jaringan jalan Kediri, atau tampilan
memblokir lokasi (pratinjau claude.ai), start tetap di titik bawaan dan pengguna bisa menempel koordinat atau tautan Google Maps.
Deteksi lokasi hanya berjalan di HTTPS atau localhost.

Tab Rute punya dua cara membuat rute:

- **Rekomendasi**: dari titik start, target jarak, dan intensitas (santai, sedang, berat) muncul 5–7 rute berbeda (putaran,
  putaran segitiga; di jaringan jalan yang jarang ditambah rute satu arah dan pergi-pulang), diurutkan menurut dosis per km,
  porsi jalan besar, dan selisih dari target jarak. Rute terpilih bisa disesuaikan di peta.
- **Buat sendiri di peta**: ketuk peta untuk start, checkpoint, dan finish (penanda bisa digeser); jarak tiap bagian dan jarak
  total muncul otomatis. Finish boleh sama dengan start.

**Riwayat dan progres** (tab Riwayat): 27 sesi pengguna U47 dari `10_sesi_olahraga` dan `11_jejak_aktivitas_5detik`
(1 September–24 Oktober 2026) ditambah sesi yang diselesaikan di demo. Tampilan **Mingguan**: jarak total dan selisih dari minggu
sebelumnya, sesi, durasi, hari aktif, target mingguan (bawaan 20 km, diubah di Profil), grafik jarak per hari, dan tren 8 minggu
(ketuk batang untuk membuka minggu itu). Tampilan **Bulanan**: angka yang sama dengan target bulanan dan kalender jarak harian.
Keduanya bisa disaring per jenis olahraga dan menampilkan udara selama olahraga (dosis PM2.5, PM2.5 rata-rata, menit di atas
ambang, dosis yang terhindar dibanding rute terpendek). Ketuk satu sesi untuk melihat rutenya di peta (diwarnai ISPU indikatif
saat itu), split per km (pace, detak jantung, PM2.5), dan tombol **Ulangi rute ini dengan udara sekarang**.

**Dua bahasa**: tombol ID/EN di atas aplikasi (juga di Profil) mengganti seluruh teks aplikasi dan kolom fitur ke bahasa
Indonesia atau Inggris, termasuk arah belok, nama rute, peringatan, dan format angka (5,2 km / 5.2 km). Pilihan bahasa dan sesi
demo diingat di peramban (localStorage).

Hari demo: Sabtu, 24 Oktober 2026, pukul 16:30 (ada pembakaran lahan di Kabupaten Kediri sebelah timur laut kota sejak 15:06), supaya seluruh riwayat
8 minggu berada sebelum "hari ini".

Setiap rute punya **Detail jalan**: urutan nama jalan, nomor jalan, dan gang yang dilewati, arah belok (lurus, serong, belok,
putar balik), jarak, dan desa yang dilalui; ketuk satu langkah untuk menyorotnya di peta. Saat olahraga, tab Aktivitas
menampilkan jalan saat ini dan belokan berikutnya.

**Peta vektor AtrackFit**: nama jalan, nomor jalan (mis. "Jl. Semeru XII", "Jl. Bandarkidul 12"), dan gang tertulis langsung di peta
mengikuti arah jalan (jalan besar mulai zoom 12, jalan lokal 14, gang 15); nama desa/kelurahan mulai zoom 12,3; nama dusun mulai zoom 13,6; dan 2.219 tempat
bergambar ikon per kategori (taman, sekolah, kantor, rumah sakit, puskesmas, masjid, gereja, halte, wisata, dll.). Ketuk ikon
tempat untuk menjadikannya start atau checkpoint; nama tempat muncul di daftar titik, dan tempat yang dilewati rute ditandai di
peta serta di Detail jalan ("Melewati Taman Sekartaji"). Kotak pencarian start juga mencari nama tempat. Label digambar dengan
huruf Barlow Semi Condensed dari Google Fonts (tanpa berkas glyph).

**Detail peta Kabupaten dari OSM PBF** (`peta_aplikasi/peta/`): `siapkan_osm_pbf.py` membaca ekstrak OpenStreetMap
`planet_111.750_-8.050_112.450_-7.550.osm.pbf` (extract.bbbike.org, 6 Desember 2026) dan menulis satu berkas per kecamatan
(29 berkas, total 12,4 MB; terbesar Pare 1,7 MB). Isinya 308.360 bangunan, 8.957 poligon tata guna lahan (sawah/ladang, kebun,
hutan, semak, rawa, permukiman, niaga, industri, makam, taman), 1.171 sungai dan saluran, 7.199 jalan/gang tambahan yang tidak
masuk graf (gang buntu pendek, jalan di luar komponen utama), dan 954 ikon masjid, musala, sekolah, dan tempat lain yang tidak
bernama. Berkas kecamatan dimuat saat bagian itu terlihat di peta mulai zoom 13, jadi pembukaan aplikasi tetap cepat. Bangunan
digambar mulai zoom 14,5, lahan mulai zoom 11. Kartu detail desa menampilkan jumlah bangunan di OSM dan daftar dusun.

Batas data OSM sendiri: 141 dari 390 desa/kelurahan belum punya bangunan yang dipetakan di OSM (antara lain sebagian besar Kras,
Kandat, Tarokan, Banyakan, Pagu, Mojo, Kunjang, Grogol, dan Ringinrejo), baru 306 dusun yang punya nama di OSM, banyak jalan desa
belum bernama, dan nomor rumah baru 91. Bangunan dari Overture Maps (gabungan OSM, Google Open Buildings CC BY 4.0, dan Microsoft
ODbL) bisa ditambahkan tanpa mengubah aplikasi:

```bash
pip install overturemaps
overturemaps download --bbox=111.75,-8.05,112.45,-7.55 -f geojson --type=building -o sumber/_unduhan/bangunan_overture.geojson
python siapkan_osm_pbf.py sumber/_unduhan/kediri_bbbike.osm.pbf --bangunan-tambahan sumber/_unduhan/bangunan_overture.geojson
```

Isi Google Maps Platform (Places, Geocoding, ubin) tidak disalin ke dataset atau graf karena Ketentuan Layanan Google Maps
Platform melarang menyimpan, mengekstrak, atau membuat konten turunan dari isi Google; Google hanya dipakai sebagai peta dasar
saat aplikasi berjalan (dengan API key pengguna) dan tautan "Buka di Google Maps".

Berkas aplikasi ditulis oleh DAG Airflow `atrackfit_muat_awal` (sekali) dan `atrackfit_per_jam` (tiap jam); jalankan sistem
dengan `docker compose up -d --build` dari folder induk lalu buka http://localhost:8088.

## Membangun ulang dari sumber

1. **Ekstrak OSM**: unduh PBF dari extract.bbbike.org dengan kotak `111.75,-8.05,112.45,-7.55` (format Protocol Buffer), simpan
   di `sumber/_unduhan/kediri_bbbike.osm.pbf`, lalu `python siapkan_osm_pbf.py sumber/_unduhan/kediri_bbbike.osm.pbf --tanggal-ekstrak 2026-12-06`.
   Hasil: `sumber/jalan_osm_kab_kediri.geojson` (50.230 ruas, 8.308 km; topologi dipecah di simpul bersama, gang buntu tanpa nama
   < 60 m dibuang), `sumber/tempat_osm.geojson` (1.213 tempat bernama), `sumber/nomor_rumah_osm.geojson`, `sumber/dusun_osm.geojson`,
   `sumber/rekap_osm_desa.json`, dan `peta_aplikasi/peta/` (detail per kecamatan, `indeks.json`, `dusun.json`). Butuh `pip install osmium shapely pyproj`.
2. **Batas wilayah resmi**: `python siapkan_wilayah_resmi.py --folder sumber/_unduhan/batas_resmi` (390 desa/kelurahan, 29 kecamatan).
3. **Dataset**: `python -u generate_dataset.py` (graf 63 ribu ruas; rute dihitung dengan `scipy.sparse.csgraph`).
4. **Peta ringkas**: `python peta_preview.py data data/00_peta_wilayah.png`.
5. **Tempat**: `python siapkan_tempat.py` (gabung OSM, Dapodik, dan sumber GitHub di bawah → `data/13_tempat.csv`, `peta_aplikasi/tempat.json`).
6. **Aplikasi**: dijalankan DAG Airflow `atrackfit_peta_osm` (langkah 1–5 sekaligus) lalu `atrackfit_muat_awal`; lihat `../README.md`.

## Mengganti dengan data asli

1. **IQAir asli**: isi `IQAIR_KEY`, lalu jalankan `python ambil_iqair.py --keluar data_asli/iqair_kota_jam.csv` tiap jam (cron
   `5 * * * *`) atau `--ulang` selama periode penelitian. Skrip memanggil `/v2/city` untuk 11 kota dengan jeda 13 detik dan
   menambah baris berskema sama seperti `04_iqair_kota_jam`.
2. **ISPU asli**: salin data per jam stasiun "Kota Kediri Ngronggo" dari portal ISPU KLHK (ispu.menlhk.go.id) ke CSV, lalu
   `python siapkan_ispu.py masukan.csv --keluar data_asli/ispu_ngronggo_jam.csv --kolom waktu=... pm25=...` (ISPU dihitung ulang).
3. Bangun ulang dari kedua sumber asli: `python generate_dataset.py --iqair data_asli/iqair_kota_jam.csv --ispu data_asli/ispu_ngronggo_jam.csv`.
   PM2.5 latar dan cuaca diambil dari IQAir; gas latar dari SPKU × 0,75 (porsi latar tanpa lalu lintas sekitar stasiun).
4. **Sensor asli**: tulis telemetri lapangan dengan kolom yang sama seperti `06_telemetri_perangkat`; pipeline dan aplikasi tetap.

## Asumsi dan batasan

- Lokasi persis stasiun Ngronggo tidak tersedia; dipakai titik representatif poligon Kel. Ngronggo. Belum ada SPKU resmi
  Kabupaten Kediri di dataset ini.
- Elevasi lokasi acuan dan ruas adalah perkiraan kasar dari jarak ke G. Kelud dan G. Wilis, bukan DEM.
- Jalan tol dibuang dari graf (tidak untuk olahraga). Komponen jalan terpisah disambung otomatis bila berjarak ≤ 120 m.
- Model simulasi: latar dari 11 kota IQAir (IDW) × koreksi elevasi × faktor urban + kontribusi lalu lintas (kelas jalan × profil jam sibuk × dispersi) +
  kejadian lokal. Bukan model dispersi fisik; pakai untuk mengembangkan dan membandingkan algoritma.
- IQAir untuk Kediri berasal dari model berbasis satelit (bukan stasiun darat), dan koordinat kota IQAir di sini perkiraan.
  IQAir dipakai untuk PM2.5 latar dan cuaca; satu-satunya acuan darat adalah SPKU Ngronggo. IQAir tidak memberi hujan, jadi hujan
  diturunkan dari kode ikon cuaca (`ic` 09/10/11), dan tinggi lapisan batas diperkirakan dari jam, angin, dan hujan.
- Latar di lereng G. Wilis dan G. Kelud dikoreksi lebih bersih (−15% per 1.000 m di atas elevasi kota IQAir terdekat), karena
  kota IQAir berada di dataran.
- PM2.5 rata-rata per ruas 30,3 µg/m³ (tinggi pukul 20.00–07.00, ±39–40; terendah pukul 13.00–14.00, 15,0); ISPU indikatif
  per ruas-jam 17,9% Baik, 76,2% Sedang, 5,9% Tidak Sehat.
- Selisih dosis antara rute terpendek dan kandidat berdosis terendah (560 sesi dengan titik selesai berbeda): median 0,1%,
  persentil 90 sekitar 6,2%, maksimum 33,2% saat ada kejadian lokal. Dengan jalan desa dan gang Kabupaten kini lengkap, pilihan
  rute di Kabupaten jauh lebih banyak daripada versi sebelumnya.
- Label 0 di `12_kandidat_rute_peringkat` sebagian karena kandidat tidak ditampilkan (bias tampilan); bandingkan dengan baseline
  "urut menurut dosis" dan pertimbangkan melatih hanya pada `ditampilkan == True`.

## Sumber dan atribusi

- Jalan Kota Kediri: layer *JaringanJalan* (RBI; Kepgub Jatim; Kepmen PUPR 367/2023; Kepmen Hub 296/2020), dari
  github.com/nafishaalmaswibowo21/WebGIS-Service-Area-Halte-Bus-di-Kota-Kediri (AGPL-3.0).
- Jalan Kabupaten Kediri, bangunan, tata guna lahan, sungai kecil, dusun, dan tempat OSM: © kontributor OpenStreetMap (ODbL),
  ekstrak PBF dari extract.bbbike.org (6 Desember 2026). Basis data turunan (`02_ruas_jalan`, `peta_aplikasi/peta/`) juga berlisensi ODbL.
- Batas desa/kelurahan: github.com/fityannugroho/idn-area-boundary (dari Alf-Anas/batas-administrasi-indonesia, 13 Juni 2023);
  nama dan kode wilayah idn-area-data 4.0.1 (Kepmendagri).
- Sungai: layer Sungai dari github.com/dheaawp/PETA-PERSEBARAN-WISATA-DAN-UMKM-KABUPATEN-KEDIRI.
- ISPU: Permen LHK No. P.14/MENLHK/SETJEN/KUM.1/7/2020; skema data stasiun mengikuti portal ISPU KLHK (ispu.menlhk.go.id).
- IQAir: AirVisual API v2 (api.airvisual.com/v2, dokumentasi api-docs.iqair.com); kisaran suhu, kelembapan, angin, dan US AQI per
  jam dikalibrasi ke prakiraan IQAir untuk Kediri (iqair.com/indonesia/east-java/kediri).
- Peta aplikasi: MapLibre GL JS 5.24.1 (BSD-3-Clause); ubin opsional © kontributor OpenStreetMap (ODbL, tile.openstreetmap.org) dan Google Maps (Map Tiles API, dengan API key pengguna); tautan Google Maps URLs; huruf label Barlow Semi Condensed (SIL Open Font License, via Google Fonts). Atribusi "© kontributor OpenStreetMap (ODbL)" selalu tampil di pojok peta.
- Tempat (`13_tempat`, `peta_aplikasi/tempat.json`): fasilitas kesehatan dari github.com/reisha2263-cloud/PETA-SEBARAN-FASILITAS-KESEHATAN-KABUPATEN-KEDIRI;
  wisata, hotel, dan kuliner dari github.com/dheaawp/PETA-PERSEBARAN-WISATA-DAN-UMKM-KABUPATEN-KEDIRI; halte dari
  github.com/apepzzz/Analisis-Jangkauan-Halte-Kota-Kediri; titik penting desa dari github.com/AyoBuatPeta (Karangpakis, Puhsarang);
  sekolah semua jenjang dari Dapodik Kemendikbud; SMA/SMK/MA dari peta sebaran sekolah Kemendikbud yang dikumpulkan github.com/pstyd/angkot-project. Data OSM: © kontributor
  OpenStreetMap (ODbL).
