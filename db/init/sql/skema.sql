-- Skema data sistem AtrackFit (PostgreSQL + PostGIS + TimescaleDB).
-- Idempoten: dijalankan saat database pertama kali dibuat dan diulang oleh DAG atrackfit_muat_awal.
-- PostGIS dan TimescaleDB dipakai bila terpasang; tanpa keduanya tabel tetap berfungsi (uji lokal).

-- ---------- data statis (dimuat dari dataset / ekstrak OSM)
CREATE TABLE IF NOT EXISTS ruas (
  idx integer PRIMARY KEY,            -- urutan sama dengan 02_ruas_jalan.csv dan larik ruas di graf.json
  segment_id text UNIQUE NOT NULL,
  u text, v text, nama_jalan text, kelas text, panjang_m real,
  mid_lon double precision, mid_lat double precision,
  desa text, kecamatan text, kabupaten_kota text,
  indeks_lalin real, faktor_urban real, jarak_ke_jalan_besar_m real, kepadatan_jalan real, sumber_geometri text
);
CREATE TABLE IF NOT EXISTS perangkat (
  device_id text PRIMARY KEY, nama_lokasi text, desa text, kecamatan text, kabupaten_kota text, tipe text,
  lon double precision, lat double precision, ruas_idx integer, sensor text, komunikasi text,
  interval_kirim_s integer, tanggal_pasang date
);
CREATE TABLE IF NOT EXISTS iqair_lokasi (
  kota text PRIMARY KEY, lon double precision, lat double precision, elevasi real, wilayah text
);

-- ---------- pengumpulan data
CREATE TABLE IF NOT EXISTS telemetri (            -- pesan MQTT mentah dari perangkat IoT (layanan ingest)
  device_id text NOT NULL, ts timestamptz NOT NULL, seq integer,
  pm1_0 real, pm2_5 real, pm10 real, co_ppm real, no2_ppb real,
  temp_c real, rh_pct real, press_hpa real, batt_v real, rssi_dbm smallint,
  diterima timestamptz DEFAULT now(),
  PRIMARY KEY (device_id, ts)
);
CREATE TABLE IF NOT EXISTS iqair_kota_jam (       -- API IQAir AirVisual /v2/city, tiap jam
  kota text NOT NULL, waktu timestamptz NOT NULL,
  aqius integer, mainus text, aqicn integer, p2_conc real,
  tp real, pr real, hu real, ws real, wd real, ic text, sumber text,
  PRIMARY KEY (kota, waktu)
);
CREATE TABLE IF NOT EXISTS ispu_spku_jam (        -- ISPU KLHK stasiun SPKU Kota Kediri Ngronggo, tiap jam
  id_stasiun text NOT NULL, waktu timestamptz NOT NULL,
  pm10 real, pm25 real, so2 real, co real, o3 real, no2 real, hc real,
  ispu integer, parameter_kritis text, kategori text, sumber text,
  PRIMARY KEY (id_stasiun, waktu)
);
CREATE TABLE IF NOT EXISTS kejadian (             -- kejadian polusi lokal (laporan atau deteksi dari sensor)
  id text PRIMARY KEY, jenis text, mulai timestamptz, selesai timestamptz,
  lon double precision, lat double precision, radius_m real,
  puncak_pm25 real, puncak_no2 real, puncak_co real, terbawa_angin boolean, sumber text
);

-- ---------- pra-pemrosesan
CREATE TABLE IF NOT EXISTS sensor_10menit (       -- median 10 menit bacaan lolos QC, PM2.5 dan NO2 terkalibrasi (A1)
  device_id text NOT NULL, waktu timestamptz NOT NULL,
  n integer, n_valid integer, pm25_mentah real, pm25_kal real, no2_kal real, rh real, suhu real,
  PRIMARY KEY (device_id, waktu)
);
CREATE TABLE IF NOT EXISTS qc_sensor_jam (        -- kontrol mutu per perangkat per jam
  device_id text NOT NULL, jam timestamptz NOT NULL,
  n_harap integer, n_terima integer, n_valid integer, n_macet integer, n_lonjakan integer, n_luar_rentang integer,
  baterai real, rssi real,
  PRIMARY KEY (device_id, jam)
);
CREATE TABLE IF NOT EXISTS kalibrasi (            -- koefisien kalibrasi A1 (PM2.5 dan NO2 terhadap SPKU)
  id serial PRIMARY KEY, dibuat timestamptz DEFAULT now(), parameter text NOT NULL, device_id text,
  koef double precision[], fitur text[], n integer,
  rmse_mentah real, rmse_latih real, rmse_uji real, r2_uji real, awal timestamptz, akhir timestamptz
);

