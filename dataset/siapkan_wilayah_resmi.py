"""Batas wilayah resmi Kota dan Kabupaten Kediri: 390 desa/kelurahan dan 29 kecamatan dengan kode Kemendagri.

Sumber:
  - nama dan kode wilayah: idn-area-data 4.0.1 (npm, github.com/fityannugroho/idn-area-data), mengikuti Kepmendagri terbaru
  - poligon: github.com/fityannugroho/idn-area-boundary (data/villages, data/districts), diturunkan dari
    github.com/Alf-Anas/batas-administrasi-indonesia (pembaruan 13 Juni 2023)

    python siapkan_wilayah_resmi.py                       # unduh poligon (raw.githubusercontent.com) lalu proses
    python siapkan_wilayah_resmi.py --folder sumber/_unduhan/batas_resmi --idn-area-data path/ke/data

Keluaran:
  sumber/batas_desa_kelurahan.geojson, sumber/batas_kecamatan.geojson   (dipakai generate_dataset.py dan siapkan_tempat.py)
  data/01_wilayah_studi.geojson, data/01_batas_kecamatan.geojson          (diperbarui)
  desa/kecamatan pada data/02_ruas_jalan.csv dan .geojson, data/06_registri_perangkat.csv, kecamatan_mulai pada
  data/10_sesi_olahraga.csv ditetapkan ulang dari poligon resmi (titik tengah ruas, lokasi perangkat, simpul mulai).
"""
import argparse
import csv
import io
import json
import os
import urllib.request
from collections import Counter

import pandas as pd
from pyproj import Transformer
from shapely.geometry import Point, mapping, shape
from shapely.ops import transform, unary_union
from shapely.strtree import STRtree

from geodata import KORIDOR_UJI

RAW_AREA = 'https://raw.githubusercontent.com/fityannugroho/idn-area-data/main/data'
RAW_BATAS = 'https://raw.githubusercontent.com/fityannugroho/idn-area-boundary/HEAD/data'
KAB = {'35.06': 'Kabupaten Kediri', '35.71': 'Kota Kediri'}
UTM = Transformer.from_crs('EPSG:4326', 'EPSG:32749', always_xy=True).transform


def baca_csv(folder, nama):
    if folder:
        return list(csv.DictReader(open(os.path.join(folder, nama), encoding='utf-8')))
    with urllib.request.urlopen(f'{RAW_AREA}/{nama}', timeout=120) as r:
        return list(csv.DictReader(io.StringIO(r.read().decode('utf-8'))))


def poligon(folder, jenis, kode):
    p = os.path.join(folder, jenis, f'{kode}.geojson')
    if not os.path.exists(p):
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with urllib.request.urlopen(f'{RAW_BATAS}/{jenis}/{kode}.geojson', timeout=120) as r:
            open(p, 'wb').write(r.read())
    g = json.load(open(p))
    f = g if g.get('type') == 'Feature' else g['features'][0]
    return shape(f['geometry']).buffer(0)


