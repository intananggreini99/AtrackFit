"""Olah ekstrak OpenStreetMap berformat PBF (mis. dari extract.bbbike.org) untuk Kota dan Kabupaten Kediri.

    pip install osmium
    python siapkan_osm_pbf.py sumber/_unduhan/kediri.osm.pbf --tanggal-ekstrak 2026-12-06

Ekstrak yang dipakai: kotak 111,750 -8,050 112,450 -7,550 (BBBike, format Protocol Buffer). Semua isi OSM berlisensi ODbL:
tampilkan "© kontributor OpenStreetMap".

Keluaran:
  sumber/jalan_osm_kab_kediri.geojson   jalan Kabupaten untuk graf rute (di luar Kota; Kota tetap RBI): semua kelas yang
                                        bisa dilalui pejalan kaki dan pesepeda (trunk sampai residential, living_street,
                                        unclassified, track, path, footway, cycleway, pedestrian, steps, service jalan/gang),
                                        dipecah di persimpangan OSM. Gang buntu tanpa nama < 60 m dan service halaman/parkir
                                        tidak masuk graf, tetapi tetap digambar di peta (lapisan jalan tambahan).
  sumber/tempat_osm.geojson             tempat bernama (sekolah, masjid, gereja, kantor, toko, kesehatan, dll.)
  sumber/nomor_rumah_osm.geojson        addr:housenumber
  sumber/dusun_osm.geojson              place=hamlet/neighbourhood/isolated_dwelling (nama dusun dan lingkungan)
  peta_aplikasi/peta/<kode kecamatan>.json   lapisan tampilan per kecamatan: bangunan, guna lahan, perairan, jalan tambahan,
                                        ikon tempat tanpa nama (masjid, musala, sekolah)
  peta_aplikasi/peta/indeks.json             daftar potongan beserta bbox dan jumlah isi
  peta_aplikasi/peta/dusun.json              label dusun
  sumber/rekap_osm_desa.json            jumlah bangunan dan nama dusun per desa/kelurahan (dipakai ekspor statis pipeline Airflow)

Bangunan OSM belum merata (sebagian desa di Kras, Kandat, Tarokan, Banyakan, Pagu, Mojo belum dipetakan). Jejak bangunan
terbuka lain bisa ditambahkan, misalnya dari Overture Maps (memuat Google Open Buildings CC BY 4.0 dan Microsoft ODbL):

    pip install overturemaps
    overturemaps download --bbox=111.75,-8.05,112.45,-7.55 -f geojson --type=building -o sumber/_unduhan/bangunan_overture.geojson
    python siapkan_osm_pbf.py sumber/_unduhan/kediri_bbbike.osm.pbf --bangunan-tambahan sumber/_unduhan/bangunan_overture.geojson
"""
import argparse
import json
import os
import re
from collections import Counter, defaultdict

import osmium
from pyproj import Geod
from shapely.geometry import LineString, MultiPolygon, Point, Polygon, shape
from shapely.ops import unary_union
from shapely.prepared import prep
from shapely.strtree import STRtree

from ambil_tempat_osm import alamat, kategori
from siapkan_sumber import KELAS_OSM

GEOD = Geod(ellps='WGS84')
SERVICE_BUKAN_JALAN = {'driveway', 'parking_aisle', 'drive-through', 'emergency_access', 'parking'}
AMENITY_TEMPAT = {'school', 'kindergarten', 'college', 'university', 'townhall', 'courthouse', 'police', 'fire_station', 'post_office',
                  'hospital', 'clinic', 'doctors', 'dentist', 'pharmacy', 'place_of_worship', 'marketplace', 'bus_station', 'fuel',
                  'bank', 'library', 'community_centre', 'restaurant', 'cafe', 'fast_food', 'grave_yard'}
