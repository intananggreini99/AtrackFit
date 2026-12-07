"""Layanan ingest AtrackFit: berlangganan pesan MQTT perangkat dan menulisnya ke tabel telemetri (TimescaleDB).

Topik: atrackfit/kediri/+/telemetry (sama untuk simulator dan perangkat asli). Pesan dikumpulkan lalu ditulis per
2 detik atau per 500 pesan dengan COPY; bacaan ganda (device_id, ts sama) diabaikan. Pesan rusak dicatat lalu dibuang.
Variabel lingkungan: MQTT_HOST, MQTT_PORT, MQTT_USER, MQTT_PASSWORD (opsional), ATRACKFIT_DB_URL.
"""
import json
import logging
import os
import queue
import signal
import threading
import time
from datetime import datetime

import paho.mqtt.client as mqtt
import psycopg

log = logging.getLogger('ingest')
KOLOM = ['device_id', 'ts', 'seq', 'pm1_0', 'pm2_5', 'pm10', 'co_ppm', 'no2_ppb', 'temp_c', 'rh_pct', 'press_hpa', 'batt_v', 'rssi_dbm']
antrean = queue.Queue(maxsize=100000)
statistik = {'diterima': 0, 'ditulis': 0, 'rusak': 0}
jalan = True


def urai(topik, isi):
    """Pesan MQTT -> baris telemetri, atau None bila tidak sah."""
    bagian = topik.split('/')
    if len(bagian) != 4 or bagian[0] != 'atrackfit' or bagian[3] != 'telemetry':
        return None
    d = json.loads(isi)
    ts = datetime.fromisoformat(d['ts'])
    if ts.tzinfo is None:
        return None
    angka = lambda k: None if d.get(k) is None else float(d[k])
    return (bagian[2][:32], ts, int(d['seq']) if d.get('seq') is not None else None, angka('pm1_0'), angka('pm2_5'), angka('pm10'),
            angka('co_ppm'), angka('no2_ppb'), angka('temp_c'), angka('rh_pct'), angka('press_hpa'), angka('batt_v'),
            int(d['rssi_dbm']) if d.get('rssi_dbm') is not None else None)


def saat_pesan(cl, u, m):
    statistik['diterima'] += 1
    try:
        b = urai(m.topic, m.payload)
        if b is None:
            raise ValueError('topik atau ts tidak sah')
        antrean.put_nowait(b)
    except Exception as e:     # pesan rusak tidak menghentikan layanan
        statistik['rusak'] += 1
        if statistik['rusak'] <= 20:
            log.warning('pesan dibuang (%s): %s', m.topic, e)


def tulis(conn, baris):
    with conn.cursor() as cur:
        cur.execute('CREATE TEMP TABLE IF NOT EXISTS _t (LIKE telemetri INCLUDING DEFAULTS) ON COMMIT DELETE ROWS')
        with cur.copy(f"COPY _t ({', '.join(KOLOM)}) FROM STDIN") as cp:
            for b in baris:
                cp.write_row(b)
        cur.execute(f"INSERT INTO telemetri ({', '.join(KOLOM)}) SELECT {', '.join(KOLOM)} FROM _t ON CONFLICT (device_id, ts) DO NOTHING")
        n = cur.rowcount
    conn.commit()
    return n


def penulis(db_url):
    conn = None
    terakhir = time.time()
    while jalan or not antrean.empty():
        try:
            if conn is None or conn.closed:
                conn = psycopg.connect(db_url)
                log.info('tersambung ke database')
            baris = []
            batas = time.time() + 2
            while len(baris) < 500 and time.time() < batas:
                try:
                    baris.append(antrean.get(timeout=0.2))
                except queue.Empty:
                    pass
            if baris:
                statistik['ditulis'] += tulis(conn, baris)
            if time.time() - terakhir > 60:
                log.info('statistik: %s', statistik)
                terakhir = time.time()
        except psycopg.Error as e:
            log.warning('database belum siap atau putus (%s), coba lagi 5 detik', e)
            for b in baris:      # baris dikembalikan ke antrean agar tidak hilang
                try:
                    antrean.put_nowait(b)
                except queue.Full:
                    break
            conn = None
            time.sleep(5)


def main():
    logging.basicConfig(level=logging.INFO, format='%(asctime)s %(name)s %(message)s')
    signal.signal(signal.SIGTERM, lambda *a: globals().__setitem__('jalan', False))
    db_url = os.environ.get('ATRACKFIT_DB_URL', 'postgresql://atrackfit:atrackfit@db:5432/atrackfit')
    host, port = os.environ.get('MQTT_HOST', 'mqtt'), int(os.environ.get('MQTT_PORT', '1883'))
    th = threading.Thread(target=penulis, args=(db_url,), daemon=True)
    th.start()
    c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='atrackfit-ingest', clean_session=False)
    if os.environ.get('MQTT_USER'):
        c.username_pw_set(os.environ['MQTT_USER'], os.environ.get('MQTT_PASSWORD'))
    c.on_connect = lambda cl, u, f, rc, p=None: (log.info('tersambung ke MQTT (rc=%s)', rc), cl.subscribe('atrackfit/kediri/+/telemetry', qos=1))
    c.on_message = saat_pesan
    while jalan:
        try:
            c.connect(host, port, keepalive=60)
            break
        except OSError as e:
            log.warning('broker MQTT belum siap (%s), coba lagi 5 detik', e)
            time.sleep(5)
    c.loop_start()
    while jalan:
        time.sleep(1)
    c.loop_stop()
    th.join(timeout=10)


if __name__ == '__main__':
    main()
