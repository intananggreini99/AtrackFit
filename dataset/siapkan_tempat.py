"""Gabungkan titik tempat dan nomor rumah menjadi data peta prototipe dan tabel dataset.

Masukan (yang ada saja yang dipakai):
    sumber/tempat_sumber_terbuka.geojson   hasil kumpulkan_tempat.py
    sumber/tempat_osm.geojson              hasil ambil_tempat_osm.py (opsional, paling lengkap)
    sumber/nomor_rumah_osm.geojson         hasil ambil_tempat_osm.py (opsional)
    sumber/batas_desa_kelurahan.geojson, data/02_ruas_jalan.geojson

Keluaran:
    peta_aplikasi/tempat.json    titik tempat + nomor rumah untuk peta MapLibre
    data/13_tempat.csv      satu baris per tempat: kategori, alamat, desa, kecamatan, jalan terdekat, sumber
"""
import csv
import json
import os
import re
from datetime import date

from shapely.geometry import Point, shape
from shapely.strtree import STRtree

KATEGORI = [
    ('sekolah', 'Sekolah dan kampus'), ('kantor', 'Kantor pemerintahan'), ('taman', 'Taman'),
    ('olahraga', 'Lapangan dan olahraga'), ('rumah_sakit', 'Rumah sakit'), ('kesehatan', 'Puskesmas, klinik, apotek'),
    ('masjid', 'Masjid dan musala'), ('gereja', 'Gereja'), ('ibadah_lain', 'Klenteng dan vihara'),
    ('makam', 'Makam dan ziarah'), ('museum', 'Museum dan cagar budaya'), ('wisata', 'Tempat wisata'),
    ('alam', 'Wisata alam'), ('penginapan', 'Hotel dan penginapan'), ('kuliner', 'Kuliner'),
    ('belanja', 'Pasar, toko, dan belanja'), ('halte', 'Halte dan terminal'), ('layanan', 'Layanan umum'), ('lainnya', 'Tempat lain'),
]
KID = {k: i for i, (k, _) in enumerate(KATEGORI)}
UMUM = re.compile(r'^(balai desa|kantor desa|lapangan|tpu|makam umum|puskesmas pembantu|pustu|polindes|sanggar senam|'
                  r'madrasah ibtidaiyah|tk dharma wanita|playgroup raudhatul athfal|masjid|musholla?|pasar)$', re.I)
LUAR = re.compile(r'surabaya|sukolilo|keputih', re.I)   # alamat yang jelas di luar Kediri: titiknya tidak bisa dipercaya


def kunci(n):
    n = n.lower()
    for s_, l_ in (('sdn', 'sd negeri'), ('smpn', 'smp negeri'), ('sman', 'sma negeri'), ('smkn', 'smk negeri'), ('sds', 'sd swasta')):
        n = re.sub(rf'\b{s_}\b', l_, n)
    return re.sub(r'[^a-z0-9]', '', n)


