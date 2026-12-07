"""Ubah data ASLI stasiun SPKU Kota Kediri Ngronggo (ISPU KLHK, ispu.menlhk.go.id) ke skema data/05.

Unduh atau salin data konsentrasi per jam stasiun dari portal ISPU KLHK ke CSV, lalu sesuaikan nama kolom bila perlu:

    python siapkan_ispu.py masukan.csv --keluar data_asli/ispu_ngronggo_jam.csv \
        --kolom waktu=waktu pm10=pm10 pm25=pm25 so2=so2 co=co o3=o3 no2=no2 hc=hc

Konsentrasi dalam ug/m3. ISPU per parameter dihitung ulang sesuai Permen LHK P.14/2020 (rata-rata bergerak:
PM10, PM2.5, SO2 24 jam; CO 8 jam; O3 dan NO2 1 jam; HC 3 jam).
"""
import argparse

import pandas as pd

from ispu import ispu_stasiun


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('masukan')
    ap.add_argument('--keluar', default='data_asli/ispu_ngronggo_jam.csv')
    ap.add_argument('--kolom', nargs='*', default=[], help='pemetaan nama_baku=nama_di_file')
    a = ap.parse_args()
    peta = dict(k.split('=', 1) for k in a.kolom)
    df = pd.read_csv(a.masukan)
    df = df.rename(columns={v: k for k, v in peta.items()})
    df['waktu'] = pd.to_datetime(df['waktu'])
    df = df.set_index('waktu').sort_index().resample('h').mean(numeric_only=True)
    kol = {p: p for p in ['pm10', 'pm25', 'so2', 'co', 'o3', 'no2', 'hc'] if p in df}
    out = pd.concat([df[list(kol)], ispu_stasiun(df, kolom=kol)], axis=1)
    out.insert(0, 'waktu', df.index.strftime('%Y-%m-%d %H:%M'))
    out.insert(1, 'id_stasiun', 'KDR_NGRONGGO')
    out.insert(2, 'nama_stasiun', 'KOTA KEDIRI NGRONGGO')
    out.to_csv(a.keluar, index=False)
    print(a.keluar, len(out), 'jam')


if __name__ == '__main__':
    main()
