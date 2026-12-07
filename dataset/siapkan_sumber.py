"""Siapkan data geospasial sumber untuk seluruh Kota Kediri dan Kabupaten Kediri.

Masukan (unduh/klon dulu dari GitHub):
  --batas    folder `kelurahan/` dari github.com/aaronsanger/idn-geojson (file 35_06_*.geojson dan 35_71_*.geojson)
  --osm-jatim  frontend/public/data/geojson/jawa_timur.geojson dari github.com/Breaxks/indonesia-osm-bigdata
               (OSM Jawa Timur: jalan motorway-secondary lengkap, jalan kecil disampel)
  --osm-desa   layer qgis2web AyoBuatPeta (Titik-Semen, Puhsarang-Semen, Karangpakis-Purwosari), boleh lebih dari satu
  --sungai     data/Sungai_7.js dari github.com/dheaawp/PETA-PERSEBARAN-WISATA-DAN-UMKM-KABUPATEN-KEDIRI

Keluaran di sumber/:
  batas_desa_kelurahan.geojson, batas_kecamatan.geojson, jalan_osm_kab_kediri.geojson, sungai.geojson

Jalan OSM dipotong di luar Kota Kediri (Kota memakai RBI), dipecah di setiap persimpangan, dan jalan tol dibuang
(tidak boleh untuk olahraga).
"""
import argparse
import glob
import json
import os
from collections import Counter

from shapely.geometry import shape, mapping
from shapely.ops import unary_union
from shapely.strtree import STRtree

KELAS_OSM = {
    'trunk': 'Jalan Arteri Primer', 'trunk_link': 'Jalan Arteri Primer',
    'primary': 'Jalan Arteri Primer', 'primary_link': 'Jalan Arteri Primer',
    'secondary': 'Jalan Kolektor Primer', 'secondary_link': 'Jalan Kolektor Primer',
    'tertiary': 'Jalan Lokal Primer', 'tertiary_link': 'Jalan Lokal Primer',
    'residential': 'Jalan Lingkungan Primer', 'unclassified': 'Jalan Lingkungan Primer',
    'living_street': 'Jalan Lingkungan Primer', 'service': 'Jalan Lingkungan Primer',
    'track': 'Jalan Setapak', 'path': 'Jalan Setapak', 'footway': 'Jalan Setapak',
    'cycleway': 'Jalan Setapak', 'pedestrian': 'Jalan Setapak', 'steps': 'Jalan Setapak',
}


def baca_qgis2web(p):
    s = open(p, encoding='utf-8').read()
    return json.loads(s[s.index('{'):s.rindex('}') + 1])


