"""Tahap 3: analisis A2, estimasi PM2.5 dan NO2 di setiap ruas jalan per jam, lalu ISPU indikatif.

Model regresi guna lahan (LUR) aditif dengan koreksi residual, dilatih ulang tiap jam dari sensor terkalibrasi:
  latar b(x)   = IDW PM2.5 IQAir 11 kota pada jam itu
  PM2.5(x)     = b(x) * (b0 + b1*urban_baku + b2*elevasi_km) + b3*indeks_lalin + e(x)
  e(x)         = residual sensor disebar dengan kernel Gauss (sigma 600 m) dan penyusut, untuk sumber lokal yang tidak terlapor
Koefisien diselesaikan dengan ridge ke koefisien jam sebelumnya (stabil saat sensor sedikit).
NO2: latar = NO2 SPKU x 0,75 dengan struktur yang sama.
Koreksi jaringan: unit sensor murah berbeda penguatannya, sehingga kalibrasi A1 dari satu node kolokasi tidak berlaku
sama untuk semua. Tiap jam model dilatih pada sensor selain node kolokasi lalu diprediksi di lokasi kolokasi; rasio
bacaan node kolokasi (terkalibrasi ke SPKU) terhadap prediksi itu, dimedian 72 jam, menjadi faktor k yang dikalikan
ke semua sensor jaringan sebelum model akhir dilatih.
Kontribusi kejadian yang dilaporkan dikeluarkan dari bacaan sensor sebelum model dilatih; aplikasi menambahkannya lagi
dengan rumus sebaran yang sama, sehingga tidak dihitung dua kali.

Mode simulasi: hasil dibandingkan dengan medan benar dataset (evaluasi_estimasi), bersama dua pembanding:
latar IQAir saja dan IDW sensor saja.
"""
import json
from datetime import timedelta

import numpy as np
import pandas as pd

from . import db, geo, konfig, sumber
from .konfig import log
from .waktu import jam_bulat, ke_sim

SIGMA = 600.0        # m, jangkauan koreksi residual di sekitar sensor
W0 = 0.6             # bobot penyusut: koreksi di titik sensor paling besar ~60%, menjauh -> 0
LAMBDA = 1.0         # kekuatan ridge ke koefisien jam sebelumnya
_RUAS = {}


def ruas(conn):
    """Fitur statis semua ruas (disimpan di memori proses)."""
    n = db.baca('SELECT count(*) AS n, max(idx) AS m FROM ruas', conn=conn).iloc[0]
    kunci = (int(n['n']), int(n['m'] or -1))
    if _RUAS.get('kunci') != kunci:
        r = db.baca('SELECT idx, mid_lon, mid_lat, indeks_lalin, faktor_urban, kecamatan, kabupaten_kota FROM ruas ORDER BY idx', conn=conn)
        x, y = geo.ke_xy(r['mid_lon'], r['mid_lat'])
        _RUAS.update(kunci=kunci, r=r, x=x, y=y, X=fitur(r['indeks_lalin'], r['faktor_urban'], r['mid_lon'], r['mid_lat']))
    return _RUAS


def fitur(lalin, urban, lon, lat):
    """[indeks lalu lintas, faktor urban baku, elevasi km] per titik."""
    return np.c_[np.asarray(lalin, float), (np.asarray(urban, float) - 1.13) / 0.054, geo.elevasi(lon, lat) / 1000.0]


def desain(b, F):
    """Matriks desain model aditif: b, b*urban, b*elevasi, indeks lalu lintas."""
    return np.c_[b, b * F[:, 1], b * F[:, 2], F[:, 0]]


def _ridge(X, y, prior, lam=LAMBDA):
    A = X.T @ X + lam * np.eye(X.shape[1])
    return np.linalg.solve(A, X.T @ y + lam * prior)


