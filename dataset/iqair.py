"""Data acuan IQAir (AirVisual API v2) untuk Kota dan Kabupaten Kediri, dan konversinya ke masukan generator.

Lokasi acuan adalah "kota" IQAir di dalam dan sekitar wilayah studi (endpoint /v2/city). Untuk Kediri, halaman IQAir
menyebut datanya berasal dari model berbasis satelit, bukan stasiun darat; karena itu IQAir dipakai sebagai PM2.5 latar
regional dan cuaca, sedangkan acuan darat tetap SPKU Ngronggo (ISPU KLHK).

Skema per jam mengikuti respons API: pollution {ts, aqius, mainus, aqicn, maincn, p2 {conc, aqius, aqicn}} dan
weather {ts, tp, pr, hu, ws, wd, ic, heatIndex}; ts dalam UTC. ws dalam m/s, pr dalam hPa, tp dan heatIndex dalam derajat C.
"""
import json

import numpy as np
import pandas as pd

from atmosfer import elevasi_perkiraan, lengkapi_blh

# Kota IQAir (provinsi East Java). Koordinat perkiraan; saat memakai data asli diganti data.location.coordinates.
# kecamatan = nama kecamatan Kab. Kediri yang titik representatifnya dipakai sebagai perkiraan lokasi.
KOTA_IQAIR = [
    dict(city='Kediri', lat=-7.8166, lon=112.0118, wilayah='Kota Kediri'),
    dict(city='Pare', kecamatan='Pare', wilayah='Kabupaten Kediri'),
    dict(city='Ngasem', kecamatan='Ngasem', wilayah='Kabupaten Kediri'),
    dict(city='Gampengrejo', kecamatan='Gampengrejo', wilayah='Kabupaten Kediri'),
    dict(city='Wates', kecamatan='Wates', wilayah='Kabupaten Kediri'),
    dict(city='Kertosono', lat=-7.5838, lon=112.0961, wilayah='Kab. Nganjuk (utara)'),
    dict(city='Nganjuk', lat=-7.6051, lon=111.9035, wilayah='Kab. Nganjuk (barat laut)'),
    dict(city='Jombang', lat=-7.5460, lon=112.2330, wilayah='Kab. Jombang (timur laut)'),
    dict(city='Ngantru', lat=-8.0050, lon=111.9520, wilayah='Kab. Tulungagung (barat daya)'),
    dict(city='Tulungagung', lat=-8.0657, lon=111.9025, wilayah='Kab. Tulungagung (barat daya)'),
    dict(city='Blitar', lat=-8.0983, lon=112.1681, wilayah='Blitar (tenggara)'),
]
HUJAN_IC = ('09d', '09n', '10d', '10n', '11d', '11n')


def lokasi_iqair(desa_path='sumber/batas_desa_kelurahan.geojson'):
    """Tabel lokasi acuan: location_id, city, latitude, longitude, elevation, wilayah."""
    from shapely.geometry import shape
    from shapely.ops import unary_union
    kec = {}
    for f in json.load(open(desa_path))['features']:
        p = f['properties']
        if p['kabupaten_kota'] == 'Kabupaten Kediri':
            kec.setdefault(p['kecamatan'], []).append(shape(f['geometry']))
    rows = []
    for i, k in enumerate(KOTA_IQAIR):
        if 'kecamatan' in k:
            pt = unary_union(kec[k['kecamatan']]).representative_point()
            lat, lon = round(pt.y, 4), round(pt.x, 4)
        else:
            lat, lon = k['lat'], k['lon']
        rows.append({'location_id': i, 'city': k['city'], 'state': 'East Java', 'country': 'Indonesia',
                     'latitude': lat, 'longitude': lon, 'wilayah': k['wilayah']})
    df = pd.DataFrame(rows)
    df['elevation'] = elevasi_perkiraan(df['longitude'], df['latitude']).round(0)
    return df


