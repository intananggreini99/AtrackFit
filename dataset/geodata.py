"""Graf ruas jalan seluruh Kota Kediri dan Kabupaten Kediri beserta fitur statis per ruas.

Jalan Kota Kediri dari RBI (layer JaringanJalan); jalan Kabupaten Kediri dari OpenStreetMap (jaringan utama lengkap,
jalan kecil sebagian; desa Titik, Puhsarang, dan Karangpakis lebih rinci). Koridor uji lapangan yang rapat sensor tetap
Sidomulyo - Bulu - Mojoroto - Semampir - Balowerti.
"""
import json
import math
import numpy as np
import networkx as nx
from scipy.spatial import cKDTree
from shapely.geometry import shape, Point, LineString, mapping
from shapely.ops import linemerge
from shapely.strtree import STRtree

KORIDOR_UJI = ['Sidomulyo', 'Bulu', 'Mojoroto', 'Semampir', 'Balowerti']

LAT0, LON0 = -7.8200, 112.0050           # titik acuan proyeksi lokal (pusat Kota Kediri)
KX = 111320.0 * math.cos(math.radians(LAT0))
KY = 110574.0

# Bobot emisi lalu lintas per kelas jalan (kenaikan PM2.5 tepi jalan, ug/m3, saat jam sibuk)
BOBOT_KELAS = {
    'Jalan Arteri Primer': 15.0, 'Jalan Arteri Sekunder': 14.0,
    'Jalan Kolektor Primer': 10.0, 'Jalan Kolektor Sekunder': 8.0,
    'Jalan Lokal Primer': 3.5, 'Jalan Lokal Sekunder': 3.0,
    'Jalan Lingkungan Primer': 1.0, 'Jalan Lingkungan Sekunder': 1.0,
    'Jalan Setapak': 0.3,
}
KELAS_SINGKAT = {
    'Jalan Arteri Primer': 'arteri', 'Jalan Arteri Sekunder': 'arteri',
    'Jalan Kolektor Primer': 'kolektor_primer', 'Jalan Kolektor Sekunder': 'kolektor_sekunder',
    'Jalan Lokal Primer': 'lokal', 'Jalan Lokal Sekunder': 'lokal',
    'Jalan Lingkungan Primer': 'lingkungan', 'Jalan Lingkungan Sekunder': 'lingkungan',
    'Jalan Setapak': 'setapak',
}
KELAS_BESAR = ('arteri', 'kolektor_primer', 'kolektor_sekunder')


def to_xy(lon, lat):
    return (np.asarray(lon) - LON0) * KX, (np.asarray(lat) - LAT0) * KY


def to_lonlat(x, y):
    return np.asarray(x) / KX + LON0, np.asarray(y) / KY + LAT0


def _proj_line(coords):
    xs, ys = to_xy([c[0] for c in coords], [c[1] for c in coords])
    return LineString(list(zip(xs, ys)))


def load_desa(path):
    out = []
    for f in json.load(open(path))['features']:
        out.append({'geom': shape(f['geometry']).buffer(0), 'props': f['properties']})
    return out


def _sumber(p):
    s = str(p.get('sumber_data'))
    if 'OpenStreetMap' in s:
        return 'OpenStreetMap'
    return 'RBI Kota Kediri'