def _sebar(xs, ys, e, x, y):
    """Sebaran residual sensor ke ruas: rata-rata berbobot Gauss dengan penyusut W0."""
    out = np.zeros(len(x))
    wsum = np.full(len(x), W0)
    for xi, yi, ei in zip(xs, ys, e):
        d2 = (x - xi) ** 2 + (y - yi) ** 2
        dekat = d2 < (4 * SIGMA) ** 2
        w = np.exp(-d2[dekat] / (2 * SIGMA ** 2))
        out[dekat] += w * ei
        wsum[dekat] += w
    return out / wsum


def faktor_jaringan(c, jam, nama, Xs, y, is_ref, prior, jendela=72):
    """Faktor koreksi jaringan terhadap node kolokasi, median 72 jam (lihat docstring modul)."""
    k_jam = None
    if is_ref.any() and (~is_ref).sum() >= 5 and not np.isnan(y[is_ref]).all():
        ok = ~is_ref & ~np.isnan(y)
        b = _ridge(Xs[ok], y[ok], prior)
        pred = float((Xs[is_ref] @ b)[0])
        if pred > 0:
            k_jam = float(np.clip(y[is_ref][0] / pred, 0.4, 2.5))
    lalu = db.baca(f"""SELECT (info->>'k_{nama}_jam')::float AS k FROM model_estimasi
                       WHERE waktu < %s AND waktu >= %s AND info ? 'k_{nama}_jam'""", (jam, jam - timedelta(hours=jendela)), conn=c)['k'].dropna().tolist()
    semua = lalu + ([k_jam] if k_jam else [])
    k = float(np.exp(np.median(np.log(semua)))) if semua else 1.0
    return k, k_jam


def masukan_jam(c, jam):
    """Data satu jam dari database: sensor terkalibrasi, IQAir, SPKU, kejadian, dan koefisien jam sebelumnya."""
    sen = db.baca("""SELECT s.device_id, avg(s.pm25_kal) AS pm25, avg(s.no2_kal) AS no2, count(*) AS n, p.lon, p.lat, p.ruas_idx
                     FROM sensor_10menit s JOIN perangkat p USING (device_id)
                     WHERE s.waktu >= %s AND s.waktu < %s AND s.pm25_kal IS NOT NULL
                     GROUP BY s.device_id, p.lon, p.lat, p.ruas_idx HAVING count(*) >= 3""", (jam, jam + timedelta(hours=1)), conn=c)
    iq = db.baca("""SELECT DISTINCT ON (k.kota) k.kota, l.lon, l.lat, k.p2_conc, k.ws, k.wd FROM iqair_kota_jam k JOIN iqair_lokasi l USING (kota)
                    WHERE k.waktu <= %s AND k.waktu > %s AND k.p2_conc IS NOT NULL ORDER BY k.kota, k.waktu DESC""",
                 (jam, jam - timedelta(hours=3)), conn=c)
    sp = db.baca("""SELECT pm25, no2 FROM ispu_spku_jam WHERE id_stasiun = %s AND waktu <= %s AND waktu > %s ORDER BY waktu DESC LIMIT 1""",
                 (konfig.STASIUN_SPKU, jam, jam - timedelta(hours=3)), conn=c)
    kej = db.baca("""SELECT * FROM kejadian WHERE mulai < %s AND selesai > %s""", (jam + timedelta(hours=1), jam), conn=c)
    for k in ('mulai', 'selesai'):
        if len(kej):
            kej[k] = pd.to_datetime(kej[k], utc=True).dt.tz_convert('Asia/Jakarta')
    prev = db.baca("""SELECT beta, gamma FROM model_estimasi WHERE waktu < %s AND waktu >= %s ORDER BY waktu DESC LIMIT 1""",
                   (jam, jam - timedelta(hours=6)), conn=c)
    return sen, iq, sp, kej, prev