LEISURE_TEMPAT = {'park', 'garden', 'playground', 'pitch', 'stadium', 'sports_centre', 'swimming_pool', 'fitness_centre', 'track'}
TOURISM_TEMPAT = {'museum', 'attraction', 'viewpoint', 'theme_park', 'zoo', 'hotel', 'guest_house', 'motel'}
LAHAN = {   # kelas guna lahan untuk peta (urutan = urutan gambar)
    'pertanian': ('landuse', {'farmland', 'paddy', 'farmyard', 'greenhouse_horticulture', 'allotments'}),
    'kebun': ('landuse', {'orchard', 'plantation', 'vineyard'}),
    'hutan': ('landuse', {'forest'}),
    'semak': ('landuse', {'grass', 'meadow', 'village_green', 'recreation_ground'}),
    'permukiman': ('landuse', {'residential'}),
    'niaga': ('landuse', {'commercial', 'retail'}),
    'industri': ('landuse', {'industrial', 'quarry'}),
    'makam': ('landuse', {'cemetery'}),
}
NATURAL_LAHAN = {'wood': 'hutan', 'scrub': 'semak', 'grassland': 'semak', 'heath': 'semak', 'wetland': 'rawa',
                 'bare_rock': 'batuan', 'sand': 'batuan', 'scree': 'batuan', 'water': 'air'}
SKALA = 1e6   # koordinat potongan: bilangan bulat 1e-6 derajat (sekitar 0,11 m)


def kategori_osm(t):
    """kategori() dari ambil_tempat_osm.py, ditambah tebakan dari nama untuk tempat ibadah tanpa religion=*."""
    k = kategori(t)
    if t.get('amenity') == 'place_of_worship' and k == 'ibadah_lain':
        n = (t.get('name') or '').lower()
        if re.match(r'^(masjid|mush?all?a|musola|langgar|surau)', n) or t.get('building') == 'mosque':
            return 'masjid'
        if re.match(r'^(gereja|gkj|gki|gpdi|gkjw|hkbp)', n) or t.get('building') == 'church':
            return 'gereja'
    return k


def enkode(coords, o):
    """[x0, y0, dx1, dy1, ...] relatif terhadap titik asal potongan, dalam 1e-6 derajat."""
    out, px, py = [], None, None
    for x, y in coords:
        ix, iy = round((x - o[0]) * SKALA), round((y - o[1]) * SKALA)
        if px is None:
            out += [ix, iy]
        else:
            if ix == px and iy == py:
                continue
            out += [ix - px, iy - py]
        px, py = ix, iy
    return out