-- ---------- analisis
CREATE TABLE IF NOT EXISTS estimasi_ruas_jam (    -- A2: PM2.5 dan NO2 per ruas per jam + ISPU indikatif
  waktu timestamptz NOT NULL, ruas_idx integer NOT NULL,
  pm25 real, no2 real, ispu smallint,
  PRIMARY KEY (waktu, ruas_idx)
);
CREATE TABLE IF NOT EXISTS model_estimasi (       -- koefisien model per jam (untuk ditelusuri dan sebagai prior jam berikutnya)
  waktu timestamptz PRIMARY KEY, beta double precision[], gamma double precision[], n_sensor integer, info jsonb
);
CREATE TABLE IF NOT EXISTS evaluasi_estimasi (    -- mode simulasi: estimasi dibanding nilai benar per ruas
  waktu timestamptz NOT NULL, metode text NOT NULL, n integer,
  rmse real, mae real, r2 real, bias real, rmse_no2 real,
  PRIMARY KEY (waktu, metode)
);
CREATE TABLE IF NOT EXISTS ringkasan_harian (     -- rekap harian per kecamatan (ISPU, jam di atas ambang)
  tanggal date NOT NULL, kecamatan text NOT NULL, kabupaten_kota text,
  pm25_rerata real, pm25_maks real, ispu_maks integer, persen_baik real, persen_sedang real, persen_tidak_sehat real,
  PRIMARY KEY (tanggal, kecamatan)
);

-- ---------- aplikasi
CREATE TABLE IF NOT EXISTS sesi_aplikasi (        -- sesi olahraga yang diselesaikan di aplikasi web
  id text PRIMARY KEY, dibuat timestamptz DEFAULT now(), pengguna text, data jsonb NOT NULL
);
CREATE TABLE IF NOT EXISTS status_pipa (          -- jejak terakhir tiap tahap pipeline (dibaca /api/status)
  nama text PRIMARY KEY, waktu timestamptz DEFAULT now(), info jsonb
);

CREATE INDEX IF NOT EXISTS telemetri_ts ON telemetri (ts DESC);
CREATE INDEX IF NOT EXISTS sensor_10menit_waktu ON sensor_10menit (waktu DESC);
CREATE INDEX IF NOT EXISTS estimasi_ruas ON estimasi_ruas_jam (ruas_idx, waktu DESC);

-- ---------- PostGIS: geometri ruas dan lokasi perangkat
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'postgis') THEN
    EXECUTE 'ALTER TABLE ruas ADD COLUMN IF NOT EXISTS geom geometry(LineString, 4326)';
    EXECUTE 'ALTER TABLE perangkat ADD COLUMN IF NOT EXISTS geom geometry(Point, 4326)
               GENERATED ALWAYS AS (ST_SetSRID(ST_MakePoint(lon, lat), 4326)) STORED';
    EXECUTE 'CREATE INDEX IF NOT EXISTS ruas_geom ON ruas USING gist (geom)';
  END IF;
EXCEPTION WHEN others THEN RAISE NOTICE 'PostGIS dilewati: %', SQLERRM;
END $$;

-- ---------- TimescaleDB: hypertable, kompresi, dan retensi
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_extension WHERE extname = 'timescaledb') THEN
    PERFORM create_hypertable('telemetri', 'ts', chunk_time_interval => INTERVAL '1 day', if_not_exists => TRUE, migrate_data => TRUE);
    PERFORM create_hypertable('sensor_10menit', 'waktu', chunk_time_interval => INTERVAL '7 days', if_not_exists => TRUE, migrate_data => TRUE);
    PERFORM create_hypertable('estimasi_ruas_jam', 'waktu', chunk_time_interval => INTERVAL '1 day', if_not_exists => TRUE, migrate_data => TRUE);
    EXECUTE 'ALTER TABLE estimasi_ruas_jam SET (timescaledb.compress, timescaledb.compress_segmentby = ''ruas_idx'')';
    PERFORM add_compression_policy('estimasi_ruas_jam', INTERVAL '3 days', if_not_exists => TRUE);
    PERFORM add_retention_policy('telemetri', INTERVAL '120 days', if_not_exists => TRUE);
  END IF;
EXCEPTION WHEN others THEN RAISE NOTICE 'TimescaleDB dilewati: %', SQLERRM;
END $$;