def estimasi(jam):
    jam = jam_bulat(jam)
    with db.konek() as c:
        R = ruas(c)
        sen, iq, sp, kej, prev = masukan_jam(c, jam)
        if len(iq) < 3 or len(sen) < 5:
            log.warning('Estimasi %s dilewati: IQAir %s kota, sensor %s', jam, len(iq), len(sen))
            db.catat_status('estimasi', {'jam': jam, 'status': 'dilewati', 'iqair': len(iq), 'sensor': len(sen)}, conn=c)
            return {'status': 'dilewati'}
        ix, iy = geo.ke_xy(iq['lon'], iq['lat'])
        b_ruas = geo.idw(ix, iy, iq['p2_conc'].astype(float), R['x'], R['y'])
        kd = iq[iq['kota'] == 'Kediri']
        angin = (float(kd['ws'].iloc[0]) * 3.6, float(kd['wd'].iloc[0])) if len(kd) and pd.notna(kd['ws'].iloc[0]) else None

        # fitur sensor: ruas tempat sensor terpasang (atau ruas terdekat), elevasi di titik sensor
        sx, sy = geo.ke_xy(sen['lon'], sen['lat'])
        ri = sen['ruas_idx'].astype('Int64')
        dekat = [int(np.argmin((R['x'] - a) ** 2 + (R['y'] - b) ** 2)) if pd.isna(i) else int(i) for a, b, i in zip(sx, sy, ri)]
        rr = R['r'].iloc[dekat]
        Xs = fitur(rr['indeks_lalin'].values, rr['faktor_urban'].values, sen['lon'].values, sen['lat'].values)
        b_s = geo.idw(ix, iy, iq['p2_conc'].astype(float), sx, sy)
        e_pm, e_no2, _ = geo.sebaran_kejadian(kej, sx, sy, jam, angin)
        y = np.maximum(1.0, sen['pm25'].to_numpy(float) - e_pm)
        is_ref = (sen['device_id'] == konfig.PERANGKAT_KOLOKASI).to_numpy()

        # PM2.5: LUR aditif + koreksi residual
        prior_b = np.array(prev['beta'].iloc[0], float) if len(prev) and prev['beta'].iloc[0] is not None and len(prev['beta'].iloc[0]) == 4 else np.array([1.1, 0.05, -0.15, 0.5])
        Xs_pm = desain(b_s, Xs)
        k_pm, k_pm_jam = faktor_jaringan(c, jam, 'pm25', Xs_pm, y, is_ref, prior_b)
        y = np.where(is_ref, y, y * k_pm)
        beta = _ridge(Xs_pm, y, prior_b)
        lur_s = np.maximum(0.3 * b_s, Xs_pm @ beta)
        e_s = y - lur_s
        pm25 = np.maximum(0.3 * b_ruas, desain(b_ruas, R['X']) @ beta + _sebar(sx, sy, e_s, R['x'], R['y']))

        # NO2: latar SPKU + struktur yang sama, koreksi residual aditif
        yn = sen['no2'].to_numpy(float) - e_no2
        okn = ~np.isnan(yn)
        bg = float(sp['no2'].iloc[0]) * 0.75 if len(sp) and pd.notna(sp['no2'].iloc[0]) else float(np.nanmedian(yn) * 0.6)
        bgs = np.full(len(sen), bg)
        prior_g = np.array(prev['gamma'].iloc[0], float) if len(prev) and prev['gamma'].iloc[0] is not None and len(prev['gamma'].iloc[0]) == 4 else np.array([1.1, 0.05, 0.0, 1.0])
        Xs_no = desain(bgs, Xs)
        k_no2, k_no2_jam = faktor_jaringan(c, jam, 'no2', Xs_no, yn, is_ref, prior_g)
        yn = np.where(is_ref, yn, yn * k_no2)
        gamma = _ridge(Xs_no[okn], yn[okn], prior_g) if okn.sum() >= 5 else prior_g
        no2_s = np.maximum(0.3 * bg, Xs_no @ gamma)
        en = np.where(okn, yn - no2_s, 0.0)
        no2 = np.maximum(0.3 * bg, desain(np.full(len(R['x']), bg), R['X']) @ gamma + _sebar(sx, sy, en, R['x'], R['y']))

        isp = np.maximum(geo.ispu('pm25', pm25), geo.ispu('no2', no2)).astype(int)
        out = pd.DataFrame({'waktu': jam, 'ruas_idx': R['r']['idx'].values, 'pm25': np.round(pm25, 1), 'no2': np.round(no2, 1), 'ispu': isp})
        db.salin(c, 'estimasi_ruas_jam', out, ['waktu', 'ruas_idx'])
        info = {'k_pm25': round(k_pm, 4), 'k_pm25_jam': k_pm_jam, 'k_no2': round(k_no2, 4), 'k_no2_jam': k_no2_jam, 'n_sensor': int(len(sen)), 'n_iqair': int(len(iq)), 'latar_no2': round(bg, 1), 'kejadian': int(len(kej)),
                'rmse_sensor_sebelum_koreksi': round(float(np.sqrt((e_s ** 2).mean())), 2), 'beta': [round(float(v), 3) for v in beta],
                'pm25_rerata': round(float(pm25.mean()), 2), 'ispu_maks': int(isp.max())}
        db.jalankan("""INSERT INTO model_estimasi (waktu, beta, gamma, n_sensor, info) VALUES (%s, %s, %s, %s, %s)
                       ON CONFLICT (waktu) DO UPDATE SET beta = EXCLUDED.beta, gamma = EXCLUDED.gamma, n_sensor = EXCLUDED.n_sensor, info = EXCLUDED.info""",
                    (jam, [float(v) for v in beta], [float(v) for v in gamma], int(len(sen)), json.dumps(info)), conn=c)
        if konfig.mode() == 'simulasi':
            info['evaluasi'] = evaluasi(c, jam, R, pm25, no2, b_ruas, sx, sy, sen['pm25'].to_numpy(float), kej, angin)
        db.catat_status('estimasi', {'jam': jam, 'status': 'ok', **info}, conn=c)
    log.info('estimasi %s: %s', jam, info)
    return info


