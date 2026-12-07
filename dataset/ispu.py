"""Perhitungan ISPU sesuai Permen LHK No. P.14/MENLHK/SETJEN/KUM.1/7/2020.

Rumus (Lampiran I):  I = (Ia - Ib) / (Xa - Xb) * (Xx - Xb) + Ib
Semua konsentrasi dalam ug/m3. Periode rata-rata: PM10, PM2.5, SO2 = 24 jam; CO = 8 jam;
O3 dan NO2 = 1 jam; HC = 3 jam.
"""
import numpy as np
import pandas as pd

ISPU_BATAS = [0, 50, 100, 200, 300, 500]
# batas atas konsentrasi untuk ISPU 50, 100, 200, 300, 500 (batas bawah ISPU 0 = konsentrasi 0)
KONS_BATAS = {
    'pm10': [0, 50, 150, 350, 420, 500],
    'pm25': [0, 15.5, 55.4, 150.4, 250.4, 500],
    'so2':  [0, 52, 180, 400, 800, 1200],
    'co':   [0, 4000, 8000, 15000, 30000, 45000],
    'o3':   [0, 120, 235, 400, 800, 1000],
    'no2':  [0, 80, 200, 1130, 2260, 3000],
    'hc':   [0, 45, 100, 215, 432, 648],
}
PERIODE_JAM = {'pm10': 24, 'pm25': 24, 'so2': 24, 'co': 8, 'o3': 1, 'no2': 1, 'hc': 3}
KATEGORI = [(50, 'Baik', 'Hijau'), (100, 'Sedang', 'Biru'), (200, 'Tidak Sehat', 'Kuning'),
            (300, 'Sangat Tidak Sehat', 'Merah'), (float('inf'), 'Berbahaya', 'Hitam')]


def hitung_ispu(param, konsentrasi):
    """Konversi konsentrasi (skalar/array, ug/m3) ke ISPU. NaN tetap NaN; nilai > batas tertinggi = 500."""
    x = np.asarray(konsentrasi, dtype=float)
    kb = KONS_BATAS[param]
    out = np.interp(x, kb, ISPU_BATAS)  # interpolasi linear per rentang = rumus Lampiran I
    out = np.where(x > kb[-1], 500.0, out)
    return np.where(np.isnan(x), np.nan, np.round(out))


def kategori(ispu):
    v = np.asarray(ispu, dtype=float)
    nama = np.full(v.shape, '', dtype=object)
    warna = np.full(v.shape, '', dtype=object)
    lo = -np.inf
    for hi, n, w in KATEGORI:
        m = (v > lo) & (v <= hi)
        nama[m], warna[m] = n, w
        lo = hi
    return nama, warna


def ispu_stasiun(df, kolom={'pm10': 'pm10', 'pm25': 'pm25', 'so2': 'so2', 'co': 'co', 'o3': 'o3', 'no2': 'no2'}):
    """df: indeks waktu per jam berurutan. Mengembalikan ISPU tiap parameter dengan periode rata-rata
    sesuai Permen (rata-rata bergerak ke belakang), ISPU maksimum, kategori, dan parameter kritis."""
    out = pd.DataFrame(index=df.index)
    for p, c in kolom.items():
        n = PERIODE_JAM[p]
        rata = df[c].rolling(n, min_periods=max(1, int(0.75 * n))).mean()
        out[f'{c}_rata{n}jam'] = rata.round(2)
        out[f'ispu_{c}'] = hitung_ispu(p, rata)
    ispu_cols = [f'ispu_{c}' for c in kolom.values()]
    out['ispu'] = out[ispu_cols].max(axis=1)
    nama_param = {'pm10': 'PM10', 'pm25': 'PM2.5', 'so2': 'SO2', 'co': 'CO', 'o3': 'O3', 'no2': 'NO2', 'hc': 'HC'}
    kritis = out[ispu_cols].fillna(-1).idxmax(axis=1).str.replace('ispu_', '', regex=False)
    out['parameter_kritis'] = kritis.map(nama_param).where(out['ispu'].notna(), '')
    out['kategori'], out['warna'] = kategori(out['ispu'])
    return out
