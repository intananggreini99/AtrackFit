"""Tahap 1: pengumpulan data.

Mode simulasi memutar ulang dataset (waktu digeser ke waktu nyata, lihat waktu.py). Mode asli:
- IQAir: API AirVisual v2 /v2/city untuk 11 kota (kunci di Variable/ENV iqair_key), jeda 13 detik antar-panggilan.
- ISPU KLHK: CSV per jam stasiun SPKU Ngronggo yang ditaruh di masukan/ispu/ (atau ispu_url), dihitung ulang ISPU-nya.
- Sensor IoT: tidak lewat sini; layanan ingest menulis pesan MQTT langsung ke tabel telemetri.
"""
import glob
import os
import shutil
import sys
import time
from datetime import timedelta

import numpy as np
import pandas as pd

from . import db, konfig, sumber
from .konfig import log
from .waktu import PERIODE, SIM_MULAI, WIB, geser, sekarang, wib

KOTA_IQAIR = ['Kediri', 'Pare', 'Ngasem', 'Gampengrejo', 'Wates', 'Kertosono', 'Nganjuk', 'Jombang', 'Ngantru', 'Tulungagung', 'Blitar']
KOLOM_IQAIR = ['kota', 'waktu', 'aqius', 'mainus', 'aqicn', 'p2_conc', 'tp', 'pr', 'hu', 'ws', 'wd', 'ic', 'sumber']


def _rentang_sim(awal, akhir):
    """Pecah [awal, akhir) nyata menjadi potongan yang pergeserannya sama: [(a, b, geser), ...]."""
    out, t, akhir = [], wib(awal), wib(akhir)
    while t < akhir:
        g = geser(t)
        b = min(akhir, SIM_MULAI + g + PERIODE)   # ujung putaran 56 hari ini pada waktu nyata
        out.append((t, b, g))
        t = b
    return out


# ------------------------------------------------------------------ IQAir
def kumpul_iqair(awal, akhir=None):
    akhir = akhir or wib(awal) + timedelta(hours=1)
    if konfig.mode() == 'simulasi':
        df = sumber.iqair_sim()
        bag = []
        for a, b, g in _rentang_sim(awal, akhir):
            x = df[(df['waktu'] >= a - g) & (df['waktu'] < b - g)].copy()
            x['waktu'] = x['waktu'] + g
            bag.append(x)
        x = pd.concat(bag) if bag else df.iloc[:0]
        out = pd.DataFrame({'kota': x['city'], 'waktu': x['waktu'], 'aqius': x['aqius'], 'mainus': x['mainus'], 'aqicn': x['aqicn'],
                            'p2_conc': x['p2_conc'], 'tp': x['tp'], 'pr': x['pr'], 'hu': x['hu'], 'ws': x['ws'], 'wd': x['wd'],
                            'ic': x['ic'], 'sumber': 'simulasi (dataset 04_iqair_kota_jam)'})
    else:
        out = _iqair_api()
    with db.konek() as c:
        n = db.salin(c, 'iqair_kota_jam', out.drop_duplicates(['kota', 'waktu']), ['kota', 'waktu'])
        db.catat_status('kumpul_iqair', {'baris': n, 'mode': konfig.mode(), 'sampai': str(akhir)}, conn=c)
    log.info('IQAir: %s baris', n)
    return int(n)