class Pengumpul(osmium.SimpleHandler):
    def __init__(self, bb):
        super().__init__()
        self.bb = bb
        self.jalan, self.air_garis, self.tempat, self.nomor, self.dusun = [], [], [], [], []
        self.bangunan, self.lahan, self.ikon = [], [], []

    def dalam(self, x, y):
        b = self.bb
        return b[0] <= x <= b[2] and b[1] <= y <= b[3]

    def node(self, n):
        t = n.tags
        if not len(t) or not n.location.valid() or not self.dalam(n.location.lon, n.location.lat):
            return
        x, y = n.location.lon, n.location.lat
        if t.get('place') in ('hamlet', 'neighbourhood', 'isolated_dwelling', 'quarter') and t.get('name'):
            self.dusun.append((t['name'], t['place'], x, y))
        self._tempat(dict(t), x, y, 'node', n.id)

    def _tempat(self, t, x, y, jenis, oid):
        cocok = (t.get('amenity') in AMENITY_TEMPAT or t.get('office') in ('government', 'administrative') or t.get('shop')
                 or t.get('leisure') in LEISURE_TEMPAT or t.get('tourism') in TOURISM_TEMPAT or t.get('historic')
                 or t.get('landuse') == 'cemetery' or t.get('waterway') == 'waterfall' or t.get('highway') == 'bus_stop'
                 or t.get('building') in ('mosque', 'school', 'church'))
        if 'addr:housenumber' in t:
            self.nomor.append((t['addr:housenumber'], t.get('addr:street', ''), x, y))
        if not cocok:
            return
        nama = t.get('name') or t.get('name:id')
        if t.get('building') in ('mosque', 'school', 'church') and not t.get('amenity'):
            t['amenity'] = {'mosque': 'place_of_worship', 'church': 'place_of_worship', 'school': 'school'}[t['building']]
            t.setdefault('religion', {'mosque': 'muslim', 'church': 'christian'}.get(t['building'], ''))
        k = kategori_osm(t)
        if nama:
            if t.get('shop') or t.get('leisure') or t.get('historic') or t.get('landuse') == 'cemetery' or t.get('highway') == 'bus_stop' or t.get('waterway'):
                pass
            self.tempat.append({'nama': nama, 'kategori': k, 'alamat': alamat(t), 'osm': f'{jenis}/{oid}', 'x': x, 'y': y})
        elif k in ('masjid', 'sekolah', 'gereja', 'ibadah_lain', 'kesehatan', 'rumah_sakit', 'kantor', 'makam', 'belanja'):
            self.ikon.append((k, x, y))

    def way(self, w):
        t = w.tags
        hw, ww = t.get('highway'), t.get('waterway')
        if not hw and ww not in ('river', 'stream', 'canal', 'drain', 'ditch'):
            if w.is_closed():   # area ditangani area(); tempat dari way tertutup diambil di sana
                return
            return
        try:
            ids = [n.ref for n in w.nodes]
            pts = [(n.lon, n.lat) for n in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(pts) < 2 or not any(self.dalam(x, y) for x, y in pts):
            return
        if hw:
            if t.get('area') == 'yes':
                return
            self.jalan.append({'id': w.id, 'hw': hw, 'service': t.get('service', ''), 'nama': t.get('name', ''), 'akses': t.get('access', ''),
                               'ids': ids, 'pts': pts})
        else:
            self.air_garis.append((ww, t.get('name', ''), pts))

    def area(self, a):
        t = a.tags
        b, lu, nt = t.get('building'), t.get('landuse'), t.get('natural')
        kel = None
        if lu:
            kel = next((k for k, (_, v) in LAHAN.items() if lu in v), None)
            if lu in ('basin', 'reservoir'):
                kel = 'air'
        if not kel and nt in NATURAL_LAHAN:
            kel = NATURAL_LAHAN[nt]
        if not kel and t.get('leisure') in ('park', 'pitch', 'garden', 'stadium'):
            kel = 'taman'
        poi = (t.get('amenity') in AMENITY_TEMPAT or t.get('shop') or t.get('leisure') in LEISURE_TEMPAT or t.get('tourism') in TOURISM_TEMPAT
               or t.get('office') in ('government', 'administrative') or t.get('historic') or b in ('mosque', 'school', 'church')
               or 'addr:housenumber' in t)
        if not (b or kel or poi):
            return
        try:
            polys = []
            for outer in a.outer_rings():
                o = [(n.lon, n.lat) for n in outer]
                holes = [[(n.lon, n.lat) for n in inner] for inner in a.inner_rings(outer)]
                polys.append((o, holes))
        except osmium.InvalidLocationError:
            return
        if not polys:
            return
        xs = [p[0] for o, _ in polys for p in o]; ys = [p[1] for o, _ in polys for p in o]
        cx, cy = sum(xs) / len(xs), sum(ys) / len(ys)
        if not self.dalam(cx, cy):
            return
        if poi:
            jenis = 'way' if a.from_way() else 'relation'
            self._tempat(dict(t), cx, cy, jenis, a.orig_id())
        if b:
            for o, _ in polys:
                self.bangunan.append(o)
        if kel:
            self.lahan.append((kel, polys, (min(xs), min(ys), max(xs), max(ys))))


def panjang(pts):
    return GEOD.line_length([p[0] for p in pts], [p[1] for p in pts])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('pbf')
    ap.add_argument('--tanggal-ekstrak', default='2026-12-06')
    ap.add_argument('--buntu-m', type=float, default=60.0, help='gang buntu tanpa nama lebih pendek dari ini tidak masuk graf')
    ap.add_argument('--keluar-aplikasi', default='peta_aplikasi/peta')
    ap.add_argument('--bangunan-tambahan', nargs='*', default=[],
                    help='GeoJSON jejak bangunan terbuka (mis. Overture Maps: Google Open Buildings, Microsoft) untuk desa yang belum '
                         'dipetakan di OSM; hanya bangunan yang tidak bertumpuk dengan bangunan OSM yang ditambahkan')
    a = ap.parse_args()
    sumber_teks = f'OpenStreetMap (ODbL), ekstrak BBBike PBF {a.tanggal_ekstrak}'

    kec = json.load(open('sumber/batas_kecamatan.geojson'))['features']
    desa = json.load(open('sumber/batas_desa_kelurahan.geojson'))['features']
    gk = [shape(f['geometry']).buffer(0) for f in kec]
    kab = unary_union([g for g, f in zip(gk, kec) if f['properties']['kabupaten_kota'] == 'Kabupaten Kediri'])
    kota = unary_union([g for g, f in zip(gk, kec) if f['properties']['kabupaten_kota'] == 'Kota Kediri'])
    semua = unary_union([kab, kota]).buffer(0.003)
    semua_p, kota_p = prep(semua), prep(kota)
    wil_osm = kab.buffer(0.003).difference(kota)
    wil_osm_p = prep(wil_osm)
    bb = semua.bounds
    tree_k = STRtree(gk)

    def kec_di(x, y):
        pt = Point(x, y)
        for i in tree_k.query(pt):
            if gk[i].contains(pt):
                return i
        c = list(tree_k.query(pt.buffer(0.01)))
        return min(c, key=lambda i: gk[i].distance(pt)) if c else None

    print('membaca PBF (dua lintasan: lokasi simpul dan poligon multipolygon)…')
    h = Pengumpul(bb)
    h.apply_file(a.pbf, locations=True)
    print(f'  jalan {len(h.jalan)}, sungai/saluran {len(h.air_garis)}, bangunan {len(h.bangunan)}, lahan {len(h.lahan)}, '
          f'tempat {len(h.tempat)}, ikon tanpa nama {len(h.ikon)}, nomor rumah {len(h.nomor)}, dusun {len(h.dusun)}')

    # ================= graf jalan Kabupaten
    pilih = [w for w in h.jalan if w['hw'] in KELAS_OSM and not (w['hw'] == 'service' and w['service'] in SERVICE_BUKAN_JALAN)
             and w['akses'] not in ('private', 'no')]
    id_pilih = {id(w) for w in pilih}
    tambahan = [w for w in h.jalan if id(w) not in id_pilih and w['hw'] not in ('motorway', 'motorway_link', 'construction', 'proposed', 'raceway')]
    pakai = Counter()
    for w in pilih:
        for r in set(w['ids']):
            pakai[r] += 1
    potong = []   # (ujung_a, ujung_b, pts, way)
    for w in pilih:
        ids, pts = w['ids'], w['pts']
        s = 0
        for i in range(1, len(ids)):
            if pakai[ids[i]] > 1 or i == len(ids) - 1:
                seg = pts[s:i + 1]
                if len(seg) >= 2:
                    potong.append([ids[s], ids[i], seg, w])
                s = i
    # hanya bagian di Kabupaten (di luar Kota); potongan yang melintasi batas Kota dipotong tepat di batas
    graf, buang = [], []
    for u, v, seg, w in potong:
        xs, ys = zip(*seg)
        mid = seg[len(seg) // 2]
        ls = LineString(seg)
        if all(wil_osm_p.contains(Point(p)) for p in (seg[0], seg[-1], mid)):
            graf.append([u, v, seg, w])
        elif ls.intersects(wil_osm):
            g = ls.intersection(wil_osm)
            for k, q in enumerate(g.geoms if hasattr(g, 'geoms') else [g]):
                if q.geom_type == 'LineString' and panjang(list(q.coords)) > 5:
                    cs = list(q.coords)
                    uu = u if cs[0] == seg[0] else f'p{u}_{k}a'
                    vv = v if cs[-1] == seg[-1] else f'p{v}_{k}b'
                    graf.append([uu, vv, cs, w])
    # pangkas gang buntu pendek tanpa nama (berulang), pindahkan ke lapisan tampilan
    while True:
        deg = Counter()
        for u, v, _, _ in graf:
            deg[u] += 1; deg[v] += 1
        sisa, lepas = [], []
        for e in graf:
            u, v, seg, w = e
            if (deg[u] == 1 or deg[v] == 1) and not w['nama'] and panjang(seg) < a.buntu_m:
                lepas.append(e)
            else:
                sisa.append(e)
        if not lepas:
            break
        buang += lepas
        graf = sisa
    # gabungkan rantai lewat simpul berderajat 2 bila kelas dan nama sama (mengurangi ruas tanpa mengubah jalur)
    deg = Counter()
    adj = defaultdict(list)
    for k, (u, v, _, _) in enumerate(graf):
        deg[u] += 1; deg[v] += 1
        adj[u].append(k); adj[v].append(k)
    kunci = lambda e: (e[3]['hw'], e[3]['nama'])
    dipakai = [False] * len(graf)
    gabung = []
    for k in range(len(graf)):
        if dipakai[k]:
            continue
        u, v, seg, w = graf[k]
        dipakai[k] = True
        rantai = list(seg)
        for ujung_awal in (False, True):   # perpanjang ke dua arah
            ujung = v if not ujung_awal else u
            while deg[ujung] == 2:
                lain = [j for j in adj[ujung] if not dipakai[j] and kunci(graf[j]) == kunci(graf[k])]
                if not lain:
                    break
                j = lain[0]; dipakai[j] = True
                uj, vj, sj, _ = graf[j]
                sj = list(sj) if uj == ujung else list(reversed(sj))
                nxt = vj if uj == ujung else uj
                if not ujung_awal:
                    rantai = rantai + sj[1:]
                else:
                    rantai = list(reversed(sj))[:-1] + rantai
                ujung = nxt
                if ujung == (u if not ujung_awal else v):
                    break
            if not ujung_awal:
                v = ujung
            else:
                u = ujung
        gabung.append((rantai, w))
    fitur = []
    for pts, w in gabung:
        fitur.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': [[round(x, 6), round(y, 6)] for x, y in pts]},
                      'properties': {'kelas_rbi': KELAS_OSM[w['hw']], 'nama_jalan': w['nama'], 'osm_highway': w['hw'], 'osm_id': str(w['id']),
                                     'sumber_data': sumber_teks}})
    lama = 'sumber/jalan_osm_kab_kediri.geojson'
    if os.path.exists(lama) and not os.path.exists('sumber/jalan_osm_kab_kediri_github.geojson'):
        os.rename(lama, 'sumber/jalan_osm_kab_kediri_github.geojson')
    json.dump({'type': 'FeatureCollection', 'name': 'jalan_osm_kab_kediri', 'features': fitur}, open(lama, 'w'))
    km = sum(panjang(f['geometry']['coordinates']) for f in fitur) / 1000
    print(f'graf Kabupaten: {len(fitur)} ruas ({len(potong)} potongan sebelum dipangkas/digabung), {km:.0f} km, bernama '
          f'{sum(1 for f in fitur if f["properties"]["nama_jalan"])}; gang buntu dipangkas {len(buang)}')
    print('  kelas', Counter(f['properties']['osm_highway'] for f in fitur).most_common(12))

    # ================= tempat, nomor rumah, dusun
    tempat = [t for t in h.tempat if semua_p.contains(Point(t['x'], t['y']))]
    seen, tf = set(), []
    for t in tempat:
        key = (t['nama'].lower(), round(t['x'], 4), round(t['y'], 4))
        if key in seen:
            continue
        seen.add(key)
        tf.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(t['x'], 6), round(t['y'], 6)]},
                   'properties': {'nama': t['nama'], 'kategori': t['kategori'], 'alamat': t['alamat'], 'sumber': 'OpenStreetMap',
                                  'sumber_url': f'https://www.openstreetmap.org/{t["osm"]}', 'osm': t['osm']}})
    json.dump({'type': 'FeatureCollection', 'features': tf}, open('sumber/tempat_osm.geojson', 'w'), ensure_ascii=False)
    print('tempat bernama', len(tf), Counter(f['properties']['kategori'] for f in tf).most_common())
    nomor = [{'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(x, 6), round(y, 6)]}, 'properties': {'nomor': n, 'jalan': j}}
             for n, j, x, y in h.nomor if semua_p.contains(Point(x, y))]
    json.dump({'type': 'FeatureCollection', 'features': nomor}, open('sumber/nomor_rumah_osm.geojson', 'w'), ensure_ascii=False)
    gd = [shape(f['geometry']).buffer(0) for f in desa]
    tree_d = STRtree(gd)
    dusun = []
    for nama, jenis, x, y in h.dusun:
        pt = Point(x, y)
        i = next((i for i in tree_d.query(pt) if gd[i].contains(pt)), None)
        if i is None:
            continue
        p = desa[i]['properties']
        if nama.strip().lower() == p['nama'].strip().lower():
            continue
        dusun.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': [round(x, 6), round(y, 6)]},
                      'properties': {'nama': nama, 'jenis': jenis, 'kode_desa': p['kode'], 'desa': p['nama'], 'kecamatan': p['kecamatan'],
                                     'kabupaten_kota': p['kabupaten_kota']}})
    json.dump({'type': 'FeatureCollection', 'features': dusun}, open('sumber/dusun_osm.geojson', 'w'), ensure_ascii=False)
    print('nomor rumah', len(nomor), '| dusun/lingkungan', len(dusun))

    # ================= potongan tampilan per kecamatan
    os.makedirs(a.keluar_aplikasi, exist_ok=True)
    pot = defaultdict(lambda: {'bangunan': [], 'lahan': defaultdict(list), 'air_garis': [], 'jalan': [], 'ikon': [], 'nama': {}, 'bb': [180, 90, -180, -90]})

    def ke(kidx, xs, ys):
        p = pot[kidx]; b = p['bb']
        b[0] = min(b[0], min(xs)); b[1] = min(b[1], min(ys)); b[2] = max(b[2], max(xs)); b[3] = max(b[3], max(ys))
        return p

    def nm(p, s):
        if s not in p['nama']:
            p['nama'][s] = len(p['nama'])
        return p['nama'][s]

    # bangunan tambahan dari sumber terbuka lain: dipakai hanya bila titik tengahnya tidak jatuh di bangunan OSM
    tambah_b, sumber_b = [], []
    if a.bangunan_tambahan:
        osm_poly = [Polygon(o) for o in h.bangunan if len(o) >= 4]
        tree_b = STRtree(osm_poly)
        for path in a.bangunan_tambahan:
            fs = json.load(open(path))['features'] if path.endswith('json') and not path.endswith('.geojsonl') else [json.loads(l) for l in open(path) if l.strip()]
            n0 = len(tambah_b)
            for f in fs:
                g = shape(f['geometry'])
                for q in (g.geoms if g.geom_type == 'MultiPolygon' else [g]):
                    if q.geom_type != 'Polygon':
                        continue
                    c = q.centroid
                    if not semua_p.contains(c) or any(osm_poly[i].contains(c) for i in tree_b.query(c)):
                        continue
                    tambah_b.append(list(q.exterior.coords))
            sumber_b.append(f'{os.path.basename(path)}: {len(tambah_b) - n0}')
        print('bangunan tambahan (tidak bertumpuk dengan OSM):', ', '.join(sumber_b))
    n_b = Counter()
    bgn_desa = Counter()
    for o in h.bangunan + tambah_b:
        cx = sum(x for x, _ in o) / len(o); cy = sum(y for _, y in o) / len(o)
        if not semua_p.contains(Point(cx, cy)):
            continue
        pt = Point(cx, cy)
        di = next((i for i in tree_d.query(pt) if gd[i].contains(pt)), None)
        if di is not None:
            bgn_desa[desa[di]['properties']['kode']] += 1
        poly = Polygon(o)
        if poly.is_valid and poly.area > 0:
            o = list(poly.simplify(4e-6, preserve_topology=True).exterior.coords)
        i = kec_di(cx, cy)
        if i is None:
            continue
        xs, ys = zip(*o)
        ke(i, xs, ys)['bangunan'].append(o[:-1] if o[0] == o[-1] else o)
        n_b[i] += 1
    for kel, polys, b in h.lahan:
        cx, cy = (b[0] + b[2]) / 2, (b[1] + b[3]) / 2
        if not semua_p.contains(Point(cx, cy)):
            continue
        i = kec_di(cx, cy)
        if i is None:
            continue
        for o, holes in polys:
            try:
                g = Polygon(o, holes).buffer(0).simplify(2e-5, preserve_topology=True)
            except Exception:
                continue
            if g.is_empty or (g.area < 2e-8 and kel not in ('air', 'taman', 'makam')):
                continue
            for q in (g.geoms if isinstance(g, MultiPolygon) else [g]):
                rings = [list(q.exterior.coords)] + [list(r.coords) for r in q.interiors]
                xs, ys = zip(*rings[0])
                ke(i, xs, ys)['lahan'][kel].append(rings)
    for ww, nama, pts in h.air_garis:
        ls = LineString(pts)
        if not semua_p.intersects(ls):
            continue
        ls = ls.simplify(2e-5)
        m = ls.interpolate(0.5, normalized=True)
        i = kec_di(m.x, m.y)
        if i is None:
            continue
        xs, ys = zip(*ls.coords)
        p = ke(i, xs, ys)
        p['air_garis'].append((ww, nm(p, nama) if nama else -1, list(ls.coords)))
    for e in tambahan + [{'hw': u[3]['hw'], 'nama': u[3]['nama'], 'pts': u[2]} for u in buang]:
        pts = e['pts']
        m = pts[len(pts) // 2]
        if kota_p.contains(Point(m)) or not semua_p.contains(Point(m)):
            continue   # Kota sudah rinci dari RBI
        i = kec_di(*m)
        if i is None:
            continue
        xs, ys = zip(*pts)
        p = ke(i, xs, ys)
        p['jalan'].append((e['hw'], nm(p, e['nama']) if e['nama'] else -1, pts))
    for k, x, y in h.ikon:
        if not semua_p.contains(Point(x, y)):
            continue
        i = kec_di(x, y)
        if i is not None:
            ke(i, [x], [y])['ikon'].append((k, x, y))

    rekap = {}
    for f in desa:
        k = f['properties']['kode']
        rekap[k] = {'bangunan': bgn_desa.get(k, 0), 'dusun': sorted({d['properties']['nama'] for d in dusun if d['properties']['kode_desa'] == k})}
    json.dump(rekap, open('sumber/rekap_osm_desa.json', 'w'), ensure_ascii=False, indent=0)
    print('rekap per desa: desa dengan bangunan', sum(1 for v in rekap.values() if v['bangunan']), 'dari', len(rekap))

    indeks = []
    HW = ['service', 'track', 'path', 'footway', 'residential', 'living_street', 'unclassified', 'cycleway', 'pedestrian', 'steps', 'tertiary', 'secondary', 'primary', 'trunk']
    for i, p in sorted(pot.items()):
        pr = kec[i]['properties']
        o = (round(p['bb'][0], 4), round(p['bb'][1], 4))
        isi = {'kode': pr['kode'], 'kecamatan': pr['kecamatan'], 'o': o, 'skala': SKALA,
               'bangunan': [enkode(r, o) for r in p['bangunan']],
               'lahan': {k: [[enkode(r, o) for r in rings] for rings in v] for k, v in p['lahan'].items()},
               'air': [[ww, n, enkode(pts, o)] for ww, n, pts in p['air_garis']],
               'jalan': [[HW.index(hw) if hw in HW else 0, n, enkode(pts, o)] for hw, n, pts in p['jalan']],
               'ikon': [[k, round((x - o[0]) * SKALA), round((y - o[1]) * SKALA)] for k, x, y in p['ikon']],
               'nama': list(p['nama'].keys()), 'kelas_jalan': HW}
        fn = f"{pr['kode']}.json"
        json.dump(isi, open(os.path.join(a.keluar_aplikasi, fn), 'w'), ensure_ascii=False, separators=(',', ':'))
        indeks.append({'kode': pr['kode'], 'kecamatan': pr['kecamatan'], 'kab': pr['kabupaten_kota'], 'berkas': fn,
                       'bbox': [round(v, 5) for v in p['bb']], 'bangunan': len(p['bangunan']),
                       'lahan': sum(len(v) for v in p['lahan'].values()), 'air': len(p['air_garis']), 'jalan': len(p['jalan']), 'ikon': len(p['ikon']),
                       'kb': round(os.path.getsize(os.path.join(a.keluar_aplikasi, fn)) / 1024)})
    json.dump({'sumber': sumber_teks, 'lisensi': '© kontributor OpenStreetMap, ODbL', 'bangunan_tambahan': sumber_b, 'potongan': indeks},
              open(os.path.join(a.keluar_aplikasi, 'indeks.json'), 'w'), ensure_ascii=False, indent=1)
    json.dump([[f['properties']['nama'], f['properties']['jenis'], f['geometry']['coordinates'][0], f['geometry']['coordinates'][1], f['properties']['kode_desa']]
               for f in dusun], open(os.path.join(a.keluar_aplikasi, 'dusun.json'), 'w'), ensure_ascii=False, separators=(',', ':'))
    tot = sum(x['kb'] for x in indeks)
    print(f'potongan peta: {len(indeks)} berkas, {tot / 1024:.1f} MB; bangunan {sum(x["bangunan"] for x in indeks)}, '
          f'lahan {sum(x["lahan"] for x in indeks)}, perairan {sum(x["air"] for x in indeks)}, jalan tambahan {sum(x["jalan"] for x in indeks)}, '
          f'ikon {sum(x["ikon"] for x in indeks)}; terbesar {max(indeks, key=lambda x: x["kb"])["kecamatan"]} {max(x["kb"] for x in indeks)} KB')


if __name__ == '__main__':
    main()
