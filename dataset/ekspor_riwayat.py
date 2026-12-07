"""Ekspor riwayat aktivitas satu pengguna untuk prototipe aplikasi (riwayat.json untuk aplikasi; dipanggil pipeline Airflow).

    python ekspor_riwayat.py --pengguna U31 --sebelum 2026-10-24T16:30

Sumber: data/10_sesi_olahraga.csv (ringkasan sesi) dan data/11_jejak_aktivitas_5detik.csv.gz (jejak 5 detik).
Per sesi disimpan ringkasan, urutan indeks ruas yang dilewati (sama dengan urutan baris 02_ruas_jalan.csv, yaitu indeks
ruas di aplikasi/data.json), kategori ISPU indikatif tertinggi per ruas saat dilewati, dan split per kilometer.
Hanya sesi yang dimulai sebelum --sebelum (tanggal dan jam demo di aplikasi) yang diekspor.
"""
import argparse
import heapq
import json
import os
import numpy as np
import pandas as pd

D = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')


def kat(v):
    return 0 if v <= 50 else 1 if v <= 100 else 2 if v <= 200 else 3 if v <= 300 else 4


def jarak_m(lat, lon):
    la, lo = np.radians(lat), np.radians(lon)
    d = 2 * 6371000 * np.arcsin(np.sqrt(np.sin(np.diff(la) / 2) ** 2 + np.cos(la[:-1]) * np.cos(la[1:]) * np.sin(np.diff(lo) / 2) ** 2))
    return np.concatenate([[0], np.cumsum(d)])


