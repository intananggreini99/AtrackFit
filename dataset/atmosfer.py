"""Dunia simulasi: cuaca dan kualitas udara latar di lokasi acuan IQAir, kejadian polusi, dan medan polusi per ruas.

Semua nilai SINTETIS. Parameter dikalibrasi kasar ke data IQAir untuk Kediri (prakiraan per jam: suhu 22-33 C,
kelembapan ~50% siang hingga ~95% malam, angin 5-22 km/j dari selatan-barat daya, US AQI sekitar 55-136 atau PM2.5
sekitar 11-50 ug/m3 dengan puncak dini hari) dan ke kisaran ISPU stasiun SPKU. Dunia ini "diukur" oleh IQAir (iqair.py)
dan SPKU; medan per ruas dan bacaan sensor lalu dibangun dari rekaman acuan itu.
Kolom internal memakai nama netral (temperature_2m, pm2_5, ...) agar data asli dari sumber mana pun mudah dipetakan.
"""
import numpy as np
import pandas as pd
from geodata import to_xy

ZONA = 'Asia/Jakarta'


# ----------------------------------------------------------------------------- waktu & lalu lintas
def indeks_waktu(mulai, hari, freq='h'):
    return pd.date_range(pd.Timestamp(mulai), periods=int(hari * (24 if freq == 'h' else 288)), freq=freq)


def profil_lalin(waktu):
    """Profil lalu lintas relatif 0-1.1 per waktu (hari kerja vs akhir pekan)."""
    h = waktu.hour + waktu.minute / 60.0
    akhir_pekan = waktu.dayofweek >= 5
    kerja = (0.12 + 0.88 * np.exp(-((h - 7.0) / 1.0) ** 2) + 0.95 * np.exp(-((h - 17.0) / 1.2) ** 2)
             + 0.45 * np.exp(-((h - 12.5) / 2.5) ** 2) + 0.25 * np.exp(-((h - 20.0) / 1.5) ** 2))
    libur = (0.12 + 0.45 * np.exp(-((h - 9.0) / 1.8) ** 2) + 0.70 * np.exp(-((h - 19.0) / 1.8) ** 2)
             + 0.35 * np.exp(-((h - 13.0) / 2.5) ** 2))
    return np.where(akhir_pekan, libur, kerja).clip(0.08, 1.15)


def _ar1(n, rho, sigma, rng):
    e = rng.normal(0, sigma, n)
    x = np.zeros(n)
    for i in range(1, n):
        x[i] = rho * x[i - 1] + e[i]
    return x


