"""Kumpulkan titik tempat nyata (sekolah, kesehatan, taman, wisata, ibadah, halte, kantor desa, dll.)
dari peta web terbuka tentang Kediri yang dipublikasikan di GitHub.

Hasil: sumber/tempat_sumber_terbuka.geojson (satu titik per tempat, dengan kategori, alamat, dan sumber).
Berkas sumber diunduh sekali ke sumber/_unduhan/ lalu dibaca sebagai JSON (tidak dijalankan).

Cakupan sumber ini terbatas: fasilitas kesehatan dan wisata Kabupaten Kediri, halte Kota Kediri,
titik penting beberapa desa (Ayo Buat Peta), MA dari peta sebaran sekolah Kemendikbud, dan sekolah Dapodik:
SD, SMP, SMA, SMK, SLB yang masih aktif di Dapodik 2024/2 (nama dan status) dengan koordinat dari referensi
sekolah Kemendikbud 2019 (dicocokkan lewat NPSN). Rekap jumlah satuan pendidikan per kecamatan (Dapodik 2025/1,
termasuk TK, KB, PKBM) ditulis ke sumber/rekap_sekolah_kecamatan.json.
Untuk data lengkap (semua sekolah, kantor, taman, nomor rumah), jalankan ambil_tempat_osm.py di
komputer yang terhubung ke internet, lalu siapkan_tempat.py.

Pemakaian:
    python kumpulkan_tempat.py
"""
import csv
import io
import json
import os
import re
import urllib.parse
import urllib.request

RAW = 'https://raw.githubusercontent.com'
SUMBER = {
    'fasyankes': ('reisha2263-cloud/PETA-SEBARAN-FASILITAS-KESEHATAN-KABUPATEN-KEDIRI', 'main', 'data/FASYANKES_2.js',
                  'Peta Sebaran Fasilitas Kesehatan Kabupaten Kediri'),
    'wisata': ('dheaawp/PETA-PERSEBARAN-WISATA-DAN-UMKM-KABUPATEN-KEDIRI', 'main',
               ['data/WisataReligi_2.js', 'data/WisataBudaya_5.js', 'data/WisataAlam_4.js', 'data/WisataBuatan_3.js',
                'data/RESTODANPENGINAPAN2_6.js'], 'Peta Persebaran Wisata dan UMKM Kabupaten Kediri'),
    'halte': ('apepzzz/Analisis-Jangkauan-Halte-Kota-Kediri', 'main', 'data/Halte_9.js', 'Analisis Jangkauan Halte Kota Kediri'),
    'desa': [('AyoBuatPeta/Karangpakis-Purwosari-Kediri', 'main', 'layers/TitikPentingDesa_15.js', 'Ayo Buat Peta: Karangpakis'),
             ('AyoBuatPeta/Puhsarang-Semen-Kediri', 'main', 'layers/Titik_14.js', 'Ayo Buat Peta: Puhsarang')],
    'sma': ('pstyd/angkot-project', 'master', 'SMA/050000_Prop. Jawa Timur_SMA.csv',
            'Peta sebaran sekolah Kemendikbud (SMA/SMK/MA), dikumpulkan pstyd/angkot-project'),
    'dapodik_koordinat': ('suryavip/daftar-sekolah-indonesia', 'HEAD', ['result/051300.json', 'result/056300.json']),
    'dapodik_aktif': ('rahadiana/data_sekolah_shell_scrapper', 'HEAD'),
}
DAPODIK_NAMA = 'Dapodik Kemendikbud: sekolah aktif 2024/2, koordinat referensi sekolah 2019 (suryavip, rahadiana)'
KAB_DAPODIK = {'051300': 'Kabupaten Kediri', '056300': 'Kota Kediri'}
SINGKAT = {'SD', 'SDN', 'SDS', 'SMP', 'SMPN', 'SMPS', 'SMA', 'SMAN', 'SMAS', 'SMK', 'SMKN', 'SMKS', 'SLB', 'SLBN', 'SDLB', 'SMPLB', 'SMALB',
           'PGRI', 'IT', 'NU', 'YPM', 'KH', 'TNI', 'MBI', 'II', 'III', 'IV', 'VI', 'VII', 'VIII', 'IX', 'XI', 'XII', 'PSM', 'BPI', 'YBPK', 'PPM'}


def rapikan_nama_sekolah(n):
    n = re.sub(r'\s+', ' ', n).strip()
    if re.search(r'[a-z]', n):          # sudah huruf campuran (gaya Dapodik terbaru): biarkan
        return n
    return ' '.join(w if w in SINGKAT or re.fullmatch(r'[IVX]+|\d+\w*', w) else w.capitalize() for w in n.split(' '))


