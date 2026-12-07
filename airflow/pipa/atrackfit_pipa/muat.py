"""Pemuatan awal: skema, data statis (ruas, perangkat, lokasi IQAir), dan isi awal 7 hari pada mode simulasi."""
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from . import db, estimasi, geo, kalibrasi, konfig, kumpul, praproses
from .konfig import log
from .waktu import hari_bulat, jam_bulat, sekarang


def buat_skema():
    sql = open(konfig.SKEMA).read()
    with db.konek() as c:
        with c.cursor() as cur:
            cur.execute(sql)
    return {'skema': konfig.SKEMA}


def muat_statis():
    D = konfig.jalur('data')
    r = pd.read_csv(f'{D}/02_ruas_jalan.csv')
    ruas = pd.DataFrame({'idx': np.arange(len(r)), 'segment_id': r['segment_id'], 'u': r['u'], 'v': r['v'], 'nama_jalan': r['nama_jalan'],
                         'kelas': r['kelas'], 'panjang_m': r['panjang_m'], 'mid_lon': r['mid_lon'], 'mid_lat': r['mid_lat'],
                         'desa': r['desa_kelurahan'], 'kecamatan': r['kecamatan'], 'kabupaten_kota': r['kabupaten_kota'],
                         'indeks_lalin': r['indeks_lalin'], 'faktor_urban': r['faktor_urban'], 'jarak_ke_jalan_besar_m': r['jarak_ke_jalan_besar_m'],
                         'kepadatan_jalan': r['kepadatan_jalan_km_per_km2'], 'sumber_geometri': r['sumber_geometri']})
    reg = pd.read_csv(f'{D}/06_registri_perangkat.csv')
    idx = dict(zip(r['segment_id'], ruas['idx']))
    rx, ry = geo.ke_xy(r['mid_lon'], r['mid_lat'])
    sx, sy = geo.ke_xy(reg['lon'], reg['lat'])
    reg['ruas_idx'] = [idx.get(s, int(np.argmin((rx - a) ** 2 + (ry - b) ** 2))) for s, a, b in zip(reg['segment_id'], sx, sy)]
    per = reg[['device_id', 'nama_lokasi', 'desa_kelurahan', 'kecamatan', 'kabupaten_kota', 'tipe', 'lon', 'lat', 'ruas_idx', 'sensor',
               'komunikasi', 'interval_kirim_s', 'tanggal_pasang']].rename(columns={'desa_kelurahan': 'desa'})
    lok = pd.read_csv(f'{D}/03_iqair_lokasi.csv')
    lok = pd.DataFrame({'kota': lok['city'], 'lon': lok['longitude'], 'lat': lok['latitude'], 'elevasi': lok['elevation'], 'wilayah': lok['wilayah']})
    with db.konek() as c:
        lama = db.baca('SELECT segment_id FROM ruas ORDER BY idx', conn=c)['segment_id'].tolist()
        if lama and lama != r['segment_id'].tolist():   # graf berubah (peta OSM baru): estimasi lama tidak cocok lagi
            log.warning('Graf jalan berubah: estimasi lama dihapus')
            db.jalankan('TRUNCATE estimasi_ruas_jam, model_estimasi, evaluasi_estimasi', conn=c)
            db.jalankan('DELETE FROM ruas WHERE idx >= %s', (len(r),), conn=c)
        db.salin(c, 'ruas', ruas, ['idx'])
        db.salin(c, 'perangkat', per, ['device_id'])
        db.salin(c, 'iqair_lokasi', lok, ['kota'])
        geom = False
        if db.ada_ekstensi(c, 'postgis'):
            fs = json.load(open(f'{D}/02_ruas_jalan.geojson'))['features']
            g = pd.DataFrame({'segment_id': [f['properties']['segment_id'] for f in fs], 'g': [json.dumps(f['geometry']) for f in fs]})
            with c.cursor() as cur:
                cur.execute('CREATE TEMP TABLE _geom (segment_id text, g text) ON COMMIT DROP')
                with cur.copy('COPY _geom (segment_id, g) FROM STDIN') as cp:
                    for row in g.itertuples(index=False):
                        cp.write_row(row)
                cur.execute('UPDATE ruas SET geom = ST_SetSRID(ST_GeomFromGeoJSON(_geom.g), 4326) FROM _geom WHERE ruas.segment_id = _geom.segment_id')
            geom = True
        info = {'ruas': len(ruas), 'perangkat': len(per), 'kota_iqair': len(lok), 'geometri_postgis': geom}
        db.catat_status('muat_statis', info, conn=c)
    log.info('muat statis: %s', info)
    return info


def isi_awal(hari=7):
    """Mode simulasi: isi 7 hari terakhir (sumber, telemetri, kalibrasi, QC) dan estimasi sejak tengah malam."""
    if konfig.mode() != 'simulasi':
        return {'status': 'mode asli: tidak ada isi awal'}
    now = sekarang()
    jam_ini = jam_bulat(now)
    awal = jam_ini - timedelta(days=hari)
    info = {'iqair': kumpul.kumpul_iqair(awal, now), 'ispu': kumpul.kumpul_ispu(awal, now),
            'kejadian': kumpul.kumpul_kejadian(awal, now), 'telemetri': kumpul.isi_telemetri_sim(awal, now)}
    info['kalibrasi'] = kalibrasi.kalibrasi(now)
    info['praproses'] = praproses.praproses(awal, jam_ini)
    n = 0
    t = hari_bulat(now) - timedelta(hours=3)      # beberapa jam sebelum tengah malam sebagai prior model
    while t < jam_ini:
        estimasi.estimasi(t)
        t += timedelta(hours=1)
        n += 1
    info['jam_diestimasi'] = n
    log.info('isi awal: %s', {k: v for k, v in info.items() if k != 'praproses'})
    return info