# ----------------------------------------------------------------------------- cuaca regional (deret acuan Kota Kediri)
def cuaca_sintetis(waktu, rng):
    n = len(waktu)
    h = waktu.hour.values.astype(float)
    f = np.linspace(0, 1, n)                       # progres periode: kemarau -> peralihan
    hari = (waktu.normalize() - waktu[0].normalize()).days.values
    nhari = hari.max() + 1

    # hujan: peluang harian naik dari ~6% ke ~45%, umumnya sore
    hujan = np.zeros(n)
    p_hari = 0.06 + 0.40 * np.linspace(0, 1, nhari)
    for d in range(nhari):
        if rng.random() < p_hari[d]:
            mulai = int(np.clip(rng.normal(15.5, 1.8), 12, 21))
            dur = int(rng.integers(1, 4))
            puncak = rng.exponential(5.0) + 0.5
            for k in range(dur):
                idx = np.where((hari == d) & (h == mulai + k))[0]
                hujan[idx] = round(puncak * (0.6 ** k), 1)
    basah = pd.Series(hujan > 0).rolling(3, min_periods=1).max().values > 0

    anomali_t = np.repeat(_ar1(nhari, 0.7, 0.7, rng), 24)[:n]
    tmin, tmax = 22.6 + 0.8 * f, 32.8 - 0.6 * f
    s = 0.5 + 0.45 * np.cos(2 * np.pi * (h - 14) / 24) + 0.05 * np.cos(4 * np.pi * (h - 14) / 24)
    suhu = tmin + (tmax - tmin) * s + anomali_t - 2.8 * basah + rng.normal(0, 0.25, n)

    td = 20.8 + 1.3 * f + _ar1(n, 0.95, 0.15, rng) + 1.2 * basah
    rh = 100 * np.exp(17.625 * td / (243.04 + td)) / np.exp(17.625 * suhu / (243.04 + suhu))
    rh = np.clip(np.where(hujan > 0, np.maximum(rh, rng.uniform(90, 97, n)), rh), 35, 99)

    mult_angin = np.repeat(np.exp(_ar1(nhari, 0.6, 0.22, rng)), 24)[:n]
    angin = (5.5 + 15.0 * np.clip(np.sin(np.pi * (h - 8) / 12), 0, None)) * mult_angin + rng.normal(0, 1.8, n)
    angin = np.clip(angin, 0.5, None)
    arah = 192 + 18 * np.sin(2 * np.pi * (h - 3) / 24) + _ar1(n, 0.9, 6, rng)
    barat = np.repeat(rng.random(nhari) < np.linspace(0.0, 0.35, nhari), 24)[:n]   # episode angin baratan
    arah = np.where(barat, 275 + rng.normal(0, 15, n), arah) % 360

    tekanan = 1006.5 - 1.5 * f + 1.2 * np.cos(4 * np.pi * (h - 10) / 24) + _ar1(n, 0.98, 0.15, rng)
    blh = 230 + 1350 * np.clip(np.sin(np.pi * (h - 7) / 11), 0, None) ** 1.2
    blh = blh * np.where(basah, 0.65, 1.0) + 12 * angin + rng.normal(0, 30, n)

    return pd.DataFrame({
        'time': waktu.strftime('%Y-%m-%dT%H:%M'),
        'temperature_2m': suhu.round(1), 'relative_humidity_2m': rh.round(0),
        'precipitation': hujan, 'wind_speed_10m': angin.round(1), 'wind_direction_10m': arah.round(0),
        'surface_pressure': tekanan.round(1), 'boundary_layer_height': np.clip(blh, 120, None).round(0),
    })


def lengkapi_blh(cuaca):
    """Bila data asli tidak punya boundary_layer_height, perkirakan dari jam, angin, dan hujan."""
    if 'boundary_layer_height' in cuaca and cuaca['boundary_layer_height'].notna().all():
        return cuaca
    w = pd.to_datetime(cuaca['time'])
    h = w.dt.hour.values
    basah = pd.Series(cuaca['precipitation'].values > 0).rolling(3, min_periods=1).max().values > 0
    blh = 230 + 1350 * np.clip(np.sin(np.pi * (h - 7) / 11), 0, None) ** 1.2
    cuaca = cuaca.copy()
    cuaca['boundary_layer_height'] = (blh * np.where(basah, 0.65, 1.0) + 12 * cuaca['wind_speed_10m']).round(0)
    return cuaca


def faktor_dispersi(cuaca):
    blh = cuaca['boundary_layer_height'].values
    ws = cuaca['wind_speed_10m'].values
    return np.clip((600 / blh) ** 0.45, 0.6, 2.2) * (10 / (ws + 4)) ** 0.3