def sekolah_dapodik():
    """Sekolah aktif Dapodik 2024/2 (atau 2023/2 bila kosong) yang punya koordinat di referensi 2019, plus rekap per kecamatan."""
    repo, cab, paths = SUMBER['dapodik_koordinat']
    koord = {}
    for path in paths:
        for s in list(json.load(open(unduh(repo, cab, path))).values())[0]:
            koord[s['npsn'].strip()] = s
    repo2, cab2 = SUMBER['dapodik_aktif']
    aktif, rekap = {}, {}
    for kab in KAB_DAPODIK:
        rk = None
        for sem in ('20251', '20242', '20241'):
            try:
                rk = json.load(open(unduh(repo2, cab2, f'data_sekolah/city/{sem}/{kab}/{kab}.json')))
                break
            except Exception:
                continue
        for k in rk or []:
            kode = k['kode_wilayah'].strip()
            rekap[kode] = {'kecamatan': k['nama'].replace('Kec. ', '').strip(), 'kabupaten_kota': KAB_DAPODIK[kab], 'semester': sem,
                           **{j: int(k.get(j) or 0) for j in ('tk', 'kb', 'tpa', 'sps', 'pkbm', 'sd', 'smp', 'sma', 'smk', 'slb', 'sekolah')}}
            for sem_r in ('20242', '20232'):
                try:
                    daftar = json.load(open(unduh(repo2, cab2, f'data_sekolah/region/{sem_r}/{kode}/{kode}.json')))
                except Exception:
                    continue
                for s in daftar:
                    aktif[str(s['npsn'])] = s
                rekap[kode]['semester_daftar'] = sem_r
                break
    keluar = []
    for npsn, s in aktif.items():
        if s['bentuk_pendidikan'] not in ('SD', 'SMP', 'SMA', 'SMK', 'SLB') or npsn not in koord:
            continue
        k = koord[npsn]
        try:
            lat, lon = float(k['lintang']), float(k['bujur'])
        except (TypeError, ValueError):
            continue
        if not (BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]):
            continue
        kec = s['induk_kecamatan'].replace('Kec. ', '').strip()
        alamat = ', '.join(x for x in [(k.get('alamat_jalan') or '').strip().title(), f'Kec. {kec}'] if x)
        keluar.append((rapikan_nama_sekolah(s['nama']), (round(lon, 6), round(lat, 6)), alamat,
                       {'npsn': npsn, 'jenjang': s['bentuk_pendidikan'], 'status': s['status_sekolah']}))
    lama = sum(1 for n in koord if n not in aktif)
    return keluar, rekap, lama
BBOX = (111.75, -8.05, 112.40, -7.55)


def unduh(repo, cabang, path, folder='sumber/_unduhan'):
    os.makedirs(folder, exist_ok=True)
    lokal = os.path.join(folder, repo.replace('/', '__') + '__' + path.replace('/', '__'))
    if not os.path.exists(lokal):
        url = f'{RAW}/{repo}/{cabang}/{urllib.parse.quote(path)}'
        with urllib.request.urlopen(url, timeout=60) as r, open(lokal, 'wb') as f:
            f.write(r.read())
    return lokal


def baca_qgis2web(p):
    s = open(p, encoding='utf-8', errors='ignore').read()
    return json.loads(s[s.index('{'):s.rindex('}') + 1])['features']


def titik(f):
    g = f.get('geometry') or {}
    c = g.get('coordinates')
    if not c:
        return None
    if g['type'] == 'MultiPoint':
        c = c[0]
    return round(float(c[0]), 6), round(float(c[1]), 6)


def kategori_nama(n, bawaan='lainnya'):
    s = n.lower()
    aturan = [
        ('rumah_sakit', r'\brs\b|rumah sakit|rsud|rsia'),
        ('kesehatan', r'puskesmas|pustu|klinik|apotek|laboratorium|polindes|poskesdes|bidan'),
        ('sekolah', r'\bsd|\bsmp|\bsma|\bsmk|\bmi\b|\bmts|\bma\b|\btk\b|paud|playgroup|madrasah|sekolah|raudhatul|pondok|pesantren|universitas|institut|politeknik'),
        ('kantor', r'kantor|balai desa|balai kota|kelurahan|kecamatan|polsek|polres|koramil|kodim|pemkab|pemkot'),
        ('taman', r'taman|hutan kota|alun'),
        ('olahraga', r'lapangan|stadion|gor\b|kolam renang|waterpark|senam|sport'),
        ('museum', r'museum|musium|monumen|candi|situs|prasasti'),
        ('masjid', r'masjid|masjis|musholl?a|musala|langgar'),
        ('gereja', r'gereja|kapel'),
        ('ibadah_lain', r'klenteng|vihara|pura\b'),
        ('makam', r'makam|\btpu\b|pemakaman|setono'),
        ('penginapan', r'hotel|homestay|villa|resort|residence|penginapan|glamping|votel|guest'),
        ('kuliner', r'resto|rumah makan|warung|cafe|kafe|depot'),
        ('halte', r'halte|terminal|stasiun'),
        ('alam', r'air terjun|sumber|gunung|bukit|goa|gua|danau|telaga|kelud|lembah'),
    ]
    for k, pola in aturan:
        if re.search(pola, s):
            return k
    return bawaan


