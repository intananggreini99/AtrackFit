"""Tahap 2b: kalibrasi A1 sensor murah (PMS5003, MiCS-6814) terhadap SPKU Ngronggo.

Node ATF-KDR-00 dipasang berdampingan dengan stasiun SPKU. Rata-rata per jam bacaan mentah (minimal 45 bacaan per jam)
dipasangkan dengan konsentrasi SPKU jam yang sama, lalu regresi linear dengan kelembapan:
    PM2.5_ref = a * PM2.5_mentah + b * RH + c          (koreksi kelembapan ala Barkjohn dkk.)
    NO2_ref   = a * NO2_mentah(ug/m3) + b * RH + c
Evaluasi: 70% jam pertama untuk latih, 30% terakhir untuk uji (urut waktu, tanpa kebocoran), lalu model akhir dilatih
pada semua jam. Koefisien disimpan di tabel kalibrasi dan dipakai praproses berikutnya.
"""
from datetime import timedelta

import numpy as np

from . import db, konfig
from .konfig import log
from .praproses import PPB_KE_UGM3
from .waktu import sekarang, wib


def _r2(y, p):
    return float(1 - ((y - p) ** 2).sum() / max(1e-9, ((y - y.mean()) ** 2).sum()))


def kalibrasi(akhir=None, hari=14):
    akhir = wib(akhir) if akhir else sekarang()
    awal = akhir - timedelta(days=hari)
    sql = """
      SELECT date_trunc('hour', t.ts) AS jam, avg(t.pm2_5) AS pm_mentah, avg(t.rh_pct) AS rh, avg(t.no2_ppb) AS no2_mentah, count(*) AS n
      FROM telemetri t
      WHERE t.device_id = %s AND t.ts >= %s AND t.ts < %s AND t.pm2_5 BETWEEN 0 AND 1000 AND t.rh_pct BETWEEN 0 AND 100
      GROUP BY 1 HAVING count(*) >= 45"""
    hasil = {}
    with db.konek() as c:
        h = db.baca(sql, (konfig.PERANGKAT_KOLOKASI, awal, akhir), conn=c)
        ref = db.baca("SELECT waktu AS jam, pm25, no2 FROM ispu_spku_jam WHERE id_stasiun = %s AND waktu >= %s AND waktu < %s",
                      (konfig.STASIUN_SPKU, awal, akhir), conn=c)
        d = h.merge(ref, on='jam').dropna(subset=['pm_mentah', 'rh', 'pm25']).sort_values('jam')
        if len(d) < 48:
            log.warning('Kalibrasi dilewati: baru %s jam berpasangan (perlu 48)', len(d))
            db.catat_status('kalibrasi', {'status': 'dilewati', 'jam_berpasangan': len(d)}, conn=c)
            return {'status': 'dilewati', 'jam_berpasangan': len(d)}
        d['no2_ugm3'] = d['no2_mentah'] * PPB_KE_UGM3
        nl = int(len(d) * 0.7)
        for param, xk, yk in (('pm25', 'pm_mentah', 'pm25'), ('no2', 'no2_ugm3', 'no2')):
            dd = d.dropna(subset=[xk, yk])
            if len(dd) < 48:
                continue
            nl = int(len(dd) * 0.7)
            X = np.c_[dd[xk], dd['rh'], np.ones(len(dd))].astype(float)
            y = dd[yk].to_numpy(float)
            k_latih = np.linalg.lstsq(X[:nl], y[:nl], rcond=None)[0]
            p_latih, p_uji = X[:nl] @ k_latih, X[nl:] @ k_latih
            k = np.linalg.lstsq(X, y, rcond=None)[0]
            r = {'parameter': param, 'device_id': konfig.PERANGKAT_KOLOKASI, 'koef': [round(float(v), 5) for v in k],
                 'fitur': [xk, 'rh', 'konstanta'], 'n': int(len(dd)),
                 'rmse_mentah': float(np.sqrt(((X[nl:, 0] - y[nl:]) ** 2).mean())),
                 'rmse_latih': float(np.sqrt(((p_latih - y[:nl]) ** 2).mean())),
                 'rmse_uji': float(np.sqrt(((p_uji - y[nl:]) ** 2).mean())),
                 'r2_uji': _r2(y[nl:], p_uji), 'awal': dd['jam'].min(), 'akhir': dd['jam'].max()}
            db.jalankan("""INSERT INTO kalibrasi (parameter, device_id, koef, fitur, n, rmse_mentah, rmse_latih, rmse_uji, r2_uji, awal, akhir)
                           VALUES (%(parameter)s, %(device_id)s, %(koef)s, %(fitur)s, %(n)s, %(rmse_mentah)s, %(rmse_latih)s,
                                   %(rmse_uji)s, %(r2_uji)s, %(awal)s, %(akhir)s)""", r, conn=c)
            hasil[param] = {k2: (round(v, 3) if isinstance(v, float) else v) for k2, v in r.items() if k2 not in ('awal', 'akhir', 'fitur')}
        db.catat_status('kalibrasi', {'status': 'ok', **hasil}, conn=c)
    log.info('kalibrasi: %s', hasil)
    return hasil
