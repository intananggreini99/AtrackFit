"""Generator dataset simulasi AtrackFit - seluruh Kota Kediri dan Kabupaten Kediri.

Data acuan diambil dari dua sumber dengan skema aslinya: ISPU stasiun SPKU Kota Kediri Ngronggo (KLHK) dan API IQAir
(AirVisual v2, endpoint /v2/city) untuk 11 kota IQAir di dalam dan sekitar Kediri. Dari data acuan itu dibangun medan
polusi per ruas, lalu bacaan 43 perangkat IoT dibuat seolah-olah dikirim sensor lewat MQTT (bias kelembapan, drift,
data hilang, macet, lonjakan). Nilai "sebenarnya" dunia simulasi dipisah ke folder kebenaran_simulasi/ untuk evaluasi.

Contoh:
    python generate_dataset.py
    python generate_dataset.py --iqair data_asli/iqair_kota_jam.csv --ispu data_asli/ispu_ngronggo_jam.csv
    python generate_dataset.py --jalan sumber/jalan_rbi_kota_kediri.geojson sumber/jalan_osm_lengkap.geojson
"""
import argparse
import json
import os
import numpy as np
import pandas as pd
from shapely.geometry import Point
from shapely.ops import unary_union

import geodata as gd
import atmosfer as atm
import sesi as ss
import iqair as iq
from ispu import hitung_ispu, ispu_stasiun

CO_UG_PER_PPM = 1145.0     # 25 C, 1 atm
NO2_UG_PER_PPB = 1.88
BESAR = ('arteri', 'kolektor_primer', 'kolektor_sekunder')
KECIL = ('lokal', 'lingkungan')
SEMUA = BESAR + KECIL

# Perangkat khusus (bukan di ruas): ko-lokasi SPKU dan permukiman tanpa jalan di graf
NODE_SPESIAL = {
    'N00': dict(nama='Ko-lokasi SPKU Kota Kediri Ngronggo (perkiraan lokasi)', desa='Ngronggo', kec='Kota', tipe='kolokasi_referensi',
                faktor_urban=1.08, indeks_lalin=4.0),
    'N01': dict(nama='Desa Bulu - permukiman', desa='Bulu', kec='Semen', tipe='permukiman', faktor_urban=1.00, indeks_lalin=1.5),
    'N10': dict(nama='Desa Sidomulyo - permukiman', desa='Sidomulyo', kec='Semen', tipe='permukiman', faktor_urban=1.00, indeks_lalin=1.2),
}
# (id, kecamatan, desa/kelurahan atau '', kelas yang dicari, nama jalan yang diutamakan, tipe, interval kirim s)
RENCANA_NODE = [
    ('N02', 'Mojoroto', 'Banjarmlati', ('kolektor_primer', 'kolektor_sekunder', 'lokal'), '', 'tepi_jalan_penghubung', 60),
    ('N03', 'Mojoroto', 'Mojoroto', BESAR, '', 'tepi_jalan_besar', 60),
    ('N04', 'Mojoroto', 'Mojoroto', ('lingkungan',), '', 'permukiman', 60),
    ('N05', 'Kota', 'Semampir', ('arteri',), 'Mayor Bismo', 'tepi_jalan_besar', 60),
    ('N06', 'Kota', 'Semampir', KECIL, '', 'permukiman', 60),
    ('N07', 'Kota', 'Balowerti', ('kolektor_sekunder',), 'Dhoho', 'tepi_jalan_besar', 60),
    ('N08', 'Kota', 'Balowerti', KECIL, '', 'permukiman', 60),
    ('N09', 'Semen', 'Sidomulyo', SEMUA, '', 'tepi_jalan_desa', 60),
    ('N11', 'Semen', 'Semen', ('kolektor_primer', 'kolektor_sekunder', 'lokal'), '', 'tepi_jalan_besar', 60),
    ('N12', 'Pesantren', '', ('arteri', 'kolektor_primer'), '', 'tepi_jalan_besar', 60),
    ('N13', 'Pesantren', '', ('lingkungan',), '', 'permukiman', 60),
    ('N14', 'Kota', 'Ngadirejo', SEMUA, '', 'tepi_jalan_besar', 60),
    ('N15', 'Mojoroto', 'Sukorame', ('lingkungan',), '', 'permukiman', 60),
    ('N41', 'Pare', '', KECIL, '', 'permukiman', 300),
    ('N42', 'Ngasem', '', ('arteri', 'kolektor_primer'), '', 'tepi_jalan_besar', 300),
]
KEC_KAB = ['Mojo', 'Ngadiluwih', 'Kras', 'Ringinrejo', 'Kandat', 'Wates', 'Ngancar', 'Plosoklaten', 'Gurah', 'Puncu',
           'Kepung', 'Kandangan', 'Pare', 'Badas', 'Kunjang', 'Plemahan', 'Purwoasri', 'Papar', 'Pagu', 'Kayen Kidul',
           'Gampengrejo', 'Ngasem', 'Banyakan', 'Grogol', 'Tarokan']        # satu perangkat per kecamatan (N16-N40)