def main():
    desa = [(shape(f['geometry']), f['properties']) for f in json.load(open('sumber/batas_desa_kelurahan.geojson'))['features']]
    pohon_desa = STRtree([g for g, _ in desa])
    ruas = json.load(open('data/02_ruas_jalan.geojson'))['features']
    geom_ruas = [shape(f['geometry']) for f in ruas]
    pohon_ruas = STRtree(geom_ruas)

    def desa_di(pt):
        for i in pohon_desa.query(pt, predicate='intersects'):
            return desa[i][1]
        i = pohon_desa.nearest(pt)
        return desa[i][1] if desa[i][0].distance(pt) < 0.003 else None

    # nama desa/kelurahan dan kecamatan untuk mencocokkan alamat dengan titik
    per_desa, per_kec = {}, {}
    for g, pr in desa:
        per_desa.setdefault(pr['nama'].lower(), []).append((g, pr['kecamatan'].lower()))
        per_kec.setdefault(pr['kecamatan'].lower(), []).append(g)

    def cocok_alamat(alamat, pt, desa_titik):
        """False bila koordinat jelas bertentangan dengan alamatnya: jauh dari kecamatan yang disebut (> 1,5 km),
        jauh dari desa/kelurahan yang disebut bersama kecamatannya (> 500 m), atau > 3 km dari desa yang disebut tanpa kecamatan."""
        m_ = lambda gs: min(g.distance(pt) for g in gs) * 110540
        bag = [b.strip() for b in (alamat or '').split(',')[1:]]
        if any(re.sub(r'^(?:kel\.?|kelurahan|desa|ds\.?)\s+', '', x, flags=re.I).lower() == desa_titik.lower() for x in bag):
            return True
        kec = [m.group(1).strip().lower() for b in bag for m in [re.match(r'^(?:kec\.?|kecamatan)\s+(.+)$', b, re.I)] if m]
        if any(k in per_kec and m_(per_kec[k]) > 1500 for k in kec):
            return False
        for b in bag:
            nama = re.sub(r'^(?:kel\.?|kelurahan|desa|ds\.?)\s+', '', b, flags=re.I).lower()
            if nama not in per_desa:
                continue
            cal = [g for g, k in per_desa[nama] if not kec or k in kec]
            if cal and m_(cal) > (500 if kec else 3000):
                return False
        return True

    def jalan_dekat(pt):
        i = pohon_ruas.nearest(pt)
        p = ruas[i]['properties']
        d = geom_ruas[i].distance(pt) * 110540
        nama = p['nama_jalan'] or ''
        if p.get('gang') and p.get('jalan_induk') and not nama.startswith('Jl.'):
            nama = f"{p['jalan_induk']} {p['gang']}"
        return nama, round(d)

    masuk = []
    for path, prioritas in [('sumber/tempat_osm.geojson', 0), ('sumber/tempat_sumber_terbuka.geojson', 1)]:
        if os.path.exists(path):
            for f in json.load(open(path))['features']:
                masuk.append((prioritas, f))
    masuk.sort(key=lambda x: x[0])

    hasil, sumber, buang = [], [], {'luar_wilayah': 0, 'alamat_luar': 0, 'ganda': 0, 'lokasi_tidak_cocok_alamat': 0, 'bukan_tempat': 0}
    for _, f in masuk:
        p = f['properties']
        lon, lat = f['geometry']['coordinates'][:2]
        pt = Point(lon, lat)
        if LUAR.search(p.get('alamat') or ''):
            buang['alamat_luar'] += 1
            continue
        d = desa_di(pt)
        if not d:
            buang['luar_wilayah'] += 1
            continue
        nama = p['nama'].strip()
        if re.match(r'^batas\b', nama, re.I):   # penanda batas dusun, bukan tempat
            buang['bukan_tempat'] += 1
            continue
        cocok = cocok_alamat(p.get('alamat'), pt, d['nama'])
        if not cocok:
            buang['lokasi_tidak_cocok_alamat'] += 1
        if UMUM.match(nama):
            nama = f"{nama} {d['nama']}"
        if any(kunci(h['nama']) == kunci(nama) and abs(h['lon'] - lon) < 0.003 and abs(h['lat'] - lat) < 0.003 for h in hasil):
            buang['ganda'] += 1
            continue
        if p['sumber'] not in sumber:
            sumber.append(p['sumber'])
        jl, jarak = jalan_dekat(pt)
        hasil.append({'nama': nama, 'kategori': p['kategori'] if p['kategori'] in KID else 'lainnya', 'lon': round(lon, 6), 'lat': round(lat, 6),
                      'alamat': p.get('alamat') or '', 'desa': d['nama'], 'kecamatan': d['kecamatan'], 'kab': d['kabupaten_kota'],
                      'jalan': jl, 'jarak_jalan_m': jarak, 'sumber': p['sumber'], 'url': p.get('sumber_url', ''), 'cocok': cocok})

    nomor = []
    if os.path.exists('sumber/nomor_rumah_osm.geojson'):
        for f in json.load(open('sumber/nomor_rumah_osm.geojson'))['features']:
            lon, lat = f['geometry']['coordinates'][:2]
            if desa_di(Point(lon, lat)):
                nomor.append([round(lon, 6), round(lat, 6), str(f['properties']['nomor'])[:8]])

    hasil.sort(key=lambda h: (h['kab'], h['kecamatan'], h['desa'], h['kategori'], h['nama']))
    os.makedirs('data', exist_ok=True)
    with open('data/13_tempat.csv', 'w', newline='') as fh:
        w = csv.writer(fh)
        w.writerow(['tempat_id', 'nama', 'kategori', 'lon', 'lat', 'alamat', 'desa_kelurahan', 'kecamatan', 'kabupaten_kota',
                    'jalan_terdekat', 'jarak_ke_jalan_m', 'lokasi_cocok_alamat', 'sumber', 'sumber_url'])
        for i, h in enumerate(hasil):
            w.writerow([f't{i:04d}', h['nama'], h['kategori'], h['lon'], h['lat'], h['alamat'], h['desa'], h['kecamatan'], h['kab'],
                        h['jalan'], h['jarak_jalan_m'], h['cocok'], h['sumber'], h['url']])
    tampil = [h for h in hasil if h['cocok']]   # titik yang koordinatnya bertentangan dengan alamatnya tidak dipetakan
    app = {'meta': {'dibuat': date.today().isoformat(), 'jumlah_tempat': len(tampil), 'jumlah_nomor_rumah': len(nomor),
                    'sumber': sumber, 'osm': os.path.exists('sumber/tempat_osm.geojson')},
           'kategori': [{'id': k, 'nama': n} for k, n in KATEGORI],
           'tempat': [[h['lon'], h['lat'], KID[h['kategori']], h['nama'], h['alamat'], sumber.index(h['sumber']),
                       f"{h['desa']}, Kec. {h['kecamatan']}"] for h in tampil],
           'nomor': nomor}
    json.dump(app, open('peta_aplikasi/tempat.json', 'w'), ensure_ascii=False, separators=(',', ':'))
    from collections import Counter
    for h in hasil:
        if not h['cocok']:
            print('  lokasi tidak cocok alamat:', h['nama'], '|', h['alamat'][:70], '| titik di', h['desa'])
    print(f'peta_aplikasi/tempat.json: {len(tampil)} tempat dari {len(hasil)}, {len(nomor)} nomor rumah; dibuang {buang}')
    print(dict(Counter(h['kategori'] for h in hasil)))
    print(dict(Counter(h['kab'] for h in hasil)))


if __name__ == '__main__':
    main()
