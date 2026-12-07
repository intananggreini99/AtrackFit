"""Medan polusi kontinu untuk simulator rute (A5, deep reinforcement learning), uji pengalihan, dan ekspor label.

Memakai medan PM2.5 dan NO2 per ruas per jam (kebenaran_simulasi/medan_polusi_ruas_jam.npz) yang diinterpolasi
linear, lalu mengganti rata-rata kejadian per jam dengan kejadian yang dihitung TEPAT pada waktu yang diminta,
sehingga lonjakan dalam hitungan menit (P3) ikut terasa oleh agen.

    from simulator_medan import MedanPolusi
    mp = MedanPolusi('data', 'kebenaran_simulasi')
    pm = mp.pm25(['s00012', 's00013'], '2026-09-14T06:42:30')   # ug/m3
    ispu = mp.ispu_indikatif(['s00012'], '2026-09-14T06:42:30')
    mp.ekspor_csv('medan_minggu1.csv.gz', '2026-09-01', '2026-09-08')   # label per ruas per jam ke CSV
"""
import numpy as np
import pandas as pd
import geodata as gd
import atmosfer as atm
from ispu import hitung_ispu


class MedanPolusi:
    def __init__(self, folder='data', kebenaran='kebenaran_simulasi'):
        self.ruas = pd.read_csv(f'{folder}/02_ruas_jalan.csv')
        z = np.load(f'{kebenaran}/medan_polusi_ruas_jam.npz')
        self.segment_id = z['segment_id']
        self.idx = {s: i for i, s in enumerate(self.segment_id)}
        self.waktu_jam = pd.DatetimeIndex(pd.to_datetime(z['waktu']))
        self.jam_pm25 = z['pm25_x10'].astype(np.float32) / 10.0
        self.jam_no2 = z['no2_x10'].astype(np.float32) / 10.0
        self.cuaca = pd.read_csv(f'{kebenaran}/cuaca_acuan_kota.csv')
        self.ev = pd.read_csv(f'{kebenaran}/kejadian_polusi.csv', parse_dates=['mulai', 'selesai'])
        r = self.ruas.set_index('segment_id').loc[self.segment_id]
        self.x, self.y = gd.to_xy(r['mid_lon'].values, r['mid_lat'].values)
        evh, _, _ = atm.rata_kejadian_per_jam(self.ev, self.x, self.y, self.waktu_jam, self.cuaca)
        self.dasar = np.clip(self.jam_pm25 - evh, 0, None)       # medan tanpa kejadian
        self.cidx = atm.siapkan_indeks_cuaca(self.waktu_jam, self.cuaca)
        self.t0 = self.waktu_jam[0]

    def pm25(self, segment_ids, waktu):
        t = pd.Timestamp(waktu)
        j = np.array([self.idx[s] for s in segment_ids])
        f = (t - self.t0).total_seconds() / 3600.0
        h = int(np.clip(np.floor(f), 0, len(self.waktu_jam) - 2))
        r = f - h
        nilai = self.dasar[h, j] * (1 - r) + self.dasar[h + 1, j] * r
        aktif = self.ev[(self.ev['mulai'] <= t) & (self.ev['selesai'] > t)]
        if len(aktif):
            a, _, _ = atm.kontribusi_kejadian(aktif, self.x[j], self.y[j], t, self.cidx)
            nilai = nilai + a
        return nilai

    def ispu_indikatif(self, segment_ids, waktu):
        return hitung_ispu('pm25', self.pm25(segment_ids, waktu))

    def ekspor_csv(self, path, mulai, selesai, segment_ids=None):
        """Tulis label per ruas per jam (pm25, no2, ispu_pm25_indikatif) untuk rentang waktu ke CSV."""
        m = (self.waktu_jam >= pd.Timestamp(mulai)) & (self.waktu_jam < pd.Timestamp(selesai))
        cols = np.arange(len(self.segment_id)) if segment_ids is None else np.array([self.idx[s] for s in segment_ids])
        pm, no2 = self.jam_pm25[m][:, cols], self.jam_no2[m][:, cols]
        w = self.waktu_jam[m]
        df = pd.DataFrame({'waktu': np.repeat(w.strftime('%Y-%m-%dT%H:%M'), len(cols)),
                           'segment_id': np.tile(self.segment_id[cols], len(w)),
                           'pm25': pm.ravel().round(1), 'no2': no2.ravel().round(1)})
        df['ispu_pm25_indikatif'] = hitung_ispu('pm25', df['pm25'].values).astype(int)
        df.to_csv(path, index=False)
        return len(df)