def sambung(ruas, kats, n0, U, V, L, adj):
    """Isi celah: ruas pendek yang terlewat di antara dua sampel 5 detik diisi jalur terpendek pada graf."""
    if not ruas:
        return ruas, kats
    a = ruas[0]
    cur = n0 if n0 in (U[a], V[a]) else (V[a] if len(ruas) > 1 and V[a] not in (U[ruas[1]], V[ruas[1]]) else U[a])
    out, ok = [], []
    for s, k in zip(ruas, kats):
        if cur not in (U[s], V[s]):
            dist, prev = {cur: 0.0}, {}
            h = [(0.0, cur)]
            tujuan = {U[s], V[s]}
            hit = None
            while h:
                d, n = heapq.heappop(h)
                if d > dist[n]:
                    continue
                if n in tujuan:
                    hit = n
                    break
                if d > 3000:
                    break
                for e, o in adj[n]:
                    nd = d + L[e]
                    if nd < dist.get(o, 1e18):
                        dist[o] = nd
                        prev[o] = (n, e)
                        heapq.heappush(h, (nd, o))
            if hit is None:
                return None, None
            jalur = []
            n = hit
            while n != cur:
                n, e = prev[n]
                jalur.append(e)
            for e in reversed(jalur):
                out.append(e)
                ok.append(k)
            cur = hit
        out.append(s)
        ok.append(k)
        cur = V[s] if cur == U[s] else U[s]
    return out, ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pengguna', default='U31')
    ap.add_argument('--sebelum', default='2026-10-24T16:30')
    ap.add_argument('--keluar', default=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'riwayat.json'))
    a = ap.parse_args()

    sesi = pd.read_csv(f'{D}/10_sesi_olahraga.csv')
    sesi = sesi[(sesi.user_id == a.pengguna) & (sesi.mulai < a.sebelum)].sort_values('mulai')
    prof = pd.read_csv(f'{D}/09_profil_pengguna.csv').set_index('user_id').loc[a.pengguna]
    rj = pd.read_csv(f'{D}/02_ruas_jalan.csv', usecols=['segment_id', 'u', 'v', 'panjang_m'])
    sid = {s: i for i, s in enumerate(rj['segment_id'])}
    nid = {n: i for i, n in enumerate(pd.read_csv(f'{D}/02_graf_node.csv', usecols=['node_id'])['node_id'])}
    U, V, L = [nid[x] for x in rj.u], [nid[x] for x in rj.v], rj.panjang_m.tolist()
    adj = {}
    for e, (u, v) in enumerate(zip(U, V)):
        adj.setdefault(u, []).append((e, v))
        adj.setdefault(v, []).append((e, u))
    celah = 0

    jejak = pd.concat(c[c.user_id == a.pengguna] for c in pd.read_csv(f'{D}/11_jejak_aktivitas_5detik.csv.gz', chunksize=200_000))
    out = []
    for _, s in sesi.iterrows():
        j = jejak[jejak.session_id == s.session_id].sort_values('detik')
        # urutan ruas: ruas berurutan yang sama digabung; kategori = ISPU indikatif tertinggi selama di ruas itu
        blok = (j.segment_id != j.segment_id.shift()).cumsum()
        g = j.groupby(blok, sort=True).agg(seg=('segment_id', 'first'), ispu=('ispu_pm25_indikatif', 'max'))
        ruas0 = [sid[x] for x in g.seg]
        ruas, kats = sambung(ruas0, [kat(v) for v in g.ispu], nid[s.node_mulai], U, V, L, adj)
        if ruas is None:
            raise SystemExit(f'jejak {s.session_id} tidak tersambung pada graf')
        celah += len(ruas) - len(ruas0)
        # split per km
        cum = jarak_m(j.lat.values, j.lon.values)
        skala = s.jarak_m / cum[-1] if cum[-1] > 0 else 1.0
        cum = cum * skala
        km = np.floor(cum / 1000).astype(int)
        split = []
        for k in range(km.max() + 1):
            m = km == k
            if m.sum() < 2 and k == km.max():
                continue
            d0 = k * 1000
            d1 = min((k + 1) * 1000, cum[-1])
            if d1 - d0 < 50:
                continue
            t = (j.detik.values[m].max() - j.detik.values[m].min() + 5) / 60
            split.append([round(t, 2), int(round(j.hr_bpm.values[m].mean())), round(float(j.pm25_ugm3.values[m].mean()), 1), int(round(d1 - d0))])
        out.append({
            'id': s.session_id, 'mulai': s.mulai, 'jenis': s.jenis_olahraga,
            'jarak': round(float(s.jarak_m)), 'durasi': round(float(s.durasi_menit), 1),
            'hr': round(float(s.hr_rerata)), 'hr_maks': int(j.hr_bpm.max()), 'pm25': round(float(s.pm25_rerata), 1),
            'dosis': round(float(s.dosis_total_ug), 1), 'dosis_pilih': round(float(s.dosis_prediksi_rute_dipilih_ug), 1),
            'dosis_terpendek': round(float(s.dosis_prediksi_rute_terpendek_ug), 1), 'atas': round(float(s.menit_di_atas_ambang), 1),
            'rating': int(s.rating_kenyamanan), 'kec': s.kecamatan_mulai, 'kandidat': int(s.jumlah_kandidat),
            'target': None if pd.isna(s.target_jarak_m) else round(float(s.target_jarak_m)),
            'n0': nid[s.node_mulai], 'n1': nid[s.node_selesai], 'ruas': ruas, 'kat': kats, 'split': split,
        })
    meta = {'pengguna': a.pengguna, 'sebelum': a.sebelum, 'jumlah_sesi': len(out),
            'profil': {'usia': int(prof.usia), 'jenis_kelamin': prof.jenis_kelamin, 'kelompok_risiko': prof.kelompok_risiko,
                       'olahraga_utama': prof.olahraga_utama, 'kecamatan_rumah': prof.kecamatan_rumah},
            'sumber': ['data/10_sesi_olahraga.csv', 'data/11_jejak_aktivitas_5detik.csv.gz']}
    with open(a.keluar, 'w') as f:
        json.dump({'meta': meta, 'sesi': out}, f, ensure_ascii=False, separators=(',', ':'))
    print('tersimpan', a.keluar, round(os.path.getsize(a.keluar) / 1024), 'KB |', len(out), 'sesi', a.pengguna,
          '|', sesi.mulai.min(), '–', sesi.mulai.max(), '|', celah, 'ruas pengisi celah')


if __name__ == '__main__':
    main()
