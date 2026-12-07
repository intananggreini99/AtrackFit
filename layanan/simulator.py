"""Simulator perangkat IoT AtrackFit (fase uji, sebelum sensor lapangan terpasang).

Memutar ulang bacaan 43 perangkat dari dataset (06_telemetri_perangkat.csv.gz) ke broker MQTT secara waktu nyata,
dengan format pesan yang sama seperti firmware: topik atrackfit/kediri/<device_id>/telemetry, payload JSON
{ts, seq, pm1_0, pm2_5, pm10, co_ppm, no2_ppb, temp_c, rh_pct, press_hpa, batt_v, rssi_dbm}.
Waktu dataset digeser kelipatan 56 hari agar jam dan hari dalam minggu sama dengan sekarang (sama dengan pipeline).

Variabel lingkungan: MQTT_HOST, MQTT_PORT, ATRACKFIT_DATASET, ATRACKFIT_SEKARANG (opsional, jam awal untuk demo),
SIMULATOR_PERCEPATAN (1 = waktu nyata; 60 = satu jam dataset per menit, untuk demo).
"""
import json
import logging
import math
import os
import signal
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import pandas as pd
import paho.mqtt.client as mqtt

log = logging.getLogger('simulator')
WIB = ZoneInfo('Asia/Jakarta')
SIM_MULAI = datetime(2026, 9, 1, tzinfo=WIB)
PERIODE = timedelta(days=56)
KOLOM = ['seq', 'pm1_0', 'pm2_5', 'pm10', 'co_ppm', 'no2_ppb', 'temp_c', 'rh_pct', 'press_hpa', 'batt_v', 'rssi_dbm']
jalan = True


def geser(t):
    return math.floor((t - SIM_MULAI) / PERIODE) * PERIODE


def baca(dataset):
    df = pd.read_csv(os.path.join(dataset, 'data', '06_telemetri_perangkat.csv.gz'))
    df['ts'] = pd.to_datetime(df['ts'], format='ISO8601')
    df['detik'] = (df['ts'] - pd.Timestamp(SIM_MULAI)).dt.total_seconds()
    return df.sort_values('detik').reset_index(drop=True)


def sambung(host, port):
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='atrackfit-simulator', clean_session=True)
    c.on_connect = lambda cl, u, f, rc, p=None: log.info('tersambung ke MQTT %s:%s (rc=%s)', host, port, rc)
    while jalan:
        try:
            c.connect(host, port, keepalive=60)
            c.loop_start()
            return c
        except OSError as e:
            log.warning('broker MQTT belum siap (%s), coba lagi 5 detik', e)
            time.sleep(5)


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(message)s')
    signal.signal(signal.SIGTERM, lambda *a: globals().__setitem__('jalan', False))
    dataset = os.environ.get('ATRACKFIT_DATASET', '/opt/atrackfit/dataset')
    host, port = os.environ.get('MQTT_HOST', 'mqtt'), int(os.environ.get('MQTT_PORT', '1883'))
    cepat = float(os.environ.get('SIMULATOR_PERCEPATAN', '1'))
    df = baca(dataset)
    detik = df['detik'].to_numpy()
    log.info('dataset: %s bacaan, %s perangkat', len(df), df['device_id'].nunique())
    c = sambung(host, port)
    awal_env = os.environ.get('ATRACKFIT_SEKARANG')
    t0_nyata = time.time()
    t0_sim = datetime.fromisoformat(awal_env).replace(tzinfo=WIB) if awal_env else datetime.now(WIB)
    sekarang = lambda: t0_sim + timedelta(seconds=(time.time() - t0_nyata) * cepat)
    t = sekarang()
    posisi = int(detik.searchsorted(((t - geser(t)) - SIM_MULAI).total_seconds()))
    terkirim, catat = 0, time.time()
    nilai = lambda v: None if pd.isna(v) else (v.item() if hasattr(v, 'item') else v)
    while jalan:
        t = sekarang()
        g = geser(t)
        target = ((t - g) - SIM_MULAI).total_seconds()
        if posisi and target < detik[posisi - 1] - 3600:        # putaran 56 hari selesai: mulai lagi dari awal dataset
            posisi = 0
        akhir = int(detik.searchsorted(target, side='right'))
        for r in df.iloc[posisi:akhir].itertuples(index=False):
            payload = {'ts': (r.ts + g).isoformat(), **{k: nilai(getattr(r, k)) for k in KOLOM}}
            c.publish(f'atrackfit/kediri/{r.device_id}/telemetry', json.dumps(payload), qos=1)
            terkirim += 1
        posisi = akhir
        if time.time() - catat > 60:
            log.info('terkirim %s pesan; jam dataset %s', terkirim, (t - g).strftime('%Y-%m-%d %H:%M'))
            catat = time.time()
        time.sleep(1.0)
    c.loop_stop()
    c.disconnect()


if __name__ == '__main__':
    main()
