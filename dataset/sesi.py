"""Pengguna, sesi olahraga, kandidat rute (data latih peringkat LightGBM), dan jejak aktivitas 5 detik. SINTETIS."""
import math
from itertools import islice
import numpy as np
import pandas as pd
import networkx as nx
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import dijkstra
from ispu import hitung_ispu
from atmosfer import kontribusi_kejadian, siapkan_indeks_cuaca

AMBANG_PENGALIHAN = {'umum': 101, 'rentan': 51}   # ISPU indikatif (A9)

# Profil tiap jenis olahraga: kecepatan (km/jam), intensitas (fraksi cadangan HR), jarak putaran & A->B (m)
OLAHRAGA = {
    'lari':       dict(v=(7.7, 11.3), intens=(0.65, 0.85), putaran=(3000, 8000), ab=(2000, 5000)),
    'bersepeda':  dict(v=(14.0, 22.0), intens=(0.55, 0.80), putaran=(8000, 16000), ab=(4000, 9000)),
    'jalan_kaki': dict(v=(4.5, 6.2), intens=(0.40, 0.60), putaran=(2000, 4000), ab=(1500, 3500)),
}


def ventilasi_menit(hr, jk):
    """Zuurbier dkk. (2009): ln VE = 1.03 + 0.021 HR (pria); 0.57 + 0.023 HR (wanita). L/menit."""
    hr = np.asarray(hr, dtype=float)
    return np.where(np.asarray(jk) == 'L', np.exp(1.03 + 0.021 * hr), np.exp(0.57 + 0.023 * hr))


def buat_pengguna(G, ruas, rng, n=60):
    """Pengguna tersebar di seluruh Kediri: +-55% berumah di Kota Kediri, sisanya di Kabupaten Kediri."""
    kecil = ruas['kelas'].isin(['lingkungan', 'lokal'])
    node_kota = sorted({*ruas.loc[kecil & (ruas['kabupaten_kota'] == 'Kota Kediri'), 'u']})
    node_kab = sorted({*ruas.loc[ruas['kabupaten_kota'] == 'Kabupaten Kediri', 'u']})
    node_koridor = sorted({*ruas.loc[ruas['koridor_uji'], 'u']})
    rows = []
    for i in range(n):
        rentan = i < round(n * 0.27)
        kondisi = rng.choice(['asma', 'penyakit_jantung', 'usia_lanjut']) if rentan else 'tidak_ada'
        usia = int(rng.integers(60, 70)) if kondisi == 'usia_lanjut' else int(rng.integers(18, 56))
        jk = 'L' if rng.random() < 0.55 else 'P'
        p_jenis = [0.25, 0.25, 0.50] if rentan else [0.45, 0.33, 0.22]
        jenis = str(rng.choice(['lari', 'bersepeda', 'jalan_kaki'], p=p_jenis))
        vmin, vmax = OLAHRAGA[jenis]['v']
        kec = rng.uniform(vmin, vmax) * (0.92 if rentan else 1.0)
        r = rng.random()
        rumah = rng.choice(node_koridor) if r < 0.15 else (rng.choice(node_kota) if r < 0.55 else rng.choice(node_kab))
        rows.append({'user_id': f'U{i + 1:02d}', 'usia': usia, 'jenis_kelamin': jk,
                     'kelompok_risiko': 'rentan' if rentan else 'umum', 'kondisi': kondisi,
                     'hr_istirahat': int(rng.integers(54, 76)), 'hr_maks': int(round(208 - 0.7 * usia)),
                     'olahraga_utama': jenis, 'kecepatan_dasar_kmj': round(float(kec), 1),
                     'node_rumah': rumah,
                     'kecamatan_rumah': ruas.loc[ruas['u'] == rumah, 'kecamatan'].iloc[0],
                     'preferensi_paparan_laten': round(float(rng.uniform(0.6, 0.9) if rentan else rng.uniform(0.25, 0.7)), 2),
                     'ambang_pengalihan_ispu': AMBANG_PENGALIHAN['rentan' if rentan else 'umum']})
    return pd.DataFrame(rows)