def judul(s):
    return ' '.join(w.capitalize() for w in s.replace('KEL. ', '').replace('KEC. ', '').replace('DESA ', '').split())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--batas', required=True)
    ap.add_argument('--osm-jatim', required=True)
    ap.add_argument('--osm-desa', nargs='*', default=[])
    ap.add_argument('--sungai', default=None)
    ap.add_argument('--keluar', default='sumber')
    a = ap.parse_args()
    os.makedirs(a.keluar, exist_ok=True)

    # ---- batas desa/kelurahan dan kecamatan
    desa = []
    for p in sorted(glob.glob(os.path.join(a.batas, '35_06_*.geojson')) + glob.glob(os.path.join(a.batas, '35_71_*.geojson'))):
        for f in json.load(open(p))['features']:
            pr = f['properties']
            kab = 'Kota Kediri' if pr['code'].startswith('35.71') else 'Kabupaten Kediri'
            desa.append({'type': 'Feature', 'geometry': f['geometry'], 'properties': {
                'kode': pr['code'], 'nama': judul(pr['name']), 'kecamatan': judul(pr['parent_name']), 'kabupaten_kota': kab}})
    json.dump({'type': 'FeatureCollection', 'name': 'batas_desa_kelurahan_kediri', 'features': desa},
              open(os.path.join(a.keluar, 'batas_desa_kelurahan.geojson'), 'w'))
    kec = {}
    for f in desa:
        k = (f['properties']['kabupaten_kota'], f['properties']['kecamatan'])
        kec.setdefault(k, []).append(shape(f['geometry']).buffer(0))
    kec_feats = [{'type': 'Feature', 'geometry': mapping(unary_union(g).buffer(0.00005).buffer(-0.00005)),
                  'properties': {'kecamatan': k[1], 'kabupaten_kota': k[0], 'jumlah_desa': len(g)}} for k, g in sorted(kec.items())]
    json.dump({'type': 'FeatureCollection', 'name': 'batas_kecamatan_kediri', 'features': kec_feats},
              open(os.path.join(a.keluar, 'batas_kecamatan.geojson'), 'w'))
    print('desa/kelurahan', len(desa), '| kecamatan', len(kec_feats))

    kota = unary_union([shape(f['geometry']).buffer(0) for f in desa if f['properties']['kabupaten_kota'] == 'Kota Kediri'])
    kab = unary_union([shape(f['geometry']).buffer(0) for f in desa if f['properties']['kabupaten_kota'] == 'Kabupaten Kediri'])
    wilayah_osm = kab.buffer(0.003).difference(kota)

    # ---- jalan OSM: Jawa Timur (utama) + ekspor desa (lebih rinci)
    ways = {}
    for f in json.load(open(a.osm_jatim))['features']:
        pr = f['properties']
        hw = pr.get('highway') or ''
        if hw not in KELAS_OSM:
            continue
        ways[str(pr['osm_id'])] = {'geom': shape(f['geometry']), 'highway': hw, 'name': pr.get('name') or '',
                                   'sumber': 'OSM Jawa Timur (Breaxks/indonesia-osm-bigdata)'}
    for p in a.osm_desa:
        for f in baca_qgis2web(p)['features']:
            pr = f['properties']
            hw = pr.get('highway') or ''
            oid = str(pr.get('osm_id'))
            if hw not in KELAS_OSM or oid in ways or f['geometry'] is None:
                continue
            ways[oid] = {'geom': shape(f['geometry']), 'highway': hw, 'name': pr.get('name') or '',
                         'sumber': 'OSM ekspor AyoBuatPeta'}
    lines, meta = [], []
    for oid, w in ways.items():
        if not w['geom'].intersects(wilayah_osm):
            continue
        g = w['geom'].intersection(wilayah_osm)
        parts = list(g.geoms) if hasattr(g, 'geoms') else [g]
        for q in parts:
            if q.geom_type == 'LineString' and q.length > 2e-6:
                lines.append(q); meta.append((oid, w))
    print('ruas OSM sebelum dipecah', len(lines))
    noded = unary_union(lines)
    pieces = list(noded.geoms) if hasattr(noded, 'geoms') else [noded]
    tree = STRtree(lines)
    feats = []
    for pc in pieces:
        m = pc.interpolate(0.5, normalized=True)
        idx = list(tree.query(m.buffer(2e-6)))
        if not idx:
            idx = list(tree.query(m.buffer(5e-4)))
        if not idx:
            continue
        i = min(idx, key=lambda i: lines[i].distance(m))
        oid, w = meta[i]
        feats.append({'type': 'Feature', 'geometry': {'type': 'LineString', 'coordinates': [[round(x, 6), round(y, 6)] for x, y in pc.coords]},
                      'properties': {'kelas_rbi': KELAS_OSM[w['highway']], 'nama_jalan': w['name'], 'osm_highway': w['highway'],
                                     'osm_id': oid, 'sumber_data': f"OpenStreetMap (ODbL), {w['sumber']}"}})
    json.dump({'type': 'FeatureCollection', 'name': 'jalan_osm_kab_kediri', 'features': feats},
              open(os.path.join(a.keluar, 'jalan_osm_kab_kediri.geojson'), 'w'))
    print('potongan OSM', len(feats), Counter(f['properties']['osm_highway'] for f in feats).most_common())

    if a.sungai:
        sg = baca_qgis2web(a.sungai)['features']
        out = [{'type': 'Feature', 'geometry': f['geometry'], 'properties': {'nama': f['properties'].get('NAMOBJ')}} for f in sg]
        json.dump({'type': 'FeatureCollection', 'name': 'sungai_kediri', 'features': out}, open(os.path.join(a.keluar, 'sungai.geojson'), 'w'))
        print('sungai', len(out))


if __name__ == '__main__':
    main()
