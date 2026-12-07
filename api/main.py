"""API AtrackFit (FastAPI) di belakang nginx (/api/).

Aplikasi React membaca data besar dari berkas JSON hasil Airflow (/data/); API ini melayani hal yang berubah cepat
atau ditulis pengguna: status pipeline, bacaan sensor terbaru, deret ISPU/estimasi, evaluasi, kalibrasi, dan sesi
olahraga yang diselesaikan di aplikasi. Dokumentasi interaktif: /api/docs.
"""
import json
import os
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import Body, FastAPI, HTTPException, Query
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool

DB_URL = os.environ.get('ATRACKFIT_DB_URL', 'postgresql://atrackfit:atrackfit@db:5432/atrackfit')
MODE = os.environ.get('ATRACKFIT_MODE', 'simulasi')
pool = ConnectionPool(DB_URL, min_size=1, max_size=8, open=False, kwargs={'row_factory': dict_row})


@asynccontextmanager
async def umur(app):
    pool.open(wait=False)
    yield
    pool.close()

app = FastAPI(title='API AtrackFit', version='2.0.0', root_path='/api', docs_url='/docs', openapi_url='/openapi.json', lifespan=umur,
              description='Status pipeline Airflow, sensor terkini, ISPU, estimasi per ruas, evaluasi, kalibrasi, dan sesi olahraga.')


def koneksi():
    """Koneksi dari pool; pool dibuka saat pertama dipakai bila lifespan belum membukanya."""
    if pool.closed:
        pool.open(wait=False)
    return pool.connection()


def kueri(sql, params=None, satu=False):
    with koneksi() as c, c.cursor() as cur:
        cur.execute(sql, params)
        return cur.fetchone() if satu else cur.fetchall()


@app.get('/kesehatan', summary='Cek hidup (dipakai healthcheck Docker)')
def kesehatan():
    kueri('SELECT 1', satu=True)
    return {'ok': True}


@app.get('/status', summary='Status pipeline dan aliran data sensor')
def status():
    pipa = {r['nama']: {'waktu': r['waktu'], 'info': r['info']} for r in kueri('SELECT nama, waktu, info FROM status_pipa ORDER BY nama')}
    t = kueri("""SELECT count(*) AS pesan_10_menit, count(DISTINCT device_id) AS perangkat_aktif, max(ts) AS terakhir
                 FROM telemetri WHERE diterima > now() - interval '10 minutes'""", satu=True)
    est = kueri('SELECT max(waktu) AS jam_terakhir FROM estimasi_ruas_jam WHERE waktu > now() - interval \'3 days\'', satu=True)
    return {'mode': MODE, 'waktu_server': datetime.now(timezone.utc), 'telemetri': t, 'estimasi': est, 'pipa': pipa}


@app.get('/sensor/terkini', summary='Median 10 menit terakhir tiap perangkat (PM2.5 terkalibrasi) dan bacaan mentah terakhir')
def sensor_terkini():
    return kueri("""SELECT p.device_id, p.nama_lokasi, p.kecamatan, p.kabupaten_kota, p.lon, p.lat, p.komunikasi,
                           s.waktu, s.pm25_kal, s.no2_kal, s.n_valid, t.ts AS ts_mentah, t.pm2_5 AS pm25_mentah, t.batt_v, t.rssi_dbm
                    FROM perangkat p
                    LEFT JOIN LATERAL (SELECT * FROM sensor_10menit x WHERE x.device_id = p.device_id ORDER BY waktu DESC LIMIT 1) s ON true
                    LEFT JOIN LATERAL (SELECT * FROM telemetri y WHERE y.device_id = p.device_id ORDER BY ts DESC LIMIT 1) t ON true
                    ORDER BY p.device_id""")


@app.get('/ispu/spku', summary='ISPU SPKU Kota Kediri Ngronggo per jam')
def ispu_spku(jam: int = Query(48, ge=1, le=24 * 31)):
    return kueri("""SELECT waktu, pm10, pm25, so2, co, o3, no2, ispu, parameter_kritis, kategori, sumber FROM ispu_spku_jam
                    WHERE waktu > now() - make_interval(hours => %s) ORDER BY waktu""", (jam,))


@app.get('/ruas/{idx}', summary='Estimasi PM2.5, NO2, dan ISPU satu ruas per jam')
def ruas(idx: int, jam: int = Query(48, ge=1, le=24 * 31)):
    r = kueri('SELECT idx, segment_id, nama_jalan, kelas, panjang_m, desa, kecamatan, kabupaten_kota FROM ruas WHERE idx = %s', (idx,), satu=True)
    if not r:
        raise HTTPException(404, 'ruas tidak ada')
    r['jam'] = kueri("""SELECT waktu, pm25, no2, ispu FROM estimasi_ruas_jam WHERE ruas_idx = %s AND waktu > now() - make_interval(hours => %s)
                        ORDER BY waktu""", (idx, jam))
    return r