def _iqair_api():
    import requests
    kunci = konfig.pengaturan('iqair_key')
    if not kunci:
        log.warning('Mode asli tetapi iqair_key kosong: IQAir dilewati. Isi Variable Airflow "iqair_key" atau IQAIR_KEY di .env.')
        return pd.DataFrame(columns=KOLOM_IQAIR)
    rows = []
    for i, kota in enumerate(KOTA_IQAIR):
        if i:
            time.sleep(13)   # batas paket Community: 5 panggilan per menit
        try:
            r = requests.get('https://api.airvisual.com/v2/city', timeout=30,
                             params={'city': kota, 'state': 'East Java', 'country': 'Indonesia', 'key': kunci})
            j = r.json()
            if j.get('status') != 'success':
                log.warning('IQAir %s: %s', kota, j.get('data'))
                continue
            p, w = j['data']['current']['pollution'], j['data']['current']['weather']
            rows.append({'kota': kota, 'waktu': pd.Timestamp(p['ts']).tz_convert(WIB).floor('h'), 'aqius': p.get('aqius'),
                         'mainus': p.get('mainus'), 'aqicn': p.get('aqicn'), 'p2_conc': (p.get('p2') or {}).get('conc'),
                         'tp': w.get('tp'), 'pr': w.get('pr'), 'hu': w.get('hu'), 'ws': w.get('ws'), 'wd': w.get('wd'),
                         'ic': w.get('ic'), 'sumber': 'api.airvisual.com/v2/city'})
        except Exception as e:     # satu kota gagal tidak menggagalkan kota lain
            log.warning('IQAir %s gagal: %s', kota, e)
    return pd.DataFrame(rows, columns=KOLOM_IQAIR)


# ------------------------------------------------------------------ ISPU KLHK (SPKU Ngronggo)
def kumpul_ispu(awal, akhir=None):
    akhir = akhir or wib(awal) + timedelta(hours=1)
    if konfig.mode() == 'simulasi':
        df = sumber.spku_sim()
        bag = []
        for a, b, g in _rentang_sim(awal, akhir):
            x = df[(df['waktu'] >= a - g) & (df['waktu'] < b - g)].copy()
            x['waktu'] = x['waktu'] + g
            bag.append(x)
        x = pd.concat(bag) if bag else df.iloc[:0]
        x = x.assign(sumber='simulasi (dataset 05_spku_ngronggo_ispu_jam)')
    else:
        x = _ispu_berkas()
    kol = ['id_stasiun', 'waktu', 'pm10', 'pm25', 'so2', 'co', 'o3', 'no2', 'hc', 'ispu', 'parameter_kritis', 'kategori', 'sumber']
    x = x.reindex(columns=kol)
    with db.konek() as c:
        n = db.salin(c, 'ispu_spku_jam', x.drop_duplicates(['id_stasiun', 'waktu']), ['id_stasiun', 'waktu'])
        db.catat_status('kumpul_ispu', {'baris': n, 'mode': konfig.mode(), 'sampai': str(akhir)}, conn=c)
    log.info('ISPU SPKU: %s baris', n)
    return int(n)


def _ispu_berkas():
    """CSV ISPU KLHK yang ditaruh di masukan/ispu/ (kolom: waktu, pm10, pm25, so2, co, o3, no2, hc; ug/m3).

    Nama kolom lain dipetakan dengan Variable ispu_kolom, misalnya 'waktu=Waktu,pm25=PM2.5'. Berkas yang sudah
    dimuat dipindah ke masukan/ispu/selesai/. Variable ispu_url (opsional) diunduh lebih dulu dengan format yang sama."""
    sys.path.insert(0, konfig.DATASET)
    from ispu import ispu_stasiun   # skrip dataset: ISPU per parameter dengan rata-rata bergerak sesuai Permen
    folder = os.path.join(konfig.MASUKAN, 'ispu')
    os.makedirs(os.path.join(folder, 'selesai'), exist_ok=True)
    url = konfig.pengaturan('ispu_url')
    if url:
        import requests
        try:
            r = requests.get(url, timeout=60)
            r.raise_for_status()
            with open(os.path.join(folder, f'unduh_{sekarang():%Y%m%d%H%M}.csv'), 'wb') as f:
                f.write(r.content)
        except Exception as e:
            log.warning('ispu_url gagal diunduh: %s', e)
    peta = dict(p.split('=', 1) for p in (konfig.pengaturan('ispu_kolom') or '').split(',') if '=' in p)
    bag = []
    for f in sorted(glob.glob(os.path.join(folder, '*.csv'))):
        d = pd.read_csv(f).rename(columns={v: k for k, v in peta.items()})
        d['waktu'] = pd.to_datetime(d['waktu'])
        d = d.set_index('waktu').sort_index().resample('h').mean(numeric_only=True)
        kol = {p: p for p in ['pm10', 'pm25', 'so2', 'co', 'o3', 'no2', 'hc'] if p in d}
        out = pd.concat([d[list(kol)], ispu_stasiun(d, kolom=kol)], axis=1).reset_index()
        out['waktu'] = out['waktu'].dt.tz_localize(WIB)
        out['id_stasiun'] = konfig.STASIUN_SPKU
        out['sumber'] = f'ISPU KLHK ({os.path.basename(f)})'
        bag.append(out)
        shutil.move(f, os.path.join(folder, 'selesai', os.path.basename(f)))
    if not bag:
        log.info('Tidak ada CSV ISPU baru di %s', folder)
        return pd.DataFrame()
    return pd.concat(bag)


