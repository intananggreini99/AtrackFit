"""Tahap 2: pra-pemrosesan telemetri sensor.

1. Kontrol mutu per bacaan: di luar rentang fisik, macet (nilai sama berturut-turut), lonjakan (jauh di atas median bergerak).
2. Kalibrasi A1: PM2.5 = a*mentah + b*RH + c dan NO2 = a*(ppb*1,88) + b*RH + c, koefisien terbaru dari tabel kalibrasi.
3. Agregasi median 10 menit dari bacaan lolos QC -> sensor_10menit; rekap QC per jam -> qc_sensor_jam.
4. Mode asli: lonjakan yang bertahan >= 20 menit dicatat sebagai kejadian (deteksi dari sensor).
"""
from datetime import timedelta

import numpy as np
import pandas as pd

from . import db, konfig
from .konfig import log
from .waktu import wib

KOEF_BAWAAN = {'pm25': [0.62, -0.16, 10.2], 'no2': [0.75, 0.0, 0.0]}   # dipakai sampai kalibrasi pertama selesai
PPB_KE_UGM3 = 1.88


def koef_terbaru(conn):
    k = dict(KOEF_BAWAAN)
    d = db.baca("SELECT DISTINCT ON (parameter) parameter, koef FROM kalibrasi ORDER BY parameter, dibuat DESC", conn=conn)
    for _, r in d.iterrows():
        k[r['parameter']] = list(r['koef'])
    return k


def tandai_qc(t, interval):
    """t: bacaan satu perangkat urut waktu. Menambah kolom luar, macet, lonjakan, valid."""
    pm, rh = t['pm2_5'], t['rh_pct']
    luar = pm.isna() | (pm < 0) | (pm > 1000) | rh.isna() | (rh < 0) | (rh > 100) | (t['temp_c'] < -5) | (t['temp_c'] > 60)
    k = 10 if interval <= 60 else 4          # 10 menit nilai sama (perangkat 60 s) atau 20 menit (300 s)
    blok = (pm != pm.shift()).cumsum()
    panjang = pm.groupby(blok).transform('size')
    macet = (panjang >= k) & ~luar
    p = pm.where(~luar)
    med = p.rolling(7, center=True, min_periods=3).median()
    mad = (p - med).abs().rolling(7, center=True, min_periods=3).median()
    lonjakan = ((p - med) > np.maximum(25, 5 * 1.4826 * mad)) & (p > 1.8 * med)
    return t.assign(luar=luar, macet=macet, lonjakan=lonjakan.fillna(False), valid=~(luar | macet | lonjakan.fillna(False)))