@app.get('/evaluasi', summary='Akurasi estimasi per jam dibanding nilai benar (mode simulasi)')
def evaluasi(hari: int = Query(7, ge=1, le=60)):
    rata = kueri("""SELECT metode, count(*) AS jam, avg(rmse) AS rmse, avg(mae) AS mae, avg(r2) AS r2, avg(bias) AS bias, avg(rmse_no2) AS rmse_no2
                    FROM evaluasi_estimasi WHERE waktu > now() - make_interval(days => %s) GROUP BY metode ORDER BY avg(rmse)""", (hari,))
    per_jam = kueri("""SELECT waktu, metode, rmse, r2, bias FROM evaluasi_estimasi WHERE waktu > now() - make_interval(days => %s)
                       ORDER BY waktu, metode""", (hari,))
    return {'rata_rata': rata, 'per_jam': per_jam}


@app.get('/kalibrasi', summary='Riwayat koefisien kalibrasi A1')
def kalibrasi(n: int = Query(20, ge=1, le=200)):
    return kueri('SELECT * FROM kalibrasi ORDER BY dibuat DESC LIMIT %s', (n,))


@app.get('/kualitas-sensor', summary='Rekap kontrol mutu per perangkat (24 jam)')
def kualitas_sensor():
    return kueri("""SELECT device_id, sum(n_harap) AS harap, sum(n_terima) AS terima, sum(n_valid) AS valid, sum(n_macet) AS macet,
                           sum(n_lonjakan) AS lonjakan, sum(n_luar_rentang) AS luar_rentang,
                           round(100.0 * sum(n_terima) / nullif(sum(n_harap), 0), 1) AS kelengkapan_persen
                    FROM qc_sensor_jam WHERE jam > now() - interval '24 hours' GROUP BY device_id ORDER BY device_id""")


@app.get('/sesi', summary='Sesi olahraga yang diselesaikan di aplikasi')
def sesi_daftar(pengguna: str = 'demo'):
    rows = kueri('SELECT data FROM sesi_aplikasi WHERE pengguna = %s ORDER BY dibuat', (pengguna,))
    return {'sesi': [r['data'] for r in rows]}


@app.post('/sesi', summary='Simpan sesi olahraga dari aplikasi')
def sesi_simpan(sesi: dict = Body(...), pengguna: str = 'demo'):
    wajib = {'id', 'mulai', 'jenis', 'jarak', 'durasi', 'ruas', 'n0'}
    if not wajib <= set(sesi):
        raise HTTPException(422, f'kolom wajib: {sorted(wajib)}')
    if len(json.dumps(sesi)) > 200_000:
        raise HTTPException(413, 'sesi terlalu besar')
    with koneksi() as c:
        c.execute("""INSERT INTO sesi_aplikasi (id, pengguna, data) VALUES (%s, %s, %s)
                     ON CONFLICT (id) DO UPDATE SET data = EXCLUDED.data""", (str(sesi['id'])[:64], pengguna, json.dumps(sesi)))
    return {'ok': True, 'id': sesi['id']}


@app.delete('/sesi', summary='Hapus sesi demo pengguna')
def sesi_hapus(pengguna: str = 'demo'):
    with koneksi() as c:
        n = c.execute('DELETE FROM sesi_aplikasi WHERE pengguna = %s', (pengguna,)).rowcount
    return {'dihapus': n}


@app.get('/ringkasan/kecamatan', summary='ISPU tertinggi dan PM2.5 rata-rata per kecamatan pada jam estimasi terakhir')
def ringkasan_kecamatan():
    return kueri("""WITH j AS (SELECT max(waktu) AS w FROM estimasi_ruas_jam WHERE waktu > now() - interval '3 days')
                    SELECT r.kabupaten_kota, r.kecamatan, (SELECT w FROM j) AS waktu, round(avg(e.pm25)::numeric, 1) AS pm25_rerata,
                           max(e.ispu) AS ispu_maks, count(*) AS ruas
                    FROM estimasi_ruas_jam e JOIN ruas r ON r.idx = e.ruas_idx
                    WHERE e.waktu = (SELECT w FROM j) GROUP BY 1, 2 ORDER BY ispu_maks DESC""")