class GrafCepat:
    """Jalur terpendek berbobot vektor per ruas dengan scipy.sparse.csgraph (graf jalan lengkap: puluhan ribu ruas)."""
    def __init__(self, G, sid_idx):
        self.nodes = list(G.nodes)
        self.nid = {n: i for i, n in enumerate(self.nodes)}
        e = [(self.nid[a], self.nid[b], sid_idx[d['segment_id']], d['segment_id']) for a, b, d in G.edges(data=True)]
        self.eu = np.array([x[0] for x in e]); self.ev = np.array([x[1] for x in e])
        self.ei = np.array([x[2] for x in e]); self.es = np.array([x[3] for x in e])
        self.n = len(self.nodes)
        self.rows = np.concatenate([self.eu, self.ev]); self.cols = np.concatenate([self.ev, self.eu])

    def _m(self, w):
        w = np.maximum(np.asarray(w, dtype=float), 1e-9)
        return csr_matrix((np.concatenate([w, w]), (self.rows, self.cols)), shape=(self.n, self.n))

    def jalur(self, a, b, w):
        ia, ib = self.nid[a], self.nid[b]
        _, pred = dijkstra(self._m(w), directed=True, indices=ia, return_predecessors=True)
        p = [ib]
        while p[-1] != ia:
            q = pred[p[-1]]
            if q < 0:
                raise nx.NetworkXNoPath(f'{a} -> {b}')
            p.append(q)
        return [self.nodes[i] for i in reversed(p)]

    def jarak(self, a, cutoff, w):
        d = dijkstra(self._m(w), directed=True, indices=self.nid[a], limit=cutoff)
        ok = np.where(np.isfinite(d))[0]
        return {self.nodes[i]: float(d[i]) for i in ok}


def _jalur_ke_edges(G, path):
    return [G[a][b]['segment_id'] for a, b in zip(path[:-1], path[1:])]


def _fitur_kandidat(G, path, sid_idx, C, D, L, besar, deg):
    edges = _jalur_ke_edges(G, path)
    idx = [sid_idx[s] for s in edges]
    pj = float(L[idx].sum())
    return {
        'edges': edges, 'panjang_m': round(pj, 1), 'dosis_prediksi_ug': round(float(D[idx].sum()), 2),
        'pm25_rerata': round(float((C[idx] * L[idx]).sum() / pj), 2),
        'ispu_maks_indikatif': int(hitung_ispu('pm25', C[idx].max())),
        'porsi_jalan_besar': round(float(L[idx][besar[idx]].sum() / pj), 3),
        'jumlah_persimpangan': int(sum(1 for n in path[1:-1] if deg[n] >= 3)),
    }


def _jaccard(a, b):
    a, b = set(a), set(b)
    return len(a & b) / max(1, len(a | b))


def kandidat_rute(G, mulai, sama, target_m, tujuan, sid_idx, C, D, L, besar, deg, rng, R=None):
    """Kandidat rute satu perencana: titik selesai = titik mulai (target jarak) atau titik selesai lain."""
    R = R or GrafCepat(G, sid_idx)
    Lref, Dref = L.mean(), max(D.mean(), 1e-6)
    Le, De = L[R.ei], D[R.ei]
    bobot = lambda al: al * Le / Lref + (1 - al) * De / Dref
    out = []
    if not sama:
        for al in (1.0, 0.6, 0.3, 0.1, 0.03):
            out.append((al, R.jalur(mulai, tujuan, bobot(al))))
        sp = np.isin(R.es, _jalur_ke_edges(G, out[0][1]))
        for fak in (3.0, 6.0):   # alternatif lewat jalan lain: ruas rute terpendek diberi penalti
            out.append((1.0, R.jalur(mulai, tujuan, Le * np.where(sp, fak, 1.0))))
    else:
        dist = R.jarak(mulai, 0.55 * target_m, Le)
        cand = [n for n, dd in dist.items() if 0.38 * target_m <= dd <= 0.52 * target_m]
        if not cand:
            return []
        x0, y0 = G.nodes[mulai]['x'], G.nodes[mulai]['y']
        kuadran = {}
        for n in rng.permutation(cand):
            q = int(((math.degrees(math.atan2(G.nodes[n]['y'] - y0, G.nodes[n]['x'] - x0)) + 360) % 360) // 90)
            kuadran.setdefault(q, n)
        for q, tb in kuadran.items():
            for al in (1.0, 0.3, 0.05):
                pergi = R.jalur(mulai, tb, bobot(al))
                dipakai = np.isin(R.es, _jalur_ke_edges(G, pergi))
                pulang = R.jalur(tb, mulai, bobot(al) * np.where(dipakai, 4.0, 1.0))
                p = pergi + pulang[1:]
                pj = sum(L[sid_idx[s]] for s in _jalur_ke_edges(G, p))
                if abs(pj - target_m) / target_m <= 0.2:
                    out.append((al, p))
    hasil = []
    for al, p in out:
        f = _fitur_kandidat(G, p, sid_idx, C, D, L, besar, deg)
        if any(_jaccard(f['edges'], h['edges']) > 0.85 for h in hasil):
            continue
        f['alpha_pembangkit'] = al
        f['path'] = p
        hasil.append(f)
    return hasil


def _polyline_jalur(G, path, geom_xy):
    xs, ys, sids = [], [], []
    for a, b in zip(path[:-1], path[1:]):
        sid = G[a][b]['segment_id']
        cs = list(geom_xy[sid].coords)
        ax, ay = G.nodes[a]['x'], G.nodes[a]['y']
        if (cs[0][0] - ax) ** 2 + (cs[0][1] - ay) ** 2 > (cs[-1][0] - ax) ** 2 + (cs[-1][1] - ay) ** 2:
            cs = cs[::-1]
        for k, (x, y) in enumerate(cs):
            if xs and k == 0:
                continue
            xs.append(x); ys.append(y); sids.append(sid)
    xs, ys = np.array(xs), np.array(ys)
    s = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(ys)))])
    return xs, ys, s, sids