def _metrik(est, benar):
    d = est - benar
    return {'n': int(len(d)), 'rmse': float(np.sqrt((d ** 2).mean())), 'mae': float(np.abs(d).mean()), 'bias': float(d.mean()),
            'r2': float(1 - (d ** 2).sum() / max(1e-9, ((benar - benar.mean()) ** 2).sum()))}


def evaluasi(c, jam, R, pm25, no2, b_ruas, sx, sy, y_sensor, kej, angin):
    """Bandingkan dengan medan benar dataset pada jam yang sama (setelah pergeseran waktu simulasi)."""
    waktu, P, N = sumber.kebenaran()
    t = ke_sim(jam)
    if t not in waktu:
        return None
    i = waktu.get_loc(t)
    benar_pm, benar_no2 = P[i].astype(float) / 10, N[i].astype(float) / 10
    e_pm, e_no2, _ = geo.sebaran_kejadian(kej, R['x'], R['y'], jam, angin)    # aplikasi menambahkan kejadian dengan cara sama
    hasil = {}
    for metode, est, est_no2 in (('lur_residual', pm25 + e_pm, no2 + e_no2), ('latar_iqair', b_ruas + e_pm, None),
                                 ('idw_sensor', geo.idw(sx, sy, y_sensor, R['x'], R['y']), None)):
        m = _metrik(est, benar_pm)
        m['rmse_no2'] = float(np.sqrt(((est_no2 - benar_no2) ** 2).mean())) if est_no2 is not None else None
        hasil[metode] = {k: round(v, 3) if isinstance(v, float) else v for k, v in m.items()}
    df = pd.DataFrame([{'waktu': jam, 'metode': k, **v} for k, v in hasil.items()])[['waktu', 'metode', 'n', 'rmse', 'mae', 'r2', 'bias', 'rmse_no2']]
    db.salin(c, 'evaluasi_estimasi', df, ['waktu', 'metode'])
    return hasil