# ----------------------------------------------------------------------------- latar kualitas udara regional
def latar_sintetis(waktu, cuaca, rng, episode_regional=True):
    n = len(waktu)
    h = waktu.hour.values.astype(float)
    f = np.linspace(0, 1, n)
    disp = faktor_dispersi(cuaca)
    hujan = cuaca['precipitation'].values
    jam_sejak_hujan = np.full(n, 99.0)
    t = 99.0
    for i in range(n):
        t = 0.0 if hujan[i] > 0 else t + 1
        jam_sejak_hujan[i] = t
    cuci = 1 - 0.45 * np.exp(-jam_sejak_hujan / 6.0)
    sinop = np.exp(_ar1(n, 0.985, 0.05, rng))
    musim = 1.15 - 0.35 * f
    episode = np.zeros(n)
    for _ in range(4 if episode_regional else 0):   # episode asap pembakaran regional (musim panen tebu), paruh awal periode
        c = rng.uniform(0.05, 0.6) * n
        episode += rng.uniform(8, 20) * np.exp(-0.5 * ((np.arange(n) - c) / rng.uniform(12, 30)) ** 2)
    pm25 = 24.0 * sinop * musim * disp ** 0.75 * cuci + episode + rng.normal(0, 0.6, n)   # kisaran IQAir Kediri
    pm25 = np.clip(pm25, 3, None)
    kering = (jam_sejak_hujan > 24).astype(float)
    siang = np.clip(np.sin(np.pi * (h - 8) / 10), 0, None)
    pm10 = pm25 * (1.45 + 0.35 * kering * siang) + rng.normal(0, 1.0, n)
    lal = profil_lalin(waktu)
    co = 260 + 220 * lal * disp ** 0.7 * sinop ** 0.5 + rng.normal(0, 15, n)
    no2 = 6 + 10 * lal * disp ** 0.8 + rng.normal(0, 0.8, n)
    surya = np.clip(np.sin(np.pi * (h - 6.5) / 12), 0, None)
    o3 = 18 + 62 * surya * (1 - 0.4 * (hujan > 0)) * (1 + 0.2 * (sinop - 1)) - 0.3 * no2 + rng.normal(0, 2, n)
    so2 = 5 + 4 * sinop ** 0.5 + rng.normal(0, 0.5, n)
    return pd.DataFrame({
        'time': waktu.strftime('%Y-%m-%dT%H:%M'),
        'pm10': np.clip(pm10, 4, None).round(1), 'pm2_5': pm25.round(1),
        'carbon_monoxide': np.clip(co, 120, None).round(0), 'nitrogen_dioxide': np.clip(no2, 1, None).round(1),
        'sulphur_dioxide': np.clip(so2, 1, None).round(1), 'ozone': np.clip(o3, 2, None).round(1),
    })


# ----------------------------------------------------------------------------- kejadian polusi lokal
JENIS_KEJADIAN = {
    # jumlah, jam (rentang), durasi menit, radius m, puncak PM2.5, puncak NO2, puncak CO (ug/m3)
    'pembakaran_lahan': dict(n=60, jam=(13, 19), dur=(60, 240), r=(500, 900), pm=(80, 200), no2=(5, 15), co=(800, 2500)),
    'pembakaran_sampah': dict(n=60, jam=(16, 21), dur=(30, 120), r=(120, 300), pm=(40, 120), no2=(3, 10), co=(400, 1500)),
    'kemacetan': dict(n=90, jam=None, dur=(20, 60), r=(120, 220), pm=(15, 35), no2=(60, 150), co=(800, 2500)),
}


def buat_kejadian(waktu_jam, cuaca, ruas, titik_lahan, rng):
    """ruas: DataFrame ruas_jalan; titik_lahan: array (lon, lat) titik acak di lahan pertanian desa Kab. Kediri."""
    hujan = cuaca['precipitation'].values
    tgl = waktu_jam.normalize().unique()
    besar = ruas[ruas['kelas'].isin(['arteri', 'kolektor_primer', 'kolektor_sekunder'])]
    besar_kota, besar_kab = besar[besar['kabupaten_kota'] == 'Kota Kediri'], besar[besar['kabupaten_kota'] != 'Kota Kediri']
    lingk = ruas[ruas['kelas'].isin(['lingkungan', 'lokal'])]
    rows = []
    for jenis, p in JENIS_KEJADIAN.items():
        k = 0
        while k < p['n']:
            if jenis == 'pembakaran_lahan':   # lebih sering di paruh awal (kemarau, panen tebu)
                d = tgl[min(int(rng.beta(1.3, 2.5) * len(tgl)), len(tgl) - 1)]
            else:
                d = tgl[rng.integers(0, len(tgl))]
            if jenis == 'kemacetan':
                if d.dayofweek >= 5:
                    continue
                jam = rng.choice([6.3, 6.8, 7.2, 16.4, 17.0, 17.5]) + rng.normal(0, 0.2)
            else:
                jam = rng.uniform(*p['jam'])
            t0 = d + pd.Timedelta(hours=float(jam))
            i_jam = np.searchsorted(waktu_jam, t0.floor('h'))
            if i_jam >= len(hujan) or (jenis != 'kemacetan' and hujan[i_jam] > 0):
                continue
            if jenis == 'pembakaran_lahan':
                lon, lat = titik_lahan[rng.integers(0, len(titik_lahan))]
            elif jenis == 'kemacetan':
                pool = besar_kota if rng.random() < 0.65 else besar_kab
                r_ = pool.iloc[rng.integers(0, len(pool))]
                lon, lat = r_['mid_lon'], r_['mid_lat']
            else:
                r_ = lingk.iloc[rng.integers(0, len(lingk))]
                lon, lat = r_['mid_lon'], r_['mid_lat']
            rows.append({
                'kejadian_id': f'{jenis[:4]}_{k:03d}', 'jenis': jenis, 'mulai': t0.round('min'),
                'durasi_menit': int(rng.uniform(*p['dur'])), 'lon': round(float(lon), 6), 'lat': round(float(lat), 6),
                'radius_m': int(rng.uniform(*p['r'])), 'puncak_pm25': round(float(rng.uniform(*p['pm'])), 1),
                'puncak_no2': round(float(rng.uniform(*p['no2'])), 1), 'puncak_co': round(float(rng.uniform(*p['co'])), 0),
                'terbawa_angin': jenis != 'kemacetan'})
            k += 1
    ev = pd.DataFrame(rows).sort_values('mulai').reset_index(drop=True)
    ev['selesai'] = ev['mulai'] + pd.to_timedelta(ev['durasi_menit'], unit='min')
    return ev