def simulasi_sesi(G, ruas, geom_xy, pengguna, waktu_jam, cuaca, latar_pm25, base_pm25, ev, rng, n_sesi=400,
                  to_lonlat=None, pred_pm25=None):
    """pred_pm25: peta PM2.5 per jam x ruas yang dilihat aplikasi saat membuat kandidat (termasuk kejadian aktif)."""
    pred_pm25 = base_pm25 if pred_pm25 is None else pred_pm25
    sid_idx = {s: i for i, s in enumerate(ruas['segment_id'])}
    for a, b, d in G.edges(data=True):
        d['idx'] = sid_idx[d['segment_id']]
    R = GrafCepat(G, sid_idx)
    simpul = list(G.nodes)
    L = ruas['panjang_m'].values.astype(float)
    besar = ruas['kelas'].isin(['arteri', 'kolektor_primer', 'kolektor_sekunder']).values
    deg = dict(G.degree())
    cidx = siapkan_indeks_cuaca(waktu_jam, cuaca)
    tgl = waktu_jam.normalize().unique()[:-1]
    favorit = {u: set() for u in pengguna['user_id']}
    sesi_rows, kand_rows, jejak = [], [], []
    bobot = rng.uniform(0.5, 1.5, len(pengguna))
    k = 0
    percobaan = 0
    while k < n_sesi and percobaan < n_sesi * 3:
        percobaan += 1
        u = pengguna.iloc[rng.choice(len(pengguna), p=bobot / bobot.sum())]
        d = tgl[rng.integers(0, len(tgl))]
        jam = rng.uniform(5.25, 6.75) if rng.random() < 0.6 else rng.uniform(16.0, 17.75)
        t0 = (d + pd.Timedelta(hours=float(jam))).round('min')
        h0 = int(np.searchsorted(waktu_jam, t0.floor('h')))
        if cuaca['precipitation'].values[h0] > 2:      # hujan deras: batal
            continue
        mulai = u['node_rumah'] if rng.random() < 0.7 else rng.choice(simpul)
        jenis = u['olahraga_utama'] if rng.random() < 0.8 else str(rng.choice(list(OLAHRAGA)))
        P = OLAHRAGA[jenis]
        sama = rng.random() < 0.45      # titik selesai sama dengan titik mulai -> target jarak
        tujuan, target = None, None
        if sama:
            target = float(rng.uniform(*P['putaran']))
        else:
            dist = R.jarak(mulai, P['ab'][1], L[R.ei])
            cand = [n for n, dd in dist.items() if dd >= P['ab'][0]]
            if not cand:
                continue
            tujuan = rng.choice(cand)
        intens = rng.uniform(*P['intens'])
        hr_rencana = u['hr_istirahat'] + intens * (u['hr_maks'] - u['hr_istirahat'])
        ve = float(ventilasi_menit(hr_rencana, u['jenis_kelamin']))
        kec_dasar = u['kecepatan_dasar_kmj'] if jenis == u['olahraga_utama'] else rng.uniform(*P['v'])
        v = kec_dasar / 3.6                                           # m/s
        C = pred_pm25[h0]                                             # peta yang dilihat aplikasi saat mulai
        D = C * ve / 1000.0 * (L / v / 60.0)
        cands = kandidat_rute(G, mulai, sama, target, tujuan, sid_idx, C, D, L, besar, deg, rng, R)
        if len(cands) < 2:
            continue
        sid = f'S{k + 1:04d}'
        amb = u['ambang_pengalihan_ispu']
        pj = np.array([c['panjang_m'] for c in cands]); ds = np.array([c['dosis_prediksi_ug'] for c in cands])
        zl = (pj - pj.mean()) / (pj.std() + 1e-9); zd = (ds - ds.mean()) / (ds.std() + 1e-9)
        a_sys = 0.3 if u['kelompok_risiko'] == 'rentan' else 0.5
        biaya_sistem = a_sys * pj / pj.mean() + (1 - a_sys) * ds / ds.mean()
        tampil = set(np.argsort(biaya_sistem)[:3])
        Lsp = min(pj)
        util = []
        for i, c in enumerate(cands):
            c['kemiripan_favorit'] = round(_jaccard(c['edges'], favorit[u['user_id']]), 3) if favorit[u['user_id']] else 0.0
            a_u = u['preferensi_paparan_laten']
            ut = (-a_u * zd[i] - (1 - a_u) * zl[i] - 0.6 * max(0, c['ispu_maks_indikatif'] - amb) / 50
                  - 0.25 * c['porsi_jalan_besar'] + 0.5 * c['kemiripan_favorit'] + rng.gumbel(0, 0.35))
            util.append(ut if i in tampil else -np.inf)
        pilih = int(np.argmax(util))
        rating = int(np.clip(round(3.6 - 0.7 * zd[pilih] - 0.6 * (cands[pilih]['ispu_maks_indikatif'] >= amb)
                                   + rng.normal(0, 0.6)), 1, 5))
        ispu_latar = int(hitung_ispu('pm25', latar_pm25[h0]))
        for i, c in enumerate(cands):
            lab = (3 if rating >= 4 else 2) if i == pilih else (1 if i in tampil else 0)
            kand_rows.append({
                'session_id': sid, 'kandidat_id': f'{sid}_K{i + 1}', 'user_id': u['user_id'], 'jenis_olahraga': jenis,
                'selesai_sama_dengan_mulai': sama,
                'alpha_pembangkit': c['alpha_pembangkit'], 'panjang_m': c['panjang_m'],
                'tambahan_jarak_pct': round(100 * (c['panjang_m'] - Lsp) / Lsp, 1),
                'selisih_target_pct': round(100 * (c['panjang_m'] - target) / target, 1) if target else 0.0,
                'dosis_prediksi_ug': c['dosis_prediksi_ug'], 'pm25_rerata': c['pm25_rerata'],
                'ispu_maks_indikatif': c['ispu_maks_indikatif'], 'porsi_jalan_besar': c['porsi_jalan_besar'],
                'jumlah_persimpangan': c['jumlah_persimpangan'], 'kemiripan_favorit': c['kemiripan_favorit'],
                'kelompok_risiko': u['kelompok_risiko'], 'jam_mulai': round(jam, 2), 'hari_dalam_minggu': int(t0.dayofweek),
                'intensitas_rencana': round(intens, 2), 'ispu_latar_indikatif': ispu_latar,
                'ditampilkan': i in tampil, 'dipilih': i == pilih, 'label_relevansi': lab,
                'urutan_ruas': ' '.join(c['edges'])})
        ch = cands[pilih]
        favorit[u['user_id']] |= set(ch['edges'])
        # ---- jejak 5 detik
        xs, ys, s, sids = _polyline_jalur(G, ch['path'], geom_xy)
        total = s[-1]
        tt = [0.0]; pos = [0.0]
        while pos[-1] < total:
            kel = 1 + 0.08 * math.sin(pos[-1] / 400.0) + 0.03 * (tt[-1] / 1800.0)
            pos.append(pos[-1] + 5 * v / kel); tt.append(tt[-1] + 5)
        pos = np.clip(np.array(pos), 0, total); tt = np.array(tt)
        px, py = np.interp(pos, s, xs), np.interp(pos, s, ys)
        seg_at = np.array(sids)[np.clip(np.searchsorted(s, pos, side='right') - 1, 0, len(sids) - 1)]
        waktu = t0 + pd.to_timedelta(tt, unit='s')
        jf = (waktu - waktu_jam[0]).total_seconds().values / 3600.0
        cols = np.array([sid_idx[q] for q in seg_at])
        hj = np.clip(np.floor(jf).astype(int), 0, len(waktu_jam) - 2)
        fr = jf - hj
        pm = base_pm25[hj, cols] * (1 - fr) + base_pm25[hj + 1, cols] * fr
        ev_s = ev[(ev['mulai'] < waktu[-1]) & (ev['selesai'] > waktu[0])]
        if len(ev_s):
            for j in range(len(tt)):
                a, _, _ = kontribusi_kejadian(ev_s, px[j:j + 1], py[j:j + 1], waktu[j], cidx)
                pm[j] += a[0]
        pm = pm * np.exp(rng.normal(0, 0.03, len(pm)))
        hr = (u['hr_istirahat'] + (hr_rencana - u['hr_istirahat']) * (1 - np.exp(-tt / 90.0))
              + 3 * np.sin(tt / 300.0) + 0.04 * np.clip(pm - 35, 0, None) + rng.normal(0, 2, len(tt)))
        ve_t = ventilasi_menit(hr, u['jenis_kelamin'])
        dosis = np.cumsum(pm * ve_t / 1000.0 * (5 / 60.0))
        isp = hitung_ispu('pm25', pm)
        lon, lat = to_lonlat(px, py)
        kec_t = np.r_[v, np.diff(pos) / 5.0] * 3.6
        jejak.append(pd.DataFrame({
            'session_id': sid, 'user_id': u['user_id'], 'waktu': waktu.strftime('%Y-%m-%dT%H:%M:%S'),
            'detik': tt.astype(int), 'lat': np.round(lat, 6), 'lon': np.round(lon, 6), 'segment_id': seg_at,
            'jenis_olahraga': jenis, 'hr_bpm': np.round(hr).astype(int), 'kecepatan_kmj': np.round(kec_t, 1),
            'pace_menit_per_km': np.round(np.clip(60.0 / np.maximum(kec_t, 0.5), 1.5, 30), 2),
            've_l_per_menit': np.round(ve_t, 1), 'pm25_ugm3': np.round(pm, 1),
            'ispu_pm25_indikatif': isp.astype(int), 'melewati_ambang': isp >= amb,
            'dosis_kumulatif_ug': np.round(dosis, 2)}))
        i_sp = int(np.argmin(pj))
        sesi_rows.append({
            'session_id': sid, 'user_id': u['user_id'], 'mulai': t0.strftime('%Y-%m-%dT%H:%M'),
            'jenis_olahraga': jenis, 'node_mulai': mulai, 'node_selesai': tujuan if tujuan else mulai,
            'selesai_sama_dengan_mulai': sama, 'target_jarak_m': round(target, 0) if target else None,
            'kecamatan_mulai': ruas.loc[ruas['u'] == mulai, 'kecamatan'].iloc[0] if (ruas['u'] == mulai).any() else
            ruas.loc[ruas['v'] == mulai, 'kecamatan'].iloc[0], 'jumlah_kandidat': len(cands),
            'jarak_m': round(float(total), 1), 'durasi_menit': round(tt[-1] / 60.0, 1),
            'hr_rerata': round(float(hr.mean()), 1), 'pm25_rerata': round(float(pm.mean()), 1),
            'dosis_total_ug': round(float(dosis[-1]), 2), 'dosis_prediksi_rute_dipilih_ug': ch['dosis_prediksi_ug'],
            'dosis_prediksi_rute_terpendek_ug': cands[i_sp]['dosis_prediksi_ug'],
            'menit_di_atas_ambang': round(float((isp >= amb).sum() * 5 / 60.0), 1),
            'rating_kenyamanan': rating})
        k += 1
    return pd.DataFrame(sesi_rows), pd.DataFrame(kand_rows), pd.concat(jejak, ignore_index=True)