# ------------------------------------------------------------------ kejadian polusi (laporan)
def kumpul_kejadian(awal, akhir=None):
    """Mode simulasi: laporan kejadian (pembakaran lahan/sampah, kemacetan) dari dataset, waktu digeser.
    Mode asli: kejadian berasal dari deteksi lonjakan sensor di tahap praproses."""
    if konfig.mode() != 'simulasi':
        return 0
    akhir = akhir or wib(awal) + timedelta(hours=1)
    ev = sumber.kejadian_sim()
    bag = []
    for a, b, g in _rentang_sim(wib(awal) - timedelta(hours=6), akhir):
        x = ev[(ev['selesai'] > a - g) & (ev['mulai'] < b - g)].copy()
        x['mulai'] += g
        x['selesai'] += g
        x['id'] = x['kejadian_id'] + '-' + str(g.days)
        bag.append(x)
    x = pd.concat(bag) if bag else ev.iloc[:0]
    out = pd.DataFrame({'id': x['id'], 'jenis': x['jenis'], 'mulai': x['mulai'], 'selesai': x['selesai'], 'lon': x['lon'], 'lat': x['lat'],
                        'radius_m': x['radius_m'], 'puncak_pm25': x['puncak_pm25'], 'puncak_no2': x['puncak_no2'],
                        'puncak_co': x['puncak_co'], 'terbawa_angin': x['terbawa_angin'].astype(bool), 'sumber': 'laporan (simulasi)'})
    with db.konek() as c:
        n = db.salin(c, 'kejadian', out.drop_duplicates('id'), ['id'])
    return int(n)


# ------------------------------------------------------------------ telemetri (isi awal mode simulasi)
def isi_telemetri_sim(awal, akhir):
    """Isi tabel telemetri dari dataset untuk [awal, akhir) nyata (sekali saat sistem pertama berjalan).
    Setelah itu layanan simulator mengirim bacaan baru lewat MQTT dan layanan ingest menulisnya."""
    df = sumber.telemetri_sim()
    total = 0
    with db.konek() as c:
        for a, b, g in _rentang_sim(awal, akhir):
            x = df[(df['ts'] >= a - g) & (df['ts'] < b - g)].copy()
            x['ts'] = x['ts'] + g
            x = x[['device_id', 'ts', 'seq', 'pm1_0', 'pm2_5', 'pm10', 'co_ppm', 'no2_ppb', 'temp_c', 'rh_pct', 'press_hpa', 'batt_v', 'rssi_dbm']]
            x['rssi_dbm'] = x['rssi_dbm'].astype('Int64')
            x['seq'] = x['seq'].astype('Int64')
            total += db.salin(c, 'telemetri', x, ['device_id', 'ts'], perbarui=False)
    log.info('telemetri isi awal: %s baris', total)
    return int(total)