# ----------------------------------------------------------------------------- indeks AQI
def aqi_us_pm25(c):
    """US EPA AQI untuk PM2.5 (titik potong revisi 2024)."""
    bp = [(0, 9.0, 0, 50), (9.1, 35.4, 51, 100), (35.5, 55.4, 101, 150), (55.5, 125.4, 151, 200),
          (125.5, 225.4, 201, 300), (225.5, 325.4, 301, 500)]
    c = np.floor(np.asarray(c, float) * 10) / 10
    out = np.full(c.shape, 500.0)
    for cl, ch, il, ih in bp[::-1]:
        m = c <= ch
        out = np.where(m, (ih - il) / (ch - cl) * (np.maximum(c, cl) - cl) + il, out)
    return np.round(out).astype(int)


def aqi_cn_pm25(c):
    """AQI China (HJ 633-2012) untuk PM2.5."""
    return np.round(np.interp(np.asarray(c, float), [0, 35, 75, 115, 150, 250, 350, 500], [0, 50, 100, 150, 200, 300, 400, 500])).astype(int)


def heat_index_c(t, rh):
    """Heat index (Rothfusz, NOAA) dalam derajat C."""
    f = np.asarray(t, float) * 9 / 5 + 32
    r = np.asarray(rh, float)
    hi = (-42.379 + 2.04901523 * f + 10.14333127 * r - 0.22475541 * f * r - 6.83783e-3 * f ** 2 - 5.481717e-2 * r ** 2
          + 1.22874e-3 * f ** 2 * r + 8.5282e-4 * f * r ** 2 - 1.99e-6 * f ** 2 * r ** 2)
    hi = np.where(f < 80, 0.5 * (f + 61 + (f - 68) * 1.2 + r * 0.094), hi)
    return np.round((hi - 32) * 5 / 9).astype(int)


def ikon_cuaca(hujan, rh, jam):
    siang = (jam >= 6) & (jam < 18)
    sfx = np.where(siang, 'd', 'n')
    kode = np.where(hujan >= 4, '11', np.where(hujan >= 1, '10', np.where(hujan > 0, '09',
                    np.where(rh >= 88, '04', np.where(rh >= 75, '03', np.where(rh >= 60, '02', '01'))))))
    return np.char.add(kode.astype(str), sfx.astype(str))


# ----------------------------------------------------------------------------- simulasi respons API
def ke_respons_iqair(lokasi, cuaca_w, latar_w, rng, hilang=0.015):
    """Rekaman per jam seperti hasil polling GET /v2/city tiap jam untuk tiap kota IQAir.
    PM2.5 model IQAir dibuat halus (rata-rata 3 jam) dengan galat model sekitar 10%; sebagian jam hilang (gagal ambil)."""
    out = []
    for _, L in lokasi.iterrows():
        cw = cuaca_w[cuaca_w['location_id'] == L['location_id']].reset_index(drop=True)
        lw = latar_w[latar_w['location_id'] == L['location_id']].reset_index(drop=True)
        wib = pd.to_datetime(cw['time'])
        n = len(cw)
        model = pd.Series(lw['pm2_5'].values).rolling(3, center=True, min_periods=1).mean().values
        p2 = np.clip(model * np.exp(rng.normal(0, 0.10, n)), 1, None).round(1)
        tp = cw['temperature_2m'].round(0).astype(int).values
        hu = cw['relative_humidity_2m'].round(0).astype(int).values
        ts = (wib - pd.Timedelta(hours=7)).dt.strftime('%Y-%m-%dT%H:00:00.000Z')
        df = pd.DataFrame({
            'location_id': int(L['location_id']), 'city': L['city'], 'state': L['state'], 'country': L['country'],
            'lat': L['latitude'], 'lon': L['longitude'], 'ts': ts,
            'aqius': aqi_us_pm25(p2), 'mainus': 'p2', 'aqicn': aqi_cn_pm25(p2), 'maincn': 'p2',
            'p2_conc': p2, 'p2_aqius': aqi_us_pm25(p2), 'p2_aqicn': aqi_cn_pm25(p2),
            'tp': tp, 'pr': np.round(cw['surface_pressure'].values + 0.12 * L['elevation']).astype(int), 'hu': hu,
            'ws': (cw['wind_speed_10m'].values / 3.6).round(2), 'wd': cw['wind_direction_10m'].round(0).astype(int).values,
            'ic': ikon_cuaca(cw['precipitation'].values, hu, wib.dt.hour.values), 'heatIndex': heat_index_c(tp, hu)})
        out.append(df[rng.random(n) >= hilang])
    return pd.concat(out, ignore_index=True)