for _i, _k in enumerate(KEC_KAB):
    RENCANA_NODE.append((f'N{16 + _i:02d}', _k, '', BESAR, '', 'tepi_jalan_kecamatan', 300))


def pilih_node(ruas, desa):
    rows = []
    dipakai = []          # (lon, lat) perangkat yang sudah ditempatkan; jarak minimum 800 m
    for nid, kec, ds, kelas, nama, tipe, interval in RENCANA_NODE:
        pool = ruas[ruas['kecamatan'] == kec]
        if ds:
            pool = pool[pool['desa_kelurahan'] == ds]
        cand = pool[pool['kelas'].isin(kelas)]
        cand = cand if len(cand) else pool
        if dipakai:
            jauh = np.ones(len(cand), bool)
            for lo, la in dipakai:
                jauh &= np.hypot((cand['mid_lon'].values - lo) * 110500, (cand['mid_lat'].values - la) * 110500) > 800
            cand = cand[jauh] if jauh.any() else cand
        if nama:
            c2 = cand[cand['nama_jalan'].str.contains(nama)]
            cand = c2 if len(c2) else cand
        cx, cy = pool['mid_lon'].mean(), pool['mid_lat'].mean()
        r = cand.iloc[((cand['mid_lon'] - cx) ** 2 + (cand['mid_lat'] - cy) ** 2).values.argmin()]
        if tipe != 'permukiman':
            tipe = tipe if r['kelas'] in BESAR or tipe == 'tepi_jalan_desa' else 'tepi_jalan_desa'
        dipakai.append((r['mid_lon'], r['mid_lat']))
        rows.append({'node_id': nid, 'nama_lokasi': f"{r['desa_kelurahan']} - {r['nama_jalan'] or 'jalan tanpa nama'} ({r['kelas']})",
                     'desa_kelurahan': r['desa_kelurahan'], 'kecamatan': r['kecamatan'], 'kabupaten_kota': r['kabupaten_kota'],
                     'tipe': tipe, 'lat': round(r['mid_lat'], 6), 'lon': round(r['mid_lon'], 6), 'segment_id': r['segment_id'],
                     'faktor_urban': r['faktor_urban'], 'indeks_lalin': r['indeks_lalin'], 'interval_kirim_s': interval})
    for nid, p in NODE_SPESIAL.items():
        g = next(d['geom'] for d in desa if d['props']['nama'] == p['desa'] and d['props']['kecamatan'] == p['kec'])
        pt = g.representative_point()
        rows.append({'node_id': nid, 'nama_lokasi': p['nama'], 'desa_kelurahan': p['desa'], 'kecamatan': p['kec'],
                     'kabupaten_kota': 'Kota Kediri' if p['kec'] in ('Kota', 'Mojoroto', 'Pesantren') else 'Kabupaten Kediri',
                     'tipe': p['tipe'], 'lat': round(pt.y, 6), 'lon': round(pt.x, 6), 'segment_id': '',
                     'faktor_urban': p['faktor_urban'], 'indeks_lalin': p['indeks_lalin'], 'interval_kirim_s': 60})
    return pd.DataFrame(rows).sort_values('node_id').reset_index(drop=True)