def build_wilayah(jalan_paths, desa_path, snap_m=6.0, sambung_m=120.0):
    desa = load_desa(desa_path)
    feats = [f for p in jalan_paths for f in json.load(open(p))['features']]
    G = nx.Graph()
    node_index = {}

    def node_id(x, y):
        key = (round(x / snap_m), round(y / snap_m))
        if key not in node_index:
            node_index[key] = f'n{len(node_index):05d}'
            lon, lat = to_lonlat(x, y)
            G.add_node(node_index[key], x=float(x), y=float(y), lon=float(lon), lat=float(lat))
        return node_index[key]

    seg = {}
    nomor = 0
    for f in feats:
        p = f['properties']
        if p.get('kelas_rbi') not in BOBOT_KELAS:
            continue
        geom = shape(f['geometry'])
        merged = linemerge(geom) if geom.geom_type == 'MultiLineString' else geom
        parts = list(merged.geoms) if merged.geom_type == 'MultiLineString' else [merged]
        for part in parts:
            pl = _proj_line(list(part.coords))
            if pl.length < 0.5:
                continue
            (x1, y1), (x2, y2) = pl.coords[0], pl.coords[-1]
            u, v = node_id(x1, y1), node_id(x2, y2)
            if u == v:
                continue
            mid = part.interpolate(0.5, normalized=True)
            nama = p.get('nama_jalan')
            if nama in ('Unnamed road', 'Unnamed Road', 'unnamed road'):
                nama = ''
            row = {
                'segment_id': f's{nomor:05d}', 'u': u, 'v': v,
                'nama_jalan': nama if nama not in (None, 'None') else '',
                'kelas_rbi': p['kelas_rbi'], 'kelas': KELAS_SINGKAT[p['kelas_rbi']],
                'panjang_m': round(pl.length, 1), 'mid_lon': mid.x, 'mid_lat': mid.y,
                'sumber_geometri': _sumber(p), '_geom_ll': list(part.coords), '_geom_xy': pl,
            }
            if G.has_edge(u, v):
                lama = G[u][v]['segment_id']
                if seg[lama]['panjang_m'] <= row['panjang_m']:
                    continue
                del seg[lama]
            G.add_edge(u, v, segment_id=row['segment_id'], panjang_m=row['panjang_m'])
            seg[row['segment_id']] = row
            nomor += 1

    # sambungkan komponen terpisah (batas RBI-OSM, potongan OSM) ke komponen utama bila celahnya <= sambung_m
    n_sambung = 0
    while True:
        comps = sorted(nx.connected_components(G), key=len, reverse=True)
        utama = list(comps[0])
        xy_u = np.array([(G.nodes[n]['x'], G.nodes[n]['y']) for n in utama])
        tree = cKDTree(xy_u)
        baru = 0
        for comp in comps[1:]:
            if len(comp) < 3:
                continue
            cn = list(comp)
            xy_c = np.array([(G.nodes[n]['x'], G.nodes[n]['y']) for n in cn])
            d, k = tree.query(xy_c)
            j = int(d.argmin())
            if d[j] > sambung_m:
                continue
            a, b = cn[j], utama[int(k[j])]
            xa, ya, xb, yb = G.nodes[a]['x'], G.nodes[a]['y'], G.nodes[b]['x'], G.nodes[b]['y']
            pl = LineString([(xa, ya), (xb, yb)])
            la, lb = to_lonlat([xa, xb], [ya, yb])
            mid = pl.interpolate(0.5, normalized=True); mlon, mlat = to_lonlat(mid.x, mid.y)
            sid = f's{nomor:05d}'; nomor += 1
            row = {'segment_id': sid, 'u': a, 'v': b, 'nama_jalan': '', 'kelas_rbi': 'Jalan Lingkungan Sekunder',
                   'kelas': 'lingkungan', 'panjang_m': round(max(pl.length, 1.0), 1), 'mid_lon': float(mlon), 'mid_lat': float(mlat),
                   'sumber_geometri': 'penghubung otomatis', '_geom_ll': [(float(la[0]), float(lb[0])), (float(la[1]), float(lb[1]))],
                   '_geom_xy': pl}
            G.add_edge(a, b, segment_id=sid, panjang_m=row['panjang_m'])
            seg[sid] = row
            baru += 1
        n_sambung += baru
        if baru == 0:
            break
    comps = sorted(nx.connected_components(G), key=len, reverse=True)
    lcc = comps[0]
    info = {'jumlah_komponen_awal': len(comps), 'penghubung_otomatis': n_sambung, 'node_total': G.number_of_nodes(),
            'node_lcc': len(lcc), 'ruas_total': len(seg)}
    G = G.subgraph(lcc).copy()
    rows = [r for r in seg.values() if r['u'] in lcc and r['v'] in lcc]
    info['ruas_lcc_sebelum_dipecah'] = len(rows)
    rows = _pecah_panjang(G, rows, maks_m=300.0)
    info['ruas_lcc'] = len(rows)

    # desa/kelurahan, kecamatan, kabupaten/kota per ruas (titik tengah)
    geoms = [d['geom'] for d in desa]
    tree = STRtree(geoms)
    for r in rows:
        pt = Point(r['mid_lon'], r['mid_lat'])
        idx = [i for i in tree.query(pt) if geoms[i].contains(pt)]
        i = idx[0] if idx else min(tree.query(pt.buffer(0.02)), key=lambda i: geoms[i].distance(pt), default=None)
        if i is None:
            i = min(range(len(geoms)), key=lambda i: geoms[i].distance(pt))
        pr = desa[i]['props']
        r['desa_kelurahan'] = pr['nama']; r['kecamatan'] = pr['kecamatan']; r['kabupaten_kota'] = pr['kabupaten_kota']
        r['koridor_uji'] = pr['nama'] in KORIDOR_UJI and pr['kecamatan'] in ('Semen', 'Mojoroto', 'Kota')
    _static_features(rows)
    return G, rows, desa, info


