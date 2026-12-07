"""Ambil data ASLI dari API IQAir (AirVisual v2) untuk kota-kota IQAir di dalam dan sekitar Kediri.

Endpoint /v2/city mengembalikan kondisi saat ini (pollution + weather). Jalankan tiap jam (cron/Task Scheduler) selama
periode penelitian; setiap pemanggilan menambah satu baris per kota ke CSV dengan skema yang sama seperti
data/04_iqair_kota_jam.csv. Lalu bangun ulang dataset dari data asli:

    export IQAIR_KEY=...                              # kunci API dari dashboard IQAir
    python ambil_iqair.py --keluar data_asli/iqair_kota_jam.csv          # sekali (pasang di cron: 5 * * * *)
    python ambil_iqair.py --keluar data_asli/iqair_kota_jam.csv --ulang  # terus-menerus, tiap jam
    python generate_dataset.py --iqair data_asli/iqair_kota_jam.csv --ispu data_asli/ispu_ngronggo_jam.csv

Jeda 13 detik antar-pemanggilan menjaga laju di bawah 5 panggilan per menit. Untuk Kediri, IQAir menyebut datanya
berasal dari model berbasis satelit; perlakukan sebagai latar regional, bukan nilai per jalan.
"""
import argparse
import csv
import os
import time

import requests

from iqair import KOTA_IQAIR

URL = 'https://api.airvisual.com/v2/city'
KOLOM = ['city', 'state', 'country', 'lat', 'lon', 'ts', 'aqius', 'mainus', 'aqicn', 'maincn', 'p2_conc', 'p2_aqius',
         'p2_aqicn', 'tp', 'pr', 'hu', 'ws', 'wd', 'ic', 'heatIndex']


def baris(j):
    d = j['data']
    p, w = d['current']['pollution'], d['current']['weather']
    p2 = p.get('p2', {})
    lon, lat = d['location']['coordinates']
    return {'city': d['city'], 'state': d['state'], 'country': d['country'], 'lat': lat, 'lon': lon, 'ts': p['ts'],
            'aqius': p.get('aqius'), 'mainus': p.get('mainus'), 'aqicn': p.get('aqicn'), 'maincn': p.get('maincn'),
            'p2_conc': p2.get('conc'), 'p2_aqius': p2.get('aqius'), 'p2_aqicn': p2.get('aqicn'),
            'tp': w.get('tp'), 'pr': w.get('pr'), 'hu': w.get('hu'), 'ws': w.get('ws'), 'wd': w.get('wd'), 'ic': w.get('ic'),
            'heatIndex': w.get('heatIndex')}


def sekali(kunci, keluar):
    baru = not os.path.exists(keluar)
    os.makedirs(os.path.dirname(keluar) or '.', exist_ok=True)
    with open(keluar, 'a', newline='') as f:
        tulis = csv.DictWriter(f, fieldnames=KOLOM)
        if baru:
            tulis.writeheader()
        for k in KOTA_IQAIR:
            try:
                r = requests.get(URL, params={'city': k['city'], 'state': 'East Java', 'country': 'Indonesia', 'key': kunci}, timeout=30)
                j = r.json()
                if j.get('status') == 'success':
                    tulis.writerow(baris(j))
                else:
                    print('gagal', k['city'], j.get('data', {}).get('message', j))
            except requests.RequestException as e:
                print('gagal', k['city'], e)
            time.sleep(13)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--keluar', default='data_asli/iqair_kota_jam.csv')
    ap.add_argument('--ulang', action='store_true', help='ambil terus tiap jam sampai dihentikan')
    a = ap.parse_args()
    kunci = os.environ.get('IQAIR_KEY')
    if not kunci:
        raise SystemExit('Isi variabel lingkungan IQAIR_KEY dengan kunci API IQAir.')
    while True:
        sekali(kunci, a.keluar)
        if not a.ulang:
            break
        time.sleep(max(60, 3600 - 13 * len(KOTA_IQAIR)))


if __name__ == '__main__':
    main()
