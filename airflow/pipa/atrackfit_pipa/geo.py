"""Fungsi spasial bersama: proyeksi lokal, ISPU, elevasi perkiraan, dan sebaran kejadian (sama dengan aplikasi)."""
import math

import numpy as np
import pandas as pd

LAT0, LON0 = -7.8200, 112.0050                  # titik acuan proyeksi lokal (sama dengan dataset dan aplikasi)
KX = 111320.0 * math.cos(math.radians(LAT0))
KY = 110574.0

KONS = {'pm25': [0, 15.5, 55.4, 150.4, 250.4, 500], 'pm10': [0, 50, 150, 350, 420, 500],
        'no2': [0, 80, 200, 1130, 2260, 3000], 'co': [0, 4000, 8000, 15000, 30000, 45000]}
ISPU_B = [0, 50, 100, 200, 300, 500]
KATEGORI = ['Baik', 'Sedang', 'Tidak Sehat', 'Sangat Tidak Sehat', 'Berbahaya']
PUNCAK = {'Kelud': (112.308, -7.930, 1500.0, 9000.0), 'Wilis': (111.758, -7.808, 2000.0, 12000.0)}


def ke_xy(lon, lat):
    return (np.asarray(lon, float) - LON0) * KX, (np.asarray(lat, float) - LAT0) * KY


def ispu(param, c):
    """ISPU indikatif (Permen LHK P.14/2020, interpolasi linear antar-batas); > batas tertinggi = 500."""
    c = np.asarray(c, float)
    b = KONS[param]
    out = np.interp(c, b, ISPU_B)
    out = np.where(c > b[-1], 500, out)
    return np.where(np.isnan(c), np.nan, np.round(out))


def kategori(v):
    return KATEGORI[0 if v <= 50 else 1 if v <= 100 else 2 if v <= 200 else 3 if v <= 300 else 4]


def elevasi(lon, lat):
    """Elevasi perkiraan (m) dari jarak ke G. Kelud dan G. Wilis, seperti dataset. Ganti dengan DEM untuk data asli."""
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    e = 65.0 + 0 * lon
    for plon, plat, h, s in PUNCAK.values():
        d = np.hypot((lon - plon) * 110500, (lat - plat) * 110500)
        e = e + h * np.exp(-(d / s) ** 2)
    return e


def idw(xs, ys, vs, x, y, p=2.0):
    """Interpolasi bobot jarak (IDW) dari titik (xs, ys, vs) ke (x, y)."""
    xs, ys, vs = map(np.asarray, (xs, ys, vs))
    ok = ~np.isnan(vs)
    xs, ys, vs = xs[ok], ys[ok], vs[ok]
    if not len(vs):
        return np.full(np.shape(x), np.nan)
    d2 = (np.asarray(x)[:, None] - xs[None, :]) ** 2 + (np.asarray(y)[:, None] - ys[None, :]) ** 2
    w = 1.0 / np.maximum(d2, 25.0) ** (p / 2)
    return (w * vs[None, :]).sum(1) / w.sum(1)


def sebaran_kejadian(kej, x, y, jam, angin=None, langkah=5):
    """Rata-rata tambahan (pm25, no2, co) selama satu jam dari kejadian (rumus sama dengan aplikasi web).

    kej: DataFrame tabel kejadian; jam: awal jam (WIB); angin: (km/jam, arah derajat) untuk kejadian terbawa angin."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    pm, no2, co = (np.zeros_like(x) for _ in range(3))
    if kej is None or not len(kej):
        return pm, no2, co
    k = 60 // langkah
    for _, e in kej.iterrows():
        if not (e['puncak_pm25'] or e['puncak_no2'] or e['puncak_co']):
            continue
        ex, ey = ke_xy(e['lon'], e['lat'])
        dekat = np.hypot(x - ex, y - ey) <= 6 * e['radius_m'] + 3000
        if not dekat.any():
            continue
        dur = (e['selesai'] - e['mulai']).total_seconds() / 60.0
        for s in range(k):
            t = pd.Timestamp(jam) + pd.Timedelta(minutes=s * langkah + langkah / 2)
            tau = (t - e['mulai']).total_seconds() / 60.0 / dur
            if tau <= 0 or tau >= 1:
                continue
            cx, cy = float(ex), float(ey)
            if e['terbawa_angin'] and angin is not None:
                ws, wd = angin
                m = (t - e['mulai']).total_seconds() / 60.0
                v = ws * 1000 / 60 * 0.25
                arah = math.radians(wd + 180)
                cx += v * m * math.sin(arah)
                cy += v * m * math.cos(arah)
            d2 = (x[dekat] - cx) ** 2 + (y[dekat] - cy) ** 2
            f = math.sin(math.pi * tau) ** 1.5 * np.exp(-d2 / (2 * e['radius_m'] ** 2)) / k
            pm[dekat] += e['puncak_pm25'] * f
            no2[dekat] += e['puncak_no2'] * f
            co[dekat] += e['puncak_co'] * f
    return pm, no2, co