def kebenaran_titik(nodes, latar_g, cuaca_g, cuaca_reg, lokasi, waktu_jam, waktu_t, ev, rng):
    """Konsentrasi sebenarnya di perangkat per menit: medan dasar per jam (diinterpolasi) + kejadian tepat waktu."""
    W = atm.bobot_idw(nodes['lon'].values, nodes['lat'].values, lokasi)
    fe, dz = atm.faktor_elevasi(nodes['lon'].values, nodes['lat'].values, lokasi, W)
    base = atm.medan_dasar_grid(latar_g, cuaca_g, waktu_jam, W, nodes['faktor_urban'], nodes['indeks_lalin'], fe)
    th = (waktu_jam - waktu_jam[0]).total_seconds().values
    tt = (waktu_t - waktu_jam[0]).total_seconds().values
    interp = lambda A: np.column_stack([np.interp(tt, th, A[:, j]) for j in range(A.shape[1])])
    out = {k: interp(A) for k, A in zip(['pm25', 'pm10', 'no2', 'co', 'o3'], base)}
    x, y = gd.to_xy(nodes['lon'].values, nodes['lat'].values)
    cidx = atm.siapkan_indeks_cuaca(waktu_jam, cuaca_reg)
    for _, e in ev.iterrows():
        ex, ey = gd.to_xy(e['lon'], e['lat'])
        if np.hypot(x - ex, y - ey).min() > 6000:
            continue
        m = (waktu_t >= e['mulai']) & (waktu_t < e['selesai'])
        e1 = ev[ev['kejadian_id'] == e['kejadian_id']]
        for i in np.where(m)[0]:
            a, b, c = atm.kontribusi_kejadian(e1, x, y, waktu_t[i], cidx)
            out['pm25'][i] += a; out['pm10'][i] += 1.25 * a; out['no2'][i] += b; out['co'][i] += c
    n, m_ = out['pm25'].shape
    for k in out:   # variasi sub-jam (AR1)
        z = rng.normal(0, 0.006, (n, m_))
        e = np.zeros((n, m_))
        for i in range(1, n):
            e[i] = 0.99 * e[i - 1] + z[i]
        out[k] = out[k] * np.exp(e)
    return out, W, dz