def _pecah_panjang(G, rows, maks_m=300.0):
    """Ruas lebih dari maks_m dipecah menjadi potongan sama panjang agar resolusi polusi dan pengalihan rute cukup halus."""
    out = []
    for r in rows:
        pl = r['_geom_xy']
        n = int(math.ceil(pl.length / maks_m))
        if n <= 1:
            out.append(r)
            continue
        G.remove_edge(r['u'], r['v'])
        ll = LineString(r['_geom_ll'])
        titik = [r['u']]
        for k in range(1, n):
            p = pl.interpolate(k / n, normalized=True)
            nid = f"{r['segment_id'].replace('s', 'm')}_{k}"
            lon, lat = to_lonlat(p.x, p.y)
            G.add_node(nid, x=float(p.x), y=float(p.y), lon=float(lon), lat=float(lat))
            titik.append(nid)
        titik.append(r['v'])
        for k in range(n):
            a, b = k / n, (k + 1) / n
            sub_xy = _potong(pl, a, b)
            sub_ll = _potong(ll, a, b)
            mid = sub_ll.interpolate(0.5, normalized=True)
            q = dict(r)
            q.update({'segment_id': f"{r['segment_id']}_{k + 1}", 'u': titik[k], 'v': titik[k + 1],
                      'panjang_m': round(sub_xy.length, 1), 'mid_lon': mid.x, 'mid_lat': mid.y,
                      '_geom_ll': list(sub_ll.coords), '_geom_xy': sub_xy})
            G.add_edge(q['u'], q['v'], segment_id=q['segment_id'], panjang_m=q['panjang_m'])
            out.append(q)
    return out


def _potong(line, a, b):
    from shapely.ops import substring
    return substring(line, a, b, normalized=True)


def _static_features(rows):
    mx, my = to_xy(np.array([r['mid_lon'] for r in rows]), np.array([r['mid_lat'] for r in rows]))
    w = np.array([BOBOT_KELAS.get(r['kelas_rbi'], 1.0) for r in rows])
    L = np.array([r['panjang_m'] for r in rows])
    besar = np.array([r['kelas'] in KELAS_BESAR for r in rows])
    tree_all = cKDTree(np.c_[mx, my])
    tree_b = cKDTree(np.c_[mx[besar], my[besar]])
    idx_b = np.where(besar)[0]
    dh = [i for i, r in enumerate(rows) if 'Dhoho' in r['nama_jalan']]
    cx, cy = (mx[dh].mean(), my[dh].mean()) if dh else to_xy(112.0145, -7.8160)
    d_b, _ = tree_b.query(np.c_[mx, my], k=2)
    for i, r in enumerate(rows):
        r['jarak_ke_jalan_besar_m'] = 0.0 if besar[i] else round(float(d_b[i, 0]), 1)
        near = tree_all.query_ball_point((mx[i], my[i]), 300.0)
        r['kepadatan_jalan_km_per_km2'] = round(float(L[near].sum() / 1000.0 / (math.pi * 0.3 ** 2)), 2)
        nb = [j for j in tree_b.query_ball_point((mx[i], my[i]), 150.0) if idx_b[j] != i]
        jj = idx_b[nb]
        dd = np.hypot(mx[jj] - mx[i], my[jj] - my[i])
        r['indeks_lalin'] = round(float(w[i] + 0.5 * np.sum(w[jj] * np.exp(-dd / 40.0))), 3)
        r['jarak_ke_pusat_kota_m'] = round(float(math.hypot(mx[i] - cx, my[i] - cy)), 1)
    kp = np.array([r['kepadatan_jalan_km_per_km2'] for r in rows])
    kp_n = np.clip(kp / np.percentile(kp, 98), 0, 1)
    for i, r in enumerate(rows):
        # faktor urban: 1.00 (perdesaan) - 1.28 (pusat kota padat); kota lebih padat jalan daripada desa
        r['faktor_urban'] = round(float(1.0 + 0.28 * kp_n[i]), 3)