def main(keluar='sumber/tempat_sumber_terbuka.geojson'):
    fitur = []

    def tambah(nama, kat, lonlat, alamat, sumber, url):
        if not nama or not lonlat:
            return
        nama = re.sub(r'\s+', ' ', str(nama)).strip()
        fitur.append({'type': 'Feature', 'geometry': {'type': 'Point', 'coordinates': list(lonlat)},
                      'properties': {'nama': nama, 'kategori': kat, 'alamat': re.sub(r'\s+', ' ', str(alamat or '')).strip(),
                                     'sumber': sumber, 'sumber_url': url}})

    # sekolah Dapodik paling dulu: bila titik yang sama muncul di sumber lain, nama dan status Dapodik yang dipakai
    sek, rekap, lama = sekolah_dapodik()
    for n, ll, alamat, info in sek:
        tambah(n, 'sekolah', ll, alamat, DAPODIK_NAMA, 'https://github.com/rahadiana/data_sekolah_shell_scrapper')
        fitur[-1]['properties'].update(info)
    json.dump(rekap, open('sumber/rekap_sekolah_kecamatan.json', 'w'), ensure_ascii=False, indent=1)
    print(f'Dapodik: {len(sek)} sekolah aktif berkoordinat, {lama} sekolah referensi 2019 sudah tidak aktif,',
          f'rekap {len(rekap)} kecamatan')

    repo, cab, path, nm = SUMBER['fasyankes']
    for f in baca_qgis2web(unduh(repo, cab, path)):
        p = f['properties']
        tambah(p.get('Nama'), kategori_nama(p.get('Nama', ''), 'kesehatan'), titik(f), p.get('Alamat'), nm, f'https://github.com/{repo}')

    repo, cab, paths, nm = SUMBER['wisata']
    for path in paths:
        for f in baca_qgis2web(unduh(repo, cab, path)):
            p = f['properties']
            if 'RESTO' in path:
                n = p.get('Nama di Google Maps') or p.get('Nama usaha (data USPAR)')
                tambah(n, kategori_nama(n or '', 'kuliner'), titik(f), p.get('Alamat (data USPAR)'), nm, f'https://github.com/{repo}')
            else:
                n = p.get('Wisata')
                bawaan = 'alam' if 'Alam' in path else 'makam' if 'Religi' in path else 'wisata'
                tambah(n, kategori_nama(n or '', bawaan), titik(f), p.get('Alamat'), nm, f'https://github.com/{repo}')

    repo, cab, path, nm = SUMBER['halte']
    for f in baca_qgis2web(unduh(repo, cab, path)):
        tambah(f['properties'].get('Name'), 'halte', titik(f), 'Kota Kediri', nm, f'https://github.com/{repo}')

    for repo, cab, path, nm in SUMBER['desa']:
        for f in baca_qgis2web(unduh(repo, cab, path)):
            p = f['properties']
            n = p.get('Tempat') or p.get('NAMA') or p.get('Nama')
            k = (p.get('Kategori') or '').lower()
            bawaan = {'pendidikan': 'sekolah', 'pemerintahan': 'kantor', 'kesehatan': 'kesehatan', 'masjid': 'masjid',
                      'makam': 'makam', 'lapangan': 'olahraga'}.get(k, 'lainnya')
            tambah(n, kategori_nama(n or '', bawaan) if bawaan == 'lainnya' else bawaan, titik(f), '', nm, f'https://github.com/{repo}')

    repo, cab, path, nm = SUMBER['sma']
    teks = open(unduh(repo, cab, path), encoding='utf-8', errors='ignore').read()
    for r in csv.DictReader(io.StringIO(teks)):
        try:
            lat, lon = float(r['lat']), float(r['long'])
        except (TypeError, ValueError):
            continue
        if BBOX[0] <= lon <= BBOX[2] and BBOX[1] <= lat <= BBOX[3]:
            n = re.sub(r'\b(Sman|Smas|Smkn|Smks|Smk|Man|Mas|Sma)\b', lambda m: m.group(1).upper(), r['schoolName'].title())
            if re.match(r'^(SMA|SMK)', n):     # SMA/SMK sudah ada dari Dapodik; yang dipakai hanya madrasah aliyah
                continue
            tambah(n, 'sekolah', (round(lon, 6), round(lat, 6)), r['schoolAddress'].title(), nm, f'https://github.com/{repo}')

    json.dump({'type': 'FeatureCollection', 'features': fitur}, open(keluar, 'w'), ensure_ascii=False)
    from collections import Counter
    print(f'{keluar}: {len(fitur)} titik', dict(Counter(f['properties']['kategori'] for f in fitur)))


if __name__ == '__main__':
    main()