def _pusat_kejadian(ev_row, t, cuaca_idx):
    """Posisi pusat kejadian (m, proyeksi lokal) pada waktu t; terbawa angin 25% kecepatan angin."""
    x0, y0 = to_xy(ev_row['lon'], ev_row['lat'])
    if not ev_row['terbawa_angin']:
        return float(x0), float(y0)
    i = cuaca_idx['i'](t)
    ws = cuaca_idx['ws'][i] * 1000 / 60.0      # m/menit
    arah_ke = np.deg2rad((cuaca_idx['wd'][i] + 180) % 360)
    menit = (t - ev_row['mulai']).total_seconds() / 60.0
    jarak = 0.25 * ws * menit
    return float(x0 + jarak * np.sin(arah_ke)), float(y0 + jarak * np.cos(arah_ke))


def siapkan_indeks_cuaca(waktu_jam, cuaca):
    w0 = waktu_jam[0]
    n = len(waktu_jam)
    return {'i': lambda t: int(np.clip((t - w0).total_seconds() // 3600, 0, n - 1)),
            'ws': cuaca['wind_speed_10m'].values, 'wd': cuaca['wind_direction_10m'].values}


def kontribusi_kejadian(ev, x, y, t, cidx):
    """Tambahan (pm25, no2, co) dari semua kejadian aktif pada waktu t di titik-titik (x, y) [array m]."""
    pm = np.zeros_like(x, dtype=float)
    no2 = np.zeros_like(x, dtype=float)
    co = np.zeros_like(x, dtype=float)
    aktif = ev[(ev['mulai'] <= t) & (ev['selesai'] > t)]
    for _, e in aktif.iterrows():
        tau = (t - e['mulai']).total_seconds() / 60.0 / e['durasi_menit']
        g = np.sin(np.pi * tau) ** 1.5
        cx, cy = _pusat_kejadian(e, t, cidx)
        d2 = (x - cx) ** 2 + (y - cy) ** 2
        sp = np.exp(-d2 / (2 * e['radius_m'] ** 2)) * g
        pm += e['puncak_pm25'] * sp
        no2 += e['puncak_no2'] * sp
        co += e['puncak_co'] * sp
    return pm, no2, co


# ----------------------------------------------------------------------------- medan polusi di titik/ruas
def medan_dasar(latar, cuaca, waktu_jam, faktor_urban, indeks_lalin):
    """Komponen tanpa kejadian, per jam x titik: (pm25, pm10, no2, co, o3)."""
    lal = profil_lalin(waktu_jam)[:, None]
    disp = faktor_dispersi(cuaca)[:, None]
    u = np.asarray(faktor_urban)[None, :]
    I = np.asarray(indeks_lalin)[None, :]
    inc = I * lal * disp ** 0.8
    pm25 = latar['pm2_5'].values[:, None] * u + 1.5 * inc
    pm10 = latar['pm10'].values[:, None] * u + 1.5 * 1.5 * inc
    no2_bg = latar['nitrogen_dioxide'].values[:, None]
    no2 = no2_bg * u + 4.5 * inc
    co = latar['carbon_monoxide'].values[:, None] * u + 90 * inc
    o3 = np.clip(latar['ozone'].values[:, None] - 0.45 * (no2 - no2_bg), 2, None)
    return pm25, pm10, no2, co, o3


def rata_kejadian_per_jam(ev, x, y, waktu_jam, cuaca, langkah_menit=5):
    """Rata-rata kontribusi kejadian per jam (sampel tiap 5 menit) untuk titik-titik (x, y); hanya titik <= 6 km."""
    n = len(waktu_jam)
    pm = np.zeros((n, len(x)), dtype=np.float32)
    no2 = np.zeros((n, len(x)), dtype=np.float32)
    co = np.zeros((n, len(x)), dtype=np.float32)
    cidx = siapkan_indeks_cuaca(waktu_jam, cuaca)
    k = 60 // langkah_menit
    for _, e in ev.iterrows():
        e1 = ev[ev['kejadian_id'] == e['kejadian_id']]
        ex, ey = to_xy(e['lon'], e['lat'])
        dekat = np.where(np.hypot(x - ex, y - ey) <= 6000)[0]
        if len(dekat) == 0:
            continue
        xd, yd = x[dekat], y[dekat]
        t = e['mulai'].floor('h')
        while t < e['selesai']:
            i = np.searchsorted(waktu_jam, t)
            if i >= n:
                break
            for s in range(k):
                ts = t + pd.Timedelta(minutes=s * langkah_menit + langkah_menit / 2)
                a, b, c = kontribusi_kejadian(e1, xd, yd, ts, cidx)
                pm[i, dekat] += a / k
                no2[i, dekat] += b / k
                co[i, dekat] += c / k
            t += pd.Timedelta(hours=1)
    return pm, no2, co


# ----------------------------------------------------------------------------- elevasi dan lokasi acuan
PUNCAK = {'Kelud': (112.308, -7.930, 1500.0, 9000.0), 'Wilis': (111.758, -7.808, 2000.0, 12000.0)}


def elevasi_perkiraan(lon, lat):
    """Elevasi kasar (m) dari jarak ke G. Kelud dan G. Wilis; pengganti DEM untuk data simulasi."""
    lon, lat = np.asarray(lon, float), np.asarray(lat, float)
    e = 65.0 + 0 * lon
    for plon, plat, h, s in PUNCAK.values():
        d = np.hypot((lon - plon) * 110500, (lat - plat) * 110500)
        e = e + h * np.exp(-(d / s) ** 2)
    return e


def lokasi_grid(wilayah, langkah=0.1):
    """Titik grid berjarak 0,1 derajat yang mencakup wilayah (cadangan bila lokasi acuan IQAir tidak dipakai)."""
    from shapely.geometry import Point
    minx, miny, maxx, maxy = wilayah.bounds
    lons = np.arange(np.floor(minx / langkah) * langkah, maxx + langkah, langkah)
    lats = np.arange(np.floor(miny / langkah) * langkah, maxy + langkah, langkah)
    buf = wilayah.buffer(langkah * 0.6)
    rows = []
    for la in lats[::-1]:
        for lo in lons:
            if buf.contains(Point(lo, la)):
                rows.append({'location_id': len(rows), 'latitude': round(float(la), 2), 'longitude': round(float(lo), 2)})
    df = pd.DataFrame(rows)
    df['elevation'] = elevasi_perkiraan(df['longitude'], df['latitude']).round(0)
    return df


def cuaca_grid(waktu, lokasi, cuaca_reg, rng):
    """Cuaca per lokasi acuan: deret regional (Kota Kediri) + efek elevasi + hujan orografis + variasi lokal."""
    n = len(waktu)
    h = waktu.hour.values.astype(float)
    hari = (waktu.normalize() - waktu[0].normalize()).days.values
    nhari = hari.max() + 1
    out = []
    for _, L in lokasi.iterrows():
        dz = L['elevation'] - 65.0
        suhu = cuaca_reg['temperature_2m'].values - 0.0065 * dz + _ar1(n, 0.97, 0.08, rng)
        skala = np.repeat(rng.uniform(0.4, 1.6, nhari), 24)[:n]
        hujan = cuaca_reg['precipitation'].values * skala
        p_oro = 0.10 * L['elevation'] / 1000.0
        for d in range(nhari):
            if rng.random() < p_oro:
                mulai = int(np.clip(rng.normal(14.5, 1.5), 12, 19))
                idx = np.where((hari == d) & (h >= mulai) & (h < mulai + int(rng.integers(1, 3))))[0]
                hujan[idx] += rng.exponential(3.0) + 0.3
        hujan = np.round(hujan, 1)
        basah = pd.Series(hujan > 0).rolling(3, min_periods=1).max().values > 0
        suhu = suhu - 1.2 * (basah & (cuaca_reg['precipitation'].values == 0))
        td = 20.8 - 0.002 * dz + _ar1(n, 0.95, 0.15, rng) + 1.2 * basah + np.linspace(0, 1.3, n)
        rh = 100 * np.exp(17.625 * td / (243.04 + td)) / np.exp(17.625 * suhu / (243.04 + suhu))
        rh = np.clip(np.where(hujan > 0, np.maximum(rh, rng.uniform(90, 97, n)), rh), 35, 99)
        angin = np.clip(cuaca_reg['wind_speed_10m'].values * (1 + 0.15 * L['elevation'] / 1000.0) * rng.uniform(0.85, 1.15)
                        + rng.normal(0, 1.2, n), 0.5, None)
        arah = (cuaca_reg['wind_direction_10m'].values + _ar1(n, 0.9, 4, rng)) % 360
        tekanan = cuaca_reg['surface_pressure'].values - 0.115 * dz + rng.normal(0, 0.1, n)
        blh = np.clip(cuaca_reg['boundary_layer_height'].values * (1 + 0.2 * L['elevation'] / 1000.0) * rng.uniform(0.92, 1.08)
                      + rng.normal(0, 25, n), 120, None)
        out.append(pd.DataFrame({
            'location_id': int(L['location_id']), 'latitude': L['latitude'], 'longitude': L['longitude'], 'elevation': L['elevation'],
            'time': waktu.strftime('%Y-%m-%dT%H:%M'), 'temperature_2m': suhu.round(1), 'relative_humidity_2m': rh.round(0),
            'precipitation': hujan, 'wind_speed_10m': angin.round(1), 'wind_direction_10m': arah.round(0),
            'surface_pressure': tekanan.round(1), 'boundary_layer_height': blh.round(0)}))
    return pd.concat(out, ignore_index=True)


def latar_grid(waktu, lokasi, cuaca_g, latar_reg, rng, n_episode=6):
    """Latar per lokasi acuan: deret regional x faktor lokasi
    (dekat kota lebih tinggi, lereng gunung lebih bersih) x dispersi lokal + episode asap panen tebu yang berpusat di Kabupaten."""
    n = len(waktu)
    t = np.arange(n)
    disp_reg = None
    eps = []
    for _ in range(n_episode):
        eps.append((rng.uniform(111.95, 112.35), rng.uniform(-7.95, -7.65), rng.uniform(0.05, 0.6) * n,
                    rng.uniform(12, 30), rng.uniform(8, 22), rng.uniform(10000, 20000)))
    out = []
    for _, L in lokasi.iterrows():
        cg = cuaca_g[cuaca_g['location_id'] == L['location_id']]
        disp = faktor_dispersi(cg)
        if disp_reg is None:
            disp_reg = disp
        dk = np.hypot((L['longitude'] - 112.015) * 110500, (L['latitude'] + 7.815) * 110500)
        f = (1 + 0.12 * np.exp(-(dk / 15000.0) ** 2) - 0.15 * L['elevation'] / 1000.0) * (disp / disp.mean()) ** 0.25
        ep = np.zeros(n)
        for elon, elat, c, w, amp, sig in eps:
            d = np.hypot((L['longitude'] - elon) * 110500, (L['latitude'] - elat) * 110500)
            ep += amp * np.exp(-0.5 * ((t - c) / w) ** 2) * np.exp(-(d / sig) ** 2)
        g = rng.normal(0, 0.015, n)
        pm25 = np.clip(latar_reg['pm2_5'].values * f * np.exp(g) + ep, 3, None)
        rasio = latar_reg['pm10'].values / latar_reg['pm2_5'].values
        out.append(pd.DataFrame({
            'location_id': int(L['location_id']), 'latitude': L['latitude'], 'longitude': L['longitude'],
            'time': waktu.strftime('%Y-%m-%dT%H:%M'), 'pm10': (pm25 * rasio).round(1), 'pm2_5': pm25.round(1),
            'carbon_monoxide': np.clip(latar_reg['carbon_monoxide'].values * f, 120, None).round(0),
            'nitrogen_dioxide': np.clip(latar_reg['nitrogen_dioxide'].values * f ** 1.5, 1, None).round(1),
            'sulphur_dioxide': latar_reg['sulphur_dioxide'].values.round(1),
            'ozone': np.clip(latar_reg['ozone'].values * (1 + 0.1 * L['elevation'] / 1000.0), 2, None).round(1)}))
    return pd.concat(out, ignore_index=True)


def bobot_idw(lon, lat, lokasi, k=4):
    """Matriks bobot (n_titik x n_lokasi) inverse-distance dari k lokasi grid terdekat."""
    from scipy.spatial import cKDTree
    gx, gy = to_xy(lokasi['longitude'].values, lokasi['latitude'].values)
    px, py = to_xy(np.asarray(lon), np.asarray(lat))
    d, j = cKDTree(np.c_[gx, gy]).query(np.c_[px, py], k=k)
    w = 1.0 / np.maximum(d, 200.0) ** 2
    w = w / w.sum(axis=1, keepdims=True)
    W = np.zeros((len(px), len(lokasi)), dtype=np.float32)
    np.put_along_axis(W, j, w.astype(np.float32), axis=1)
    return W


def matriks_lokasi(df_long, kolom, n_jam):
    """Ubah tabel panjang (location_id x time) menjadi matriks n_jam x n_lokasi."""
    return df_long.pivot(index='time', columns='location_id', values=kolom).sort_index().values[:n_jam].astype(np.float32)


def faktor_elevasi(lon, lat, lokasi, W):
    """Latar lebih bersih di lereng (G. Wilis, G. Kelud) daripada di lokasi acuan IQAir yang berada di dataran kota."""
    dz = elevasi_perkiraan(lon, lat) - W @ lokasi['elevation'].values.astype(np.float32)
    return np.clip(1 - 0.15 * dz / 1000.0, 0.75, 1.05).astype(np.float32), dz


def medan_dasar_grid(latar_g, cuaca_g, waktu_jam, W, faktor_urban, indeks_lalin, f_elev=None):
    """Komponen tanpa kejadian per jam x titik dari latar dan dispersi per lokasi acuan (IDW): (pm25, pm10, no2, co, o3)."""
    nj = len(waktu_jam)
    M = {k: matriks_lokasi(latar_g, k, nj) @ W.T for k in ['pm2_5', 'pm10', 'nitrogen_dioxide', 'carbon_monoxide', 'ozone']}
    if f_elev is not None:
        for k in M:
            M[k] = M[k] * f_elev[None, :]
    blh = matriks_lokasi(cuaca_g, 'boundary_layer_height', nj) @ W.T
    ws = matriks_lokasi(cuaca_g, 'wind_speed_10m', nj) @ W.T
    disp = np.clip((600 / blh) ** 0.45, 0.6, 2.2) * (10 / (ws + 4)) ** 0.3
    lal = profil_lalin(waktu_jam)[:, None].astype(np.float32)
    u = np.asarray(faktor_urban, dtype=np.float32)[None, :]
    I = np.asarray(indeks_lalin, dtype=np.float32)[None, :]
    inc = I * lal * disp ** 0.8
    pm25 = M['pm2_5'] * u + 1.5 * inc
    pm10 = M['pm10'] * u + 2.25 * inc
    no2_bg = M['nitrogen_dioxide']
    no2 = no2_bg * u + 4.5 * inc
    co = M['carbon_monoxide'] * u + 90 * inc
    o3 = np.clip(M['ozone'] - 0.45 * (no2 - no2_bg), 2, None)
    return pm25, pm10, no2, co, o3