KOLOM_RUAS = ['segment_id', 'u', 'v', 'nama_jalan', 'jalan_induk', 'nomor_jalan', 'gang', 'kelas', 'kelas_rbi', 'panjang_m', 'mid_lat', 'mid_lon',
              'desa_kelurahan', 'kecamatan', 'kabupaten_kota', 'koridor_uji', 'jarak_ke_jalan_besar_m',
              'kepadatan_jalan_km_per_km2', 'indeks_lalin', 'faktor_urban', 'jarak_ke_pusat_kota_m', 'sumber_geometri']


def write_outputs(G, rows, desa, kec_path, out_dir):
    import pandas as pd
    nodes = pd.DataFrame([{'node_id': n, 'lat': round(d['lat'], 7), 'lon': round(d['lon'], 7),
                           'derajat': G.degree(n)} for n, d in G.nodes(data=True)])
    nodes.to_csv(f'{out_dir}/02_graf_node.csv', index=False)
    from nama_jalan import tambah_kolom, KOLOM_BARU
    df = pd.DataFrame([{c: r[c] for c in KOLOM_RUAS if c not in KOLOM_BARU} for r in rows])
    urai = tambah_kolom(df)   # jalan induk, nomor jalan, gang dari nama jalan
    for c in KOLOM_BARU:
        df[c] = urai[c]
        for r, val in zip(rows, urai[c]):
            r[c] = val
    df = df[KOLOM_RUAS]
    df['mid_lat'] = df['mid_lat'].round(7)
    df['mid_lon'] = df['mid_lon'].round(7)
    df.to_csv(f'{out_dir}/02_ruas_jalan.csv', index=False)
    gj = {'type': 'FeatureCollection', 'name': 'ruas_jalan_kediri', 'features': [
        {'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': [[round(c[0], 6), round(c[1], 6)] for c in r['_geom_ll']]},
         'properties': {c: r[c] for c in KOLOM_RUAS if c not in ('mid_lat', 'mid_lon')}} for r in rows]}
    json.dump(gj, open(f'{out_dir}/02_ruas_jalan.geojson', 'w'))
    ada = df.groupby(['desa_kelurahan', 'kecamatan']).size().to_dict()
    wil = {'type': 'FeatureCollection', 'name': 'wilayah_studi_kediri', 'features': [
        {'type': 'Feature', 'geometry': mapping(d['geom'].simplify(0.00005)),
         'properties': {**d['props'], 'koridor_uji': d['props']['nama'] in KORIDOR_UJI and d['props']['kecamatan'] in ('Semen', 'Mojoroto', 'Kota'),
                        'jumlah_ruas': int(ada.get((d['props']['nama'], d['props']['kecamatan']), 0))}} for d in desa]}
    json.dump(wil, open(f'{out_dir}/01_wilayah_studi.geojson', 'w'))
    kec = json.load(open(kec_path))
    for f in kec['features']:
        f['geometry'] = mapping(shape(f['geometry']).simplify(0.0001))
    json.dump(kec, open(f'{out_dir}/01_batas_kecamatan.geojson', 'w'))
    return df, nodes