def luas_km2(g):
    return round(transform(UTM, g).area / 1e6, 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--folder', default='sumber/_unduhan/batas_resmi', help='folder villages/ dan districts/ (diunduh bila belum ada)')
    ap.add_argument('--idn-area-data', default=None, help='folder berisi villages.csv dan districts.csv (default: unduh dari GitHub)')
    ap.add_argument('--data', default='data')
    a = ap.parse_args()

    dist = [r for r in baca_csv(a.idn_area_data, 'districts.csv') if r['regency_code'] in KAB]
    vill = [r for r in baca_csv(a.idn_area_data, 'villages.csv') if r['district_code'][:5] in KAB]
    nama_kec = {r['code']: r['name'] for r in dist}

    desa = []
    for r in sorted(vill, key=lambda r: r['code']):
        g = poligon(a.folder, 'villages', r['code'])
        desa.append({'geom': g, 'props': {
            'kode': r['code'], 'nama': r['name'], 'jenis': 'kelurahan' if r['code'].split('.')[3].startswith('1') else 'desa',
            'kecamatan': nama_kec[r['district_code']], 'kode_kecamatan': r['district_code'], 'kabupaten_kota': KAB[r['code'][:5]],
            'luas_km2': luas_km2(g)}})
    kec = []
    for r in sorted(dist, key=lambda r: r['code']):
        g = poligon(a.folder, 'districts', r['code'])
        isi = [d for d in desa if d['props']['kode_kecamatan'] == r['code']]
        kec.append({'geom': g, 'props': {
            'kode': r['code'], 'kecamatan': r['name'], 'kabupaten_kota': KAB[r['regency_code']], 'luas_km2': luas_km2(g),
            'jumlah_desa': sum(d['props']['jenis'] == 'desa' for d in isi), 'jumlah_kelurahan': sum(d['props']['jenis'] == 'kelurahan' for d in isi)}})
    fc = lambda xs, simp=0.0: {'type': 'FeatureCollection', 'features': [
        {'type': 'Feature', 'geometry': mapping(x['geom'].simplify(simp) if simp else x['geom']), 'properties': x['props']} for x in xs]}
    json.dump({**fc(desa), 'name': 'batas_desa_kelurahan_kediri_resmi'}, open('sumber/batas_desa_kelurahan.geojson', 'w'))
    json.dump({**fc(kec), 'name': 'batas_kecamatan_kediri_resmi'}, open('sumber/batas_kecamatan.geojson', 'w'))
    print('desa/kelurahan', len(desa), Counter(d['props']['kabupaten_kota'] for d in desa), '| kecamatan', len(kec),
          '| luas Kab.', round(sum(k['props']['luas_km2'] for k in kec if k['props']['kabupaten_kota'] == 'Kabupaten Kediri'), 1), 'km2',
          '| Kota', round(sum(k['props']['luas_km2'] for k in kec if k['props']['kabupaten_kota'] == 'Kota Kediri'), 1), 'km2')

    geoms = [d['geom'] for d in desa]
    tree = STRtree(geoms)

    def cari(lon, lat):
        pt = Point(lon, lat)
        idx = [i for i in tree.query(pt) if geoms[i].contains(pt)]
        i = idx[0] if idx else min(tree.query(pt.buffer(0.02)), key=lambda i: geoms[i].distance(pt), default=None)
        if i is None:
            i = min(range(len(geoms)), key=lambda i: geoms[i].distance(pt))
        return desa[i]['props']

    # ---- ruas jalan
    D = a.data
    ruas = pd.read_csv(f'{D}/02_ruas_jalan.csv')
    lama = ruas[['desa_kelurahan', 'kecamatan', 'kabupaten_kota']].copy()
    pr = [cari(x, y) for x, y in zip(ruas['mid_lon'], ruas['mid_lat'])]
    ruas['desa_kelurahan'] = [p['nama'] for p in pr]
    ruas['kecamatan'] = [p['kecamatan'] for p in pr]
    ruas['kabupaten_kota'] = [p['kabupaten_kota'] for p in pr]
    ruas['koridor_uji'] = [p['nama'] in KORIDOR_UJI and p['kecamatan'] in ('Semen', 'Mojoroto', 'Kota') for p in pr]
    ganti = (lama['desa_kelurahan'] != ruas['desa_kelurahan']) | (lama['kecamatan'] != ruas['kecamatan'])
    print('ruas berganti desa/kecamatan:', int(ganti.sum()), 'dari', len(ruas), '| berganti kecamatan:', int((lama['kecamatan'] != ruas['kecamatan']).sum()))
    ruas.to_csv(f'{D}/02_ruas_jalan.csv', index=False)
    gj = json.load(open(f'{D}/02_ruas_jalan.geojson'))
    by = ruas.set_index('segment_id')
    for f in gj['features']:
        r = by.loc[f['properties']['segment_id']]
        for c in ('desa_kelurahan', 'kecamatan', 'kabupaten_kota'):
            f['properties'][c] = r[c]
        f['properties']['koridor_uji'] = bool(r['koridor_uji'])
    json.dump(gj, open(f'{D}/02_ruas_jalan.geojson', 'w'))

    # ---- perangkat
    reg = pd.read_csv(f'{D}/06_registri_perangkat.csv')
    pr = [cari(x, y) for x, y in zip(reg['lon'], reg['lat'])]
    n0 = int(((reg['desa_kelurahan'] != [p['nama'] for p in pr]) | (reg['kecamatan'] != [p['kecamatan'] for p in pr])).sum())
    reg['desa_kelurahan'] = [p['nama'] for p in pr]
    reg['kecamatan'] = [p['kecamatan'] for p in pr]
    reg['kabupaten_kota'] = [p['kabupaten_kota'] for p in pr]
    reg.to_csv(f'{D}/06_registri_perangkat.csv', index=False)
    print('perangkat berganti desa/kecamatan:', n0)

    # ---- kecamatan mulai sesi (dari simpul mulai)
    node = pd.read_csv(f'{D}/02_graf_node.csv').set_index('node_id')
    sesi = pd.read_csv(f'{D}/10_sesi_olahraga.csv')
    baru = [cari(node.loc[n, 'lon'], node.loc[n, 'lat'])['kecamatan'] for n in sesi['node_mulai']]
    print('sesi berganti kecamatan_mulai:', int((sesi['kecamatan_mulai'] != baru).sum()))
    sesi['kecamatan_mulai'] = baru
    sesi.to_csv(f'{D}/10_sesi_olahraga.csv', index=False)

    # ---- 01_wilayah_studi dan 01_batas_kecamatan
    ada = ruas.groupby(['desa_kelurahan', 'kecamatan']).size().to_dict()
    pj = ruas.groupby(['desa_kelurahan', 'kecamatan'])['panjang_m'].sum().to_dict()
    wil = {'type': 'FeatureCollection', 'name': 'wilayah_studi_kediri', 'features': [
        {'type': 'Feature', 'geometry': mapping(d['geom'].simplify(0.00005)),
         'properties': {**d['props'], 'koridor_uji': d['props']['nama'] in KORIDOR_UJI and d['props']['kecamatan'] in ('Semen', 'Mojoroto', 'Kota'),
                        'jumlah_ruas': int(ada.get((d['props']['nama'], d['props']['kecamatan']), 0)),
                        'panjang_jalan_km': round(pj.get((d['props']['nama'], d['props']['kecamatan']), 0) / 1000, 2)}} for d in desa]}
    json.dump(wil, open(f'{D}/01_wilayah_studi.geojson', 'w'))
    rk = ruas.groupby('kecamatan').agg(n=('segment_id', 'size'), m=('panjang_m', 'sum'))
    kfc = {'type': 'FeatureCollection', 'name': 'batas_kecamatan_kediri', 'features': [
        {'type': 'Feature', 'geometry': mapping(k['geom'].simplify(0.0001)),
         'properties': {**k['props'], 'jumlah_ruas': int(rk['n'].get(k['props']['kecamatan'], 0)),
                        'panjang_jalan_km': round(float(rk['m'].get(k['props']['kecamatan'], 0)) / 1000, 1)}} for k in kec]}
    json.dump(kfc, open(f'{D}/01_batas_kecamatan.geojson', 'w'))
    tanpa = [d['props']['nama'] for d in desa if not ada.get((d['props']['nama'], d['props']['kecamatan']))]
    print('desa/kelurahan tanpa ruas di graf:', len(tanpa))

    # ---- metadata
    mp = f'{D}/metadata.json'
    m = json.load(open(mp))
    w = m.setdefault('wilayah', {})
    w.update({'desa_kelurahan': len(desa), 'kecamatan': len(kec),
              'desa_kelurahan_berjalan_di_graf': int(ruas.groupby(['desa_kelurahan', 'kecamatan']).ngroups),
              'desa_kelurahan_tanpa_ruas_di_graf': len(tanpa)})
    m.setdefault('sumber', {})['batas_desa'] = ('github.com/fityannugroho/idn-area-boundary (dari Alf-Anas/batas-administrasi-indonesia, '
                                                '13 Juni 2023) + nama/kode idn-area-data 4.0.1 (Kepmendagri)')
    json.dump(m, open(mp, 'w'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