def contoh_respons(iq, n=3):
    """Beberapa respons JSON lengkap (bentuk asli API) untuk dokumentasi dan uji ingest."""
    rows = []
    for _, r in iq.groupby('location_id').head(n).iterrows():
        rows.append({'status': 'success', 'data': {
            'city': r['city'], 'state': r['state'], 'country': r['country'],
            'location': {'type': 'Point', 'coordinates': [float(r['lon']), float(r['lat'])]},
            'current': {'pollution': {'ts': r['ts'], 'aqius': int(r['aqius']), 'mainus': r['mainus'], 'aqicn': int(r['aqicn']),
                                      'maincn': r['maincn'], 'p2': {'conc': float(r['p2_conc']), 'aqius': int(r['p2_aqius']),
                                                                    'aqicn': int(r['p2_aqicn'])}},
                        'weather': {'ts': r['ts'], 'tp': int(r['tp']), 'pr': int(r['pr']), 'hu': int(r['hu']), 'ws': float(r['ws']),
                                    'wd': int(r['wd']), 'ic': r['ic'], 'heatIndex': int(r['heatIndex'])}}}})
    return rows


# ----------------------------------------------------------------------------- dari rekaman IQAir ke masukan generator
def _lengkap_per_jam(iq, waktu_jam):
    """Rekaman IQAir -> tabel per lokasi per jam (WIB) lengkap; jam yang hilang diisi interpolasi."""
    iq = iq.copy()
    iq['wib'] = pd.to_datetime(iq['ts'].str[:19]) + pd.Timedelta(hours=7)
    out = []
    for lid, g in iq.groupby('location_id'):
        g = g.drop_duplicates('wib').set_index('wib').reindex(waktu_jam)
        num = ['p2_conc', 'tp', 'pr', 'hu', 'ws']
        g[num] = g[num].astype(float).interpolate(limit_direction='both')
        s, c = np.sin(np.radians(g['wd'].astype(float))), np.cos(np.radians(g['wd'].astype(float)))
        g['wd'] = (np.degrees(np.arctan2(s.interpolate(limit_direction='both'), c.interpolate(limit_direction='both'))) % 360).round(0)
        g['ic'] = g['ic'].ffill().bfill()
        g['location_id'] = lid
        out.append(g)
    return pd.concat(out).rename_axis('wib').reset_index()


def cuaca_dari_iqair(iq, lokasi, waktu_jam):
    """Cuaca per lokasi (kolom internal generator) dari tp, hu, pr, ws, wd, ic IQAir; hujan diturunkan dari kode ikon
    (09/10/11 = hujan) dan tinggi lapisan batas diperkirakan dari jam, angin, dan hujan."""
    g = _lengkap_per_jam(iq, waktu_jam).merge(lokasi[['location_id', 'latitude', 'longitude', 'elevation']], on='location_id')
    hujan = np.where(g['ic'].str[:2] == '11', 4.0, np.where(g['ic'].str[:2] == '10', 1.5, np.where(g['ic'].str[:2] == '09', 0.5, 0.0)))
    cu = pd.DataFrame({'location_id': g['location_id'], 'latitude': g['latitude'], 'longitude': g['longitude'], 'elevation': g['elevation'],
                       'time': g['wib'].dt.strftime('%Y-%m-%dT%H:%M'), 'temperature_2m': g['tp'], 'relative_humidity_2m': g['hu'],
                       'precipitation': hujan, 'wind_speed_10m': (g['ws'] * 3.6).round(1), 'wind_direction_10m': g['wd'],
                       'surface_pressure': (g['pr'] - 0.12 * g['elevation']).round(1)})
    return pd.concat([lengkapi_blh(x.reset_index(drop=True)) for _, x in cu.groupby('location_id')], ignore_index=True)