def praproses(awal, akhir=None):
    awal = wib(awal)
    akhir = wib(akhir) if akhir else awal + timedelta(hours=1)
    with db.konek() as c:
        tel = db.baca("SELECT * FROM telemetri WHERE ts >= %s AND ts < %s ORDER BY device_id, ts",
                      (awal - timedelta(minutes=30), akhir), conn=c)
        reg = db.baca("SELECT device_id, interval_kirim_s, lon, lat FROM perangkat", conn=c).set_index('device_id')
        K = koef_terbaru(c)
        if not len(tel):
            log.warning('Tidak ada telemetri %s - %s', awal, akhir)
            db.catat_status('praproses', {'awal': awal, 'akhir': akhir, 'bacaan': 0}, conn=c)
            return {'bacaan': 0}
        tel['ts'] = pd.to_datetime(tel['ts'], utc=True).dt.tz_convert('Asia/Jakarta')
        bag = []
        for dev, t in tel.groupby('device_id', sort=False):
            iv = int(reg['interval_kirim_s'].get(dev, 60)) if dev in reg.index else 60
            bag.append(tandai_qc(t.reset_index(drop=True), iv).assign(interval=iv))
        t = pd.concat(bag)
        t = t[(t['ts'] >= awal) & (t['ts'] < akhir)].copy()
        a, b, cc = K['pm25']
        t['pm25_kal'] = np.clip(a * t['pm2_5'] + b * t['rh_pct'] + cc, 0, None)
        a, b, cc = K['no2']
        t['no2_kal'] = np.clip(a * t['no2_ppb'] * PPB_KE_UGM3 + b * t['rh_pct'] + cc, 0, None)
        t['slot'] = t['ts'].dt.floor('10min')
        v = t[t['valid']]
        agg = v.groupby(['device_id', 'slot']).agg(pm25_mentah=('pm2_5', 'median'), pm25_kal=('pm25_kal', 'median'),
                                                   no2_kal=('no2_kal', 'median'), rh=('rh_pct', 'median'), suhu=('temp_c', 'median'),
                                                   n_valid=('pm2_5', 'size'))
        n_all = t.groupby(['device_id', 'slot']).size().rename('n')
        s10 = pd.concat([n_all, agg], axis=1).reset_index().rename(columns={'slot': 'waktu'})
        s10['n_valid'] = s10['n_valid'].fillna(0).astype(int)
        s10 = s10[['device_id', 'waktu', 'n', 'n_valid', 'pm25_mentah', 'pm25_kal', 'no2_kal', 'rh', 'suhu']]
        s10 = s10.round({k: 2 for k in ('pm25_mentah', 'pm25_kal', 'no2_kal', 'rh', 'suhu')})
        t['jam'] = t['ts'].dt.floor('h')
        qc = t.groupby(['device_id', 'jam']).agg(n_terima=('pm2_5', 'size'), n_valid=('valid', 'sum'), n_macet=('macet', 'sum'),
                                                 n_lonjakan=('lonjakan', 'sum'), n_luar_rentang=('luar', 'sum'),
                                                 baterai=('batt_v', 'last'), rssi=('rssi_dbm', 'mean'), interval=('interval', 'first')).reset_index()
        qc['n_harap'] = (3600 // qc['interval']).astype(int)
        qc = qc[['device_id', 'jam', 'n_harap', 'n_terima', 'n_valid', 'n_macet', 'n_lonjakan', 'n_luar_rentang', 'baterai', 'rssi']].round({'baterai': 2, 'rssi': 1})
        n1 = db.salin(c, 'sensor_10menit', s10, ['device_id', 'waktu'])
        db.salin(c, 'qc_sensor_jam', qc, ['device_id', 'jam'])
        nk = deteksi_kejadian(c, s10, reg) if konfig.mode() == 'asli' else 0
        info = {'awal': awal, 'akhir': akhir, 'bacaan': int(len(t)), 'lolos_qc': int(t['valid'].sum()), 'macet': int(t['macet'].sum()),
                'lonjakan': int(t['lonjakan'].sum()), 'luar_rentang': int(t['luar'].sum()), 'slot_10menit': int(n1), 'kejadian_terdeteksi': nk,
                'koef_pm25': K['pm25']}
        db.catat_status('praproses', info, conn=c)
    log.info('praproses %s: %s', awal, info)
    return info


def deteksi_kejadian(conn, s10, reg):
    """Lonjakan lokal: PM2.5 terkalibrasi >= 2x median semua sensor dan >= +60 ug/m3 selama >= 2 slot berturut-turut."""
    if not len(s10):
        return 0
    med = s10.groupby('waktu')['pm25_kal'].transform('median')
    s = s10.assign(tinggi=(s10['pm25_kal'] >= np.maximum(2 * med, med + 60))).sort_values(['device_id', 'waktu'])
    rows = []
    for dev, g in s.groupby('device_id'):
        run = (g['tinggi'] != g['tinggi'].shift()).cumsum()
        for _, r in g[g['tinggi']].groupby(run[g['tinggi']]):
            if len(r) >= 2 and dev in reg.index:
                m0 = r['waktu'].min()
                rows.append({'id': f'det-{dev}-{m0:%Y%m%d%H%M}', 'jenis': 'lonjakan_sensor', 'mulai': m0, 'selesai': r['waktu'].max() + timedelta(minutes=10),
                             'lon': reg.at[dev, 'lon'], 'lat': reg.at[dev, 'lat'], 'radius_m': 300.0,
                             'puncak_pm25': 0.0, 'puncak_no2': 0.0, 'puncak_co': 0.0, 'terbawa_angin': False,
                             'sumber': f'deteksi sensor {dev} (PM2.5 {r["pm25_kal"].max():.0f} ug/m3)'})
    if rows:
        db.salin(conn, 'kejadian', pd.DataFrame(rows), ['id'])
    return len(rows)