def ekspor_perangkat(nodes, benar, cuaca_g, W, waktu_jam, waktu_t, rng, dz=None):
    """Bacaan perangkat seperti ekspor broker MQTT: PMS5003 (PM1/2.5/10), MiCS-6814 (CO ppm, NO2 ppb), BME280.
    Perangkat yang mati tidak mengirim pesan (baris tidak ada). Mengembalikan (ekspor, kebenaran+label QC)."""
    nj = len(waktu_jam)
    th = (waktu_jam - waktu_jam[0]).total_seconds().values
    tt = (waktu_t - waktu_jam[0]).total_seconds().values
    dz = np.zeros(len(nodes), np.float32) if dz is None else dz
    Tm = atm.matriks_lokasi(cuaca_g, 'temperature_2m', nj) @ W.T - 0.0065 * dz[None, :]     # laju penurunan suhu
    RHm = np.clip(atm.matriks_lokasi(cuaca_g, 'relative_humidity_2m', nj) @ W.T + 0.004 * dz[None, :], 20, 100)
    Pm = atm.matriks_lokasi(cuaca_g, 'surface_pressure', nj) @ W.T - 0.115 * dz[None, :]
    jam = waktu_t.hour.values + waktu_t.minute.values / 60.0
    ekspor, benar_rows = [], []
    for j, nd in nodes.iterrows():
        step = int(nd['interval_kirim_s'] // 60)
        sel = np.arange(0, len(waktu_t), step)
        n = len(sel)
        wt = waktu_t[sel]
        T = np.interp(tt[sel], th, Tm[:, j]); RH = np.interp(tt[sel], th, RHm[:, j]); P = np.interp(tt[sel], th, Pm[:, j])
        did = f"ATF-KDR-{int(nd['node_id'][1:]):02d}"
        gain = rng.normal(1.0, 0.08)
        rh = np.clip(RH + rng.normal(0, 1.5, n), 20, 100)
        pm_true = benar['pm25'][sel, j]
        higro = 1 + 0.6 * np.clip((rh - 85) / 15, 0, None) ** 2
        pm25 = (pm_true + 0.0862 * rh - 5.75) / 0.524 * gain * higro
        pm25 = np.clip(pm25 * (1 + rng.normal(0, 0.05, n)) + rng.normal(0, 1.0, n), 0, None)
        pm10 = np.clip(pm25 * (benar['pm10'][sel, j] / pm_true) * 0.8 + rng.normal(0, 1.5, n), 0, None)
        pm1 = np.clip(pm25 * rng.uniform(0.66, 0.74) + rng.normal(0, 0.6, n), 0, None)
        drift = np.linspace(0, rng.uniform(-150, 150), n)
        co = benar['co'][sel, j] * rng.uniform(0.9, 1.1) + drift + 8 * (T - 25) + rng.normal(0, 60, n)
        no2 = benar['no2'][sel, j] * rng.uniform(0.7, 1.3) + 0.4 * (rh - 70) + rng.normal(0, 8, n)
        suhu = T + 1.2 + 4 * (nd['faktor_urban'] - 1) + rng.normal(0, 0.3, n)
        rh_s = np.clip(rh - 4 + rng.normal(0, 2, n), 0, 100)
        tekanan = P + rng.normal(0, 0.15, n)
        surya = np.clip(np.sin(np.pi * (jam[sel] - 6.5) / 11.5), 0, None)
        batt = np.clip(3.72 + 0.4 * surya + np.cumsum(rng.normal(0, 0.0004, n)) * 0.05 + rng.normal(0, 0.01, n), 3.4, 4.2)
        rssi = np.round(rng.uniform(-112 if step > 1 else -92, -60) + rng.normal(0, 3, n)).astype(int)
        qc = np.array(['ok'] * n, dtype=object)
        for _ in range(rng.poisson(4 if nd['kabupaten_kota'] == 'Kabupaten Kediri' else 3)):
            a = rng.integers(0, n - 800 // step); L = rng.integers(60, 600) // step + 1
            qc[a:a + L] = 'hilang'
        a = rng.integers(0, n - 400 // step); L = rng.integers(120, 360) // step + 1
        qc[a:a + L] = np.where(qc[a:a + L] == 'ok', 'macet', qc[a:a + L])
        pm25[a:a + L] = pm25[a]; pm10[a:a + L] = pm10[a]; pm1[a:a + L] = pm1[a]
        lonj = (rng.random(n) < 0.0015 * step) & (qc == 'ok')
        pm25 = np.where(lonj, pm25 * rng.uniform(3, 8, n), pm25)
        qc = np.where(lonj, 'lonjakan', qc)
        kirim = qc != 'hilang'
        seq = np.zeros(n, dtype=int)
        c = 0
        for i in range(n):
            if not kirim[i]:
                c = 0
                continue
            c += 1
            seq[i] = c
        detik = rng.integers(0, 6, n) + int(rng.integers(0, 50))
        ts = (wt + pd.to_timedelta(detik, unit='s')).strftime('%Y-%m-%dT%H:%M:%S+07:00')
        ekspor.append(pd.DataFrame({
            'device_id': did, 'ts': ts, 'seq': seq, 'pm1_0': pm1.round(0).astype(int), 'pm2_5': pm25.round(0).astype(int),
            'pm10': pm10.round(0).astype(int), 'co_ppm': (np.clip(co, 0, None) / CO_UG_PER_PPM).round(2),
            'no2_ppb': (np.clip(no2, 0, None) / NO2_UG_PER_PPB).round(1), 'temp_c': suhu.round(1),
            'rh_pct': rh_s.round(1), 'press_hpa': tekanan.round(1), 'batt_v': batt.round(2), 'rssi_dbm': rssi})[kirim])
        benar_rows.append(pd.DataFrame({
            'device_id': did, 'waktu': wt.strftime('%Y-%m-%dT%H:%M'), 'pm2_5_benar': pm_true.round(1),
            'pm10_benar': benar['pm10'][sel, j].round(1), 'co_benar_ugm3': benar['co'][sel, j].round(0),
            'no2_benar_ugm3': benar['no2'][sel, j].round(1), 'label_qc': qc}))
    eks = pd.concat(ekspor, ignore_index=True).sort_values(['ts', 'device_id']).reset_index(drop=True)
    return eks, pd.concat(benar_rows, ignore_index=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--mulai', default='2026-09-01')
    ap.add_argument('--hari', type=int, default=56)
    ap.add_argument('--seed', type=int, default=2026)
    ap.add_argument('--jalan', nargs='+', default=['sumber/jalan_rbi_kota_kediri.geojson', 'sumber/jalan_osm_kab_kediri.geojson'])
    ap.add_argument('--desa', default='sumber/batas_desa_kelurahan.geojson')
    ap.add_argument('--kecamatan', default='sumber/batas_kecamatan.geojson')
    ap.add_argument('--iqair', default=None, help='CSV rekaman API IQAir asli per jam (ambil_iqair.py)')
    ap.add_argument('--ispu', default=None, help='CSV ISPU SPKU Ngronggo asli per jam (siapkan_ispu.py)')
    ap.add_argument('--jumlah-sesi', type=int, default=1000)
    ap.add_argument('--keluar', default='data')
    ap.add_argument('--hanya-graf', action='store_true', help='berhenti setelah graf jalan dan batas wilayah ditulis')
    ap.add_argument('--kebenaran', default='kebenaran_simulasi')
    a = ap.parse_args()
    rng = np.random.default_rng(a.seed)
    os.makedirs(a.keluar, exist_ok=True)
    os.makedirs(a.kebenaran, exist_ok=True)
    K = lambda f: os.path.join(a.keluar, f)
    B = lambda f: os.path.join(a.kebenaran, f)

    print('1/7 graf jalan seluruh Kota dan Kabupaten Kediri')
    G, rows, desa, info = gd.build_wilayah(a.jalan, a.desa)
    ruas, _ = gd.write_outputs(G, rows, desa, a.kecamatan, a.keluar)
    geom_xy = {r['segment_id']: r['_geom_xy'] for r in rows}
    wilayah = unary_union([d['geom'] for d in desa])
    print('   ruas', len(ruas), info)
    if a.hanya_graf:   # mode data asli: cukup graf jalan dan batas wilayah, tanpa dunia simulasi
        print('selesai (--hanya-graf):', len(ruas), 'ruas')
        return

    print('2/7 data acuan IQAir (11 kota) dan ISPU, lalu cuaca & latar per lokasi acuan')
    waktu_jam = atm.indeks_waktu(a.mulai, a.hari)
    lokasi = iq.lokasi_iqair(a.desa)
    cuaca_reg = atm.cuaca_sintetis(waktu_jam, rng)                  # dunia simulasi: deret regional Kota Kediri
    if a.iqair:
        rekam = pd.read_csv(a.iqair)
        lokasi = rekam.drop_duplicates('city')[['city', 'state', 'country', 'lat', 'lon']].rename(columns={'lat': 'latitude', 'lon': 'longitude'}) \
            .reset_index(drop=True).rename_axis('location_id').reset_index()
        lokasi['elevation'] = atm.elevasi_perkiraan(lokasi['longitude'], lokasi['latitude']).round(0)
        lokasi['wilayah'] = ''
        rekam = rekam.drop(columns='location_id', errors='ignore').merge(lokasi[['location_id', 'city']], on='city')
        w = pd.to_datetime(rekam['ts'].str[:19]) + pd.Timedelta(hours=7)
        waktu_jam = pd.date_range(w.min().floor('D'), w.max().ceil('D') - pd.Timedelta(hours=1), freq='h')
    else:
        cuaca_w = atm.cuaca_grid(waktu_jam, lokasi, cuaca_reg, rng)
        latar_reg = atm.latar_sintetis(waktu_jam, cuaca_reg, rng, episode_regional=False)
        latar_w = atm.latar_grid(waktu_jam, lokasi, cuaca_w, latar_reg, rng)
        rekam = iq.ke_respons_iqair(lokasi, cuaca_w, latar_w, rng)
    cuaca_g = iq.cuaca_dari_iqair(rekam, lokasi, waktu_jam)
    if a.iqair:
        kd = cuaca_g[cuaca_g['location_id'] == int(lokasi.loc[lokasi['city'] == 'Kediri', 'location_id'].iloc[0])]
        cuaca_reg = kd.drop(columns=['location_id', 'latitude', 'longitude', 'elevation']).reset_index(drop=True)
    spku_asli = pd.read_csv(a.ispu) if a.ispu else None
    gas = iq.gas_dari_ispu(spku_asli, lokasi, waktu_jam) if a.ispu else iq.gas_dari_latar(latar_w)
    latar_g = iq.latar_dari_iqair(rekam, lokasi, waktu_jam, gas)
    lokasi[['location_id', 'city', 'state', 'country', 'latitude', 'longitude', 'elevation', 'wilayah']] \
        .assign(endpoint=lambda d: 'GET /v2/city?city=' + d['city'] + '&state=East%20Java&country=Indonesia',
                sumber_data_iqair='model berbasis satelit (menurut halaman IQAir Kediri); bukan stasiun darat',
                koordinat='perkiraan; diganti data.location.coordinates dari respons API') \
        .to_csv(K('03_iqair_lokasi.csv'), index=False)
    rekam.drop(columns='location_id').to_csv(K('04_iqair_kota_jam.csv'), index=False)
    with open(K('04_iqair_contoh_respons.jsonl'), 'w') as f:
        for r in iq.contoh_respons(rekam):
            f.write(json.dumps(r, ensure_ascii=False) + '\n')
    cuaca_reg.to_csv(B('cuaca_acuan_kota.csv'), index=False)      # deret penggerak simulasi (angin untuk kejadian)
    print('   lokasi IQAir', len(lokasi), '| rekaman', len(rekam), '| jam', len(waktu_jam))

    print('3/7 kejadian polusi lokal')
    kab = [d['geom'] for d in desa if d['props']['kabupaten_kota'] == 'Kabupaten Kediri']
    luas = np.array([g.area for g in kab])
    pts = []
    while len(pts) < 2000:
        g = kab[rng.choice(len(kab), p=luas / luas.sum())]
        minx, miny, maxx, maxy = g.bounds
        p = Point(rng.uniform(minx, maxx), rng.uniform(miny, maxy))
        if g.contains(p) and atm.elevasi_perkiraan(p.x, p.y) < 700:    # lahan tebu/sawah, bukan lereng atas
            pts.append((p.x, p.y))
    ev = atm.buat_kejadian(waktu_jam, cuaca_reg, ruas, np.array(pts), rng)
    ev.assign(mulai=ev['mulai'].dt.strftime('%Y-%m-%dT%H:%M'), selesai=ev['selesai'].dt.strftime('%Y-%m-%dT%H:%M')) \
      .to_csv(B('kejadian_polusi.csv'), index=False)
    print('   kejadian', ev['jenis'].value_counts().to_dict())

    print('4/7 medan polusi per ruas per jam')
    Wr = atm.bobot_idw(ruas['mid_lon'].values, ruas['mid_lat'].values, lokasi)
    fe_ruas, _ = atm.faktor_elevasi(ruas['mid_lon'].values, ruas['mid_lat'].values, lokasi, Wr)
    base = atm.medan_dasar_grid(latar_g, cuaca_g, waktu_jam, Wr, ruas['faktor_urban'], ruas['indeks_lalin'], fe_ruas)
    x, y = gd.to_xy(ruas['mid_lon'].values, ruas['mid_lat'].values)
    evpm, evno2, evco = atm.rata_kejadian_per_jam(ev, x, y, waktu_jam, cuaca_reg)
    rs = np.exp(rng.normal(0, 0.04, base[0].shape)).astype(np.float32)
    pm25 = (base[0] + evpm) * rs
    no2 = base[2] + evno2
    base = [base[0]]; del evpm, evno2, evco   # hemat memori untuk graf jalan lengkap (puluhan ribu ruas)
    np.savez_compressed(B('medan_polusi_ruas_jam.npz'),
                        waktu=np.array(waktu_jam.strftime('%Y-%m-%dT%H:%M'), dtype='U16'), segment_id=np.array(ruas['segment_id'].tolist(), dtype='U16'),
                        pm25_x10=np.round(pm25 * 10).clip(0, 65535).astype(np.uint16),
                        no2_x10=np.round(no2 * 10).clip(0, 65535).astype(np.uint16))
    sampel = pm25[::3].ravel()   # tiap jam ketiga: cukup untuk sebaran, hemat memori
    ispu_ruas = hitung_ispu('pm25', sampel)
    dist_ispu = pd.Series(pd.cut(ispu_ruas, [-1, 50, 100, 200, 300, 1e9],
                                 labels=['Baik', 'Sedang', 'Tidak Sehat', 'Sangat Tidak Sehat', 'Berbahaya'])).value_counts(normalize=True)
    del sampel, ispu_ruas

    print('5/7 perangkat IoT (bacaan sensor) & SPKU Ngronggo (ISPU)')
    nodes = pilih_node(ruas, desa)
    reg = nodes.assign(device_id=[f"ATF-KDR-{int(n[1:]):02d}" for n in nodes['node_id']],
                       sensor='PMS5003; MiCS-6814; BME280', firmware='atf-node 1.4.0',
                       komunikasi=np.where(nodes['interval_kirim_s'] > 60, 'LoRaWAN', 'WiFi/4G'),
                       tinggi_pasang_m=2.0, daya=np.where(nodes['tipe'] == 'kolokasi_referensi', 'PLN', 'panel surya + Li-ion'),
                       tanggal_pasang=str((waktu_jam[0] - pd.Timedelta(days=21)).date()))
    reg[['device_id', 'node_id', 'nama_lokasi', 'desa_kelurahan', 'kecamatan', 'kabupaten_kota', 'tipe', 'lat', 'lon',
         'segment_id', 'sensor', 'firmware', 'komunikasi', 'interval_kirim_s', 'tinggi_pasang_m', 'daya', 'tanggal_pasang']] \
        .to_csv(K('06_registri_perangkat.csv'), index=False)
    waktu_m = pd.date_range(waktu_jam[0], waktu_jam[-1] + pd.Timedelta(minutes=59), freq='1min')
    benar, Wn, dz_n = kebenaran_titik(nodes, latar_g, cuaca_g, cuaca_reg, lokasi, waktu_jam, waktu_m, ev, rng)
    eksp, kb = ekspor_perangkat(nodes, benar, cuaca_g, Wn, waktu_jam, waktu_m, rng, dz_n)
    eksp.to_csv(K('06_telemetri_perangkat.csv.gz'), index=False, compression='gzip')
    kb.to_csv(B('sensor_kebenaran.csv.gz'), index=False, compression='gzip')
    contoh = eksp[(eksp['ts'] < eksp['ts'].min()[:11] + '00:10')]
    with open(K('06_contoh_payload_mqtt.jsonl'), 'w') as f:
        for _, r in contoh.iterrows():
            d = r.to_dict()
            f.write(json.dumps({'topic': f"atrackfit/kediri/{d.pop('device_id')}/telemetry",
                                'payload': {k: (int(v) if isinstance(v, (np.integer,)) else v) for k, v in d.items()}}) + '\n')
    j0 = int(np.where(nodes['node_id'] == 'N00')[0][0])
    spku = pd.DataFrame({k: benar[k][:, j0] for k in ['pm25', 'pm10', 'no2', 'co', 'o3']}, index=waktu_m)
    spku = spku.resample('h').mean().iloc[:len(waktu_jam)]
    lal = atm.profil_lalin(waktu_jam)
    so2_bg = atm.matriks_lokasi(latar_g, 'sulphur_dioxide', len(waktu_jam)) @ Wn[j0]
    spku['so2'] = so2_bg * 1.1
    spku['hc'] = 25 + 22 * lal * atm.faktor_dispersi(cuaca_reg) ** 0.6 + rng.normal(0, 2, len(spku))
    for c in spku:
        spku[c] = (spku[c] * np.exp(rng.normal(0, 0.02, len(spku)))).round(1)
    kol = {'pm10': 'pm10', 'pm25': 'pm25', 'so2': 'so2', 'co': 'co', 'o3': 'o3', 'no2': 'no2', 'hc': 'hc'}
    isp = ispu_stasiun(spku, kolom=kol)
    out = pd.concat([spku[['pm10', 'pm25', 'so2', 'co', 'o3', 'no2', 'hc']], isp], axis=1)
    out.insert(0, 'waktu', spku.index.strftime('%Y-%m-%d %H:%M'))
    out.insert(1, 'id_stasiun', 'KDR_NGRONGGO')
    out.insert(2, 'nama_stasiun', 'KOTA KEDIRI NGRONGGO')
    if spku_asli is not None:
        out = spku_asli
    out.to_csv(K('05_spku_ngronggo_ispu_jam.csv'), index=False)

    print('6/7 pengguna, sesi (lari/bersepeda/jalan kaki), kandidat rute, jejak')
    peng = ss.buat_pengguna(G, ruas, rng)
    peng.to_csv(K('09_profil_pengguna.csv'), index=False)
    latar_pm = atm.matriks_lokasi(latar_g, 'pm2_5', len(waktu_jam)).mean(axis=1)
    base_pm = base[0] * rs
    sesi, kand, jejak = ss.simulasi_sesi(G, ruas, geom_xy, peng, waktu_jam, cuaca_reg, latar_pm, base_pm, ev, rng,
                                         n_sesi=a.jumlah_sesi, to_lonlat=gd.to_lonlat, pred_pm25=pm25)
    sesi.to_csv(K('10_sesi_olahraga.csv'), index=False)
    jejak.to_csv(K('11_jejak_aktivitas_5detik.csv.gz'), index=False, compression='gzip')
    kand.to_csv(K('12_kandidat_rute_peringkat.csv'), index=False)

    print('7/7 metadata')
    meta = {'judul': 'Dataset simulasi AtrackFit - seluruh Kota Kediri dan Kabupaten Kediri',
            'status': 'DATA SIMULASI berformat keluaran sensor; bukan hasil pengukuran lapangan',
            'periode': [str(waktu_jam[0]), str(waktu_jam[-1])], 'zona_waktu': 'WIB (Asia/Jakarta, UTC+7)', 'seed': a.seed,
            'wilayah': {'desa_kelurahan': len(desa), 'kecamatan': int(len({(d['props']['kabupaten_kota'], d['props']['kecamatan']) for d in desa})),
                        'desa_kelurahan_berjalan_di_graf': int(ruas.groupby(['desa_kelurahan', 'kecamatan']).ngroups),
                        'koridor_uji_lapangan': gd.KORIDOR_UJI},
            'data_acuan': {
                'iqair': ('rekaman API IQAir asli' if a.iqair else 'simulasi berskema API IQAir AirVisual v2 (/v2/city), polling tiap jam')
                         + '; PM2.5 latar dan cuaca (tp, hu, pr, ws, wd, ic) untuk ' + str(len(lokasi)) + ' kota IQAir',
                'ispu': ('ISPU SPKU Ngronggo asli' if a.ispu else 'simulasi berskema ISPU KLHK stasiun SPKU Kota Kediri Ngronggo')
                        + '; acuan darat untuk kalibrasi A1 dan kisaran gas latar (CO, NO2, O3, SO2)',
                'kota_iqair': lokasi['city'].tolist(),
                'catatan': 'IQAir untuk Kediri berasal dari model berbasis satelit; elevasi lokasi perkiraan kasar dari jarak ke G. Kelud dan G. Wilis (bukan DEM)'},
            'graf': info, 'jumlah_ruas': int(len(ruas)),
            'panjang_jalan_km': {k: round(float(v) / 1000, 1) for k, v in ruas.groupby('kabupaten_kota')['panjang_m'].sum().items()},
            'jumlah_perangkat': int(len(nodes)),
            'perangkat_per_interval_s': {int(k): int(v) for k, v in nodes['interval_kirim_s'].value_counts().items()},
            'baris_telemetri': int(len(eksp)), 'kejadian': ev['jenis'].value_counts().to_dict(), 'jumlah_kejadian': int(len(ev)),
            'ispu_indikatif_ruas_jam_pct': {k: round(float(v) * 100, 2) for k, v in dist_ispu.items()},
            'pm25_ruas_rerata': round(float(pm25.mean()), 2),
            'jumlah_pengguna': int(len(peng)), 'jumlah_sesi': int(len(sesi)),
            'sesi_per_olahraga': sesi['jenis_olahraga'].value_counts().to_dict(),
            'sesi_selesai_sama_dengan_mulai': int(sesi['selesai_sama_dengan_mulai'].sum()),
            'sesi_per_wilayah_mulai': sesi['kecamatan_mulai'].map(lambda k: 'Kota Kediri' if k in ('Kota', 'Mojoroto', 'Pesantren') else 'Kabupaten Kediri').value_counts().to_dict(),
            'jumlah_kandidat': int(len(kand)), 'jumlah_titik_jejak': int(len(jejak)),
            'sumber': {'jalan_kota': 'Layer JaringanJalan Kota Kediri (RBI; Kepgub Jatim; Kepmen PUPR 367/2023; Kepmen Hub 296/2020), '
                                     'github.com/nafishaalmaswibowo21/WebGIS-Service-Area-Halte-Bus-di-Kota-Kediri',
                       'jalan_kabupaten': 'OpenStreetMap (ODbL): ekstrak PBF extract.bbbike.org bbox 111.75,-8.05,112.45,-7.55 '
                                          '(6 Desember 2026), diolah siapkan_osm_pbf.py',
                       'batas_desa': 'github.com/aaronsanger/idn-geojson (GADM 4.1 & cahyadsn/wilayah_boundaries)',
                       'sungai': 'github.com/dheaawp/PETA-PERSEBARAN-WISATA-DAN-UMKM-KABUPATEN-KEDIRI (layer Sungai)',
                       'ispu': 'Permen LHK P.14/MENLHK/SETJEN/KUM.1/7/2020; data stasiun dari ispu.menlhk.go.id (KLHK)',
                       'iqair': 'IQAir AirVisual API v2 (api.airvisual.com/v2/city); AQI US titik potong revisi 2024'}}
    json.dump(meta, open(K('metadata.json'), 'w'), indent=2, ensure_ascii=False)
    print(json.dumps(meta, indent=2, ensure_ascii=False))


if __name__ == '__main__':
    main()