def latar_dari_iqair(iq, lokasi, waktu_jam, gas):
    """Latar per lokasi (kolom internal generator): PM2.5 = p2.conc IQAir; PM10 dan gas dari tabel gas
    (simulasi terkalibrasi ke SPKU, atau SPKU Ngronggo asli) dengan kolom location_id, time, rasio_pm10, carbon_monoxide,
    nitrogen_dioxide, sulphur_dioxide, ozone."""
    g = _lengkap_per_jam(iq, waktu_jam)
    g['time'] = g['wib'].dt.strftime('%Y-%m-%dT%H:%M')
    m = g[['location_id', 'time', 'p2_conc']].merge(gas, on=['location_id', 'time'], how='left') \
        .merge(lokasi[['location_id', 'latitude', 'longitude']], on='location_id')
    return pd.DataFrame({'location_id': m['location_id'], 'latitude': m['latitude'], 'longitude': m['longitude'], 'time': m['time'],
                         'pm10': (m['p2_conc'] * m['rasio_pm10']).round(1), 'pm2_5': m['p2_conc'].round(1),
                         'carbon_monoxide': m['carbon_monoxide'], 'nitrogen_dioxide': m['nitrogen_dioxide'],
                         'sulphur_dioxide': m['sulphur_dioxide'], 'ozone': m['ozone']})


def gas_dari_latar(latar_w):
    """Gas latar simulasi (terkalibrasi ke kisaran SPKU Ngronggo) per lokasi IQAir."""
    return pd.DataFrame({'location_id': latar_w['location_id'], 'time': latar_w['time'],
                         'rasio_pm10': (latar_w['pm10'] / latar_w['pm2_5']).round(3),
                         'carbon_monoxide': latar_w['carbon_monoxide'], 'nitrogen_dioxide': latar_w['nitrogen_dioxide'],
                         'sulphur_dioxide': latar_w['sulphur_dioxide'], 'ozone': latar_w['ozone']})


def gas_dari_ispu(spku, lokasi, waktu_jam, porsi_latar=0.75):
    """Gas latar dari SPKU Ngronggo asli (ISPU KLHK): konsentrasi stasiun x porsi latar (tanpa sumbangan lalu lintas
    sekitar stasiun), sama untuk semua lokasi; rasio PM10/PM2.5 dari stasiun."""
    s = spku.copy()
    s['wib'] = pd.to_datetime(s['waktu'])
    s = s.set_index('wib')[['pm10', 'pm25', 'co', 'no2', 'so2', 'o3']].astype(float).reindex(waktu_jam).interpolate(limit_direction='both')
    rows = []
    for lid in lokasi['location_id']:
        rows.append(pd.DataFrame({'location_id': lid, 'time': waktu_jam.strftime('%Y-%m-%dT%H:%M'),
                                  'rasio_pm10': (s['pm10'] / s['pm25'].clip(lower=1)).clip(1.1, 3.0).round(3).values,
                                  'carbon_monoxide': (s['co'] * porsi_latar).round(0).values,
                                  'nitrogen_dioxide': (s['no2'] * porsi_latar).round(1).values,
                                  'sulphur_dioxide': (s['so2'] * porsi_latar).round(1).values,
                                  'ozone': s['o3'].round(1).values}))
    return pd.concat(rows, ignore_index=True)
