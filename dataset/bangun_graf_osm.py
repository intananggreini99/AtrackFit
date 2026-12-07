"""Unduh jaringan jalan OpenStreetMap LENGKAP untuk seluruh Kabupaten Kediri (jalankan di laptop berinternet).

Data OSM yang dipakai dataset simulasi hanya memuat jalan utama Kabupaten secara lengkap; jalan desa sebagian.
Skrip ini mengambil semua jalan yang bisa dilalui pejalan kaki dan pesepeda, di luar Kota Kediri (Kota tetap memakai RBI).

    pip install osmnx
    python bangun_graf_osm.py
    python generate_dataset.py --jalan sumber/jalan_rbi_kota_kediri.geojson sumber/jalan_osm_lengkap.geojson

Kelas OSM dipetakan ke kelas yang sama dengan siapkan_sumber.py agar generator memakai bobot emisi yang sama.
"""
import json
import osmnx as ox
from shapely.geometry import shape, mapping
from shapely.ops import unary_union

from siapkan_sumber import KELAS_OSM


def main(wilayah='data/01_wilayah_studi.geojson', keluar='sumber/jalan_osm_lengkap.geojson'):
    fs = json.load(open(wilayah))['features']
    kab = unary_union([shape(f['geometry']).buffer(0) for f in fs if f['properties']['kabupaten_kota'] == 'Kabupaten Kediri'])
    kota = unary_union([shape(f['geometry']).buffer(0) for f in fs if f['properties']['kabupaten_kota'] == 'Kota Kediri'])
    G = ox.graph_from_polygon(kab.buffer(0.003), network_type='all', simplify=True)
    G = ox.convert.to_undirected(G)
    edges = ox.graph_to_gdfs(G, nodes=False)
    feats = []
    for _, e in edges.iterrows():
        hw = e['highway'][0] if isinstance(e['highway'], list) else e['highway']
        if hw not in KELAS_OSM:
            continue
        g = e['geometry'].difference(kota)
        if g.is_empty:
            continue
        nama = e.get('name')
        nama = nama[0] if isinstance(nama, list) else (nama if isinstance(nama, str) else '')
        for part in (g.geoms if hasattr(g, 'geoms') else [g]):
            feats.append({'type': 'Feature', 'geometry': mapping(part), 'properties': {
                'kelas_rbi': KELAS_OSM[hw], 'nama_jalan': nama, 'osm_highway': hw, 'sumber_data': 'OpenStreetMap (ODbL), OSMnx'}})
    json.dump({'type': 'FeatureCollection', 'name': 'jalan_osm_lengkap', 'features': feats}, open(keluar, 'w'))
    print('tersimpan', len(feats), 'ruas ->', keluar, '| atribusi: (c) kontributor OpenStreetMap, ODbL')


if __name__ == '__main__':
    main()
